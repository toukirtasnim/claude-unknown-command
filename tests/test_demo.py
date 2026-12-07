"""Tests for the demo library: every fixture returns its expected cause,
and the negative control returns no cause.
"""

import unittest

from unknown_command.demo import (ALL_DEMO_IDS, CONTROL_ID, FIXTURE_IDS,
                                  list_demos, run_demo)


class TestDemo(unittest.TestCase):
    def test_all_cause_fixtures_pass(self):
        for fixture_id in FIXTURE_IDS:
            with self.subTest(fixture=fixture_id):
                result = run_demo(fixture_id)
                self.assertTrue(result["pass"], result)
                self.assertEqual(result["actual"], result["expected"])

    def test_control_ok_passes_with_no_cause(self):
        result = run_demo(CONTROL_ID)
        self.assertTrue(result["pass"], result)
        self.assertIsNone(result["expected"])
        self.assertIsNone(result["actual"])

    def test_unknown_fixture_raises(self):
        with self.assertRaises(FileNotFoundError):
            run_demo("no-such-cause")

    def test_list_demos(self):
        rows = list_demos()
        self.assertEqual([row[0] for row in rows], ALL_DEMO_IDS)
        self.assertEqual(len(rows), 12)
        for fixture_id, line in rows:
            self.assertTrue(line, fixture_id)

    def test_demo_result_json_shape(self):
        result = run_demo("wrong-folder")
        self.assertEqual(
            set(result.keys()),
            {"demo", "expected", "actual", "pass", "diagnosis"})
        self.assertEqual(
            set(result["diagnosis"].keys()),
            {"command", "cause", "cause_name", "detail", "fix",
             "found_at", "checked", "matched"})
        self.assertTrue(result["diagnosis"]["matched"])

    def test_wrong_directory_demo_fix_is_relative(self):
        result = run_demo("wrong-directory")
        self.assertTrue(result["pass"], result)
        self.assertEqual(result["diagnosis"]["fix"], "cd notes-app && claude")


if __name__ == "__main__":
    unittest.main()
