from django.urls import path

from .consumers import MessageConsumer, NotificationConsumer

websocket_urlpatterns = [
    path('ws/messages/<int:conversation_id>/', MessageConsumer.as_asgi()),
    path('ws/notifications/', NotificationConsumer.as_asgi()),
]
