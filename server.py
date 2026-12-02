"""Small same-origin web server and private inquiry API for Duncher India."""

from __future__ import annotations

import hmac
import json
import mimetypes
import os
import re
import sqlite3
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse


ROOT = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get("DUNCHER_DB_PATH", ROOT / "data" / "inquiries.sqlite3"))
MAX_BODY = 8 * 1024
VALID_PLOTS = {
    "Family Plot — 1,500 sq ft",
    "Founder's Plot — 1,200 sq ft",
    "Legacy Plot — 1,800 sq ft",
}
PHONE_RE = re.compile(r"^[+()0-9 .-]{7,24}$")
ALLOWED_FILES = {"index.html", "styles.css", "script.js"}


def connect_db() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_db() -> None:
    with connect_db() as connection:
        connection.execute(
            """CREATE TABLE IF NOT EXISTS inquiries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                name TEXT NOT NULL,
                phone TEXT NOT NULL,
                plot TEXT NOT NULL,
                consent INTEGER NOT NULL CHECK (consent = 1)
            )"""
        )


class InquiryHandler(BaseHTTPRequestHandler):
    server_version = "DuncherInquiry/1.0"

    def end_headers(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; media-src 'self'; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com; script-src 'self'; "
            "connect-src 'self'; object-src 'self'; base-uri 'self'; "
            "frame-ancestors 'none'; form-action 'self'",
        )
        super().end_headers()

    def send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/admin/inquiries":
            self.list_inquiries(parse_qs(parsed.query))
            return

        if parsed.path == "/api/health":
            self.send_json(200, {"ok": True})
            return

        relative = "index.html" if parsed.path == "/" else parsed.path.lstrip("/")
        if relative not in ALLOWED_FILES and not (
            relative.startswith("assets/") or relative.startswith("media/")
        ):
            self.send_error(404, "Not found")
            return
        self.send_static(relative)

    def do_POST(self) -> None:
        if urlparse(self.path).path != "/api/inquiries":
            self.send_error(404, "Not found")
            return

        origin = self.headers.get("Origin")
        if origin:
            origin_host = urlparse(origin).netloc
            if origin_host != self.headers.get("Host", ""):
                self.send_json(403, {"ok": False, "error": "Request origin not allowed."})
                return

        if self.headers.get_content_type() != "application/json":
            self.send_json(415, {"ok": False, "error": "Send the enquiry as JSON."})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if length < 1 or length > MAX_BODY:
            self.send_json(413, {"ok": False, "error": "Enquiry is empty or too large."})
            return

        try:
            payload = json.loads(self.rfile.read(length))
        except (json.JSONDecodeError, UnicodeDecodeError):
            self.send_json(400, {"ok": False, "error": "Enquiry data could not be read."})
            return
        if not isinstance(payload, dict):
            self.send_json(400, {"ok": False, "error": "Enquiry data is invalid."})
            return

        # Honeypot submissions are accepted without saving or confirming an inquiry.
        if str(payload.get("website", "")).strip():
            self.send_json(202, {"ok": True, "message": "Thank you. Your enquiry has been received."})
            return

        name = " ".join(str(payload.get("name", "")).split())[:100]
        phone = " ".join(str(payload.get("phone", "")).split())[:24]
        plot = str(payload.get("plot", ""))
        consent = payload.get("consent") is True

        if len(name) < 2:
            self.send_json(400, {"ok": False, "error": "Enter your name."})
            return
        digits = sum(character.isdigit() for character in phone)
        if not PHONE_RE.fullmatch(phone) or digits < 7:
            self.send_json(400, {"ok": False, "error": "Enter a valid phone number."})
            return
        if plot not in VALID_PLOTS:
            self.send_json(400, {"ok": False, "error": "Choose one of the listed plot sizes."})
            return
        if not consent:
            self.send_json(400, {"ok": False, "error": "Please agree to be contacted about this enquiry."})
            return

        created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        try:
            with connect_db() as connection:
                cursor = connection.execute(
                    "INSERT INTO inquiries (created_at, name, phone, plot, consent) VALUES (?, ?, ?, ?, 1)",
                    (created_at, name, phone, plot),
                )
                inquiry_id = cursor.lastrowid
        except sqlite3.Error:
            self.send_json(500, {"ok": False, "error": "We could not save your enquiry. Please try again."})
            return

        self.send_json(
            201,
            {
                "ok": True,
                "id": inquiry_id,
                "message": "Thanks. Your enquiry has been received. Our team can follow up with you.",
            },
        )

    def list_inquiries(self, query: dict[str, list[str]]) -> None:
        token = os.environ.get("DUNCHER_ADMIN_TOKEN", "")
        supplied = self.headers.get("Authorization", "")
        if not token or len(token) < 32:
            self.send_json(503, {"ok": False, "error": "Admin access is not configured on this server."})
            return
        if not supplied.startswith("Bearer ") or not hmac.compare_digest(supplied[7:], token):
            self.send_json(401, {"ok": False, "error": "Unauthorized."})
            return

        try:
            limit = max(1, min(int(query.get("limit", ["100"])[0]), 500))
        except ValueError:
            limit = 100
        try:
            with connect_db() as connection:
                rows = connection.execute(
                    "SELECT id, created_at, name, phone, plot FROM inquiries ORDER BY id DESC LIMIT ?",
                    (limit,),
                ).fetchall()
        except sqlite3.Error:
            self.send_json(500, {"ok": False, "error": "Inquiry records could not be read."})
            return
        self.send_json(200, {"ok": True, "inquiries": [dict(row) for row in rows]})

    def send_static(self, relative: str) -> None:
        candidate = (ROOT / relative).resolve()
        try:
            if relative.startswith(("assets/", "media/")):
                candidate.relative_to((ROOT / relative.split("/", 1)[0]).resolve())
            else:
                candidate.relative_to(ROOT)
        except ValueError:
            self.send_error(404, "Not found")
            return
        if not candidate.is_file():
            self.send_error(404, "Not found")
            return
        content_type = mimetypes.guess_type(candidate.name)[0] or "application/octet-stream"
        if content_type.startswith("text/") or content_type in {"application/javascript", "image/svg+xml"}:
            content_type += "; charset=utf-8"
        size = candidate.stat().st_size
        range_header = self.headers.get("Range") if relative.startswith("media/") else None
        start, end, status = 0, size - 1, 200
        if range_header:
            match = re.fullmatch(r"bytes=(\d*)-(\d*)", range_header.strip())
            if not match or size == 0:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            first, last = match.groups()
            if first:
                start = int(first)
                end = min(int(last), size - 1) if last else size - 1
            elif last:
                suffix_length = int(last)
                start = max(0, size - suffix_length)
            else:
                start = size
            if start >= size or end < start:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            status = 206
        with candidate.open("rb") as asset:
            asset.seek(start)
            body = asset.read(end - start + 1)
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        if relative.startswith("media/"):
            self.send_header("Accept-Ranges", "bytes")
            if status == 206:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format_string: str, *args: object) -> None:
        # Avoid retaining client IP addresses or submitted personal details in logs.
        return


def main() -> None:
    initialize_db()
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8769"))
    server = ThreadingHTTPServer((host, port), InquiryHandler)
    print(f"Duncher India server listening on http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
