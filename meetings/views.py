import json
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse, HttpResponseForbidden
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from .models import Meeting, ParticipantPreference, LANGUAGES

def home(request):
    if request.user.is_authenticated: return redirect("dashboard")
    return render(request, "landing.html")
@login_required
def dashboard(request):
    meetings = Meeting.objects.filter(is_active=True).order_by("-created_at")[:12]
    return render(request, "meetings/dashboard.html", {"meetings": meetings})
@login_required
@require_POST
def create_meeting(request):
    title = request.POST.get("title", "PolyVoice meeting").strip()[:140] or "PolyVoice meeting"
    meeting = Meeting.objects.create(title=title, host=request.user)
    ParticipantPreference.objects.get_or_create(meeting=meeting, user=request.user)
    return redirect("meeting_room", room_id=meeting.room_id)
@login_required
def meeting_room(request, room_id):
    meeting = get_object_or_404(Meeting, room_id=room_id, is_active=True)
    pref, _ = ParticipantPreference.objects.get_or_create(meeting=meeting, user=request.user)
    return render(request, "meetings/room.html", {"meeting":meeting,"preference":pref,"languages":LANGUAGES,"zego_app_id":settings.ZEGO_APP_ID,"zego_server":settings.ZEGO_SERVER,"zego_token_mode":settings.ZEGO_TOKEN_MODE,"translation_mode":settings.TRANSLATION_MODE})
@login_required
@require_POST
def save_preference(request, room_id):
    meeting = get_object_or_404(Meeting, room_id=room_id, is_active=True)
    language = request.POST.get("listening_language", "en")
    if language not in dict(LANGUAGES): return JsonResponse({"ok":False,"error":"Unsupported language"}, status=400)
    pref, _ = ParticipantPreference.objects.get_or_create(meeting=meeting, user=request.user)
    pref.listening_language = language
    pref.replace_original_audio = request.POST.get("replace_original_audio") == "on"
    pref.save()
    return JsonResponse({"ok":True,"language":language,"replace_original_audio":pref.replace_original_audio})
@login_required
def zego_token(request, room_id):
    meeting = get_object_or_404(Meeting, room_id=room_id, is_active=True)
    if not settings.ZEGO_APP_ID or not settings.ZEGO_SERVER or not settings.ZEGO_SERVER_SECRET:
        return JsonResponse({
            "ok": False,
            "error": "ZEGO is not fully configured. Set ZEGO_APP_ID, ZEGO_SERVER and ZEGO_SERVER_SECRET in the project .env file.",
        }, status=503)
    if settings.ZEGO_TOKEN_MODE != "production":
        return JsonResponse({"ok": False, "demo": True,
                             "error": "ZEGO_TOKEN_MODE must be production to issue live room tokens."}, status=503)

    try:
        from .zego_token04 import generate_token04
        user_id = str(request.user.pk)
        token = generate_token04(
            app_id=settings.ZEGO_APP_ID,
            user_id=user_id,
            server_secret=settings.ZEGO_SERVER_SECRET,
            effective_time_in_seconds=3600,
            payload="",  # Basic identity token; room privilege checks require ZEGO-side enablement.
        )
        return JsonResponse({
            "ok": True,
            "app_id": int(settings.ZEGO_APP_ID),
            "server": settings.ZEGO_SERVER,
            "token": token,
            "user_id": user_id,
            "room_id": room_id,
        })
    except (TypeError, ValueError) as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=503)
    except Exception:
        # Do not leak secret values or internal exception details to clients.
        return JsonResponse({"ok": False, "error": "ZEGO Token04 generation failed. Check server configuration and logs."}, status=500)
