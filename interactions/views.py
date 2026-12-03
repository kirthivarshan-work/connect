from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.utils import timezone
from django.conf import settings
from django.shortcuts import render
import json
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from accounts.models import User
from .forms import CommentForm
from .models import (
    Comment,
    Conversation,
    DirectMessage,
    Follow,
    Notification,
    PushSubscription,
    Repost,
    SavedPost,
)
from posts.models import Post
from .models import Like
from .services import create_notification

@login_required
def inbox(request):
    conversations = Conversation.objects.filter(
        Q(participant_one=request.user) | Q(participant_two=request.user)
    ).select_related('participant_one', 'participant_two').prefetch_related('messages')
    return render(request, 'interactions/inbox.html', {
        'conversations': conversations,
    })


@login_required
def start_conversation(request, username):
    other_user = get_object_or_404(User, username=username)
    if other_user == request.user:
        return redirect('inbox')

    participant_one_id, participant_two_id = sorted(
        (request.user.pk, other_user.pk)
    )
    conversation, _ = Conversation.objects.get_or_create(
        participant_one_id=participant_one_id,
        participant_two_id=participant_two_id,
    )
    return redirect('conversation', conversation_id=conversation.pk)


@login_required
def conversation_view(request, conversation_id):
    conversation = get_object_or_404(
        Conversation.objects.select_related('participant_one', 'participant_two'),
        Q(pk=conversation_id) & (
            Q(participant_one=request.user) | Q(participant_two=request.user)
        ),
    )
    DirectMessage.objects.filter(
        conversation=conversation,
        read_at__isnull=True,
    ).exclude(sender=request.user).update(read_at=timezone.now())
    return render(request, 'interactions/conversation.html', {
        'conversation': conversation,
        'other_user': conversation.other_participant(request.user),
        'messages': conversation.messages.select_related('sender').all(),
    })


@login_required
@require_POST
def send_message(request, conversation_id):
    conversation = get_object_or_404(
        Conversation.objects.filter(
            Q(participant_one=request.user) | Q(participant_two=request.user)
        ),
        pk=conversation_id,
    )
    content = request.POST.get('content', '').strip()
    if not content or len(content) > 2000:
        return JsonResponse(
            {'error': 'Messages must contain 1 to 2000 characters.'},
            status=400,
        )

    message = DirectMessage.objects.create(
        conversation=conversation,
        sender=request.user,
        content=content,
    )
    recipient = conversation.other_participant(request.user)
    create_notification(
        recipient,
        request.user,
        Notification.Kind.MESSAGE,
    )
    channel_layer = get_channel_layer()
    message_data = {
        'id': message.pk,
        'sender': request.user.username,
        'sender_id': request.user.pk,
        'content': message.content,
        'created_at': message.created_at.isoformat(),
    }
    async_to_sync(channel_layer.group_send)(
        f'conversation_{conversation.pk}',
        {
            'type': 'message.created',
            'message': message_data,
        },
    )
    message_data['is_mine'] = True
    return JsonResponse({'message': message_data})


@login_required
def notifications_view(request):
    notifications = request.user.notifications.select_related(
        'actor', 'post'
    )[:100]
    return render(request, 'interactions/notifications.html', {
        'notifications': notifications,
        'unread_count': request.user.notifications.filter(read_at__isnull=True).count(),
    })


@login_required
@require_POST
def mark_notifications_read(request):
    request.user.notifications.filter(read_at__isnull=True).update(
        read_at=timezone.now()
    )
    return redirect('notifications')


@login_required
@require_POST
def save_push_subscription(request):
    if not settings.VAPID_PUBLIC_KEY or not settings.VAPID_PRIVATE_KEY:
        return JsonResponse(
            {'error': 'Browser push is not configured on this server.'},
            status=503,
        )
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid subscription data.'}, status=400)

    if not isinstance(data, dict):
        return JsonResponse({'error': 'Invalid subscription data.'}, status=400)
    subscription_info = data.get('subscription', {})
    if not isinstance(subscription_info, dict):
        return JsonResponse({'error': 'Invalid subscription data.'}, status=400)
    endpoint = subscription_info.get('endpoint')
    keys = subscription_info.get('keys', {})
    if not isinstance(keys, dict):
        return JsonResponse({'error': 'Invalid subscription data.'}, status=400)
    if not endpoint or not keys.get('p256dh') or not keys.get('auth'):
        return JsonResponse({'error': 'Incomplete subscription data.'}, status=400)

    PushSubscription.objects.update_or_create(
        endpoint=endpoint,
        defaults={
            'user': request.user,
            'p256dh': keys['p256dh'],
            'auth': keys['auth'],
        },
    )
    return JsonResponse({'saved': True})


