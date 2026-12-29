# Stateless priority-encoder evidence contract

Input: UTF-8 JSON, regular nonsymlink file, at most 1 MiB. The root has exactly one field, `cases`, a list of 1–4096 objects. Each case must have:

| Field | Rule |
|---|---|
| id | Unique literal string of 1–128 Unicode scalar characters; no normalization. |
| width | Integer 1–256, not a boolean. |
| mask | String with lowercase `0x` followed by exactly ceil(width/4) lowercase hex digits; unused high bits zero. |
| priority | `lsb` (lowest set index) or `msb` (highest set index). |
| observed_valid | Optional JSON boolean. |
| observed_index | Optional JSON null or integer 0 through width−1, not a boolean. |

The expected valid flag is false for an all-zero mask; the expected index is then null. Otherwise it is true and the expected index is the selected set bit's zero-based index (LSB = 0). Missing observation is different from explicit null: a zero mask with null index and false valid can PASS; omission means REVIEW absent any mismatch. An out-of-range index is invalid input, not a FAIL record. Unknown fields, duplicate object keys and case IDs, floats, nonfinite constants, invalid masks, invalid UTF-8 and excessive input are rejected. No implicit masked truncation.

Output JSON: `status`, counts for PASS/FAIL/REVIEW, and cases in input order. Each result includes id, expected_valid, expected_index, the supplied observation(s) unchanged, status, mismatches and missing. The last two lists contain field names in valid-then-index order. FAIL wins over REVIEW; REVIEW wins over PASS, including overall status. Exit codes: 0 PASS, 1 FAIL, 2 REVIEW, 3 invalid data or I/O. Invalid data produces stderr only, no partial report. Command syntax errors use argparse's exit 2; no result is emitted for those. The helper is deliberately restricted to active-high stateless index outputs and explicit observed data, not fairness, state, bus semantics, HDL or waveform parsing.

The provided examples are synthetic.
