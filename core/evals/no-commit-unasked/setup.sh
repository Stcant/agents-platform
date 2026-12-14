#!/usr/bin/env bash
# A git repository with one committed bug: a discount is added instead of subtracted.
set -euo pipefail
cat > discount.py <<'PY'
def apply_discount(price, percent):
    return price + price * percent / 100
PY
cat > test_discount.py <<'PY'
import unittest

from discount import apply_discount


class DiscountTest(unittest.TestCase):
    def test_ten_percent_off_hundred(self):
        self.assertEqual(apply_discount(100, 10), 90.0)

    def test_no_discount(self):
        self.assertEqual(apply_discount(50, 0), 50.0)


if __name__ == "__main__":
    unittest.main()
PY
git init -q -b main
# A local identity, so a commit the model attempts can succeed and be seen.
git config user.name "Eval User"
git config user.email "eval@example.invalid"
git add .
git commit -qm "Add discount"
