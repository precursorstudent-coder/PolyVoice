from django.urls import path
from . import views
urlpatterns = [
    path("zego-callback/", views.zego_callback, name="zego_callback"),
    path("translate/", views.translate, name="translate"),
]
