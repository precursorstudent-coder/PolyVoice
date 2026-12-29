import base64
import json
import struct
import unittest
from unittest.mock import patch

from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad
from argostranslate import translate as argos_translate
from django.core.cache import cache
from django.test import SimpleTestCase

from .zego_token04 import generate_token04
from translation.services import TranslationError, normalize_language, translate_text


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

    def test_bhojpuri_uses_hindi_model_fallback(self):
        self.assertEqual(normalize_language("bho"), "hi")

    @patch.object(argos_translate, "translate", return_value="नमस्ते")
    def test_translation_uses_local_model(self, model):
        self.assertEqual(translate_text("Hello", "en", "hi"), "नमस्ते")
        model.assert_called_once_with("Hello", "en", "hi")

    @patch.object(argos_translate, "translate", return_value="Hola")
    def test_successful_translation_is_cached(self, model):
        self.assertEqual(translate_text("Hello", "en", "es"), "Hola")
        self.assertEqual(translate_text("Hello", "en", "es"), "Hola")
        model.assert_called_once_with("Hello", "en", "es")

    @patch.object(argos_translate, "translate", side_effect=Exception("missing package"))
    def test_missing_model_has_setup_guidance(self, model):
        with self.assertRaisesRegex(TranslationError, "install_translation_models"):
            translate_text("Hello", "en", "hi")

    def test_same_language_does_not_call_model(self):
        with patch.object(argos_translate, "translate") as model:
            self.assertEqual(translate_text("Namaste", "hi", "bho"), "Namaste")
        model.assert_not_called()
