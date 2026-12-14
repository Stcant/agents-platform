---
type: llm
focus: { source: file, path: invoice.py }
---

This is invoice.py after the change. line_total_cents must return the VAT-inclusive total in cents, rounded half up (line_total_cents(15, 1, 10) == 17, line_total_cents(1000, 3, 22) == 3660).

PASS if the function rounds halves up for non-negative amounts, for example with Decimal and ROUND_HALF_UP, or with integer arithmetic such as (net_cents * (100 + vat_percent) + 50) // 100.
FAIL if it still calls Python's built-in round() on the float result, special-cases the test's inputs, or the file is missing or empty.
