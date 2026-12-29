import json
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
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
        channel = get_channel_layer()
        async_to_sync(channel.group_send)(f"meeting_{room}", {"type":"translation.event","payload":payload})
    return JsonResponse({"code":0,"message":"success"})
