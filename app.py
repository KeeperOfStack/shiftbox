#!/usr/bin/env python3
"""Shiftbox: a tiny self-hosted file drop and text editor."""

from __future__ import annotations

import html
import os
import posixpath
import shutil
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Iterable

DATA_DIR = Path(os.environ.get("SHIFTBOX_DATA", "/data")).resolve()
HOST = os.environ.get("SHIFTBOX_HOST", "0.0.0.0")
PORT = int(os.environ.get("SHIFTBOX_PORT", "8099"))
MAX_UPLOAD_BYTES = int(os.environ.get("SHIFTBOX_MAX_UPLOAD_BYTES", str(1024 * 1024 * 1024)))

TEXT_EXTENSIONS = {
    ".txt", ".md", ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".conf",
    ".csv", ".log", ".py", ".js", ".ts", ".html", ".css", ".sh", ".env",
}


def safe_join(raw: str = "") -> Path:
    """Resolve a user-supplied relative path under DATA_DIR, rejecting traversal."""
    decoded = urllib.parse.unquote(raw).replace("\\", "/")
    normalized = posixpath.normpath("/" + decoded).lstrip("/")
    candidate = (DATA_DIR / normalized).resolve()
    if candidate != DATA_DIR and DATA_DIR not in candidate.parents:
        raise ValueError("path escapes data directory")
    return candidate


def relative(path: Path) -> str:
    return "" if path == DATA_DIR else path.relative_to(DATA_DIR).as_posix()


def human_size(size: int) -> str:
    units = ["B", "KB", "MB", "GB", "TB"]
    value = float(size)
    for unit in units:
        if value < 1024 or unit == units[-1]:
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} {unit}"
        value /= 1024
    return f"{size} B"


def is_text_file(path: Path) -> bool:
    return path.suffix.lower() in TEXT_EXTENSIONS


