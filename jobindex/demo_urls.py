from django.urls import path

from postings import demo_views

urlpatterns = [
    path("", demo_views.search, name="synthetic-search"),
    path("jobs/<int:posting_id>/", demo_views.detail, name="synthetic-detail"),
    path("assets/synthetic-demo.css", demo_views.stylesheet, name="synthetic-css"),
]
handler404 = demo_views.not_found
