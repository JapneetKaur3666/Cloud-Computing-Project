"""Read completed reports by dataset fingerprint and publish a consistent latest report."""
import json
import os
import re
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def database():
    import boto3
    return boto3.resource("dynamodb").Table(os.environ["TABLE"])

def atomic_write(path, data):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf8", dir=path.parent, delete=False) as handle:
        handle.write(data)
    os.replace(handle.name, path)

def publish(report, cloud):
    data = json.dumps(report, ensure_ascii=True)
    if len(data.encode()) > 390000:
        raise ValueError("The product catalog is too large for one report.")
    key = report["run"]
    if cloud:
        from boto3 import client
        rows = [{"id":{"S":identifier}, "report":{"S":data}, "dataset":{"S":report["dataset"]},
                 "processed":{"S":report["processed"]}} for identifier in (key, "latest")]
        client("dynamodb").transact_write_items(TransactItems=[
            {"Put":{"TableName":os.environ["TABLE"], "Item":row}} for row in rows])
    else:
        folder = ROOT / "runs"
        folder.mkdir(exist_ok=True)
        atomic_write(folder / (key + ".json"), data)
        atomic_write(ROOT / "latest.json", data)

def read(key):
    if key != "latest" and not re.fullmatch("[0-9a-f]{64}", key):
        return None
    if os.environ.get("TABLE"):
        item = database().get_item(Key={"id":key}, ConsistentRead=True).get("Item")
        return json.loads(item["report"]) if item else None
    path = ROOT / "latest.json" if key == "latest" else ROOT / "runs" / (key+".json")
    return json.loads(path.read_text(encoding="utf8")) if path.exists() else None

def history():
    entries = []
    if os.environ.get("TABLE"):
        table = database()
        options = {"ProjectionExpression":"id,dataset,#p", "ExpressionAttributeNames":{"#p":"processed"}}
        while True:
            page = table.scan(**options)
            entries.extend(dict(run=r["id"], dataset=r["dataset"], processed=r["processed"])
                           for r in page["Items"] if r["id"] != "latest" and "processed" in r)
            if "LastEvaluatedKey" not in page:
                break
            options["ExclusiveStartKey"] = page["LastEvaluatedKey"]
    else:
        for path in (ROOT/"runs").glob("*.json"):
            report = json.loads(path.read_text(encoding="utf8"))
            entries.append({key:report[key] for key in ("run","dataset","processed")})
    return sorted(entries, key=lambda r:r["processed"], reverse=True)
