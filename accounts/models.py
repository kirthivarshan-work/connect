from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    profile_picture = models.ImageField(
        upload_to='profiles/',
        blank=True,
        null=True
    )

    bio = models.TextField(
        max_length=300,
        blank=True
    )

    department = models.CharField(
        max_length=100,
        blank=True
    )

    batch = models.CharField(
        max_length=50,
        blank=True
    )
    region = models.CharField(max_length=100, blank=True)
    country = models.CharField(max_length=100, blank=True)
    terms_accepted_at = models.DateTimeField(null=True, blank=True)
    email_notifications_enabled = models.BooleanField(default=False)
    is_private = models.BooleanField(
        default=False,
    )
    email = models.EmailField(
        unique=True
    )