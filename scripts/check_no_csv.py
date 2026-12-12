"""Reject CSV files in the Git index while allowing local analysis outputs."""
from pathlib import Path
import argparse
import subprocess
import sys


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    result = subprocess.run(
        ["git", "-C", str(args.repo), "ls-files", "--cached", "-z"],
        capture_output=True,
        check=True,
    )
    files = result.stdout.decode("utf-8", errors="surrogateescape").split("\0")
    violations = sorted({name for name in files if name.lower().endswith(".csv")})
    if violations:
        print(f"Blocked: {len(violations)} CSV file(s) are tracked or staged.", file=sys.stderr)
        print("Keep them locally; remove them from Git tracking with git rm --cached.", file=sys.stderr)
        for name in violations[:15]:
            print(f"  {name}", file=sys.stderr)
        if len(violations) > 15:
            print(f"  ... and {len(violations) - 15} more", file=sys.stderr)
        return 1
    print("CSV policy passed: no CSV files are tracked or staged; local files are allowed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
