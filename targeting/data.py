"""Downloads the X5 RetailHero files and checks each one arrived complete."""
import hashlib
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
SOURCE = "https://github.com/maks-sh/scikit-uplift-data/releases/download/x5-v1/"
# SHA-256 of purchases as published on the release page. The two small files are checked by row count when they are read.
PURCHASES_SHA = "f280ae96125909f528218c5939763a05a169d6c742a18b53fcb6f422c04826f7"
FILES = ("uplift_train.csv.gz", "clients.csv.gz", "purchases.csv.gz")


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        path = RAW / name
        if not path.exists():
            part = path.with_suffix(".part")
            print(f"Downloading {name}", flush=True)
            urllib.request.urlretrieve(SOURCE + name, part)
            part.rename(path)
    if sha256(RAW / "purchases.csv.gz") != PURCHASES_SHA:
        raise SystemExit("purchases.csv.gz is incomplete or changed. Delete it and run again.")


if __name__ == "__main__":
    download()
    print("Data ready in", RAW)
