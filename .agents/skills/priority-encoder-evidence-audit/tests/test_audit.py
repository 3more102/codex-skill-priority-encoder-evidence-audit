"""Offline behavior checks using an independent bit-by-bit oracle."""
import importlib.util
import itertools
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1]
SCRIPT = SKILL / "scripts/audit.py"
SPEC = importlib.util.spec_from_file_location("audit", SCRIPT)
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)
ABSENT = object()


def case(case_id, width, mask, direction, valid=ABSENT, index=ABSENT):
    row = {"id": case_id, "width": width, "mask": "0x" + format(mask, f"0{(width+3)//4}x"),
           "priority": direction}
    if valid is not ABSENT:
        row["observed_valid"] = valid
    if index is not ABSENT:
        row["observed_index"] = index
    return row


def oracle(row):
    # Independent order-of-scan oracle, not the implementation's bit tricks.
    binary = format(int(row["mask"], 16), f"0{row['width']}b")[::-1]
    enabled = [i for i, bit in enumerate(binary) if bit == "1"]
    expected_index = (enabled[0] if row["priority"] == "lsb" else enabled[-1]) if enabled else None
    comparisons = [("observed_valid", bool(enabled)), ("observed_index", expected_index)]
    result = {"id": row["id"], "expected_valid": bool(enabled), "expected_index": expected_index}
    wrong, omitted = [], []
    for field, expectation in comparisons:
        if field not in row:
            omitted.append(field)
        else:
            result[field] = row[field]
            if row[field] != expectation:
                wrong.append(field)
    result["status"] = "FAIL" if wrong else "REVIEW" if omitted else "PASS"
    result["mismatches"] = wrong
    result["missing"] = omitted
    return result


def oracle_report(rows):
    results = [oracle(row) for row in rows]
    labels = [r["status"] for r in results]
    return {"status": "FAIL" if "FAIL" in labels else "REVIEW" if "REVIEW" in labels else "PASS",
            "counts": {s: labels.count(s) for s in ("PASS", "FAIL", "REVIEW")},
            "cases": results}


