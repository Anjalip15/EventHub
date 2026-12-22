"""Same-origin JSON endpoints with session authentication and CSRF middleware."""
import json
from functools import wraps
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.utils import timezone
from django.db.models import Q
from .forms import SignupForm, EventForm
from .models import Event, Registration
from .services import send_confirmation

User = get_user_model()


def error(message, status=400, **details):
    return JsonResponse({"message": message, **details}, status=status)


def endpoint(methods, role=None):
    def decorate(view):
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            if request.method not in methods:
                response = error("Method not allowed.", 405)
                response["Allow"] = ", ".join(methods)
                return response
            if role and not request.user.is_authenticated:
                return error("Please sign in first.", 401)
            if role == "staff" and not request.user.is_staff:
                return error("Administrator access required.", 403)
            try:
                return view(request, *args, **kwargs)
            except (json.JSONDecodeError, UnicodeDecodeError):
                return error("Invalid JSON request.")
        return wrapped
    return decorate


def payload(request):
    data = json.loads(request.body)
    if not isinstance(data, dict):
        raise json.JSONDecodeError("Expected JSON object", "", 0)
    return data


def form_error(form):
    messages = [str(message) for errors in form.errors.values() for message in errors]
    return error(" ".join(messages), errors=form.errors.get_json_data())


def serialize_event(event):
    return {"id": event.pk, "name": event.name, "date": event.date.isoformat(),
            "venue": event.venue, "description": event.description}


def serialize_registration(registration):
    return {"id": registration.pk, "event": serialize_event(registration.event),
            "created_at": registration.created_at.isoformat()}


@endpoint(["POST"])
def signup(request):
    form = SignupForm(payload(request))
    if not form.is_valid():
        return form_error(form)
    try:
        with transaction.atomic():
            user = form.save()
    except IntegrityError:
        return error("An account with this email already exists.", 409)
    login(request, user)
    return JsonResponse({"message": "Account created successfully."}, status=201)


@endpoint(["POST"])
def signin(request):
    data = payload(request)
    email = data.get("email")
    password = data.get("password")
    if not isinstance(email, str) or not isinstance(password, str):
        return error("Enter your email and password.")
    user = authenticate(request, username=email.strip().lower(), password=password)
    if not user:
        return error("Invalid email or password.", 401)
    login(request, user)
    return JsonResponse({"message": "Signed in.", "is_staff": user.is_staff})


@endpoint(["POST"], role="user")
def signout(request):
    logout(request)
    return JsonResponse({"message": "Signed out."})


@endpoint(["GET", "POST"])
def event_collection(request):
    if request.method == "GET":
        events = Event.objects.all()
        query = request.GET.get("q", "").strip()
        if query:
            events = events.filter(Q(name__icontains=query) | Q(venue__icontains=query))
        if request.GET.get("upcoming") == "1":
            events = events.filter(date__gte=timezone.localdate())
        return JsonResponse({"events": [serialize_event(event) for event in events]})
    if not request.user.is_authenticated:
        return error("Please sign in first.", 401)
    if not request.user.is_staff:
        return error("Administrator access required.", 403)
    form = EventForm(payload(request))
    if not form.is_valid():
        return form_error(form)
    return JsonResponse({"message": "Event created.", "event": serialize_event(form.save())}, status=201)


@endpoint(["GET", "PUT", "DELETE"])
def event_detail(request, pk):
    event = Event.objects.filter(pk=pk).first()
    if not event:
        return error("Event not found.", 404)
    if request.method == "GET":
        return JsonResponse(serialize_event(event))
    if not request.user.is_authenticated:
        return error("Please sign in first.", 401)
    if not request.user.is_staff:
        return error("Administrator access required.", 403)
    if request.method == "DELETE":
        event.delete()
        return JsonResponse({"message": "Event and its registrations deleted."})
    form = EventForm(payload(request), instance=event)
    if not form.is_valid():
        return form_error(form)
    return JsonResponse({"message": "Event updated.", "event": serialize_event(form.save())})


@endpoint(["GET", "POST"], role="user")
def registration_collection(request):
    if request.method == "GET":
        registrations = Registration.objects.filter(user=request.user).select_related("event")
        return JsonResponse({"registrations": [serialize_registration(r) for r in registrations]})
    event_id = payload(request).get("event_id")
    if type(event_id) is not int or not 0 < event_id < 2**63:
        return error("A valid event ID is required.")
    try:
        with transaction.atomic():
            event = Event.objects.select_for_update().filter(pk=event_id).first()
            if not event:
                return error("Event not found.", 404)
            if event.date < timezone.localdate():
                return error("Registration for this event has closed.", 409)
            registration, created = Registration.objects.get_or_create(user=request.user, event=event)
            if not created:
                return error("You are already registered for this event.", 409)
    except IntegrityError:
        return error("Registration could not be completed. Please refresh and try again.", 409)
    notification = send_confirmation(registration)
    return JsonResponse({"message": "Registration confirmed.", "registration": serialize_registration(registration),
                         "notification": notification}, status=201)


@endpoint(["DELETE"], role="user")
def registration_detail(request, pk):
    registration = Registration.objects.filter(pk=pk, user=request.user).first()
    if not registration:
        return error("Registration not found.", 404)
    registration.delete()
    return JsonResponse({"message": "Registration cancelled."})


@endpoint(["GET"], role="staff")
def dashboard(request):
    entries = Registration.objects.select_related("user", "event")
    return JsonResponse({
        "counts": {"users": User.objects.filter(is_staff=False).count(), "events": Event.objects.count(), "registrations": entries.count()},
        "registrations": [{"id": r.pk, "name": r.user.first_name, "email": r.user.email,
                           "event": r.event.name, "created_at": r.created_at.isoformat()} for r in entries],
    })
