from django import forms
from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError
from django.utils import timezone
from .models import Event

User = get_user_model()


class SignupForm(forms.Form):
    name = forms.CharField(max_length=150)
    email = forms.EmailField(max_length=150)
    password = forms.CharField(max_length=128, strip=False)

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(username=email).exists():
            raise ValidationError("An account with this email already exists.")
        return email

    def clean(self):
        data = super().clean()
        if all(key in data for key in ("name", "email", "password")):
            try:
                password_validation.validate_password(data["password"], User(username=data["email"], email=data["email"], first_name=data["name"]))
            except ValidationError as error:
                self.add_error("password", error)
        return data

    def save(self):
        data = self.cleaned_data
        return User.objects.create_user(username=data["email"], email=data["email"], first_name=data["name"], password=data["password"])


class EventForm(forms.ModelForm):
    description = forms.CharField(required=False, max_length=3000)

    class Meta:
        model = Event
        fields = ["name", "date", "venue", "description"]

    def clean_date(self):
        date = self.cleaned_data["date"]
        if date < timezone.localdate() and (not self.instance.pk or date != self.instance.date):
            raise ValidationError("Choose today or a future date.")
        return date
