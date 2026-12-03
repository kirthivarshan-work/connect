from django.test import TestCase
from django.core import mail
from django.test import override_settings
from django.urls import reverse

from interactions.models import Follow, Repost, SavedPost
from .models import User


class UserSearchTests(TestCase):
    def setUp(self):
        self.searching_user = User.objects.create_user(
            username='new-user',
            email='new@example.com',
            password='test-password-123',
        )
        self.other_user = User.objects.create_user(
            username='existing-user',
            email='existing@example.com',
            password='test-password-123',
            first_name='Existing',
            last_name='Person',
        )
        self.client.force_login(self.searching_user)

    def test_navbar_search_submits_query_to_user_search(self):
        response = self.client.get(reverse('search_users'))

        self.assertContains(response, 'action="/accounts/search/"')
        self.assertContains(response, 'name="q"')

    def test_search_finds_users_by_username_name_or_email(self):
        for query in ('EXISTING-USER', 'Person', 'existing@example.com'):
            with self.subTest(query=query):
                response = self.client.get(
                    reverse('search_users'),
                    {'q': query},
                )

                self.assertEqual(response.status_code, 200)
                self.assertIn(self.other_user, response.context['users'])

    def test_private_profile_hides_posts_until_follow_request_is_approved(self):
        self.other_user.is_private = True
        self.other_user.save(update_fields=['is_private'])
        post = self.other_user.posts.create(caption='Private caption')

        response = self.client.get(
            reverse('user_profile', args=[self.other_user.username])
        )
        self.assertContains(response, 'This account is private')
        self.assertNotContains(response, post.caption)
        self.assertEqual(
            self.client.get(reverse('post_detail', args=[post.pk])).status_code,
            404,
        )

        self.client.post(reverse('follow_user', args=[self.other_user.username]))
        follow = self.other_user.followers.get(follower=self.searching_user)
        self.assertFalse(follow.is_approved)

        self.client.force_login(self.other_user)
        self.client.post(
            reverse('accept_follow_request', args=[self.searching_user.username])
        )
        self.client.force_login(self.searching_user)
        response = self.client.get(
            reverse('user_profile', args=[self.other_user.username])
        )
        self.assertContains(response, post.caption)

    def test_missing_profile_media_is_marked_for_a_fallback(self):
        self.searching_user.profile_picture = 'profiles/missing-avatar.png'
        self.searching_user.save(update_fields=['profile_picture'])

        response = self.client.get(reverse('profile'))

        self.assertContains(response, 'data-image-fallback="profile-photo-fallback"')
        self.assertContains(response, 'profiles/missing-avatar.png')

    def test_existing_user_can_update_region_and_country_in_settings(self):
        response = self.client.post(
            reverse('account_settings'),
            {
                'email': self.searching_user.email,
                'region': 'Western Province',
                'country': 'Example Country',
                'email_notifications_enabled': 'on',
            },
        )

        self.assertRedirects(response, reverse('account_settings'))
        self.searching_user.refresh_from_db()
        self.assertEqual(self.searching_user.region, 'Western Province')
        self.assertEqual(self.searching_user.country, 'Example Country')
        self.assertTrue(self.searching_user.email_notifications_enabled)

    def test_profile_shows_own_saves_and_reposts_but_hides_saves_from_others(self):
        saved_only = self.other_user.posts.create(caption='Only Saved Content')
        reposted_post = self.other_user.posts.create(caption='Shared Repost Content')
        SavedPost.objects.create(user=self.searching_user, post=saved_only)
        SavedPost.objects.create(user=self.searching_user, post=reposted_post)
        Repost.objects.create(user=self.searching_user, post=reposted_post)
        for username in ('follower-one', 'follower-two'):
            follower = User.objects.create_user(
                username=username,
                email=f'{username}@example.com',
                password='test-password-123',
            )
            Follow.objects.create(follower=follower, following=self.other_user)

        own_profile = self.client.get(reverse('profile'))
        self.assertContains(own_profile, 'Saved posts')
        self.assertContains(own_profile, 'Only Saved Content')
        self.assertEqual(own_profile.content.decode().count('Shared Repost Content'), 1)
        self.assertEqual(len(own_profile.context['reposts']), 1)
        self.assertEqual(len(own_profile.context['saved_posts']), 1)

        self.client.force_login(self.other_user)
        other_view = self.client.get(
            reverse('user_profile', args=[self.searching_user.username])
        )
        self.assertContains(other_view, 'Reposts')
        self.assertContains(other_view, 'Shared Repost Content')
        self.assertNotContains(other_view, 'Only Saved Content')
        self.assertNotContains(other_view, 'Saved posts')


class RegistrationAndLegalTests(TestCase):
    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    def test_registration_saves_location_consent_and_sends_welcome_email(self):
        response = self.client.post(
            reverse('register'),
            {
                'username': 'campus-member',
                'email': 'member@example.com',
                'region': 'South India',
                'country': 'India',
                'password1': 'Connect!Campus2026',
                'password2': 'Connect!Campus2026',
                'accept_terms': 'on',
            },
        )

        user = User.objects.get(username='campus-member')
        self.assertRedirects(response, reverse('login'))
        self.assertEqual(user.region, 'South India')
        self.assertEqual(user.country, 'India')
        self.assertIsNotNone(user.terms_accepted_at)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [user.email])

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    def test_registration_accepts_optional_region_and_country(self):
        response = self.client.post(
            reverse('register'),
            {
                'username': 'optional-location',
                'email': 'optional-location@example.com',
                'password1': 'Connect!Campus2026',
                'password2': 'Connect!Campus2026',
                'accept_terms': 'on',
            },
        )

        self.assertRedirects(response, reverse('login'))
        user = User.objects.get(username='optional-location')
        self.assertEqual(user.region, '')
        self.assertEqual(user.country, '')

    def test_registration_requires_terms_consent(self):
        response = self.client.post(
            reverse('register'),
            {
                'username': 'missing-consent',
                'email': 'missing-consent@example.com',
                'region': 'North',
                'country': 'Example',
                'password1': 'Connect!Campus2026',
                'password2': 'Connect!Campus2026',
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username='missing-consent').exists())

    def test_legal_pages_are_linked_from_registration_and_render(self):
        registration = self.client.get(reverse('register'))
        self.assertContains(registration, reverse('legal_page', args=['terms']))
        self.assertContains(registration, reverse('legal_page', args=['privacy']))

        for page in ('terms', 'privacy', 'copyright'):
            with self.subTest(page=page):
                self.assertEqual(
                    self.client.get(reverse('legal_page', args=[page])).status_code,
                    200,
                )

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    def test_password_reset_uses_email_backend_and_styled_confirmation_page(self):
        user = User.objects.create_user(
            username='password-reset-user',
            email='reset@example.com',
            password='Valid-Password-2026!',
        )

        response = self.client.post(
            reverse('password_reset'),
            {'email': user.email},
        )

        self.assertRedirects(response, reverse('password_reset_done'))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('/accounts/reset/', mail.outbox[0].body)
        self.assertContains(
            self.client.get(reverse('password_reset_done')),
            'Check your inbox',
        )