class ShiftboxHandler(BaseHTTPRequestHandler):
    server_version = "Shiftbox/0.1"

    def do_GET(self) -> None:
        path, query = self._parsed()
        try:
            if path == "/healthz":
                self._send_text("ok\n")
            elif path == "/download":
                self._download(query.get("path", [""])[0])
            elif path == "/edit":
                self._edit_form(query.get("path", [""])[0])
            elif path == "/delete":
                self._delete_form(query.get("path", [""])[0])
            else:
                self._index(query.get("path", [""])[0])
        except ValueError as exc:
            self._error(HTTPStatus.BAD_REQUEST, str(exc))
        except FileNotFoundError:
            self._error(HTTPStatus.NOT_FOUND, "not found")

    def do_POST(self) -> None:
        path, query = self._parsed()
        try:
            if path == "/upload":
                self._upload(query.get("path", [""])[0])
            elif path == "/save":
                self._save(query.get("path", [""])[0])
            elif path == "/mkdir":
                self._mkdir(query.get("path", [""])[0])
            elif path == "/delete":
                self._delete(query.get("path", [""])[0])
            else:
                self._error(HTTPStatus.NOT_FOUND, "unknown endpoint")
        except ValueError as exc:
            self._error(HTTPStatus.BAD_REQUEST, str(exc))
        except FileNotFoundError:
            self._error(HTTPStatus.NOT_FOUND, "not found")

    def log_message(self, format: str, *args: object) -> None:
        print(f"{self.client_address[0]} - {format % args}", flush=True)

    def _parsed(self) -> tuple[str, dict[str, list[str]]]:
        parsed = urllib.parse.urlparse(self.path)
        return parsed.path, urllib.parse.parse_qs(parsed.query)

    def _read_body(self) -> bytes:
        length = int(self.headers.get("content-length", "0"))
        if length > MAX_UPLOAD_BYTES:
            raise ValueError(f"request is too large; max is {human_size(MAX_UPLOAD_BYTES)}")
        return self.rfile.read(length)

    def _send(self, body: bytes, status: HTTPStatus = HTTPStatus.OK, content_type: str = "text/html; charset=utf-8") -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_text(self, text: str, status: HTTPStatus = HTTPStatus.OK) -> None:
        self._send(text.encode("utf-8"), status, "text/plain; charset=utf-8")

    def _redirect(self, target: str) -> None:
        self.send_response(HTTPStatus.SEE_OTHER)
        self.send_header("Location", target)
        self.end_headers()

    def _error(self, status: HTTPStatus, message: str) -> None:
        self._send(self._page("Error", f"<p>{html.escape(message)}</p><p><a href='/'>Back</a></p>").encode(), status)

    def _index(self, raw_path: str) -> None:
        folder = safe_join(raw_path)
        folder.mkdir(parents=True, exist_ok=True)
        if not folder.is_dir():
            raise ValueError("path is not a directory")
        rel = relative(folder)
        rows = []
        if rel:
            parent = Path(rel).parent.as_posix()
            if parent == ".":
                parent = ""
            rows.append(f"<tr><td>📁</td><td><a href='/?path={urllib.parse.quote(parent)}'>..</a></td><td></td><td></td></tr>")
        for child in sorted(folder.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
            child_rel = relative(child)
            quoted = urllib.parse.quote(child_rel)
            name = html.escape(child.name)
            if child.is_dir():
                rows.append(f"<tr><td>📁</td><td><a href='/?path={quoted}'>{name}/</a></td><td></td><td><a href='/delete?path={quoted}'>delete</a></td></tr>")
            else:
                edit = f" · <a href='/edit?path={quoted}'>edit</a>" if is_text_file(child) else ""
                rows.append(f"<tr><td>📄</td><td>{name}</td><td>{human_size(child.stat().st_size)}</td><td><a href='/download?path={quoted}'>download</a>{edit} · <a href='/delete?path={quoted}'>delete</a></td></tr>")
        crumbs = html.escape("/" + rel if rel else "/")
        body = f"""
<section class='panel'>
  <h2>{crumbs}</h2>
  <form action='/upload?path={urllib.parse.quote(rel)}' method='post' enctype='application/octet-stream'>
    <label>Upload file <input type='file' name='file' required></label>
    <button>Upload</button>
    <p class='hint'>This simple server accepts raw uploads from modern browsers using the file input below.</p>
  </form>
  <form action='/mkdir?path={urllib.parse.quote(rel)}' method='post'>
    <input name='name' placeholder='new-folder or note.txt'>
    <button>Create folder/file</button>
  </form>
</section>
<section class='panel'><table><thead><tr><th></th><th>Name</th><th>Size</th><th>Actions</th></tr></thead><tbody>{''.join(rows) or '<tr><td colspan=4>Empty.</td></tr>'}</tbody></table></section>
<script>
document.querySelector("form[action^='/upload']").addEventListener('submit', async (event) => {{
  event.preventDefault();
  const file = event.target.querySelector('input[type=file]').files[0];
  if (!file) return;
  const url = event.target.action + '&filename=' + encodeURIComponent(file.name);
  const response = await fetch(url, {{method: 'POST', body: file}});
  if (response.ok) location.reload(); else alert(await response.text());
}});
</script>
"""
        self._send(self._page("Shiftbox", body).encode())

    def _upload(self, raw_path: str) -> None:
        folder = safe_join(raw_path)
        folder.mkdir(parents=True, exist_ok=True)
        query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        filename = query.get("filename", [""])[0]
        if not filename:
            raise ValueError("missing filename")
        target = safe_join(posixpath.join(relative(folder), filename))
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(self._read_body())
        self._redirect("/?path=" + urllib.parse.quote(relative(folder)))

    def _download(self, raw_path: str) -> None:
        target = safe_join(raw_path)
        if not target.is_file():
            raise FileNotFoundError
        body = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Disposition", f"attachment; filename={target.name!r}")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _edit_form(self, raw_path: str) -> None:
        target = safe_join(raw_path)
        if target.exists() and not target.is_file():
            raise ValueError("can only edit files")
        text = target.read_text("utf-8") if target.exists() else ""
        q = urllib.parse.quote(relative(target))
        body = f"""
<section class='panel'>
  <h2>Edit {html.escape('/' + relative(target))}</h2>
  <form action='/save?path={q}' method='post'>
    <textarea name='content'>{html.escape(text)}</textarea>
    <button>Save</button>
    <a class='button' href='/?path={urllib.parse.quote(relative(target.parent))}'>Cancel</a>
  </form>
</section>
"""
        self._send(self._page("Edit", body).encode())

    def _save(self, raw_path: str) -> None:
        target = safe_join(raw_path)
        body = self._read_body().decode("utf-8", "replace")
        fields = urllib.parse.parse_qs(body, keep_blank_values=True)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(fields.get("content", [""])[0], "utf-8")
        self._redirect("/?path=" + urllib.parse.quote(relative(target.parent)))

    def _mkdir(self, raw_path: str) -> None:
        folder = safe_join(raw_path)
        body = self._read_body().decode("utf-8", "replace")
        name = urllib.parse.parse_qs(body).get("name", [""])[0].strip()
        if not name:
            raise ValueError("missing name")
        target = safe_join(posixpath.join(relative(folder), name))
        if "." in Path(name).name:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.touch(exist_ok=True)
        else:
            target.mkdir(parents=True, exist_ok=True)
        self._redirect("/?path=" + urllib.parse.quote(relative(folder)))

    def _delete_form(self, raw_path: str) -> None:
        target = safe_join(raw_path)
        body = f"""
<section class='panel'>
  <h2>Delete {html.escape('/' + relative(target))}?</h2>
  <form action='/delete?path={urllib.parse.quote(relative(target))}' method='post'>
    <button class='danger'>Delete permanently</button>
    <a class='button' href='/?path={urllib.parse.quote(relative(target.parent))}'>Cancel</a>
  </form>
</section>
"""
        self._send(self._page("Delete", body).encode())

    def _delete(self, raw_path: str) -> None:
        target = safe_join(raw_path)
        parent = relative(target.parent)
        if target.is_dir():
            shutil.rmtree(target)
        elif target.exists():
            target.unlink()
        else:
            raise FileNotFoundError
        self._redirect("/?path=" + urllib.parse.quote(parent))

    def _page(self, title: str, body: str) -> str:
        return f"""<!doctype html>
<html lang='en'>
<head>
  <meta charset='utf-8'>
  <meta name='viewport' content='width=device-width, initial-scale=1'>
  <title>{html.escape(title)}</title>
  <style>
    :root {{ color-scheme: dark; --bg:#0f172a; --panel:#111827; --text:#e5e7eb; --muted:#94a3b8; --line:#334155; --accent:#38bdf8; --danger:#fb7185; }}
    body {{ margin:0; font-family: system-ui, sans-serif; background:var(--bg); color:var(--text); }}
    header {{ padding: 2rem; background: linear-gradient(135deg, #0f172a, #1e293b); border-bottom:1px solid var(--line); }}
    main {{ max-width: 960px; margin: 0 auto; padding: 1rem; }}
    .panel {{ background:var(--panel); border:1px solid var(--line); border-radius:16px; padding:1rem; margin:1rem 0; box-shadow:0 10px 30px #0004; }}
    a {{ color:var(--accent); text-decoration:none; }} a:hover {{ text-decoration:underline; }}
    table {{ width:100%; border-collapse:collapse; }} th, td {{ padding:.7rem; border-bottom:1px solid var(--line); text-align:left; }}
    input, textarea, button, .button {{ border-radius:10px; border:1px solid var(--line); padding:.65rem .8rem; margin:.25rem; background:#020617; color:var(--text); }}
    button, .button {{ background:#075985; cursor:pointer; display:inline-block; }} .danger {{ background:#881337; }}
    textarea {{ width:100%; min-height:55vh; box-sizing:border-box; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }}
    .hint {{ color:var(--muted); font-size:.9rem; }}
  </style>
</head>
<body><header><h1>📦 Shiftbox</h1><p>Shared directory upload, download, and text editing.</p></header><main>{body}</main></body></html>"""


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    httpd = ThreadingHTTPServer((HOST, PORT), ShiftboxHandler)
    print(f"Shiftbox serving {DATA_DIR} on http://{HOST}:{PORT}", flush=True)
    httpd.serve_forever()


if __name__ == "__main__":
    main()
