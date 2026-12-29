from django.urls import path
from . import views
urlpatterns = [path("", views.dashboard, name="dashboard"), path("create/", views.create_meeting, name="create_meeting"), path("<str:room_id>/", views.meeting_room, name="meeting_room"), path("<str:room_id>/preference/", views.save_preference, name="save_preference"), path("<str:room_id>/zego-token/", views.zego_token, name="zego_token")]
