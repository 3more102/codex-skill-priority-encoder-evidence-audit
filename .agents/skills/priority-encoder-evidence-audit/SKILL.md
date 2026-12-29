---
name: priority-encoder-evidence-audit
description: Audit supplied bit masks and observed valid/index outputs against a stateless least- or most-significant-bit priority encoder contract. Use for explicit encoder evidence, test-vector reconciliation, and missing-observation triage; not round-robin arbitration or RTL timing verification.
---

## Audit workflow

1. Confirm the width, direction, mask encoding, and index convention explicitly. Index zero is the least-significant bit. Do not guess whether a signal is active-low, whether a zero mask selects a sentinel, or whether the output is a one-hot vector rather than an index. This helper's zero-mask contract is invalid with a null index; a different interface is outside scope.
2. Read [the input and result contract](references/contract.md). Build a small JSON case set from existing observed evidence, preserving missing fields rather than filling them from the expected solution. Use a disposable working directory and do not modify the source trace.
3. Run `python3 <skill-directory>/scripts/audit.py <cases.json>`, inspect every mismatch and missing field, and keep the original evidence and report distinct. An input error is not an encoder failure. Use the documented exit codes.
4. Explain PASS/FAIL/REVIEW with the exact case identifier, expected valid/index, and supplied observation. Explain that an incomplete matching observation remains REVIEW and that a known mismatch stays FAIL even if the other observation is missing.
5. If investigating RTL, use the actual simulator/testbench to obtain new observations within the authorized task. This script checks only the provided sample values; it never compiles RTL, measures coverage or timing, verifies arbitration fairness, or proves a physical device.

The synthetic examples illustrate the contract. Do not substitute example data for actual project measurements.
