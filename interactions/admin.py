from django.contrib import admin
from .models import (
    Comment,
    Conversation,
    DirectMessage,
    Follow,
    Like,
    Notification,
    PushSubscription,
)

admin.site.register((Like, Comment, Follow, Conversation, DirectMessage, Notification, PushSubscription))