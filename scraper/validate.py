"""Validate docs/data/taplist.json against scraper/schema/taplist.schema.json."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = ROOT / "scraper" / "schema" / "taplist.schema.json"
DATA = ROOT / "docs" / "data" / "taplist.json"


def validate(data_path: Path = DATA) -> list[str]:
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    data = json.loads(data_path.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)
    errors = [f"{'/'.join(map(str, e.absolute_path)) or '<root>'}: {e.message}" for e in validator.iter_errors(data)]
    ids = [v["id"] for v in data.get("venues", [])]
    dupes = {i for i in ids if ids.count(i) > 1}
    if dupes:
        errors.append(f"duplicate venue ids: {sorted(dupes)}")
    return errors


def main() -> int:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DATA
    errors = validate(path)
    if errors:
        print(f"INVALID {path}")
        for e in errors[:25]:
            print("  -", e)
        return 1
    print(f"OK {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
