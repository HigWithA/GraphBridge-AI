"""Fetch pinned sources or verify the local cache without network access."""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

DATA = Path(__file__).resolve().parents[1] / "data"


def verify(offline=True):
    raw = DATA / "raw"
    raw.mkdir(exist_ok=True)
    for name, source in json.loads((DATA / "sources.json").read_text()).items():
        path = raw / name
        if path.exists() or offline:
            content = path.read_bytes()
        else:
            with urlopen(source["url"], timeout=60) as stream:
                content = stream.read()
        if hashlib.sha256(content).hexdigest() != source["sha256"]:
            raise ValueError(f"Checksum mismatch: {name}. Preserve and inspect before replacing.")
        if not path.exists():
            path.write_bytes(content)
        print("OK", name)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--offline", action="store_true")
    verify(cli.parse_args().offline)
