import json
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from django.contrib.auth.decorators import login_required
from meetings.models import Meeting
from .services import TranslationError, translate_text
@csrf_exempt
def zego_callback(request):
    """Receive ZEGO ASR/translation callback. Configure this URL in ZEGO console.
    Verify callback signatures according to the enabled ZEGO product before production use.
    """
    if request.method != "POST": return HttpResponse(status=405)
    try: payload = json.loads(request.body.decode("utf-8"))
    except Exception: return JsonResponse({"ok":False,"error":"Invalid JSON"}, status=400)
    room = str(payload.get("RoomId") or payload.get("room_id") or "")
    if room:
        text = str(
            payload.get("text")
            or payload.get("Text")
            or payload.get("transcript")
            or payload.get("recognized_text")
            or ""
        ).strip()
        source_language = str(
            payload.get("source_language")
            or payload.get("SourceLanguage")
            or "hi"
        ).lower()
        if source_language not in {"en", "hi", "bho"}:
            source_language = "hi"

        if text:
            meeting = Meeting.objects.filter(room_id=room, is_active=True).first()
            target_languages = (
                list(meeting.preferences.values_list("listening_language", flat=True).distinct())
                if meeting else []
            )
            for target_language in target_languages:
                try:
                    translated_text = translate_text(text, source_language, target_language)
                except TranslationError as exc:
                    translated_text = ""
                    error = str(exc)
                else:
                    error = None
                payload = {
                    "demo": False,
                    "text": text,
                    "source_language": source_language,
                    "target_language": target_language,
                    "translated_text": translated_text,
                    "error": error,
                }
                channel = get_channel_layer()
                async_to_sync(channel.group_send)(
                    f"meeting_{room}",
                    {"type": "translation.event", "payload": payload},
                )
        channel = get_channel_layer()
        async_to_sync(channel.group_send)(f"meeting_{room}", {"type":"translation.event","payload":payload})
    return JsonResponse({"code":0,"message":"success"})


@login_required
@require_POST
def translate(request):
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except Exception:
        return JsonResponse({"ok": False, "error": "Invalid JSON"}, status=400)

    text = str(payload.get("text") or "").strip()
    source_language = str(payload.get("source_language") or "en")
    target_language = str(payload.get("target_language") or "en")

    if not text:
        return JsonResponse({"ok": False, "error": "Text is required"}, status=400)
    if source_language not in {"en", "hi", "bho"} or target_language not in {"en", "hi", "bho"}:
        return JsonResponse({"ok": False, "error": "Unsupported language"}, status=400)

    try:
        translated_text = translate_text(text, source_language, target_language)
    except TranslationError as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=502)

    return JsonResponse({
        "ok": True,
        "text": text,
        "translated_text": translated_text,
        "source_language": source_language,
        "target_language": target_language,
    })
