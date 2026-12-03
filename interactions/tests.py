import json
from datetime import timedelta

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from channels.testing import WebsocketCommunicator
from django.core import mail
from django.test import TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from .consumers import MessageConsumer
from .models import (
    Conversation,
    DirectMessage,
    Follow,
    Notification,
    PushSubscription,
    Repost,
    SavedPost,
)


class MessagingAndNotificationTests(TestCase):
    def setUp(self):
        self.sender = User.objects.create_user(
            username='sender',
            email='sender@example.com',
            password='test-password-123',
        )
        self.recipient = User.objects.create_user(
            username='recipient',
            email='recipient@example.com',
            password='test-password-123',
        )
        self.conversation = Conversation.objects.create(
            participant_one=self.sender,
            participant_two=self.recipient,
        )

    def test_message_is_persisted_and_generates_notification(self):
        self.client.force_login(self.sender)
        response = self.client.post(
            reverse('send_message', args=[self.conversation.pk]),
            {'content': 'Hello there'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['message']['content'], 'Hello there')
        self.assertTrue(
            DirectMessage.objects.filter(
                conversation=self.conversation,
                sender=self.sender,
                content='Hello there',
            ).exists()
        )
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.recipient,
                actor=self.sender,
                kind=Notification.Kind.MESSAGE,
            ).exists()
        )

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    def test_social_email_notifications_follow_the_user_setting(self):
        self.recipient.email_notifications_enabled = True
        self.recipient.save(update_fields=['email_notifications_enabled'])
        self.client.force_login(self.sender)

        self.client.post(
            reverse('send_message', args=[self.conversation.pk]),
            {'content': 'Email notification test'},
        )

        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.recipient.email])

    def test_user_can_save_and_repost_public_posts_and_see_them_in_feed(self):
        post = self.sender.posts.create(caption='Share this post')
        self.client.force_login(self.recipient)

        save_response = self.client.post(
            reverse('toggle_saved_post', args=[post.pk])
        )
        self.assertEqual(save_response.json(), {'saved': True})
        self.assertTrue(
            SavedPost.objects.filter(user=self.recipient, post=post).exists()
        )
        self.assertContains(
            self.client.get(reverse('saved_posts')),
            'Share this post',
        )

        repost_response = self.client.post(
            reverse('toggle_repost', args=[post.pk])
        )
        self.assertEqual(repost_response.json()['reposted'], True)
        self.assertTrue(
            Repost.objects.filter(user=self.recipient, post=post).exists()
        )
        feed = self.client.get(reverse('feed'))
        self.assertContains(feed, 'recipient</a> reposted')
        self.assertContains(feed, 'Share this post')

        self.assertEqual(
            self.client.post(
                reverse('toggle_saved_post', args=[post.pk])
            ).json(),
            {'saved': False},
        )
        self.assertFalse(
            SavedPost.objects.filter(user=self.recipient, post=post).exists()
        )
        self.assertFalse(
            self.client.post(
                reverse('toggle_repost', args=[post.pk])
            ).json()['reposted']
        )

    def test_private_post_cannot_be_saved_without_approved_follow(self):
        self.sender.is_private = True
        self.sender.save(update_fields=['is_private'])
        post = self.sender.posts.create(caption='Private content')
        self.client.force_login(self.recipient)

        response = self.client.post(
            reverse('toggle_saved_post', args=[post.pk])
        )

        self.assertEqual(response.status_code, 404)
        self.assertFalse(
            SavedPost.objects.filter(user=self.recipient, post=post).exists()
        )

    def test_feed_shows_one_latest_repost_for_a_post_reposted_by_many_people(self):
        second_reposter = User.objects.create_user(
            username='second-reposter',
            email='second-reposter@example.com',
            password='test-password-123',
        )
        Follow.objects.create(follower=self.sender, following=self.recipient)
        Follow.objects.create(follower=self.sender, following=second_reposter)
        author = User.objects.create_user(
            username='original-author',
            email='original-author@example.com',
            password='test-password-123',
        )
        post = author.posts.create(caption='One feed entry only')
        first_repost = Repost.objects.create(user=self.recipient, post=post)
        latest_repost = Repost.objects.create(user=second_reposter, post=post)
        Repost.objects.filter(pk=first_repost.pk).update(
            created_at=timezone.now() - timedelta(hours=1),
        )
        Repost.objects.filter(pk=latest_repost.pk).update(
            created_at=timezone.now(),
        )
        Follow.objects.create(follower=self.sender, following=author)
        self.client.force_login(self.sender)

        response = self.client.get(reverse('feed'))
        matching_items = [
            item for item in response.context['feed_items']
            if item['post'].pk == post.pk
        ]

        self.assertEqual(len(matching_items), 1)
        self.assertEqual(matching_items[0]['reposted_by'], second_reposter)
        self.assertContains(response, 'second-reposter</a> reposted')
        self.assertNotContains(response, 'recipient</a> reposted')

    def test_inbox_chat_notifications_and_account_settings_render(self):
        self.client.force_login(self.sender)

        pages = (
            reverse('inbox'),
            reverse('conversation', args=[self.conversation.pk]),
            reverse('notifications'),
            reverse('account_settings'),
        )
        for url in pages:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_nonparticipant_cannot_read_or_send_in_conversation(self):
        outsider = User.objects.create_user(
            username='outsider',
            email='outsider@example.com',
            password='test-password-123',
        )
        self.client.force_login(outsider)

        self.assertEqual(
            self.client.get(
                reverse('conversation', args=[self.conversation.pk])
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(
                reverse('send_message', args=[self.conversation.pk]),
                {'content': 'Not allowed'},
            ).status_code,
            404,
        )

    @override_settings(VAPID_PUBLIC_KEY='public', VAPID_PRIVATE_KEY='private')
    def test_push_subscription_is_saved_for_authenticated_user(self):
        self.client.force_login(self.recipient)
        response = self.client.post(
            reverse('save_push_subscription'),
            data=json.dumps({
                'subscription': {
                    'endpoint': 'https://push.example.test/subscription/1',
                    'keys': {'p256dh': 'public-key', 'auth': 'auth-token'},
                },
            }),
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            PushSubscription.objects.filter(
                user=self.recipient,
                endpoint='https://push.example.test/subscription/1',
            ).exists()
        )


class MessageWebsocketTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        self.sender = User.objects.create_user(
            username='socket-sender',
            email='socket-sender@example.com',
            password='test-password-123',
        )
        self.recipient = User.objects.create_user(
            username='socket-recipient',
            email='socket-recipient@example.com',
            password='test-password-123',
        )
        self.outsider = User.objects.create_user(
            username='socket-outsider',
            email='socket-outsider@example.com',
            password='test-password-123',
        )
        self.conversation = Conversation.objects.create(
            participant_one=self.sender,
            participant_two=self.recipient,
        )

    def test_participant_receives_live_message_and_outsider_is_rejected(self):
        async def exercise_websockets():
            communicator = WebsocketCommunicator(
                MessageConsumer.as_asgi(),
                f'/ws/messages/{self.conversation.pk}/',
            )
            communicator.scope['user'] = self.recipient
            communicator.scope['url_route'] = {
                'kwargs': {'conversation_id': self.conversation.pk},
            }
            connected, _ = await communicator.connect()
            await get_channel_layer().group_send(
                f'conversation_{self.conversation.pk}',
                {
                    'type': 'message.created',
                    'message': {
                        'id': 42,
                        'sender': self.sender.username,
                        'sender_id': self.sender.pk,
                        'content': 'Live message',
                        'created_at': '2026-12-02T00:00:00+00:00',
                    },
                },
            )
            received = await communicator.receive_json_from()
            await communicator.disconnect()

            outsider_socket = WebsocketCommunicator(
                MessageConsumer.as_asgi(),
                f'/ws/messages/{self.conversation.pk}/',
            )
            outsider_socket.scope['user'] = self.outsider
            outsider_socket.scope['url_route'] = {
                'kwargs': {'conversation_id': self.conversation.pk},
            }
            outsider_connected, _ = await outsider_socket.connect()
            return connected, received, outsider_connected

        connected, received, outsider_connected = async_to_sync(
            exercise_websockets
        )()
        self.assertTrue(connected)
        self.assertEqual(received['content'], 'Live message')
        self.assertFalse(received['is_mine'])
        self.assertFalse(outsider_connected)
