"""
Photo / video / document storage.

Uploads are sent as the raw request body (not multipart) and streamed straight
to disk, so a long phone video never has to fit in memory or be written twice.
The file type is decided by its first bytes, never by its name or the
browser's claim, and only known media types are accepted - nothing that a
browser could run as a page (HTML, SVG) is ever stored or served.
"""
import logging
import os
import re
from datetime import datetime
from urllib.parse import unquote

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, Response, StreamingResponse
from PIL import Image, ImageOps
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import MEDIA_DIR, get_db
from app.models import HealthRecord, Media, Moment, new_uid, utcnow

try:  # iPhone photos; without it they're stored fine, just not previewed
    from pillow_heif import register_heif_opener

    register_heif_opener()
except ImportError:
    pass

log = logging.getLogger("babymonitor.media")
router = APIRouter(prefix="/api/media")

MAX_UPLOAD_BYTES = int(os.environ.get("MAX_UPLOAD_MB", "4096")) * 1024 * 1024
MAX_POSTER_BYTES = 10 * 1024 * 1024
THUMB_SIZE = (640, 640)
VIEW_SIZE = (2048, 2048)
CHUNK = 1024 * 1024

UID_RE = re.compile(r"^[0-9a-f]{32}$")
# every (kind, mime, ext) that can be stored
TYPES = {
    "jpg": ("image", "image/jpeg"),
    "png": ("image", "image/png"),
    "gif": ("image", "image/gif"),
    "webp": ("image", "image/webp"),
    "heic": ("image", "image/heic"),
    "avif": ("image", "image/avif"),
    "mp4": ("video", "video/mp4"),
    "mov": ("video", "video/quicktime"),
    "webm": ("video", "video/webm"),
    "pdf": ("document", "application/pdf"),
}
HEIC_BRANDS = {b"heic", b"heix", b"hevc", b"heim", b"heis", b"mif1", b"msf1"}


def sniff_ext(head: bytes) -> str | None:
    if head.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    if head.startswith(b"%PDF-"):
        return "pdf"
    if head.startswith(b"\x1a\x45\xdf\xa3"):
        return "webm"
    if head[4:8] == b"ftyp":
        brand = head[8:12]
        if brand in HEIC_BRANDS:
            return "heic"
        if brand in (b"avif", b"avis"):
            return "avif"
        return "mov" if brand == b"qt  " else "mp4"
    if head[4:8] in (b"moov", b"mdat", b"wide", b"free"):  # old QuickTime files
        return "mov"
    return None


def original_path(m: Media) -> str:
    return os.path.join(MEDIA_DIR, f"{m.uid}.{m.ext}")


def thumb_path(uid: str) -> str:
    return os.path.join(MEDIA_DIR, f"{uid}.thumb.jpg")


def view_path(uid: str) -> str:
    return os.path.join(MEDIA_DIR, f"{uid}.view.jpg")


def _save_jpeg(img: Image.Image, size: tuple[int, int], dest: str, quality: int) -> None:
    copy = img.copy()
    copy.thumbnail(size)
    if copy.mode in ("RGBA", "LA", "P", "PA"):  # transparent areas become white, not black
        copy = copy.convert("RGBA")
        background = Image.new("RGB", copy.size, (255, 255, 255))
        background.paste(copy, mask=copy.getchannel("A"))
        copy = background
    copy.convert("RGB").save(dest, "JPEG", quality=quality, optimize=True)


def _exif_taken_at(img: Image.Image) -> str | None:
    try:
        exif = img.getexif()
        raw = exif.get_ifd(0x8769).get(0x9003) or exif.get(0x0132)  # DateTimeOriginal, else DateTime
        taken = datetime.strptime(str(raw).strip("\x00 ")[:19], "%Y:%m:%d %H:%M:%S")
        return taken.strftime("%Y-%m-%dT%H:%M")
    except Exception:  # missing or malformed EXIF is normal
        return None


