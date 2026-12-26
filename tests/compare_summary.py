# SPDX-License-Identifier: MIT
"""Compare two strict JSON summaries. Ignore only root run metadata.

Usage: python tests/compare_summary.py FRESH_SUMMARY GOLDEN_SUMMARY
"""
import json
from math import isfinite
from pathlib import Path
import sys


def _unique(pairs):
    result = {}
    for field, value in pairs:
        if field in result:
            raise ValueError(f"duplicate JSON key {field!r}")
        result[field] = value
    return result


def _number(text):
    x = float(text)
    if not isfinite(x):
        raise ValueError("non-finite number")
    return x


def load(path):
    doc = json.loads(Path(path).read_text(encoding="utf-8-sig"), object_pairs_hook=_unique,
                     parse_float=_number, parse_constant=_number)
    if not isinstance(doc, dict):
        raise ValueError("expected a summary object")
    return {k: v for k, v in doc.items() if k not in ("environment", "generated_at")}


def differences(left, right, path="$"):
    if type(left) is not type(right):
        yield f"{path}: {type(left).__name__} != {type(right).__name__}"
    elif isinstance(left, dict):
        for key in sorted(set(left) | set(right)):
            child = f"{path}.{key}"
            if key not in left or key not in right:
                yield f"{child}: absent from {'fresh' if key not in left else 'published'} summary"
            else:
                yield from differences(left[key], right[key], child)
    elif isinstance(left, list):
        if len(left) != len(right):
            yield f"{path}: length {len(left)} != {len(right)}"
        for i, (a, b) in enumerate(zip(left, right)):
            yield from differences(a, b, f"{path}[{i}]")
    elif left != right:
        yield f"{path}: {left!r} != {right!r}"


def main(argv):
    if len(argv) != 3:
        raise SystemExit(__doc__)
    try:
        mismatch = next(differences(load(argv[1]), load(argv[2])), None)
    except (ValueError, OSError) as error:
        raise SystemExit(f"Invalid summary: {error}") from error
    if mismatch:
        raise SystemExit(f"First summary difference at {mismatch}")
    print("Summary matches (only root environment and generated_at excluded).")


if __name__ == "__main__":
    main(sys.argv)
