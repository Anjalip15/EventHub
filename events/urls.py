from django.urls import path
from . import api, views

urlpatterns = [
    path("", views.home, name="home"),
    path("login/", views.auth_page, {"mode": "login"}, name="login"),
    path("register/", views.auth_page, {"mode": "register"}, name="register"),
    path("events/", views.event_list, name="events"),
    path("my-registrations/", views.my_registrations, name="registrations"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("api/auth/register/", api.signup, name="api_signup"),
    path("api/auth/login/", api.signin, name="api_signin"),
    path("api/auth/logout/", api.signout, name="api_signout"),
    path("api/events/", api.event_collection, name="api_events"),
    path("api/events/<int:pk>/", api.event_detail, name="api_event"),
    path("api/registrations/", api.registration_collection, name="api_registrations"),
    path("api/registrations/<int:pk>/", api.registration_detail, name="api_registration"),
    path("api/dashboard/", api.dashboard, name="api_dashboard"),
]
