from django.urls import re_path
from .consumers import MeetingConsumer
websocket_urlpatterns = [re_path(r"ws/meeting/(?P<room_id>[A-Za-z0-9_-]+)/$", MeetingConsumer.as_asgi())]
