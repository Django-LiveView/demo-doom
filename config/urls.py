"""
URL configuration for vizdoom_liveview project.
"""

from django.contrib import admin
from django.contrib.staticfiles.urls import staticfiles_urlpatterns
from django.urls import path, include

urlpatterns = [
	path("admin/", admin.site.urls),
	path("", include("viewer.urls")),
]

# Uvicorn does not serve static files; Django does it while DEBUG is on
urlpatterns += staticfiles_urlpatterns()