@login_required
@require_POST
def delete_push_subscription(request):
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid subscription data.'}, status=400)
    if not isinstance(data, dict):
        return JsonResponse({'error': 'Invalid subscription data.'}, status=400)
    endpoint = data.get('endpoint')
    if not endpoint:
        return JsonResponse({'error': 'Missing subscription endpoint.'}, status=400)
    request.user.push_subscriptions.filter(endpoint=endpoint).delete()
    return JsonResponse({'deleted': True})

@login_required
@require_POST
def follow_user(request, username):
    target_user = get_object_or_404(User,username=username)
    if request.user != target_user:
        _, created = Follow.objects.get_or_create(
            follower=request.user,
            following=target_user,
            defaults={'is_approved': not target_user.is_private},
        )
        if created:
            create_notification(
                target_user,
                request.user,
                (
                    Notification.Kind.FOLLOW
                    if not target_user.is_private
                    else Notification.Kind.FOLLOW_REQUEST
                ),
            )

    return redirect('user_profile',username=username)

@login_required
@require_POST
def unfollow_user(request, username):
    target_user = get_object_or_404(User,username=username)
    Follow.objects.filter(follower=request.user,following=target_user).delete()
    return redirect('user_profile',username=username)
    
@login_required
@require_POST
def like_post(request, post_id):
    post = get_object_or_404(Post,id=post_id)
    _, created = Like.objects.get_or_create(user=request.user,post=post)
    if created:
        create_notification(
            post.author,
            request.user,
            Notification.Kind.LIKE,
            post=post,
        )
    return JsonResponse({"likes_count": post.likes.count()})

@login_required
@require_POST
def unlike_post(request, post_id):
    post = get_object_or_404(Post,id=post_id)
    Like.objects.filter(user=request.user,post=post).delete()
    return JsonResponse({"likes_count": post.likes.count()})


def _visible_posts_for(user):
    return Post.objects.filter(
        Q(author=user)
        | Q(author__is_private=False)
        | Q(
            author__followers__follower=user,
            author__followers__is_approved=True,
        )
    ).distinct()


@login_required
@require_POST
def toggle_saved_post(request, post_id):
    post = get_object_or_404(_visible_posts_for(request.user), pk=post_id)
    saved_post = SavedPost.objects.filter(user=request.user, post=post)
    if saved_post.exists():
        saved_post.delete()
        saved = False
    else:
        SavedPost.objects.create(user=request.user, post=post)
        saved = True
    return JsonResponse({'saved': saved})


@login_required
@require_POST
def toggle_repost(request, post_id):
    post = get_object_or_404(_visible_posts_for(request.user), pk=post_id)
    if post.author_id == request.user.pk:
        return JsonResponse(
            {'error': 'You cannot repost your own post.'},
            status=400,
        )

    repost = Repost.objects.filter(user=request.user, post=post)
    if repost.exists():
        repost.delete()
        reposted = False
    else:
        Repost.objects.create(user=request.user, post=post)
        create_notification(
            post.author,
            request.user,
            Notification.Kind.REPOST,
            post=post,
        )
        reposted = True
    return JsonResponse({
        'reposted': reposted,
        'reposts_count': post.reposts.count(),
    })

@login_required
def add_comment(request, post_id):
    post = get_object_or_404(Post,id=post_id)
    if request.method == 'POST':
        form = CommentForm(request.POST)
        if form.is_valid():
            comment = form.save(commit=False)
            comment.user = request.user
            comment.post = post
            comment.save()
            create_notification(
                post.author,
                request.user,
                Notification.Kind.COMMENT,
                post=post,
            )

    return redirect(f'/#post-{post.id}')

@login_required
def delete_comment(request, comment_id):
    comment = get_object_or_404(Comment,id=comment_id)
    post_id = comment.post.id
    comment.delete()

    return redirect(f"/#post-{post_id}")

@login_required
def reply_comment(request, comment_id):
    parent_comment = get_object_or_404(Comment,id=comment_id)
    if request.method == 'POST':
        content = request.POST.get('content')
        if content:
            Comment.objects.create(user=request.user,post=parent_comment.post,parent=parent_comment,content=content)

    return redirect(f'/#post-{parent_comment.post.id}')

@login_required
@require_POST
def remove_follower(request, username):
    follower_user = get_object_or_404(User, username=username)

    Follow.objects.filter(
        follower=follower_user,
        following=request.user
    ).delete()

    return redirect('followers_list', username=request.user.username)


@login_required
@require_POST
def accept_follow_request(request, username):
    follower = get_object_or_404(User, username=username)
    follow = get_object_or_404(
        Follow,
        follower=follower,
        following=request.user,
        is_approved=False,
    )
    follow.is_approved = True
    follow.save(update_fields=['is_approved'])
    create_notification(
        follower,
        request.user,
        Notification.Kind.FOLLOW,
    )
    return redirect('account_settings')