from django.urls import path
from . import views
app_name = "accounts"
urlpatterns = [
    path("signup/",views.signup,name="signup"),path("login/",views.login,name="login"),path("logout/",views.logout,name="logout"),
    path("verify/<str:token>/",views.verify,name="verify"),path("password-reset/",views.password_reset,name="password_reset"),
    path("password-reset/done/",views.password_reset_done,name="password_reset_done"),path("password-reset/complete/",views.password_reset_complete,name="password_reset_complete"),path("password-reset/confirm/<str:token>/",views.password_reset_confirm,name="password_reset_confirm"),
    path("password-change/",views.password_change,name="password_change"),path("preferences/",views.preferences,name="preferences"),path("delete/",views.delete,name="delete"),
    path("saved-jobs/",views.saved_jobs,name="saved_jobs"),path("saved-jobs/<int:job_id>/save/",views.save_job,name="save_job"),path("saved-jobs/<int:pk>/delete/",views.delete_saved_job,name="delete_saved_job"),
    path("saved-searches/",views.saved_searches,name="saved_searches"),path("saved-searches/save/",views.save_search,name="save_search"),path("saved-searches/<int:pk>/delete/",views.delete_saved_search,name="delete_saved_search"),path("saved-searches/<int:pk>/alerts/",views.toggle_saved_search,name="toggle_saved_search"),
]
