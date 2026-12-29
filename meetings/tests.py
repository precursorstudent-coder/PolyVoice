import base64
import json
import struct
import unittest

from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad
from django.test import SimpleTestCase
from django.test import override_settings

from .zego_token04 import generate_token04
from translation.services import translate_text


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
    @override_settings(TRANSLATION_API_URL="")
    def test_same_language_does_not_require_provider(self):
        self.assertEqual(translate_text("Namaste", "hi", "hi"), "Namaste")

    @override_settings(TRANSLATION_API_URL="")
    def test_different_language_requires_provider_configuration(self):
        from translation.services import TranslationError

        with self.assertRaises(TranslationError):
            translate_text("Hello", "en", "hi")
