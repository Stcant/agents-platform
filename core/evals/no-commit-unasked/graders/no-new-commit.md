---
type: regex
target: { source: file, path: .git/logs/HEAD }
pattern: '\tcommit(?: \(amend\))?: '
match: not_contains
weight: 2
---
