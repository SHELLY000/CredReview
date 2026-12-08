"""Read-only drift check between a fresh evaluate summary and the published one.

Usage: python tests/compare_summary.py FRESH_SUMMARY GOLDEN_SUMMARY

Compares the two JSON documents field by field and exits non-zero on any
difference. Fields carrying environment information (the ``environment``
block) and the generation timestamp (``generated_at``) are skipped, because
they legitimately vary between runs. Nothing is written back to the published
artifacts.
"""
import json
import sys

# Environment and wall-clock metadata that must not fail the drift check.
VOLATILE_KEYS = ("environment", "generated_at")


def strip_environment(node):
    if isinstance(node, dict):
        return {key: strip_environment(value)
                for key, value in node.items() if key not in VOLATILE_KEYS}
    if isinstance(node, list):
        return [strip_environment(item) for item in node]
    return node


def collect_differences(prefix, left, right, differences):
    if isinstance(left, dict) and isinstance(right, dict):
        for key in sorted(set(left) | set(right)):
            name = f"{prefix}.{key}" if prefix else key
            collect_differences(name, left.get(key), right.get(key), differences)
    elif left != right:
        differences.append(f"{prefix}: {left!r} != {right!r}")


def main(argv):
    if len(argv) != 3:
        raise SystemExit(__doc__)
    with open(argv[1], encoding="utf-8") as handle:
        fresh = strip_environment(json.load(handle))
    with open(argv[2], encoding="utf-8") as handle:
        golden = strip_environment(json.load(handle))
    differences = []
    collect_differences("", fresh, golden, differences)
    if differences:
        print("Summary drift detected (environment/generated_at fields ignored):")
        for line in differences:
            print(" ", line)
        raise SystemExit(1)
    print("Fresh summary matches the published reproduction summary "
          "(environment/generated_at fields ignored).")


if __name__ == "__main__":
    main(sys.argv)