def _process_image(m: Media) -> None:
    """Dimensions, capture date, thumbnail and screen-sized copy. A picture
    Pillow can't read is still kept - it just has no preview."""
    try:
        with Image.open(original_path(m)) as src:
            m.taken_at = _exif_taken_at(src)
            img = ImageOps.exif_transpose(src)
            m.width, m.height = img.size
            _save_jpeg(img, THUMB_SIZE, thumb_path(m.uid), 82)
            m.has_thumb = True
            # a GIF's copy would lose its animation; the original is shown instead
            if m.ext != "gif":
                _save_jpeg(img, VIEW_SIZE, view_path(m.uid), 88)
                m.has_view = True
    except Exception as err:
        log.warning("no preview for %s.%s: %s", m.uid, m.ext, err)


def media_out(m: Media) -> dict:
    base = f"/api/media/{m.uid}"
    return {
        "uid": m.uid,
        "kind": m.kind,
        "mime": m.mime,
        "filename": m.filename,
        "size": m.size,
        "width": m.width,
        "height": m.height,
        "taken_at": m.taken_at,
        "url": base,
        "view_url": f"{base}/view" if m.has_view else base,
        "thumb_url": f"{base}/thumb" if m.has_thumb else None,
        "immich": m.immich_id is not None,
    }


def delete_files(m: Media) -> None:
    for path in (original_path(m), thumb_path(m.uid), view_path(m.uid)):
        try:
            os.remove(path)
        except FileNotFoundError:
            pass


async def stream_to_file(request: Request, path: str, max_bytes: int) -> int:
    """Request body -> file; removes the partial file if anything goes wrong
    (too big, connection lost, disk full)."""
    size = 0
    try:
        with open(path, "wb") as f:
            async for chunk in request.stream():
                size += len(chunk)
                if size > max_bytes:
                    raise HTTPException(413, f"File is larger than {max_bytes // (1024 * 1024)} MB")
                await run_in_threadpool(f.write, chunk)
    except BaseException:
        if os.path.exists(path):
            os.remove(path)
        raise
    return size


def require_filename(request: Request) -> str:
    """The X-Filename header (percent-encoded). Required: a custom header is
    something other websites can't send here without the browser asking first,
    so a random page can't push files into the app."""
    raw = request.headers.get("x-filename")
    if not raw:
        raise HTTPException(400, "X-Filename header is required")
    return os.path.basename(unquote(raw).replace("\\", "/"))[:300]


@router.post("")
async def upload(request: Request, db: Session = Depends(get_db)):
    """`X-Upload-Id` (32 hex digits, made up by the sender) becomes the file's
    uid, so a phone that doesn't know whether a file arrived can send it again."""
    filename = require_filename(request)
    uid = request.headers.get("x-upload-id") or new_uid()
    if not UID_RE.match(uid):
        raise HTTPException(400, "X-Upload-Id must be 32 hex digits")
    tmp = os.path.join(MEDIA_DIR, f"{uid}.{new_uid()}.part")
    size = await stream_to_file(request, tmp, MAX_UPLOAD_BYTES)
    if known := _find(uid, db):
        os.remove(tmp)
        return media_out(known)
    try:
        with open(tmp, "rb") as f:
            ext = sniff_ext(f.read(16))
        if ext is None:
            raise HTTPException(415, "Only photos, videos and PDF files can be added")
        kind, mime = TYPES[ext]
        m = Media(uid=uid, kind=kind, mime=mime, ext=ext, filename=filename, size=size)
        m.has_thumb = m.has_view = False
        os.replace(tmp, original_path(m))
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise

    def finish() -> dict:
        if kind == "image":
            _process_image(m)
        db.add(m)
        db.commit()
        return media_out(m)

    try:
        return await run_in_threadpool(finish)
    except IntegrityError:  # arrived twice at the same moment; the files are the same
        db.rollback()
        return media_out(get_media(uid, db))
    except BaseException:
        delete_files(m)
        raise


class FileName(BaseModel):
    name: str = Field(max_length=300)
    size: int


