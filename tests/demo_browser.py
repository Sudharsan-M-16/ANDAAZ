"""Serve only the reviewed test ZIP under an unguessable loopback path."""

import re
import secrets
import subprocess
from contextlib import closing, suppress
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from zipfile import ZipFile

import pytest

from test_demo_scope import demo, dummy

TYPES = {
    ".html": "text/html; charset=utf-8",
    ".vtt": "text/vtt",
    ".json": "application/json",
    ".webm": "video/webm",
    ".jpg": "image/jpeg",
    ".txt": "text/plain; charset=utf-8",
}


def test_local_only_playback_and_removal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(demo, "OUT", tmp_path / "exports")
    plan = demo.plan()
    decision = dummy(plan)
    receipt = demo.export(lambda: decision)
    archive = demo.OUT / (decision.review_key + ".zip")
    base = "/recipes/" + secrets.token_hex(16) + "/"
    allowed = {base + item.name: item.name for item in plan.assets}

    class Preview(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            pass

        def do_GET(self) -> None:
            member = allowed.get(self.path)
            if (
                member is None
                or not archive.is_file()
                or self.headers.get("Host") != f"127.0.0.1:{server.server_port}"
            ):
                self.send_error(404)
                return
            with ZipFile(archive) as z:
                raw = z.read(member)
            start, end = 0, len(raw) - 1
            partial = self.headers.get("Range")
            if partial:
                m = re.fullmatch(r"bytes=(\d+)-(\d*)", partial)
                if m is None or int(m[1]) > min(end, int(m[2] or end)):
                    self.send_error(416)
                    return
                start, end = int(m[1]), min(end, int(m[2] or end))
            self.send_response(206 if partial else 200)
            if partial:
                self.send_header("Content-Range", f"bytes {start}-{end}/{len(raw)}")
            self.send_header("Content-Type", TYPES[Path(member).suffix])
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(end - start + 1))
            self.end_headers()
            with suppress(BrokenPipeError, ConnectionResetError):
                self.wfile.write(raw[start : end + 1])

    with ThreadingHTTPServer(("127.0.0.1", 0), Preview) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}" + base
            with demo.rehearse(lambda: decision) as preview:
                subprocess.run(
                    ["node", "scripts/product/demo-check.mjs", str(preview), url],
                    check=True,
                    timeout=80,
                )
            assert not preview.exists()
            demo.withdraw(receipt.model_copy(update={"confirmed": True}))
            for path in allowed:
                with closing(HTTPConnection("127.0.0.1", server.server_port, timeout=2)) as client:
                    client.request("GET", path)
                    response = client.getresponse()
                    assert response.status == 404
                    response.read()
            assert len(allowed) == 27
            print("All 27 routes returned 404 after verified withdrawal. Temporary preview absent.")
        finally:
            server.shutdown()
            thread.join(timeout=3)
            assert not thread.is_alive()
