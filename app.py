import json, os, tempfile, threading
from urllib.parse import parse_qs, urlsplit
from reports import read, history
from pipeline import process
IMPORT_LOCK = threading.Lock()
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
ROOT = Path(__file__).resolve().parent

class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != "/api/import":
            return self.send_error(404)
        if self.headers.get("Content-Type") != "text/csv" or self.headers.get("X-Retail-Upload") != "1":
            return self.send_error(415)
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return self.send_error(400)
        if not 0 < size <= 5_000_000:
            return self.send_error(413)
        import re
        name = self.headers.get("X-Filename", "upload.csv")
        if not re.fullmatch(r"[a-zA-Z0-9_-][a-zA-Z0-9_. -]{0,100}\.csv", name, re.I):
            name = "upload.csv"
        if not IMPORT_LOCK.acquire(blocking=False):
            return self.send_error(409, "Another import is running")
        try:
            with tempfile.TemporaryDirectory(dir=ROOT) as directory:
                path = Path(directory) / name
                path.write_bytes(self.rfile.read(size))
                process(path, bool(os.getenv("TABLE")))
        except (ValueError, UnicodeError) as error:
            return self.send_error(400, str(error))
        except Exception:
            self.log_error("Import failed. Check the processing service and permissions.")
            return self.send_error(500)
        finally:
            IMPORT_LOCK.release()
        self.send_response(204)
        self.end_headers()

    def do_GET(self):
        route = self.path.split("?")[0]
        if route == "/":
            data, mime = (ROOT/"index.html").read_bytes(), "text/html; charset=utf-8"
        elif route == "/dashboard.js":
            data, mime = (ROOT/"dashboard.js").read_bytes(), "text/javascript; charset=utf-8"
        elif route == "/api/runs":
            data, mime = json.dumps(history()).encode(), "application/json"
        elif route in ("/api/report","/api/sales-by-category","/api/sales-by-region","/api/monthly-trends","/api/order-frequency"):
            key = parse_qs(urlsplit(self.path).query).get("run", ["latest"])[0]
            report = read(key)
            if report is None:
                return self.send_error(404, "Report not found")
            fields = {"/api/sales-by-category":"category", "/api/sales-by-region":"region",
                      "/api/monthly-trends":"month", "/api/order-frequency":"frequency"}
            result = report if route == "/api/report" else report.get(fields[route], {})
            data, mime = json.dumps(result).encode(), "application/json"
        else:
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type",mime)
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        self.wfile.write(data)

if __name__ == "__main__":
    ThreadingHTTPServer((os.getenv("HOST","127.0.0.1"),int(os.getenv("PORT","8080"))),Handler).serve_forever()
