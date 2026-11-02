"""Dependency-free contract checks; runnable directly without app conftest.

These are parser/validator tests, not Flask, ORM or release acceptance.
"""

import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.utils.readiness_payloads import (
    ReadinessDataError,
    decode_dimension,
    validate_dimension_payload,
    validate_dimension_updates,
)


class ReadinessPayloadTests(unittest.TestCase):
    def test_rejects_scalar_and_list_dimensions_including_falsey_values(self):
        for value in (None, False, True, 0, 1, "", "private value", [], ["private"]):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_dimension_payload(value)

    def test_preserves_explicit_empty_object(self):
        self.assertEqual(validate_dimension_payload({}), {})
        self.assertEqual(decode_dimension("{}"), {})

    def test_does_not_invent_status_vocabulary_or_drop_metadata(self):
        for status in ("critical", "hard_stop", "weak", "unknown", "adequate", "strong"):
            value = {"status": status, "confidence": "high", "blocker_flag": False,
                     "evidence": {"synthetic": True}}
            self.assertEqual(decode_dimension(json.dumps(value)), value)

    def test_rejects_unsafe_known_member_shapes(self):
        for value in ({"status": []}, {"status": None}, {"confidence": {}},
                      {"confidence": 1}, {"blocker_flag": "false"}, {"blocker_flag": 0}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_dimension_payload(value)

    def test_requires_object_patch(self):
        for value in (None, False, 0, "", [], ["private"]):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_dimension_updates(value, ["financial_readiness"])

    def test_checks_entire_patch_without_modifying_input(self):
        patch = {"financial_readiness": {"status": "critical"}, "time_capacity": False}
        original = json.dumps(patch)
        with self.assertRaises(ValueError):
            validate_dimension_updates(patch, ["financial_readiness", "time_capacity"])
        self.assertEqual(json.dumps(patch), original)

    def test_unknown_names_retain_ignored_field_compatibility(self):
        self.assertEqual(validate_dimension_updates({"not_a_dimension": None}, []), {})

    def test_corruption_never_becomes_an_empty_dimension(self):
        for raw in (None, "", "not-json private contents", "null", "false", "0",
                    '"private"', "[]", '["private"]', '{"status": []}'):
            with self.subTest(raw=raw), self.assertRaises(ReadinessDataError) as result:
                decode_dimension(raw)
            self.assertEqual(str(result.exception), "Venture guidance needs review")

    def test_valid_patch_can_replace_corrupt_data_explicitly(self):
        patch = validate_dimension_updates(
            {"financial_readiness": {"status": "critical"}}, ["financial_readiness"],
        )
        self.assertEqual(decode_dimension(json.dumps(patch["financial_readiness"])),
                         {"status": "critical"})


if __name__ == "__main__":
    unittest.main()