class KnownIn(BaseModel):
    files: list[FileName] = Field(max_length=5000)


@router.post("/known")
def known_files(body: KnownIn, db: Session = Depends(get_db)):
    """Which of these files (by name and exact size) are in a moment or health
    record already - so importing a folder again adds only what is new. Gives
    their positions in the list."""
    rows = db.execute(
        select(Media.filename, Media.size)
        .outerjoin(Moment, Moment.id == Media.moment_id)
        .outerjoin(HealthRecord, HealthRecord.id == Media.health_id)
        .where(
            or_(
                Media.moment_id.is_not(None) & Moment.deleted_at.is_(None),
                Media.health_id.is_not(None) & HealthRecord.deleted_at.is_(None),
            )
        )
    )
    have = {(name, size) for name, size in rows}
    return {"known": [i for i, f in enumerate(body.files) if (f.name, f.size) in have]}


def _find(uid: str, db: Session) -> Media | None:
    return db.execute(select(Media).where(Media.uid == uid)).scalars().first()


def get_media(uid: str, db: Session) -> Media:
    m = _find(uid, db) if UID_RE.match(uid) else None
    if m is None:
        raise HTTPException(404, "File not found")
    return m


@router.put("/{uid}/poster")
async def upload_poster(uid: str, request: Request, db: Session = Depends(get_db)):
    """A still for a video, grabbed by the browser that uploads it (the server
    has no video decoder)."""
    m = get_media(uid, db)
    if m.kind != "video":
        raise HTTPException(400, "Only videos take a poster")
    tmp = os.path.join(MEDIA_DIR, f"{uid}.{new_uid()}.part")
    await stream_to_file(request, tmp, MAX_POSTER_BYTES)

    def finish() -> dict:
        try:
            with Image.open(tmp) as img:
                m.width, m.height = img.size
                _save_jpeg(img, THUMB_SIZE, thumb_path(uid), 82)
        except Exception as err:
            raise HTTPException(415, "Poster is not a readable image") from err
        finally:
            os.remove(tmp)
        m.has_thumb = True
        db.commit()
        return media_out(m)

    return await run_in_threadpool(finish)


@router.delete("/{uid}")
def discard(uid: str, db: Session = Depends(get_db)):
    """Drop an upload that was never saved with a moment or health record.
    Anything attached is removed by editing that entry instead."""
    m = get_media(uid, db)
    if m.moment_id is not None or m.health_id is not None:
        raise HTTPException(409, "This file belongs to a saved entry")
    db.delete(m)
    db.commit()
    delete_files(m)
    return {"ok": True}


# contents never change under a uid, so browsers may keep them
HEADERS = {
    "Cache-Control": "private, max-age=31536000, immutable",
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; sandbox",
}


def _parse_range(header: str, size: int) -> tuple[int, int] | None:
    """A single "bytes=a-b" range as inclusive (start, end); None = ignore the
    header and send everything. Raises 416 when it lies outside the file."""
    match = re.fullmatch(r"bytes=(\d*)-(\d*)", header.strip())
    if not match or match.group(1) == match.group(2) == "":
        return None
    first, last = match.groups()
    if first == "":
        start, end = max(0, size - int(last)), size - 1
    else:
        start, end = int(first), min(int(last), size - 1) if last else size - 1
    if start >= size or start > end:
        raise HTTPException(416, "Range not satisfiable", headers={"Content-Range": f"bytes */{size}"})
    return start, end


def _file_slice(path: str, start: int, end: int):
    with open(path, "rb") as f:
        f.seek(start)
        left = end - start + 1
        while left > 0:
            chunk = f.read(min(CHUNK, left))
            if not chunk:
                return
            left -= len(chunk)
            yield chunk


