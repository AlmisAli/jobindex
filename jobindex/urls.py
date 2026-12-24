from django.urls import path

from .health import readiness

urlpatterns = [path("health/ready/", readiness, name="readiness")]
