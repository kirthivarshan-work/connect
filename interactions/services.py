import json
import logging
from smtplib import SMTPException

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.conf import settings
from django.core.mail import send_mail
from django.urls import reverse
from pywebpush import WebPushException, webpush

from .models import Notification

logger = logging.getLogger(__name__)


def create_notification(recipient, actor, kind, post=None):
    if recipient == actor:
        return None

    notification = Notification.objects.create(
        recipient=recipient,
        actor=actor,
        kind=kind,
        post=post,
    )
    if recipient.email_notifications_enabled and recipient.email:
        try:
            send_mail(
                f'Connect: {notification.get_kind_display()}',
                f'{actor.username if actor else "Someone"} '
                f'{notification.get_kind_display()}. Open Connect: '
                f'{settings.SITE_URL}{reverse("notifications")}',
                settings.DEFAULT_FROM_EMAIL,
                [recipient.email],
                fail_silently=False,
            )
        except (SMTPException, OSError):
            logger.exception(
                'Email notification could not be sent for notification %s',
                notification.pk,
            )
    if post:
        url = reverse('post_detail', kwargs={'pk': post.pk})
    elif kind == Notification.Kind.MESSAGE:
        url = reverse('inbox')
    elif kind == Notification.Kind.FOLLOW_REQUEST:
        url = reverse('account_settings')
    elif actor:
        url = reverse('user_profile', kwargs={'username': actor.username})
    else:
        url = reverse('notifications')

    payload = {
        'id': notification.pk,
        'actor': actor.username if actor else 'Connect',
        'kind': notification.get_kind_display(),
        'url': url,
        'created_at': notification.created_at.isoformat(),
    }

    channel_layer = get_channel_layer()
    async_to_sync(channel_layer.group_send)(
        f'notifications_{recipient.pk}',
        {'type': 'notification.created', 'notification': payload},
    )
    send_web_push(recipient, payload)
    return notification


def send_web_push(recipient, payload):
    subscriptions = recipient.push_subscriptions.all()
    if not subscriptions.exists():
        return
    if not settings.VAPID_PUBLIC_KEY or not settings.VAPID_PRIVATE_KEY:
        logger.warning('Push subscriptions exist but VAPID keys are not configured.')
        return

    for subscription in subscriptions:
        try:
            webpush(
                subscription_info={
                    'endpoint': subscription.endpoint,
                    'keys': {
                        'p256dh': subscription.p256dh,
                        'auth': subscription.auth,
                    },
                },
                data=json.dumps(payload),
                vapid_private_key=settings.VAPID_PRIVATE_KEY,
                vapid_claims={'sub': settings.VAPID_ADMIN_EMAIL},
            )
        except WebPushException as exc:
            logger.warning(
                'Web push delivery failed for subscription %s: %s',
                subscription.pk,
                exc,
            )
            if exc.response and exc.response.status_code in (404, 410):
                subscription.delete()
