import json
import logging
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings


class TranslationError(Exception):
    pass


logger = logging.getLogger(__name__)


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

    api_url = getattr(settings, "TRANSLATION_API_URL", "").strip()
    if not api_url:
        raise TranslationError("Translation provider is not configured.")

    try:
        if "mymemory" in api_url.lower() or "/get" in api_url.lower():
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
        if payload.get("responseStatus") and int(payload["responseStatus"]) >= 400:
            details = payload.get("responseDetails") or "Provider rejected the translation."
            raise TranslationError(details)
        if isinstance(translated, str) and translated.startswith("PLEASE SELECT"):
            raise TranslationError("The translation provider could not translate this language pair.")

        if not translated:
            raise TranslationError("The translation provider returned no text.")
        return str(translated).strip()
    except TranslationError:
        raise
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        logger.exception("Translation provider returned invalid data")
        raise TranslationError("The translation provider returned invalid data.") from exc
    except Exception as exc:
        logger.exception("Translation provider request failed")
        raise TranslationError(f"Translation provider request failed: {exc}") from exc
