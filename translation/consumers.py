import json
from channels.generic.websocket import AsyncWebsocketConsumer
from asgiref.sync import sync_to_async

from meetings.models import Meeting
from .services import TranslationError, translate_text


@sync_to_async
def meeting_target_languages(room_id):
    meeting = Meeting.objects.filter(room_id=room_id, is_active=True).first()
    if not meeting:
        return []
    return list(
        meeting.preferences.exclude(listening_language="")
        .values_list("listening_language", flat=True)
        .distinct()
    )


class MeetingConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.room_id = self.scope["url_route"]["kwargs"]["room_id"]
        if not await sync_to_async(
            lambda: Meeting.objects.filter(room_id=self.room_id, is_active=True).exists()
        )():
            await self.close(code=4404)
            return
        if not self.scope["user"].is_authenticated:
            await self.close(code=4401)
            return
        self.group_name = f"meeting_{self.room_id}"
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(self.group_name, self.channel_name)
    async def receive(self, text_data=None, bytes_data=None):
        # Client demo events are only for local UI testing; production speech events come from provider callbacks.
        try: data = json.loads(text_data or "{}")
        except Exception: return
        if data.get("type") == "demo_transcript":
            await self.channel_layer.group_send(self.group_name, {"type":"translation.event","payload":{"demo":True,"text":data.get("text",""),"source_language":data.get("source_language","hi"),"target_language":data.get("target_language","en"),"translated_text":data.get("translated_text","")}})
        elif data.get("type") == "speech_transcript":
            text = str(data.get("text") or "").strip()
            source_language = str(data.get("source_language") or "hi")
            if not text or source_language not in {"en", "hi", "bho"}:
                return

            target_languages = await meeting_target_languages(self.room_id)
            for target_language in target_languages:
                try:
                    translated_text = await sync_to_async(translate_text)(
                        text, source_language, target_language
                    )
                except TranslationError as exc:
                    translated_text = ""
                    error = str(exc)
                else:
                    error = None
                await self.channel_layer.group_send(
                    self.group_name,
                    {
                        "type": "translation.event",
                        "payload": {
                            "demo": False,
                            "text": text,
                            "source_language": source_language,
                            "target_language": target_language,
                            "translated_text": translated_text,
                            "error": error,
                        },
                    },
                )
    async def translation_event(self, event):
        await self.send(text_data=json.dumps({"type":"translation_event","payload":event["payload"]}))
