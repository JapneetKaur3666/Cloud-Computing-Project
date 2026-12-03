"""Hadoop Streaming mapper and reducer. Monetary amounts use integer paise."""
import sys, json
from itertools import groupby

def map_row(row):
    amount = row["paise"] * row["quantity"]
    for key in ("month", "region", "category"):
        yield [key, row[key]], amount
    yield ["product", row["product"]], row["quantity"]
    yield ["order", [row["month"], row["order_id"]]], 1

def mapped(rows):
    for row in rows:
        for key, value in map_row(row):
            yield json.dumps(key) + "\t" + str(value)

def reduced(lines):
    pairs = (line.rstrip("\n").split("\t") for line in lines)
    for key, values in groupby(pairs, lambda pair: pair[0]):
        kind, label = json.loads(key)
        total = sum(int(pair[1]) for pair in values)
        yield [kind, label, 1 if kind == "order" else total]

if __name__ == "__main__":
    if sys.argv[1] == "map":
        for item in mapped(map(json.loads, sys.stdin)):
            print(item)
    else:
        for item in reduced(sys.stdin):
            print(json.dumps(item))
