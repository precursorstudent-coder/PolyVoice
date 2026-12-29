from django.contrib import admin
from django.urls import path, include
from meetings import views as meeting_views
urlpatterns = [path("admin/", admin.site.urls), path("", meeting_views.home, name="home"), path("accounts/", include("accounts.urls")), path("app/", include("meetings.urls")), path("integrations/", include("translation.urls"))]
