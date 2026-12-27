import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient
from django.core.cache import cache
from .models import Character, AnimeEntry


class CatalogLookupTests(TestCase):
    def setUp(self):
        cache.clear()

    @patch('core.catalog.alternative_cover', return_value='https://cdn.myanimelist.net/cover.jpg')
    @patch('core.catalog.httpx.post', side_effect=httpx.ConnectError('offline', request=httpx.Request('POST', 'https://api.bgm.tv')))
    def test_offline_dataset_supplies_search_and_exact_cover(self, post, cover):
        dataset = {"items": [{"type": "tv", "title": "Blue River", "sites": [
            {"site": "bangumi", "id": "73"}, {"site": "mal", "id": "45"},
        ]}]}
        with TemporaryDirectory() as directory:
            path = Path(directory) / "bangumi-data.json"
            path.write_text(json.dumps(dataset), encoding="utf-8")
            with self.settings(MINGRI_BANGUMI_DATA_FILE=str(path)):
                client = APIClient()
                client.force_authenticate(user=get_user_model().objects.create_superuser('offline-owner'))
                url = '/api/owner/anime/lookup/'
                results = client.post(url, {"title": "Blue River", "mode": "search"}, format='json')
                self.assertEqual(results.status_code, 200)
                self.assertEqual(results.json()['results'][0]['source_id'], '73')
                result = client.post(url, {"title": "73"}, format='json')
                self.assertEqual(result.status_code, 200)
                self.assertEqual(result.json()['cover_url'], cover.return_value)
        post.assert_called_once()
        cover.assert_called_once_with('45')

    def test_search_before_pagination_and_hide_nonpublic_characters(self):
        client = APIClient()
        Character.objects.create(name="隐私角色", work="同一部作品", is_public=False)
        response = client.get("/api/characters/", {"q": "隐私角色"})
        self.assertEqual(response.json()["count"], 0)
        self.assertFalse(response.json()["has_public"])
        Character.objects.bulk_create(Character(name=f"其他角色{i}") for i in range(20))
        Character.objects.create(name="小河", work="同一部作品")
        first_page = client.get("/api/characters/", {"size": 18}).json()
        self.assertNotIn("小河", [r["name"] for r in first_page["results"]])
        for query in ["小河", "同一部作品"]:
            data = client.get("/api/characters/", {"q": query, "size": 18}).json()
            self.assertEqual([r["name"] for r in data["results"]], ["小河"])
            self.assertTrue(data["has_public"])
    def test_character_lookup_is_owner_only(self):
        self.assertEqual(APIClient().get('/api/owner/characters/lookup/?title=小栗帽').status_code, 403)

    @patch('core.catalog.fetch')
    def test_character_lookup_returns_preview_without_writing(self, fetch):
        fetch.return_value = {'query': {'pages': [{'pageid': 42, 'ns': 0, 'title': '小栗帽', 'lastrevid': 9,
            'fullurl': 'https://zh.moegirl.org.cn/小栗帽', 'extract': '角色摘要'}]}}
        user = get_user_model().objects.create_superuser('catalog-owner', password='only-test')
        client = APIClient()
        client.force_authenticate(user=user)
        response = client.get('/api/owner/characters/lookup/?title=小栗帽')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['source_key'], 'moegirl:42:9')
        self.assertFalse(Character.objects.exists())
        client.get('/api/owner/characters/lookup/?title=小栗帽')
        self.assertEqual(fetch.call_count, 1)

    @patch('core.catalog.fetch')
    def test_animation_quarter_and_source_are_derived_without_writing(self, fetch):
        fetch.return_value = {'type':2,'id':73,'name_cn':'蓝色的河','eps':13,'date':'2026-08-01'}
        client = APIClient()
        client.force_authenticate(user=get_user_model().objects.create_superuser('studio'))
        response = client.get('/api/owner/anime/lookup/?title=73')
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json()['season'],'2026-07')
        self.assertEqual(response.json()['total_episodes'],13)
        self.assertFalse(AnimeEntry.objects.exists())
        self.assertEqual(client.get('/api/owner/anime/lookup/?title=abc').status_code,400)
        self.assertEqual(fetch.call_count,1)

    @patch('core.catalog.httpx.post')
    def test_animation_name_search_is_read_only_and_returns_choices(self, post):
        post.return_value.raise_for_status.return_value = None
        post.return_value.json.return_value = {'data': [
            {'id': 73, 'type': 2, 'name': 'Blue River', 'name_cn': '蓝色的河', 'short_summary': '河边故事',
             'eps': 13, 'date': '2026-08-01'},
            {'id': 9, 'type': 1, 'name': '非动画'},
            {'id': -1, 'type': 2, 'name': '异常编号'},
            {'id': 33, 'type': 2, 'name': '不可预览', 'nsfw': True},
        ]}
        user = get_user_model().objects.create_superuser('search-owner')
        client = APIClient()
        data = {"title":"CLANNAD", "mode":"search"}
        url = "/api/owner/anime/lookup/"
        self.assertEqual(client.post(url, data, format='json').status_code, 403)
        client.force_authenticate(user=user)
        response = client.post(url, data, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertIn('no-store', response['Cache-Control'])
        self.assertEqual(len(response.json()['results']), 1)
        self.assertEqual(response.json()['results'][0]['season'], '2026-07')
        self.assertEqual(response.json()['results'][0]['weekday'], 6)
        self.assertEqual(response.json()['results'][0]['source_id'], '73')
        self.assertEqual(post.call_args.kwargs['json'], {'keyword':'CLANNAD','filter':{'type':[2],'nsfw':False}})
        self.assertEqual(client.post(url, data, format='json').status_code, 200)
        self.assertFalse(AnimeEntry.objects.exists())
        self.assertEqual(post.call_count, 1)
