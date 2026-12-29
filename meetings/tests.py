import base64
import json
import struct
import unittest
from io import BytesIO
from urllib.error import HTTPError
from unittest.mock import patch

from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad
from django.test import SimpleTestCase
from django.test import override_settings

from .zego_token04 import generate_token04
from translation.services import TranslationError, translate_text
from django.core.cache import cache


class GenerateToken04Tests(unittest.TestCase):
    def test_encrypted_payload_contains_expiration(self):
        token = generate_token04(
            app_id=12345,
            user_id="test-user",
            server_secret="0123456789abcdef0123456789abcdef",
            effective_time_in_seconds=3600,
        )
        packed = base64.b64decode(token[2:])
        expire_time = struct.unpack(">Q", packed[:8])[0]
        iv_length = struct.unpack(">H", packed[8:10])[0]
        iv = packed[10:10 + iv_length]
        encrypted_length_offset = 10 + iv_length
        encrypted_length = struct.unpack(">H", packed[encrypted_length_offset:encrypted_length_offset + 2])[0]
        encrypted = packed[encrypted_length_offset + 2:encrypted_length_offset + 2 + encrypted_length]
        cipher = AES.new(b"0123456789abcdef0123456789abcdef", AES.MODE_CBC, iv)
        payload = json.loads(unpad(cipher.decrypt(encrypted), AES.block_size))

        self.assertEqual(payload["expire"], expire_time)


class TranslationServiceTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    @override_settings(TRANSLATION_API_URL="")
    def test_same_language_does_not_require_provider(self):
        self.assertEqual(translate_text("Namaste", "hi", "hi"), "Namaste")

    @override_settings(TRANSLATION_API_URL="")
    def test_different_language_requires_provider_configuration(self):
        with self.assertRaises(TranslationError):
            translate_text("Hello", "en", "hi")

    @override_settings(TRANSLATION_API_URL="https://api.mymemory.translated.net/get")
    @patch("translation.services.urlopen")
    def test_successful_translation_is_cached(self, urlopen):
        response = BytesIO(b'{"responseData":{"translatedText":"Hola"},"responseStatus":200}')
        urlopen.return_value = response

        self.assertEqual(translate_text("Hello", "en", "es"), "Hola")
        self.assertEqual(translate_text("Hello", "en", "es"), "Hola")
        urlopen.assert_called_once()

    @override_settings(TRANSLATION_API_URL="https://api.mymemory.translated.net/get")
    @patch("translation.services.urlopen")
    def test_rate_limit_is_not_retried_and_sets_cooldown(self, urlopen):
        urlopen.side_effect = HTTPError(
            "https://api.mymemory.translated.net/get",
            429,
            "Too Many Requests",
            {"Retry-After": "120"},
            None,
        )

        with self.assertRaisesRegex(TranslationError, "Retry in about 120 seconds"):
            translate_text("Hello", "en", "es")
        with self.assertRaisesRegex(TranslationError, "rate limit reached"):
            translate_text("Goodbye", "en", "es")
        urlopen.assert_called_once()
