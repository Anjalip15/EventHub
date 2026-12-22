from datetime import timedelta
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.core import mail
from django.db import IntegrityError, transaction
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from .models import Event, Registration

User = get_user_model()


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
                   PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class EventHubTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("student@example.com", "student@example.com", "ExamplePass!234")
        cls.other = User.objects.create_user("other@example.com", "other@example.com", "ExamplePass!234")
        cls.admin = User.objects.create_superuser("admin@example.com", "admin@example.com", "ExamplePass!234")
        cls.event = Event.objects.create(name="Coding Workshop", date=timezone.localdate() + timedelta(days=5), venue="Lab 2")

    def json(self, method, url, data=None, client=None):
        client = client or self.client
        return getattr(client, method)(url, data=data or {}, content_type="application/json")

    def event_data(self):
        return {"name": "Career talk", "date": (timezone.localdate() + timedelta(days=7)).isoformat(),
                "venue": "Auditorium", "description": "Industry event."}

    def test_home_and_public_events(self):
        self.assertContains(self.client.get(reverse("home")), "EventHub")
        self.assertContains(self.client.get(reverse("events")), "Coding Workshop")
        self.assertEqual(self.client.get(reverse("api_events")).json()["events"][0]["id"], self.event.pk)

    def test_signup_hashes_password_and_cannot_escalate_role(self):
        response = self.json("post", reverse("api_signup"), {"name": "Student", "email": "NEW@example.com",
                             "password": "GoodPassword!479", "is_staff": True})
        self.assertEqual(response.status_code, 201)
        user = User.objects.get(username="new@example.com")
        self.assertFalse(user.is_staff)
        self.assertTrue(user.check_password("GoodPassword!479"))
        self.assertNotEqual(user.password, "GoodPassword!479")

    def test_duplicate_email(self):
        response = self.json("post", reverse("api_signup"), {"name": "Student", "email": "STUDENT@example.com", "password": "GoodPassword!479"})
        self.assertEqual(response.status_code, 400)

    def test_weak_password_rejected(self):
        response = self.json("post", reverse("api_signup"), {"name": "Student", "email": "new@example.com", "password": "123"})
        self.assertEqual(response.status_code, 400)

    def test_login_and_logout(self):
        response = self.json("post", reverse("api_signin"), {"email": "STUDENT@example.com", "password": "ExamplePass!234"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get(reverse("registrations")).status_code, 200)
        self.assertEqual(self.json("post", reverse("api_signout")).status_code, 200)
        self.assertEqual(self.client.get(reverse("api_registrations")).status_code, 401)

    def test_wrong_password(self):
        self.assertEqual(self.json("post", reverse("api_signin"), {"email": self.user.email, "password": "wrong"}).status_code, 401)

    def test_csrf_required(self):
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(self.json("post", reverse("api_signin"), {}, client=client).status_code, 403)
        client.get(reverse("login"))
        token = client.cookies["csrftoken"].value
        response = client.post(reverse("api_signin"), {"email": self.user.email, "password": "ExamplePass!234"},
                               content_type="application/json", HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.status_code, 200)

    def test_anonymous_cannot_create_event_or_register(self):
        self.assertEqual(self.json("post", reverse("api_events"), self.event_data()).status_code, 401)
        self.assertEqual(self.json("post", reverse("api_registrations"), {"event_id": self.event.pk}).status_code, 401)

    def test_non_staff_cannot_create_edit_delete_or_view_dashboard(self):
        self.client.force_login(self.user)
        self.assertEqual(self.json("post", reverse("api_events"), self.event_data()).status_code, 403)
        url = reverse("api_event", args=[self.event.pk])
        self.assertEqual(self.json("put", url, self.event_data()).status_code, 403)
        self.assertEqual(self.json("delete", url).status_code, 403)
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 403)
        self.assertEqual(self.client.get(reverse("api_dashboard")).status_code, 403)

    def test_admin_creates_updates_deletes_event(self):
        self.client.force_login(self.admin)
        response = self.json("post", reverse("api_events"), self.event_data())
        self.assertEqual(response.status_code, 201)
        pk = response.json()["event"]["id"]
        url = reverse("api_event", args=[pk])
        data = self.event_data() | {"name": "Updated title"}
        self.assertEqual(self.json("put", url, data).status_code, 200)
        self.assertEqual(Event.objects.get(pk=pk).name, "Updated title")
        Registration.objects.create(user=self.user, event_id=pk)
        self.assertEqual(self.json("delete", url).status_code, 200)
        self.assertFalse(Registration.objects.filter(event_id=pk).exists())

    def test_event_validation(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.json("post", reverse("api_events"), {"name": "", "date": "invalid"}).status_code, 400)
        data = self.event_data() | {"date": (timezone.localdate() - timedelta(days=1)).isoformat()}
        self.assertEqual(self.json("post", reverse("api_events"), data).status_code, 400)

    def test_registration_email_and_duplicate(self):
        self.client.force_login(self.user)
        response = self.json("post", reverse("api_registrations"), {"event_id": self.event.pk, "user_id": self.other.pk})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Registration.objects.get().user_id, self.user.pk)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(self.user.email, mail.outbox[0].to)
        self.assertEqual(self.json("post", reverse("api_registrations"), {"event_id": self.event.pk}).status_code, 409)
        self.assertEqual(Registration.objects.count(), 1)
        self.assertEqual(len(mail.outbox), 1)

    def test_database_unique_constraint(self):
        Registration.objects.create(user=self.user, event=self.event)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Registration.objects.create(user=self.user, event=self.event)

    def test_missing_and_past_event(self):
        self.client.force_login(self.user)
        self.assertEqual(self.json("post", reverse("api_registrations"), {"event_id": 999999}).status_code, 404)
        past = Event.objects.create(name="Past", date=timezone.localdate()-timedelta(days=1), venue="Hall")
        self.assertEqual(self.json("post", reverse("api_registrations"), {"event_id": past.pk}).status_code, 409)

    def test_cancel_only_own_registration(self):
        own = Registration.objects.create(user=self.user, event=self.event)
        other = Registration.objects.create(user=self.other, event=self.event)
        self.client.force_login(self.user)
        records = self.client.get(reverse("api_registrations")).json()["registrations"]
        self.assertEqual([record["id"] for record in records], [own.pk])
        self.assertEqual(self.json("delete", reverse("api_registration", args=[other.pk])).status_code, 404)
        self.assertEqual(self.json("delete", reverse("api_registration", args=[own.pk])).status_code, 200)
        self.assertTrue(Registration.objects.filter(pk=other.pk).exists())

    def test_email_failure_does_not_undo_registration(self):
        self.client.force_login(self.user)
        with patch("events.services.send_mail", side_effect=RuntimeError("test failure")), self.assertLogs("events.services", level="ERROR"):
            response = self.json("post", reverse("api_registrations"), {"event_id": self.event.pk})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["notification"], "unavailable")
        self.assertEqual(Registration.objects.count(), 1)

    def test_search_and_dashboard(self):
        Registration.objects.create(user=self.user, event=self.event)
        self.assertEqual(len(self.client.get(reverse("api_events"), {"q": "Coding"}).json()["events"]), 1)
        self.assertEqual(len(self.client.get(reverse("api_events"), {"q": "missing"}).json()["events"]), 0)
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse("dashboard")), "Coding Workshop")
        self.assertEqual(self.client.get(reverse("api_dashboard")).json()["counts"]["registrations"], 1)

    def test_malformed_json_and_method(self):
        response = self.client.post(reverse("api_signin"), data="{", content_type="application/json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.client.get(reverse("api_signin")).status_code, 405)

    def test_templates_escape_user_input(self):
        Event.objects.create(name="<script>unsafe()</script>", date=timezone.localdate(), venue="Hall")
        self.assertContains(self.client.get(reverse("events")), "&lt;script&gt;unsafe()&lt;/script&gt;")
