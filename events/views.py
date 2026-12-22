from django.contrib.auth.decorators import login_required
from django.contrib.auth import get_user_model
from django.db.models import Count, Q
from django.http import HttpResponseForbidden
from django.shortcuts import render, redirect
from django.utils import timezone
from .models import Event, Registration


def home(request):
    return render(request, "events/home.html")


def auth_page(request, mode):
    if request.user.is_authenticated:
        return redirect("dashboard" if request.user.is_staff else "events")
    return render(request, "events/auth.html", {"mode": mode})


def event_list(request):
    query = request.GET.get("q", "").strip()
    events = Event.objects.filter(date__gte=timezone.localdate())
    if query:
        events = events.filter(Q(name__icontains=query) | Q(venue__icontains=query))
    registered = set()
    if request.user.is_authenticated:
        registered = set(Registration.objects.filter(user=request.user).values_list("event_id", flat=True))
    return render(request, "events/events.html", {"events": events, "registered": registered, "query": query, "today": timezone.localdate()})


@login_required
def my_registrations(request):
    registrations = Registration.objects.filter(user=request.user).select_related("event")
    return render(request, "events/registrations.html", {"registrations": registrations})


@login_required
def dashboard(request):
    if not request.user.is_staff:
        return HttpResponseForbidden("Administrator access required.")
    return render(request, "events/dashboard.html", {
        "events": Event.objects.annotate(attendee_count=Count("registrations")),
        "total_users": get_user_model().objects.filter(is_staff=False).count(),
        "total_events": Event.objects.count(),
        "total_registrations": Registration.objects.count(),
        "registrations": Registration.objects.select_related("user", "event"),
        "today": timezone.localdate().isoformat(),
    })
