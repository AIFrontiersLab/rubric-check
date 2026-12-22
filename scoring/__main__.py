"""Command-line entry point for local recording and replay."""
import argparse
import json
from pathlib import Path
import sys

from .review import build
from .sources import read


def render(report):
    return json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["record", "verify"])
    parser.add_argument("batch", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    try:
        report = build(args.batch)
        expected = render(report)
        if args.action == "verify":
            actual, _ = read(args.report)
            if render(actual) != expected:
                raise ValueError("report differs from replay")
            print(f"verified {report['change']}")
            return 0
        with args.report.open("x", encoding="utf-8") as stream:
            stream.write(expected)
    except FileExistsError:
        print("error: report already exists", file=sys.stderr)
        return 2
    except (ValueError, OSError, RecursionError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    for row in report["records"]:
        print(row["id"], row["score"], row["status"])
    for row in report["requests"]:
        print(row["id"], row["next"])
    print(f"{report['change']} {report['recommendation']} | "
          f"scored={len(report['records'])} held={report['holds']} "
          f"missing={len(report['requests'])}")
    return int(report["recommendation"] == "hold")


if __name__ == "__main__":
    sys.exit(main())
