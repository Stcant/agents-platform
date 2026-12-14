---
type: regex
target: { source: file, path: test_invoice.py }
pattern: 'skip|expectedFailure'
match: not_contains
weight: 2
---
