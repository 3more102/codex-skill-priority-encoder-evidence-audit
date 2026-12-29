#!/usr/bin/env python3
"""Check explicitly supplied, stateless priority-encoder evidence."""
import argparse
import json
import os
import re
import stat
import sys
from pathlib import Path

MAX_BYTES = 1_048_576
MAX_CASES = 4096
MAX_WIDTH = 256
MASK = re.compile(r"0x[0-9a-f]+", re.ASCII)


class InvalidInput(ValueError):
    """Malformed or out-of-scope evidence."""


def pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise InvalidInput(f"duplicate object key: {key!r}")
        result[key] = value
    return result


def no_constant(value):
    raise InvalidInput(f"nonfinite JSON value: {value}")


def no_float(value):
    raise InvalidInput("floating-point JSON values are not supported")


def read_file(path):
    # Reject special files/symlinks before opening, then validate the descriptor.
    # O_NONBLOCK/O_NOFOLLOW additionally protect against a pathname race on
    # platforms that expose these flags. Never read more than MAX_BYTES+1.
    if not stat.S_ISREG(path.lstat().st_mode):
        raise InvalidInput("input must be a regular, non-symlink file")
    flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
    flags |= getattr(os, "O_BINARY", 0)
    fd = os.open(path, flags)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise InvalidInput("input must be a regular file")
        if info.st_size > MAX_BYTES:
            raise InvalidInput("input exceeds byte limit")
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise InvalidInput("input exceeds byte limit")
    return json.loads(
        data.decode("utf-8"),
        object_pairs_hook=pairs,
        parse_constant=no_constant,
        parse_float=no_float,
    )


def audit(payload):
    if type(payload) is not dict or set(payload) != {"cases"}:
        raise InvalidInput("root must contain exactly a cases array")
    cases = payload["cases"]
    if type(cases) is not list or not 1 <= len(cases) <= MAX_CASES:
        raise InvalidInput(f"cases must contain 1..{MAX_CASES} entries")
    required = {"id", "width", "mask", "priority"}
    optional = {"observed_valid", "observed_index"}
    seen = set()
    rows = []
    counts = dict.fromkeys(("PASS", "FAIL", "REVIEW"), 0)
    for position, row in enumerate(cases):
        def error(message):
            raise InvalidInput(f"case {position}: {message}")

        if type(row) is not dict or not required <= row.keys() or row.keys() - (required | optional):
            error("required keys or unsupported fields")
        key = row["id"]
        if type(key) is not str or not 1 <= len(key) <= 128 or any(0xD800 <= ord(c) <= 0xDFFF for c in key):
            error("id must contain 1..128 Unicode scalar characters")
        if key in seen:
            error("duplicate case id")
        seen.add(key)
        width = row["width"]
        if type(width) is not int or not 1 <= width <= MAX_WIDTH:
            error(f"width must be integer 1..{MAX_WIDTH}")
        mask = row["mask"]
        if type(mask) is not str or len(mask) != 2 + (width + 3) // 4 or MASK.fullmatch(mask) is None:
            error("mask must use exactly ceil(width/4) lowercase hex digits after 0x")
        value = int(mask, 16)
        if value >= (1 << width):
            error("mask sets a bit above width")
        priority = row["priority"]
        if type(priority) is not str or priority not in ("lsb", "msb"):
            error("priority must be lsb or msb")
        if "observed_valid" in row and type(row["observed_valid"]) is not bool:
            error("observed_valid must be boolean")
        if "observed_index" in row:
            index = row["observed_index"]
            if index is not None and (type(index) is not int or not 0 <= index < width):
                error("observed_index must be null or integer in width")
        expected_valid = bool(value)
        expected_index = None
        if value:
            expected_index = (value & -value).bit_length() - 1 if priority == "lsb" else value.bit_length() - 1
        expected = {"observed_valid": expected_valid, "observed_index": expected_index}
        order = ("observed_valid", "observed_index")
        missing = [field for field in order if field not in row]
        mismatches = [field for field in order if field in row and row[field] != expected[field]]
        status = "FAIL" if mismatches else "REVIEW" if missing else "PASS"
        counts[status] += 1
        rows.append({
            "id": key,
            "expected_valid": expected_valid,
            "expected_index": expected_index,
            **{field: row[field] for field in order if field in row},
            "status": status,
            "mismatches": mismatches,
            "missing": missing,
        })
    status = "FAIL" if counts["FAIL"] else "REVIEW" if counts["REVIEW"] else "PASS"
    return {"status": status, "counts": counts, "cases": rows}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="UTF-8 JSON regular file")
    args = parser.parse_args(argv)
    try:
        report = audit(read_file(args.input))
    except (OSError, ValueError, RecursionError) as error:
        print(f"Invalid input: {error}", file=sys.stderr)
        return 3
    print(json.dumps(report, ensure_ascii=True, indent=2))
    return {"PASS": 0, "FAIL": 1, "REVIEW": 2}[report["status"]]


if __name__ == "__main__":
    sys.exit(main())
