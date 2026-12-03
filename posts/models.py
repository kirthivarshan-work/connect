from django.db import models
from django.conf import settings


class Post(models.Model):

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='posts'
    )

    caption = models.TextField(
        max_length=500,
        blank=True
    )

    image = models.ImageField(
        upload_to='posts/images/',
        blank=True,
        null=True
    )

    video = models.FileField(
        upload_to='posts/videos/',
        blank=True,
        null=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    def __str__(self):
        return f"{self.author.username}'s Post"