@router.get("/{uid}")
def original(uid: str, request: Request, download: bool = False, db: Session = Depends(get_db)) -> Response:
    """The untouched original. Supports byte ranges: Safari refuses to play a
    video without them, and everyone needs them for seeking."""
    m = get_media(uid, db)
    if m.immich_id:
        from app import immich  # it builds on this module

        return immich.original(m, request, download, db)
    path = original_path(m)
    if not os.path.exists(path):
        raise HTTPException(404, "File is missing on the server")
    headers = {**HEADERS, "Accept-Ranges": "bytes"}
    if m.kind == "document":
        del headers["Content-Security-Policy"]  # sandboxing breaks the built-in PDF viewers
    if download:
        return FileResponse(path, media_type=m.mime, filename=m.filename or f"{uid}.{m.ext}", headers=headers)
    size = os.path.getsize(path)
    span = _parse_range(request.headers["range"], size) if "range" in request.headers else None
    if span is None:
        return FileResponse(path, media_type=m.mime, headers=headers)
    start, end = span
    headers["Content-Range"] = f"bytes {start}-{end}/{size}"
    headers["Content-Length"] = str(end - start + 1)
    return StreamingResponse(_file_slice(path, start, end), status_code=206, media_type=m.mime, headers=headers)


@router.get("/{uid}/info")
def info(uid: str, db: Session = Depends(get_db)) -> dict:
    """Has this upload arrived?"""
    return media_out(get_media(uid, db))


@router.get("/{uid}/thumb")
def thumb(uid: str, db: Session = Depends(get_db)):
    path = thumb_path(get_media(uid, db).uid)
    if not os.path.exists(path):
        raise HTTPException(404, "No preview")
    return FileResponse(path, media_type="image/jpeg", headers=HEADERS)


@router.get("/{uid}/view")
def view(uid: str, db: Session = Depends(get_db)):
    path = view_path(get_media(uid, db).uid)
    if not os.path.exists(path):
        raise HTTPException(404, "No preview")
    return FileResponse(path, media_type="image/jpeg", headers=HEADERS)


def purge_detached(db: Session, older_than: datetime) -> int:
    """Delete files that have belonged to nothing since before `older_than`."""
    rows = (
        db.execute(
            select(Media).where(
                Media.moment_id.is_(None), Media.health_id.is_(None), Media.detached_at < older_than
            )
        ).scalars().all()
    )
    for m in rows:
        db.delete(m)
    db.commit()
    for m in rows:
        delete_files(m)
    return len(rows)


def attached(db: Session, owner: str, ids: list[int] | None = None) -> dict[int, list[dict]]:
    """Files by the id of what they belong to; `owner` is "moment_id" or
    "health_id". A short list of `ids` spares reading all the others."""
    column = getattr(Media, owner)
    files: dict[int, list[dict]] = {}
    mine = column.in_(ids) if ids is not None and len(ids) <= 500 else column.is_not(None)
    # plain rows: building thousands of objects takes longer than the query
    for f in db.execute(select(*Media.__table__.c).where(mine).order_by(Media.sort_order, Media.id)):
        files.setdefault(getattr(f, owner), []).append(media_out(f))
    return files


def sync_attached(db: Session, owner: str, owner_id: int, uids: list[str]) -> None:
    """Make exactly these files, in this order, belong to the moment or record."""
    wanted = list(dict.fromkeys(uids))
    found = {m.uid: m for m in db.execute(select(Media).where(Media.uid.in_(wanted))).scalars()} if wanted else {}
    for i, uid in enumerate(wanted):
        m = found.get(uid)
        if m is None:
            raise HTTPException(400, f"Unknown file {uid}")
        if getattr(m, owner) != owner_id and (m.moment_id or m.health_id):
            raise HTTPException(409, "A file already belongs to another entry")
        setattr(m, owner, owner_id)
        m.sort_order, m.detached_at = i, None
    for m in db.execute(select(Media).where(getattr(Media, owner) == owner_id)).scalars():
        if m.uid not in found:
            detach(m, utcnow())


def detach(m: Media, at: datetime) -> None:
    m.moment_id, m.health_id, m.detached_at = None, None, at
