from django.urls import path

from catalog import views

app_name = "catalog"
urlpatterns = [
    path("", views.search, name="search"),
    path("locations/", views.locations, name="locations"),
    path("jobs/<int:job_id>/", views.detail, name="detail"),
    path("api/v1/jobs/", views.api_search, name="api_search"),
    path("api/v1/jobs/<int:job_id>/", views.api_detail, name="api_detail"),
]
