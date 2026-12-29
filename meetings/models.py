import uuid
from django.db import models
from django.contrib.auth.models import User
LANGUAGES = [("en", "English"), ("hi", "Hindi"), ("bho", "Bhojpuri")]
def make_room_id(): return uuid.uuid4().hex[:12]
class Meeting(models.Model):
    title = models.CharField(max_length=140)
    room_id = models.CharField(max_length=64, unique=True, default=make_room_id)
    host = models.ForeignKey(User, on_delete=models.CASCADE, related_name="hosted_meetings")
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)
    def __str__(self): return self.title
class ParticipantPreference(models.Model):
    meeting = models.ForeignKey(Meeting, on_delete=models.CASCADE, related_name="preferences")
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    listening_language = models.CharField(max_length=8, choices=LANGUAGES, default="en")
    replace_original_audio = models.BooleanField(default=True)
    class Meta: unique_together = ("meeting", "user")
