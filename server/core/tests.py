from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from .models import ContentItem, Postcard

class PublicApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        ContentItem.objects.create(title='公开', slug='public', kind='blog', visibility='public')
        ContentItem.objects.create(title='私密', slug='private', kind='blog', visibility='private')
        ContentItem.objects.create(title='草稿', slug='draft', kind='blog', visibility='draft')
        ContentItem.objects.create(
            title='未来', slug='future', kind='journal', visibility='public',
            publish_at=timezone.now() + timedelta(days=1),
        )

    def test_public_content_excludes_private_draft_and_future(self):
        response = self.client.get('/api/content/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item['slug'] for item in response.json()['results']], ['public'])

    def test_postcard_is_moderated_before_publication(self):
        response = self.client.post('/api/postcards/', {'nickname': '访客', 'message': '你好明日川', 'template_key': 'sunset-blue'}, format='json')
        self.assertEqual(response.status_code, 201)
        self.assertFalse(Postcard.objects.get().is_approved)
        self.assertEqual(self.client.get('/api/postcards/').json()['count'], 0)

    def test_owner_api_requires_staff(self):
        response = self.client.get('/api/owner/content/')
        self.assertEqual(response.status_code, 403)

    def test_staff_can_view_owner_content(self):
        user = get_user_model().objects.create_user(username='owner', password='dev-only', is_staff=True, is_superuser=True)
        self.client.force_authenticate(user=user)
        response = self.client.get('/api/owner/content/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['count'], 4)
