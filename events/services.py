import logging
from django.conf import settings
from django.core.mail import send_mail

logger = logging.getLogger(__name__)


def send_confirmation(registration):
    """Registration remains recorded even if notification fails."""
    event, user = registration.event, registration.user
    try:
        count = send_mail(
            f"EventHub registration confirmed: {event.name}",
            f"Hello {user.first_name or user.username},\n\n"
            f"Your registration is confirmed.\nEvent: {event.name}\nDate: {event.date:%d %B %Y}\nVenue: {event.venue}\n",
            settings.DEFAULT_FROM_EMAIL,
            [user.email],
        )
        if count and settings.EMAIL_BACKEND == "django.core.mail.backends.console.EmailBackend":
            return "previewed"
        return "sent" if count else "unavailable"
    except Exception:
        logger.exception("Confirmation notification failed for registration %s", registration.pk)
        return "unavailable"
