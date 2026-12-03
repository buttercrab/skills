"""scripts/outcome.py, the shared Outcome type, is the table in docs/exit-codes.md."""
from __future__ import annotations

import unittest

from exit_codes import CODES
from installer_package import outcome


class OutcomeTests(unittest.TestCase):
    def test_outcome_is_the_exit_code_table(self):
        self.assertEqual(CODES, {item.name.lower(): item.value for item in outcome.Outcome})


if __name__ == "__main__":
    unittest.main()
