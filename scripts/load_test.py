"""Measure workshop reads against a running SlotSync instance."""
import argparse
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.request import urlopen

parser = argparse.ArgumentParser()
parser.add_argument("origin")
parser.add_argument("--clients", type=int, default=10)
parser.add_argument("--requests", type=int, default=100)
args = parser.parse_args()


def read_workshop(index):
    started = time.perf_counter()
    path = "/api/v1/workshops" + ("/1" if index % 2 else "")
    with urlopen(args.origin.rstrip("/") + path, timeout=10) as response:
        response.read()
    return (time.perf_counter() - started) * 1000


started = time.perf_counter()
with ThreadPoolExecutor(args.clients) as pool:
    timings = sorted(pool.map(read_workshop, range(args.requests)))
elapsed = time.perf_counter() - started
print(f"{len(timings)} successful reads, {len(timings)/elapsed:.1f} requests/s, "
      f"p95 {timings[(95*len(timings)-1)//100]:.1f} ms")