class TestAudit(unittest.TestCase):
    def invoke(self, contents):
        with tempfile.TemporaryDirectory() as directory:
            input_path = Path(directory) / "in.json"
            input_path.write_bytes(contents)
            return self.path_run(input_path)

    def path_run(self, path):
        return subprocess.run([sys.executable, str(SCRIPT), str(path)], capture_output=True, timeout=5)

    def test_examples(self):
        path = SKILL / "examples/mixed.json"
        process = self.path_run(path)
        self.assertEqual(process.returncode, 1)
        self.assertEqual(process.stdout, (SKILL / "examples/mixed-report.json").read_bytes())
        self.assertEqual(process.stderr, b"")
        self.assertEqual(json.loads(process.stdout), oracle_report(json.loads(path.read_text())["cases"]))

    def test_exhaustive_masks_and_observations(self):
        count = 0
        # All masks for widths 1..10, both policies, 3 valid states and
        # 4 distinct index possibilities (dedup at very small widths).
        for width in range(1, 11):
            rows = []
            for mask, direction in itertools.product(range(1 << width), ("lsb", "msb")):
                truth = oracle(case("seed", width, mask, direction))["expected_index"]
                indices = {None, 0, width - 1, truth, ABSENT}
                for valid, index in itertools.product((ABSENT, True, False), indices):
                    rows.append(case(str(count), width, mask, direction, valid, index))
                    count += 1
            for offset in range(0, len(rows), audit.MAX_CASES):
                batch = rows[offset:offset+audit.MAX_CASES]
                self.assertEqual(audit.audit({"cases": batch}), oracle_report(batch))
        print(f"exhaustive independent report cases={count}")

    def test_wide_masks(self):
        rng = random.Random(31)
        rows = []
        for width in range(11, 257):
            masks = [0, 1, 1 << (width-1), (1 << width)-1, rng.getrandbits(width)]
            for mask, direction in itertools.product(masks, ("lsb", "msb")):
                row = case(str(len(rows)), width, mask, direction)
                truth = oracle(row)
                row["observed_valid"] = truth["expected_valid"]
                row["observed_index"] = truth["expected_index"]
                rows.append(row)
        self.assertEqual(audit.audit({"cases": rows}), oracle_report(rows))
        print(f"wide independent report cases={len(rows)}")

    def test_cli_status_and_exact_report(self):
        rows = [
            case("pass", 7, 0, "msb", False, None),
            case("review", 7, 0, "lsb", False),
            case("fail", 7, 0b110, "msb", True, 1),
            case("missing and mismatch", 7, 0b110, "lsb", False),
            case("null nonempty", 7, 1, "msb", True, None),
        ]
        for batch, code in ((rows[:1], 0), (rows[1:2], 2), (rows[2:], 1), (rows, 1)):
            data = json.dumps({"cases": batch}).encode()
            a, b = self.invoke(data), self.invoke(data)
            self.assertEqual(a.returncode, code)
            self.assertEqual(a.stderr, b"")
            self.assertEqual(a.stdout, b.stdout)
            self.assertEqual(json.loads(a.stdout), oracle_report(batch))

    def test_invalid_inputs(self):
        row = case("a", 5, 0, "lsb", False, None)
        wrong_rows = [
            {"width": True}, {"width": 0}, {"width": 257}, {"width": 2.0},
            {"mask": "0x20"}, {"mask": "0x0"}, {"mask": "0x0A"}, {"mask": "0X00"},
            {"mask": "0x-1"}, {"mask": "0x00\n"}, {"mask": 0},
            {"priority": "low"}, {"priority": []}, {"id": ""}, {"id": "a"*129},
            {"id": "\ud800"}, {"observed_valid": 0}, {"observed_valid": None},
            {"observed_index": True}, {"observed_index": -1}, {"observed_index": 5},
            {"extra": 0},
        ]
        payloads = [json.dumps({"cases": [{**row, **changes}]}).encode() for changes in wrong_rows]
        payloads += [
            b'{"cases":[]}', b'{"cases":NaN}', b'{"cases":Infinity}', b'{"cases":-Infinity}',
            b'{"cases":[{"id":"a","id":"b"}]}', b'{"cases":[],"cases":[]}',
            b'{"cases":false}', b'null', b'{}', b'{"cases":[], "extra":0}',
            json.dumps({"cases": [row, row]}).encode(),
            json.dumps({"cases": [row]*4097}).encode(),
            b'\xff', b"["*2000+b"]"*2000, b" "*1_048_577,
            json.dumps({"cases":[{k:v for k,v in row.items() if k != "mask"}]}).encode(),
        ]
        for data in payloads:
            with self.subTest(data=data[:120]):
                result = self.invoke(data)
                self.assertEqual(result.returncode, 3)
                self.assertEqual(result.stdout, b"")
                self.assertIn(b"Invalid input", result.stderr)
        print(f"CLI invalid fixtures={len(payloads)}")

    def test_literal_ids(self):
        rows = [case(key, 1, 1, "lsb", True, 0) for key in ["a", " a", "a ", "é", "e\u0301", "🧪"]]
        self.assertEqual(audit.audit({"cases":rows}), oracle_report(rows))

    @unittest.skipUnless(os.name == "posix", "POSIX special file fixtures")
    def test_special_files(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            regular = path / "regular"
            regular.write_text('{"cases":[]}')
            link = path / "link"
            link.symlink_to(regular)
            dangling = path / "dangling"
            dangling.symlink_to(path / "nonexistent")
            fifo = path / "fifo"
            os.mkfifo(fifo)
            for item in (path, link, dangling, fifo, path / "missing"):
                result = self.path_run(item)
                self.assertEqual(result.returncode, 3)
                self.assertEqual(result.stdout, b"")


if __name__ == "__main__":
    unittest.main()
