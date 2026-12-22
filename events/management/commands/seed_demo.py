from datetime import timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from events.models import Event


class Command(BaseCommand):
    help = "Create three sample events with future dates (no demo passwords or user records)."

    def handle(self, *args, **options):
        today = timezone.localdate()
        rows = [
            ("Python & Django Workshop", 7, "Computer Lab 2", "Hands-on introduction to building web applications with Python."),
            ("Campus Hackathon", 14, "Innovation Centre", "Collaborate in teams to solve a practical technology challenge."),
            ("Career Connect", 21, "Main Auditorium", "Meet industry guests and explore career opportunities."),
        ]
        for name, offset, venue, description in rows:
            _, created = Event.objects.get_or_create(name=name, date=today + timedelta(days=offset),
                                                      defaults={"venue": venue, "description": description})
            self.stdout.write(f"{'Created' if created else 'Exists'}: {name}")
