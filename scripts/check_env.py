#!/usr/bin/env python3
"""Print the SpaceGW-Lens runtime environment snapshot.

Run from the repository root, preferably with the project virtual environment:

    .venv/bin/python scripts/check_env.py
    .venv/bin/python scripts/check_env.py --json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.config import load_config  # noqa: E402
from core.environment import collect_environment  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="print a JSON snapshot")
    args = parser.parse_args()

    config = load_config()
    report = collect_environment(config.project_root)

    if args.json:
        print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
        return 0 if report.ready else 1

    print(f"{report.project_name} {report.project_version}")
    print(f"captured (UTC): {report.captured_at_utc}")
    print(f"python: {report.python_version} ({report.python_executable})")
    print(f"platform: {report.platform}")
    print(f"cpu_count: {report.cpu_count}")
    print(f"git_commit: {report.git_commit or '—'}  git_dirty: {report.git_dirty}")
    print(f"lal_data_path: {report.lal_data_path or '(unset)'}")
    print("\npackages:")
    for pkg in report.packages:
        flag = "OK " if pkg.available else "---"
        need = "required" if pkg.required else "optional"
        version = pkg.version or "—"
        print(f"  [{flag}] {pkg.key:20s} {version:12s} {need:8s} {pkg.role}")

    print("\nmissing required:", ", ".join(report.missing_required) or "none")
    print("ready:", report.ready)
    return 0 if report.ready else 1


if __name__ == "__main__":
    raise SystemExit(main())
