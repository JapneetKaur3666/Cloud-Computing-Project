from contextlib import nullcontext
import argparse, csv, hashlib, io, json, os, subprocess, tempfile
from datetime import date, datetime, timezone
from reports import publish
from decimal import Decimal
from pathlib import Path
from job import mapped, reduced

ROOT = Path(__file__).resolve().parent

def read_orders(raw):
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    required = set("order_id date product category region quantity unit_price".split())
    if not required.issubset(reader.fieldnames or []):
        raise ValueError("Required columns: " + ", ".join(sorted(required)))
    orders = {}
    for row in reader:
        try:
            data = {k: row[k].strip() for k in required}
            if not all(data.values()):
                raise ValueError("empty field")
            day = date.fromisoformat(data["date"])
            money = Decimal(data["unit_price"]) * 100
            qty = int(data["quantity"])
            if qty <= 0 or not money.is_finite() or money < 0 or money != int(money):
                raise ValueError("invalid quantity or price")
            if orders.setdefault(data["order_id"], day) != day:
                raise ValueError("one order has multiple dates")
            yield dict(data, quantity=qty, paise=int(money), month=day.strftime("%Y-%m"))
        except (ValueError, ArithmeticError, AttributeError) as error:
            raise ValueError(f"Invalid CSV row {reader.line_num}: {error}") from error

def hadoop(rows, temp):
    import uuid
    directory = "/retail/" + uuid.uuid4().hex
    def run(*args, **kw):
        return subprocess.run(args, check=True, **kw)
    source = temp / "lines"
    with source.open("w", encoding="utf8") as f:
        for row in rows:
            print(json.dumps(row), file=f)
    run("hdfs","dfs","-mkdir","-p",directory)
    try:
        run("hdfs","dfs","-put",str(source),directory+"/input")
        run("hadoop","jar",os.environ["STREAMING_JAR"],"-files",str(ROOT/"job.py"),
            "-mapper","python3 job.py map","-reducer","python3 job.py reduce",
            "-input",directory+"/input","-output",directory+"/out")
        result = run("hdfs","dfs","-cat",directory+"/out/part-*",capture_output=True,text=True)
        return [json.loads(x) for x in result.stdout.splitlines()]
    finally:
        run("hdfs","dfs","-rm","-r",directory)

def process(path, cloud=False):
    raw = Path(path).read_bytes()
    key = hashlib.sha256(raw).hexdigest()
    rows = read_orders(raw)
    with (tempfile.TemporaryDirectory() if cloud else nullcontext()) as tmp:
        if cloud:
            import boto3
            boto3.client("s3").put_object(Bucket=os.environ["BUCKET"],Key="raw/"+key+".csv",Body=raw)
            stored = boto3.client("s3").get_object(Bucket=os.environ["BUCKET"],Key="raw/"+key+".csv")
            results = hadoop(read_orders(stored["Body"].read()),Path(tmp))
        else:
            results = reduced(sorted(mapped(rows)))
        report = {k:{} for k in ("category","region","month","product","frequency")}
        count = 0
        for kind,label,value in results:
            if kind == "order":
                month = label[0]
                report["frequency"][month] = report["frequency"].get(month, 0) + 1
                count += 1
            else:
                report[kind][label] = value
    if not count:
        raise ValueError("No orders in file")
    report.update(orders=count,revenue=sum(report["month"].values()),dataset=Path(path).name,run=key)
    report["processed"] = datetime.now(timezone.utc).isoformat()
    publish(report, cloud)
    return report

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("csv")
    parser.add_argument("--cloud",action="store_true")
    args = parser.parse_args()
    report = process(args.csv,args.cloud)
    print(f"Published {report['orders']} orders from {report['dataset']}.")


