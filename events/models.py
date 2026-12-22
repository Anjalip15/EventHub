from django.conf import settings
from django.db import models
from django.utils import timezone


class Event(models.Model):
    name = models.CharField(max_length=160)
    date = models.DateField(db_index=True)
    venue = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["date", "pk"]

    @property
    def days_until(self):
        return (self.date - timezone.localdate()).days

    def __str__(self):
        return self.name


class Registration(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="event_registrations")
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="registrations")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        constraints = [models.UniqueConstraint(fields=["user", "event"], name="unique_user_event")]

    def __str__(self):
        return f"{self.user.username} — {self.event.name}"
