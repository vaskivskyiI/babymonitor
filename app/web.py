"""How pages, scripts and answers travel: compressed, and scripts cached."""
import asyncio
import gzip
import hashlib
from pathlib import Path

STATIC_DIR = Path("app/static")
TEXT_TYPES = (b"application/json", b"text/", b"application/javascript", b"image/svg+xml", b"application/manifest")
MIN_SIZE = 1000
# big files and streams, sent as they are
AS_IS = ("/api/media", "/api/backup", "/api/immich/assets")


def asset_version() -> str:
    """Changes only when one of the files does, so that a restart doesn't make
    every phone download everything again."""
    digest = hashlib.sha256()
    for path in sorted(STATIC_DIR.iterdir()):
        digest.update(path.name.encode() + b"\0" + path.read_bytes())
    return digest.hexdigest()[:12]


class CompressMiddleware:
    """Gzip for text. Starlette's own also squeezes photos and downloads,
    which costs time and saves nothing."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"].startswith(AS_IS):
            return await self.app(scope, receive, send)
        accepts = b"gzip" in dict(scope["headers"]).get(b"accept-encoding", b"")
        immutable = scope["path"].startswith("/static/") and scope["query_string"].startswith(b"v=")
        start, parts = None, []

        async def wrapped(message):
            nonlocal start
            if message["type"] == "http.response.start":
                headers = dict(message["headers"])
                if immutable and message["status"] == 200:
                    message["headers"] = [*message["headers"], (b"cache-control", b"public, max-age=31536000, immutable")]
                text = headers.get(b"content-type", b"").startswith(TEXT_TYPES) and b"content-encoding" not in headers
                if not (accepts and text and message["status"] == 200 and scope["method"] == "GET"):
                    return await send(message)
                start = message
                return
            if start is None:
                return await send(message)
            parts.append(message.get("body", b""))
            if message.get("more_body"):
                return
            body = b"".join(parts)
            headers = [h for h in start["headers"] if h[0] != b"content-length"] + [(b"vary", b"Accept-Encoding")]
            if len(body) >= MIN_SIZE:
                # a big answer must not hold up the others meanwhile
                body = await asyncio.to_thread(gzip.compress, body, 5) if len(body) > 200_000 else gzip.compress(body, 5)
                headers.append((b"content-encoding", b"gzip"))
            headers.append((b"content-length", str(len(body)).encode()))
            await send({**start, "headers": headers})
            await send({"type": "http.response.body", "body": body})

        await self.app(scope, receive, wrapped)
