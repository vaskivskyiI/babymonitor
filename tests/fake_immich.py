"""A stand-in for Immich: just the requests MyChild makes, answering in the
shape of its OpenAPI description (checked against 4.0.0-rc.0). Run it directly
to try the screens: python tests/fake_immich.py 2283"""
import io
import json
import re
import ssl
import sys
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from PIL import Image

ALL = {"asset.read", "asset.view", "asset.download", "album.read", "person.read"}


def self_signed(path, name="immich.home"):
    """Writes key and certificate to `path`; returns the SHA-256 fingerprint."""
    from datetime import datetime, timedelta

    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    key = ec.generate_private_key(ec.SECP256R1())
    who = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, name)])
    now = datetime(2026, 1, 1)
    cert = (
        x509.CertificateBuilder().subject_name(who).issuer_name(who).public_key(key.public_key())
        .serial_number(x509.random_serial_number()).not_valid_before(now).not_valid_after(now + timedelta(days=3650))
        .sign(key, hashes.SHA256())
    )
    pem = serialization.Encoding.PEM
    private = key.private_bytes(pem, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    with open(path, "wb") as f:
        f.write(private + cert.public_bytes(pem))
    return cert.fingerprint(hashes.SHA256()).hex()


def authority(name="Home CA"):
    """(key, certificate) of a made-up certificate authority."""
    from datetime import datetime

    from cryptography import x509
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec

    key = ec.generate_private_key(ec.SECP256R1())
    who = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, name)])
    cert = (
        x509.CertificateBuilder().subject_name(who).issuer_name(who).public_key(key.public_key())
        .serial_number(x509.random_serial_number()).not_valid_before(datetime(2026, 1, 1)).not_valid_after(datetime(2036, 1, 1))
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )
    return key, cert


