import json
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings


class TranslationError(Exception):
    pass


def translate_text(text: str, source_language: str, target_language: str) -> str:
    text = (text or "").strip()
    if not text:
        return ""
    if source_language == target_language:
        return text

    api_url = getattr(settings, "TRANSLATION_API_URL", "").strip()
    if not api_url:
        raise TranslationError("Translation provider is not configured.")

    try:
        if "mymemory" in api_url.lower() or "/get" in api_url.lower():
            source = "hi" if source_language == "bho" else source_language
            target = "hi" if target_language == "bho" else target_language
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

        with urlopen(request, timeout=10) as response:
            payload = json.loads(response.read().decode("utf-8"))

        if "responseData" in payload:
            translated = payload["responseData"].get("translatedText")
        elif "translatedText" in payload:
            translated = payload["translatedText"]
        else:
            translated = payload.get("translation") or payload.get("text")

        if not translated:
            raise TranslationError("The translation provider returned no text.")
        return str(translated).strip()
    except TranslationError:
        raise
    except Exception as exc:
        raise TranslationError("Translation provider request failed.") from exc
