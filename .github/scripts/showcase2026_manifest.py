#!/usr/bin/env python3
"""Rebuild showcase2026/manifest.json from one JSON file per student."""

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path("showcase2026")
PROJECTS = ROOT / "projects"
OUT = ROOT / "manifest.json"


def load_validator():
    path = Path(__file__).with_name("showcase2026_validate.py")
    spec = importlib.util.spec_from_file_location("showcase2026_validate", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    validator = load_validator()
    items = []
    errors = []
    for path in sorted(PROJECTS.glob("*.json"), key=lambda item: item.name.lower()):
        errors.extend(validator.validate_login(path.stem))
        items.append(json.loads(path.read_text(encoding="utf-8")))

    if errors:
        print("\n".join(errors))
        return 1

    items.sort(key=lambda item: item["login"].lower())
    OUT.write_text(json.dumps(items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(items)} projects")
    return 0


if __name__ == "__main__":
    sys.exit(main())
