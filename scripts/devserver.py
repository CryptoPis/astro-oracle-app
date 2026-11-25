"""A quiet local static server for the dev tools (serves dist/: the demo build of the page and the room's files)."""
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Server(ThreadingHTTPServer):
    request_queue_size = 128   # the room loads many modules at once; the default backlog (5) refused some on Windows
    daemon_threads = True


def serve(directory=None):
    """Starts a server on a free port in a background thread; stop it with .shutdown()."""
    handler = partial(Quiet, directory=str(directory or DIST))
    httpd = Server(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd
