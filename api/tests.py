from rest_framework.test import APITestCase
from django.urls import reverse

from accounts.models import User
from posts.models import Post


class PostListPrivacyTests(APITestCase):
    def test_api_does_not_expose_posts_from_private_accounts(self):
        viewer = User.objects.create_user(
            username='api-viewer',
            email='api-viewer@example.com',
            password='test-password-123',
        )
        private_user = User.objects.create_user(
            username='api-private',
            email='api-private@example.com',
            password='test-password-123',
            is_private=True,
        )
        Post.objects.create(author=viewer, caption='My post')
        Post.objects.create(author=private_user, caption='Hidden post')
        self.client.force_authenticate(user=viewer)

        response = self.client.get(reverse('api_posts'))

        self.assertEqual(response.status_code, 200)
        captions = [post['caption'] for post in response.data]
        self.assertIn('My post', captions)
        self.assertNotIn('Hidden post', captions)
