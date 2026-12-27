"""Only public jobs and explicitly scoped personal-feature endpoints."""
from django.urls import include, path

from .health import readiness

urlpatterns = [
    path("health/ready/", readiness),
    path("accounts/", include("accounts.urls")),
    path("notifications/", include("notifications.urls")),
    path("", include("catalog.urls")),
]
