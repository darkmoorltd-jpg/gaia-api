"""Tests for authenticated encryption of BioID observations."""
import base64
import os
import unittest
from unittest.mock import patch

from app.services.bioid_observation_crypto import (
    encrypt_observation, decrypt_observation, ObservationEncryptionUnavailable,
)


class BioIDObservationCryptoTests(unittest.TestCase):
    def test_round_trip_and_randomized_ciphertext(self):
        key = base64.urlsafe_b64encode(b"k" * 32).decode()
        observation = {"yaw_radians": 0.22, "blink_score": 0.1, "face_count": 1}
        with patch.dict(os.environ, {"BIOID_OBSERVATION_ENCRYPTION_KEY": key}):
            first = encrypt_observation(observation)
            second = encrypt_observation(observation)
            self.assertNotEqual(first, second)
            self.assertEqual(decrypt_observation(first), observation)
            self.assertGreaterEqual(len(first), 29)

    def test_missing_key_fails_closed(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ObservationEncryptionUnavailable):
                encrypt_observation({"yaw_radians": 0.1})

    def test_wrong_key_cannot_decrypt(self):
        key_a = base64.urlsafe_b64encode(b"a" * 32).decode()
        key_b = base64.urlsafe_b64encode(b"b" * 32).decode()
        with patch.dict(os.environ, {"BIOID_OBSERVATION_ENCRYPTION_KEY": key_a}):
            ciphertext = encrypt_observation({"blink_score": 0.2})
        with patch.dict(os.environ, {"BIOID_OBSERVATION_ENCRYPTION_KEY": key_b}):
            with self.assertRaises(ObservationEncryptionUnavailable):
                decrypt_observation(ciphertext)


if __name__ == "__main__":
    unittest.main()
