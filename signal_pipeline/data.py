"""Read approved real datasets only; never generate or silently substitute records."""
import argparse
import hashlib
import io
import json
import shutil
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "data/catalog.json"
RAW = ROOT / "data/raw"
REPORTS = ROOT / "reports/v2"
ARTIFACTS = ROOT / "artifacts/v2"


def catalog():
    return json.loads(CATALOG.read_text())["datasets"]


def approved(dataset_id):
    entry = next((x for x in catalog() if x["id"] == dataset_id), None)
    if entry is None or entry["status"] != "approved":
        raise ValueError(f"{dataset_id}: not approved for active training")
    return entry


def archive_path(dataset_id):
    approved(dataset_id)
    return RAW / dataset_id / "source.zip"


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_table(dataset_id, member):
    entry = approved(dataset_id)
    if member not in entry["files"]:
        raise ValueError(f"{member}: not declared in approved dataset {dataset_id}")
    with zipfile.ZipFile(archive_path(dataset_id)) as z:
        if "::" in member:
            outer, inner = member.split("::")
            with zipfile.ZipFile(io.BytesIO(z.read(outer))) as nested:
                with nested.open(inner) as source:
                    return pd.read_csv(source, sep=";")
        with z.open(member) as source:
            return pd.read_csv(source)


def download(dataset_id, overwrite=False):
    entry = approved(dataset_id)
    target = archive_path(dataset_id)
    if target.exists() and not overwrite:
        with zipfile.ZipFile(target):
            pass
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_suffix(".part")
    try:
        request = urllib.request.Request(entry["download"], headers={"User-Agent": "Signal-to-Pipeline/0.2"})
        with urllib.request.urlopen(request, timeout=90) as response, temp.open("wb") as out:
            shutil.copyfileobj(response, out)
        with zipfile.ZipFile(temp) as archive:
            if archive.testzip() is not None:
                raise ValueError("Invalid archive checksum")
        temp.replace(target)
    finally:
        temp.unlink(missing_ok=True)
    return target


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, allow_nan=False, sort_keys=True) + "\n")


def audit():
    results = []
    for entry in catalog():
        row = {k: entry[k] for k in ("id", "workspace", "status", "source", "provenance")}
        if entry["status"] == "approved":
            path = archive_path(entry["id"])
            row["local_status"] = "available" if path.exists() else "missing"
            if path.exists():
                row.update(sha256=sha256(path), archive_bytes=path.stat().st_size, tables=[])
                try:
                    for member in entry["files"]:
                        frame = read_table(entry["id"], member)
                        row["tables"].append({
                            "member": member, "rows": len(frame), "columns": len(frame.columns),
                            "duplicate_rows": int(frame.duplicated().sum()),
                            "missing_by_column": {str(k): int(v) for k, v in frame.isna().sum().items() if v},
                        })
                except (ValueError, KeyError, zipfile.BadZipFile, pd.errors.ParserError) as exc:
                    row["local_status"] = "invalid"
                    row["error"] = type(exc).__name__
        else:
            row["local_status"] = "not_ingested"
        results.append(row)
    write_json(REPORTS / "dataset_audit.json", results)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["download", "audit"])
    parser.add_argument("datasets", nargs="*")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    if args.command == "download":
        for dataset_id in args.datasets or [x["id"] for x in catalog() if x["status"] == "approved"]:
            print(dataset_id, download(dataset_id, overwrite=args.overwrite))
    else:
        results = audit()
        for row in results:
            print(row["id"], row["status"], row["local_status"])
        if any(r["local_status"] == "invalid" for r in results):
            raise SystemExit(1)


if __name__ == "__main__":
    main()
