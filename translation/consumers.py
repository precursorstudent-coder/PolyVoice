import json
from channels.generic.websocket import AsyncWebsocketConsumer
class MeetingConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.room_id = self.scope["url_route"]["kwargs"]["room_id"]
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
    async def translation_event(self, event):
        await self.send(text_data=json.dumps({"type":"translation_event","payload":event["payload"]}))
