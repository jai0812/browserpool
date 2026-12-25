"""A small page owned by this project, served only to this computer."""

import threading
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

READY_SELECTOR = "body[data-ready='yes']"
PAGE = b"""<!doctype html>
<meta charset="utf-8">
<title>BrowserPool test page</title>
<link rel="icon" href="data:,">
<body><h1>BrowserPool test page</h1><ul id="rows"></ul>
<script>
  const rows = document.getElementById("rows");
  for (let i = 0; i < 200; i++) {
    const row = document.createElement("li");
    row.textContent = "Row " + i;
    rows.append(row);
  }
  document.body.dataset.ready = "yes";
</script>
"""


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(PAGE)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(PAGE)

    def log_message(self, format: str, *args: Any) -> None:
        """Keep request lines out of the terminal."""


@contextmanager
def fixture_page() -> Iterator[str]:
    """Serve the page on a free local port and give its address."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/"
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
