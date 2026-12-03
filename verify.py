"""Run reproducible checks without touching your saved reports or AWS resources."""
import io
import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import app
import reports
from pipeline import ROOT, process, read_orders

class Request:
    def __init__(self, data):
        self.input = io.BytesIO(data)
        self.output = bytearray()
    def makefile(self, *args):
        return self.input
    def sendall(self, data):
        self.output.extend(data)

def request(route, data=None):
    headers = ""
    if data is not None:
        headers = f"Content-Type: text/csv\r\nX-Retail-Upload: 1\r\nContent-Length: {len(data)}\r\n"
    wire = f"{'GET' if data is None else 'POST'} {route} HTTP/1.0\r\n{headers}\r\n".encode()
    socket = Request(wire + (data or b""))
    app.Handler(socket, ("local", 0), None)
    head, body = bytes(socket.output).split(b"\r\n\r\n", 1)
    return int(head.split()[1]), body

class SalesReportTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(self.directory.cleanup)
        folder = patch.object(reports, "ROOT", Path(self.directory.name))
        folder.start()
        self.addCleanup(folder.stop)
        env = patch.dict(os.environ, {"TABLE":""})
        env.start()
        self.addCleanup(env.stop)
        self.raw = (ROOT / "orders.csv").read_bytes()

    def test_sql_reconciliation(self):
        report = process(ROOT / "orders.csv")
        with sqlite3.connect(":memory:") as db:
            db.execute("create table sales (order_id, month, amount, units, product, category, region)")
            for r in read_orders(self.raw):
                db.execute("insert into sales values (?,?,?,?,?,?,?)",
                           (r["order_id"],r["month"],r["paise"]*r["quantity"],r["quantity"],r["product"],r["category"],r["region"]))
            self.assertEqual(db.execute("select count(distinct order_id),sum(amount) from sales").fetchone(),
                             (report["orders"], report["revenue"]))
            for field, expr, group in (("product","sum(units)","product"),("region","sum(amount)","region"),
                                        ("category","sum(amount)","category"),("month","sum(amount)","month"),
                                        ("frequency","count(distinct order_id)","month")):
                self.assertEqual(report[field], dict(db.execute(f"select {group},{expr} from sales group by {group}")))

    def test_import_history_and_invalid_file(self):
        self.assertEqual(request("/api/import",self.raw)[0],204)
        first = json.loads(request("/api/report")[1])
        self.assertEqual((first["orders"],first["revenue"]),(6,350000))
        changed = self.raw.replace(b"North,2,150",b"North,3,150")
        self.assertEqual(request("/api/import",changed)[0],204)
        self.assertEqual(request("/api/import",b"wrong header\n1")[0],400)
        latest = json.loads(request("/api/report")[1])
        self.assertEqual(latest["revenue"],365000)
        self.assertEqual(json.loads(request("/api/report?run="+first["run"])[1]),first)
        self.assertEqual(len(json.loads(request("/api/runs")[1])),2)
        self.assertEqual(json.loads(request("/api/order-frequency")[1]),{"2026-01":2,"2026-02":2,"2026-03":2})
        self.assertEqual(request("/api/report?run=missing")[0],404)
        self.assertIn(b"Sales overview",request("/")[1])

if __name__ == "__main__":
    unittest.main()
