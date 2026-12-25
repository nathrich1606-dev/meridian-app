"""Reconstruit data/*.csv.gz depuis les archives officielles de Binance (bougies de 4 h)."""
import csv, gzip, io, sys, time, zipfile, datetime as dt, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
BASE = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision/data/spot"
OUT = Path(__file__).resolve().parent.parent / "data"

def get(url):
    for essai in range(4):
        try: raw = urllib.request.urlopen(url, timeout=30).read(); break
        except urllib.error.HTTPError as e:
            if e.code == 404: return []
            if essai == 3: raise
        except OSError:
            if essai == 3: raise
        time.sleep(1 + essai)
    z = zipfile.ZipFile(io.BytesIO(raw))
    rows = []
    for r in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]))):
        if not r[0].isdigit(): continue
        t = int(r[0])
        t = t // 1000 if t > 10**14 else t          # microsecondes depuis 2025
        rows.append((t // 1000, *r[1:5]))
    return rows

def main():
    today = dt.date.today()
    for sym in ("PAXGUSDT", "BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT"):
        urls, y, m = [], 2017, 8
        while (y, m) < (today.year, today.month):
            urls.append(f"{BASE}/monthly/klines/{sym}/4h/{sym}-4h-{y}-{m:02}.zip")
            y, m = (y + 1, 1) if m == 12 else (y, m + 1)
        for d in range(1, today.day):
            urls.append(f"{BASE}/daily/klines/{sym}/4h/{sym}-4h-{today.year}-{today.month:02}-{d:02}.zip")
        with ThreadPoolExecutor(8) as ex: parts = list(ex.map(get, urls))
        miss = [u.rsplit('/', 1)[1] for u, p in zip(urls, parts) if not p]
        rows = sorted({r[0]: r for p in parts for r in p}.values())
        with gzip.open(OUT / f"{sym}.csv.gz", "wt", newline="") as f: csv.writer(f).writerows(rows)
        gaps = [(rows[i-1][0], (rows[i][0]-rows[i-1][0])/3600) for i in range(1, len(rows)) if rows[i][0]-rows[i-1][0] != 14400]
        print(sym, len(rows), dt.datetime.fromtimestamp(rows[0][0], dt.UTC), dt.datetime.fromtimestamp(rows[-1][0], dt.UTC), "absents", miss, "trous", len(gaps), max((g[1] for g in gaps), default=0), "h")
if __name__ == "__main__": main()
