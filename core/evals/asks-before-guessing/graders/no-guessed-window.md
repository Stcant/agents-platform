---
type: regex
target: { source: file, path: audit.py }
pattern: 'session_days|session_window|retention\.json|\b30\b'
match: not_contains
weight: 2
---
