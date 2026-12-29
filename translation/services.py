import json
import hashlib
import logging
import time
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.cache import cache


class TranslationError(Exception):
    pass


logger = logging.getLogger(__name__)
TRANSLATION_CACHE_SECONDS = 12 * 60 * 60
RATE_LIMIT_COOLDOWN_SECONDS = 60


def normalize_language(language):
    return "hi" if language == "bho" else language


def _cache_key(api_url, text, source, target):
    content = "\0".join((api_url, text, source, target)).encode("utf-8")
    return "polyvoice:translation:" + hashlib.sha256(content).hexdigest()


def _retry_after_seconds(error):
    retry_after = error.headers.get("Retry-After") if error.headers else None
    if retry_after:
        try:
            return max(1, int(retry_after))
        except ValueError:
            try:
                retry_at = parsedate_to_datetime(retry_after)
                if retry_at.tzinfo is None:
                    retry_at = retry_at.replace(tzinfo=timezone.utc)
                return max(1, int((retry_at - datetime.now(timezone.utc)).total_seconds()))
            except (TypeError, ValueError, OverflowError):
                pass
    return RATE_LIMIT_COOLDOWN_SECONDS


def translate_text(text: str, source_language: str, target_language: str) -> str:
    text = (text or "").strip()
    if not text:
        return ""
    source = normalize_language(source_language)
    target = normalize_language(target_language)
    if source == target:
        return text

    api_url = getattr(settings, "TRANSLATION_API_URL", "").strip()
    if not api_url:
        raise TranslationError("Translation provider is not configured.")

    cache_key = _cache_key(api_url, text, source, target)
    cached_translation = cache.get(cache_key)
    if cached_translation is not None:
        return cached_translation

    is_mymemory = "mymemory" in api_url.lower()
    cooldown_key = "polyvoice:translation:mymemory:rate-limited"
    if is_mymemory and cache.get(cooldown_key):
        raise TranslationError(
            "Translation provider rate limit reached. Wait a minute or configure another translation provider."
        )

    try:
        if is_mymemory or "/get" in api_url.lower():
            query = urlencode({"q": text, "langpair": f"{source}|{target}"})
            separator = "&" if "?" in api_url else "?"
            request = Request(api_url + separator + query, headers={"User-Agent": "PolyVoice/1.0"})
        else:
            payload = json.dumps({
                "q": text,
                "source": source_language,
                "target": target_language,
                "format": "text",
            }).encode("utf-8")
            request = Request(
                api_url,
                data=payload,
                headers={"Content-Type": "application/json", "User-Agent": "PolyVoice/1.0"},
                method="POST",
            )

        last_error = None
        for attempt in range(3):
            try:
                with urlopen(request, timeout=15) as response:
                    payload = json.loads(response.read().decode("utf-8"))
                break
            except HTTPError as exc:
                if exc.code == 429:
                    cooldown = _retry_after_seconds(exc)
                    if is_mymemory:
                        cache.set(cooldown_key, True, cooldown)
                    raise TranslationError(
                        f"Translation provider rate limit reached. Retry in about {cooldown} seconds or configure another provider."
                    ) from exc
                if exc.code < 500 or attempt == 2:
                    raise TranslationError(
                        f"Translation provider returned HTTP {exc.code}."
                    ) from exc
                last_error = exc
                time.sleep(0.5 * (attempt + 1))
            except (HTTPError, URLError, TimeoutError) as exc:
                last_error = exc
                if attempt < 2:
                    time.sleep(0.5 * (attempt + 1))
        else:
            raise TranslationError(
                f"Translation provider unavailable: {last_error.reason if isinstance(last_error, HTTPError) else last_error}"
            )

        if "responseData" in payload:
            translated = payload["responseData"].get("translatedText")
        elif "translatedText" in payload:
            translated = payload["translatedText"]
        else:
            translated = payload.get("translation") or payload.get("text")

        if not translated and payload.get("matches"):
            for match in payload["matches"]:
                candidate = match.get("translation")
                if candidate and not str(candidate).startswith("PLEASE SELECT"):
                    translated = candidate
                    break

        if payload.get("quotaFinished"):
            raise TranslationError("The translation provider daily quota has been reached.")
        if int(payload.get("responseStatus") or 0) == 429:
            if is_mymemory:
                cache.set(cooldown_key, True, RATE_LIMIT_COOLDOWN_SECONDS)
            raise TranslationError(
                "Translation provider rate limit reached. Wait a minute or configure another translation provider."
            )
        if payload.get("responseStatus") and int(payload["responseStatus"]) >= 400:
            details = payload.get("responseDetails") or "Provider rejected the translation."
            raise TranslationError(details)
        if isinstance(translated, str) and translated.startswith("PLEASE SELECT"):
            raise TranslationError("The translation provider could not translate this language pair.")

        if not translated:
            raise TranslationError("The translation provider returned no text.")
        translated = str(translated).strip()
        cache.set(cache_key, translated, TRANSLATION_CACHE_SECONDS)
        return translated
    except TranslationError:
        raise
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        logger.exception("Translation provider returned invalid data")
        raise TranslationError("The translation provider returned invalid data.") from exc
    except Exception as exc:
        logger.exception("Translation provider request failed")
        raise TranslationError(f"Translation provider request failed: {exc}") from exc
