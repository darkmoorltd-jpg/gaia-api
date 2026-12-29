import unittest
from app.phone_numbers import normalize_phone_e164

class NormalizePhoneE164Tests(unittest.TestCase):
    def test_legacy_nigerian_local_number(self):
        self.assertEqual(normalize_phone_e164("08031234567", "NG"), "+2348031234567")
    def test_nigerian_country_prefix(self):
        self.assertEqual(normalize_phone_e164("2348031234567", "NG"), "+2348031234567")
    def test_explicit_international_number(self):
        self.assertEqual(normalize_phone_e164("+447911123456"), "+447911123456")
    def test_local_number_requires_country(self):
        with self.assertRaises(ValueError): normalize_phone_e164("07911123456")
    def test_invalid_number_rejected(self):
        with self.assertRaises(ValueError): normalize_phone_e164("+999123")
    def test_shared_calling_code_region_is_explicit(self):
        self.assertEqual(normalize_phone_e164("2025550125", "US"), "+12025550125")

if __name__ == "__main__": unittest.main()
