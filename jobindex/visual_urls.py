"""Local visual routes only. Never included by the product URLconf."""
from django.urls import include, path

from catalog import visual_views

fixture_patterns = ([
    path("", visual_views.search, name="search"),
    path("locations/", visual_views.locations, name="locations"),
    path("jobs/<int:job_id>/", visual_views.detail, name="detail"),
], "catalog")
urlpatterns = [path("", include(fixture_patterns))]
