from django import forms
from django.contrib.auth import password_validation
from django.contrib.auth.forms import AuthenticationForm
from .models import User

class SignupForm(forms.Form):
    email = forms.EmailField(max_length=150)
    password = forms.CharField(widget=forms.PasswordInput, max_length=128)

    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()

    def clean(self):
        data = super().clean()
        if data.get("password"):
            password_validation.validate_password(data["password"], User(email=data.get("email", "")))
        return data

class EmailAuthenticationForm(AuthenticationForm):
    username = forms.EmailField(label="Email", max_length=150)

    def clean_username(self):
        return self.cleaned_data["username"].strip().lower()

class EmailForm(forms.Form):
    email = forms.EmailField(max_length=150)

class NewPasswordForm(forms.Form):
    password = forms.CharField(widget=forms.PasswordInput, max_length=128)
    password_confirm = forms.CharField(widget=forms.PasswordInput, max_length=128)

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean(self):
        data = super().clean()
        if data.get("password") != data.get("password_confirm"):
            raise forms.ValidationError("Passwords do not match.")
        if data.get("password"):
            password_validation.validate_password(data["password"], self.user)
        return data

class PreferencesForm(forms.Form):
    alerts_enabled = forms.BooleanField(required=False, label="Email me new matching jobs")

class DeleteForm(forms.Form):
    password = forms.CharField(widget=forms.PasswordInput, max_length=128)
