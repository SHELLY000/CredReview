# SPDX-License-Identifier: MIT
"""Check every original file in the local distribution, without network access."""
from hashlib import sha256
from pathlib import Path
import sys


def main():
    root = Path(__file__).resolve().parents[1]
    failed=[]
    names=set()
    for line in (root/"SHA256SUMS.txt").read_text(encoding="utf8").splitlines():
        expected, name = line.split("  ",1)
        path=(root/name).resolve()
        if not path.is_relative_to(root) or name in names:
            raise ValueError("Invalid manifest entry")
        names.add(name)
        if not path.is_file() or sha256(path.read_bytes()).hexdigest()!=expected:
            failed.append(name)
    if failed or not names:
        print("Missing or changed:",failed)
        return 1
    print(f"Verified {len(names)} original distribution files.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
