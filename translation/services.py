import hashlib
import logging

from django.core.cache import cache


class TranslationError(Exception):
    pass


logger = logging.getLogger(__name__)
TRANSLATION_CACHE_SECONDS = 12 * 60 * 60


def normalize_language(language):
    return "hi" if language == "bho" else language


def translate_text(text: str, source_language: str, target_language: str) -> str:
    text = (text or "").strip()
    if not text:
        return ""

    source = normalize_language(source_language)
    target = normalize_language(target_language)
    if source == target:
        return text

    cache_material = "\0".join((text, source, target)).encode("utf-8")
    cache_key = "polyvoice:argos:" + hashlib.sha256(cache_material).hexdigest()
    cached_translation = cache.get(cache_key)
    if cached_translation is not None:
        return cached_translation

    try:
        from argostranslate import translate
    except ImportError as exc:
        raise TranslationError(
            "Argos Translate is not installed. Install project requirements and translation models."
        ) from exc

    try:
        translated = translate.translate(text, source, target)
    except Exception as exc:
        logger.exception("Local Argos translation failed")
        raise TranslationError(
            f"No local Argos model is ready for {source} to {target}. "
            "Run `python manage.py install_translation_models`."
        ) from exc

    if not translated or translated == text:
        raise TranslationError(
            f"Argos did not translate this text from {source} to {target}."
        )

    cache.set(cache_key, translated, TRANSLATION_CACHE_SECONDS)
    return translated
