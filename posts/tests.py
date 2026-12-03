from tempfile import TemporaryDirectory

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import User
from .models import Post


class VideoPostCrudTests(TestCase):
    def setUp(self):
        self.media_dir = TemporaryDirectory()
        self.addCleanup(self.media_dir.cleanup)
        self.settings_override = override_settings(MEDIA_ROOT=self.media_dir.name)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)
        self.user = User.objects.create_user(
            username='creator',
            email='creator@example.com',
            password='test-password-123',
        )
        self.client.force_login(self.user)

    def test_video_post_can_be_created_read_updated_and_deleted_by_owner(self):
        video = SimpleUploadedFile(
            'sample.mp4',
            b'video-content',
            content_type='video/mp4',
        )
        response = self.client.post(
            reverse('create_post'),
            {'caption': 'A video post', 'video': video},
        )
        post = Post.objects.get(author=self.user)
        self.assertRedirects(response, reverse('feed'))
        self.assertTrue(post.video.name.endswith('sample.mp4'))
        feed = self.client.get(reverse('feed'))
        self.assertContains(feed, '<video', html=False)
        self.assertContains(feed, '0 Likes')
        self.assertContains(
            self.client.get(reverse('post_detail', args=[post.pk])),
            '<video',
            html=False,
        )

        response = self.client.post(
            reverse('edit_post', args=[post.pk]),
            {'caption': 'Updated video caption'},
        )
        self.assertRedirects(response, reverse('post_detail', args=[post.pk]))
        post.refresh_from_db()
        self.assertEqual(post.caption, 'Updated video caption')
        self.assertTrue(post.video.name.endswith('sample.mp4'))

        response = self.client.post(reverse('delete_post', args=[post.pk]))
        self.assertRedirects(response, reverse('profile'))
        self.assertFalse(Post.objects.filter(pk=post.pk).exists())

    def test_post_cannot_have_image_and_video_at_once(self):
        response = self.client.post(
            reverse('create_post'),
            {
                'caption': 'Invalid media',
                'image': SimpleUploadedFile(
                    'sample.jpg',
                    b'image-content',
                    content_type='image/jpeg',
                ),
                'video': SimpleUploadedFile(
                    'sample.mp4',
                    b'video-content',
                    content_type='video/mp4',
                ),
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Post.objects.filter(author=self.user).exists())
