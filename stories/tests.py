from datetime import timedelta
from io import BytesIO
from tempfile import TemporaryDirectory

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from accounts.models import User
from interactions.models import Follow
from .models import Story


def create_test_png():
    image_buffer = BytesIO()
    Image.new('RGB', (1, 1)).save(image_buffer, format='PNG')
    return SimpleUploadedFile(
        'story.png',
        image_buffer.getvalue(),
        content_type='image/png',
    )


class StoryTests(TestCase):
    def setUp(self):
        self.media_dir = TemporaryDirectory()
        self.addCleanup(self.media_dir.cleanup)
        self.settings_override = override_settings(MEDIA_ROOT=self.media_dir.name)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)
        self.viewer = User.objects.create_user(
            username='story-viewer',
            email='story-viewer@example.com',
            password='test-password-123',
        )
        self.author = User.objects.create_user(
            username='story-author',
            email='story-author@example.com',
            password='test-password-123',
        )
        self.client.force_login(self.viewer)

    def test_followed_video_story_is_visible_and_expires_after_24_hours(self):
        Follow.objects.create(follower=self.viewer, following=self.author)
        story = Story.objects.create(
            user=self.author,
            video=SimpleUploadedFile(
                'story.mp4',
                b'story-video',
                content_type='video/mp4',
            ),
        )
        response = self.client.get(reverse('story_detail', args=[story.pk]))
        self.assertContains(response, '<video', html=False)

        Story.objects.filter(pk=story.pk).update(
            created_at=timezone.now() - timedelta(hours=25)
        )
        self.assertEqual(
            self.client.get(reverse('story_detail', args=[story.pk])).status_code,
            404,
        )

    def test_story_upload_requires_exactly_one_media_file(self):
        response = self.client.post(
            reverse('create_story'),
            {
                'image': SimpleUploadedFile('photo.png', b'image', content_type='image/png'),
                'video': SimpleUploadedFile('clip.mp4', b'video', content_type='video/mp4'),
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Story.objects.filter(user=self.viewer).exists())

    def test_user_can_create_and_view_own_image_story(self):
        response = self.client.post(
            reverse('create_story'),
            {'image': create_test_png(), 'caption': 'A flexible story caption'},
        )

        story = Story.objects.get(user=self.viewer)
        self.assertEqual(story.caption, 'A flexible story caption')
        self.assertRedirects(response, reverse('feed'))
        story_page = self.client.get(reverse('story_detail', args=[story.pk]))
        self.assertContains(story_page, '<img', html=False)
        self.assertContains(story_page, 'A flexible story caption')
