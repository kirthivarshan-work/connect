from django.db.models import Q

from .models import DirectMessage


def navigation_counts(request):
    if not request.user.is_authenticated:
        return {'unread_notification_count': 0, 'unread_message_count': 0}

    user = request.user
    unread_message_count = DirectMessage.objects.filter(
        Q(conversation__participant_one=user)
        | Q(conversation__participant_two=user),
        read_at__isnull=True,
    ).exclude(sender=user).count()
    return {
        'unread_notification_count': user.notifications.filter(
            read_at__isnull=True
        ).count(),
        'unread_message_count': unread_message_count,
    }
