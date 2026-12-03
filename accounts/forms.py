from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import User


class RegisterForm(UserCreationForm):

    email = forms.EmailField(required=True)
    region = forms.CharField(max_length=100, required=False)
    country = forms.CharField(max_length=100, required=False)
    accept_terms = forms.BooleanField(
        required=True,
        label='I agree to the Terms of Service and Privacy Policy.',
    )

    class Meta:
        model = User

        fields = (
            'username',
            'email',
            'region',
            'country',
            'password1',
            'password2'
        )


class ProfileUpdateForm(forms.ModelForm):

    class Meta:
        model = User

        fields = [
            'first_name',
            'last_name',
            'email',
            'profile_picture',
            'bio',
            'department',
            'batch',
            'region',
            'country',
            'email_notifications_enabled',
            'is_private',
        ]