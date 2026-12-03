"""Verify a deployed lab by reconciling its S3 source, API, DynamoDB and HDFS."""
import hashlib
import json
import os
import subprocess
import urllib.request
from pipeline import read_orders

def main():
    import boto3
    with urllib.request.urlopen("http://127.0.0.1:8080/api/report", timeout=8) as response:
        report = json.load(response)
    run = report["run"]
    raw = boto3.client("s3").get_object(Bucket=os.environ["BUCKET"], Key="raw/"+run+".csv")["Body"].read()
    assert hashlib.sha256(raw).hexdigest() == run, "Source fingerprint mismatch"
    rows = list(read_orders(raw))
    assert sum(r["paise"]*r["quantity"] for r in rows) == report["revenue"]
    assert len({r["order_id"] for r in rows}) == report["orders"]
    db = boto3.resource("dynamodb").Table(os.environ["TABLE"])
    assert json.loads(db.get_item(Key={"id":run}, ConsistentRead=True)["Item"]["report"]) == report
    result = subprocess.run(["hdfs","dfsadmin","-report"],check=True,capture_output=True,text=True)
    assert "Live datanodes (1)" in result.stdout, "Expected one live HDFS data node"
    print("PASS: original S3 object, API totals, stored DynamoDB report and single-node HDFS health.")
    print(report["dataset"], "-", report["orders"], "orders")

if __name__ == "__main__":
    main()