def issue(path, ca, address="127.0.0.1"):
    """A certificate for `address` from that authority, written to `path`."""
    import ipaddress
    from datetime import datetime

    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    key = ec.generate_private_key(ec.SECP256R1())
    cert = (
        x509.CertificateBuilder().subject_name(x509.Name([])).issuer_name(ca[1].subject).public_key(key.public_key())
        .serial_number(x509.random_serial_number()).not_valid_before(datetime(2026, 1, 1)).not_valid_after(datetime(2036, 1, 1))
        .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address(address))]), critical=True)
        .sign(ca[0], hashes.SHA256())
    )
    pem = serialization.Encoding.PEM
    private = key.private_bytes(pem, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    with open(path, "wb") as f:
        f.write(private + cert.public_bytes(pem))


def _id(n):
    return str(uuid.UUID(int=n))


def _asset(n, day, **extra):
    return {
        "id": _id(n), "type": "IMAGE", "originalFileName": f"IMG_{n}.jpg", "originalMimeType": "image/jpeg",
        "localDateTime": f"{day}T10:{n % 60:02}:00.000Z", "fileCreatedAt": f"{day}T08:{n % 60:02}:00.000Z",
        "isTrashed": False, "visibility": "timeline", "duration": None, "exifInfo": {"fileSizeInByte": 1000 + n}, **extra,
    }


class FakeImmich:
    def __init__(self, port=0, cert=None):
        self.keys = {"full-key": ALL}
        self.assets = [_asset(n, f"2026-{1 + n % 9:02}-{1 + n % 27:02}") for n in range(1, 131)]
        self.assets += [
            _asset(200, "2026-10-05", type="VIDEO", originalFileName="party.mov", originalMimeType="video/quicktime", duration=4000),
            # just after midnight on the 4th in Ljubljana, still the 3rd in UTC
            _asset(204, "2026-10-04", localDateTime="2026-10-04T00:30:00.000Z", fileCreatedAt="2026-10-03T22:30:00.000Z"),
            _asset(201, "2026-10-06", isTrashed=True),
            _asset(202, "2026-10-06", visibility="hidden"),
            _asset(203, "2026-10-07", originalFileName="raw.dng", originalMimeType="image/x-adobe-dng"),
        ]
        self.album = {"id": _id(900), "albumName": "Seaside", "assetCount": 3, "endDate": "2026-05-01T00:00:00.000Z"}
        self.album_assets = {_id(n) for n in (1, 2, 200)}
        self.video = bytes(range(256)) * 40
        self.log = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args):
                pass

            def reply(self, status, body, kind="application/json", **headers):
                data = body if isinstance(body, bytes) else json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(data)))
                for k, v in headers.items():
                    self.send_header(k.replace("_", "-"), v)
                self.end_headers()
                self.wfile.write(data)

            def handle_any(self):
                length = int(self.headers.get("content-length") or 0)
                body = json.loads(self.rfile.read(length) or "{}") if length else {}
                outer.answer(self, body)

            do_GET = do_POST = handle_any

        self.server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        if cert:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.load_cert_chain(cert)
            self.server.socket = context.wrap_socket(self.server.socket, server_side=True, do_handshake_on_connect=False)
        self.url = f"{'https' if cert else 'http'}://127.0.0.1:{self.server.server_port}"

    def start(self):
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def stop(self):
        self.server.shutdown()
        self.server.server_close()

    def answer(self, h, body):
        url = urlsplit(h.path)
        path, query = url.path.removeprefix("/api"), parse_qs(url.query)
        self.log.append((h.command, path, h.headers.get("x-api-key")))
        if path == "/server/ping":
            return h.reply(200, {"res": "pong"})
        granted = self.keys.get(h.headers.get("x-api-key"))
        if granted is None:
            return h.reply(401, {"message": "Invalid API key"})

        def allowed(permission):
            if permission not in granted:
                h.reply(403, {"message": f"Missing required permission: {permission}"})
            return permission in granted

        if path == "/search/metadata":
            return allowed("asset.read") and h.reply(200, self.search(body))
        if path == "/albums":
            return allowed("album.read") and h.reply(200, [self.album])
        if path == "/people":
            people = [{"id": _id(800), "name": "Mia", "isHidden": False}, {"id": _id(801), "name": "", "isHidden": False}]
            return allowed("person.read") and h.reply(200, {"people": people, "total": 2, "hidden": 0})
        m = re.fullmatch(r"/assets/([0-9a-f-]{36})(/.+)?", path)
        asset = m and next((a for a in self.assets if a["id"] == m.group(1)), None)
        if not asset:
            return h.reply(400, {"message": "Not found or no asset.read access"})
        n, rest = uuid.UUID(asset["id"]).int, m.group(2)
        if rest is None:
            return allowed("asset.read") and h.reply(200, asset)
        if rest == "/thumbnail":
            size = (1440, 960) if query["size"] == ["preview"] else (250, 167)
            buf = io.BytesIO()
            Image.new("RGB", size, (n * 37 % 256, n * 91 % 256, n * 53 % 256)).save(buf, "WEBP" if size[0] == 250 else "JPEG")
            return allowed("asset.view") and h.reply(200, buf.getvalue(), "image/webp" if size[0] == 250 else "image/jpeg")
        if rest == "/original":
            return allowed("asset.download") and h.reply(200, b"the original " + asset["id"].encode(), asset["originalMimeType"])
        if rest == "/video/playback" and allowed("asset.view"):
            span = re.fullmatch(r"bytes=(\d+)-(\d*)", h.headers.get("range", ""))
            if not span:
                return h.reply(200, self.video, "video/mp4", Accept_Ranges="bytes")
            a, b = int(span[1]), int(span[2] or len(self.video) - 1)
            where = f"bytes {a}-{b}/{len(self.video)}"
            return h.reply(206, self.video[a : b + 1], "video/mp4", Accept_Ranges="bytes", Content_Range=where)

    def search(self, body):
        found = sorted(self.assets, key=lambda a: a["localDateTime"], reverse=body.get("order") != "asc")
        if "albumIds" in body:
            found = [a for a in found if a["id"] in self.album_assets and body["albumIds"] == [self.album["id"]]]
        if "personIds" in body:
            found = [a for a in found if uuid.UUID(a["id"]).int % 2]
        if "type" in body:
            found = [a for a in found if a["type"] == body["type"]]
        found = [a for a in found if body.get("takenAfter", "") <= a["fileCreatedAt"] <= body.get("takenBefore", "9")]
        page, size = body.get("page", 1), body.get("size", 250)
        items = found[(page - 1) * size : page * size]
        more = str(page + 1) if len(found) > page * size else None
        return {"assets": {"items": items, "count": len(items), "nextPage": more, "nextCursor": more}}


if __name__ == "__main__":
    if len(sys.argv) > 2:  # a file to put a self-signed certificate in
        print(self_signed(sys.argv[2]))
    fake = FakeImmich(int(sys.argv[1]), *sys.argv[2:3])
    print(fake.url, "key: full-key", flush=True)
    fake.server.serve_forever()
