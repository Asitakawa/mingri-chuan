from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from .models import AnimeEntry


class AnimeTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.owner = APIClient()
        self.owner.force_authenticate(get_user_model().objects.create_superuser("river"))
        self.item = AnimeEntry.objects.create(title="海风", status="watching", progress=2, total_episodes=3,
                                              season="2026-07", section="续作")
        AnimeEntry.objects.create(title="蓝天", season="2026-07", section="新作")
        AnimeEntry.objects.create(title="早春", status="completed", progress=12, season="2026-04", section="原创")
        AnimeEntry.objects.create(title="私密新番", status="watching", progress=42, season="2026-10",
                                  section="保密", is_public=False)
        AnimeEntry.objects.create(title="私密夏天", status="completed", progress=25, season="2026-07",
                                  section="续作", is_public=False)

    def test_counts_are_public_season_wide_even_while_searching(self):
        response = self.client.get("/api/anime/", {"scope": "season", "q": "海风", "size": 1})
        data = response.json()
        self.assertEqual(data["season"], "2026-07")
        self.assertEqual(data["seasons"], ["2026-07", "2026-04"])
        self.assertEqual(data["section_counts"], {"续作": 1, "新作": 1})
        self.assertEqual(data["count"], 1)
        self.assertEqual(data["summary"], {"planned": 1, "watching": 1, "completed": 0, "paused": 0,
                                           "dropped": 0, "total": 2, "episodes": 2})
        self.assertNotIn("私密", str(data))
        self.assertNotIn("保密", str(data))

    def test_library_recent_sort_all_seasons_and_no_public_records(self):
        self.item.save()
        data = self.client.get("/api/anime/?scope=library&order=recent&size=1").json()
        self.assertEqual(data["results"][0]["title"], "海风")
        self.assertEqual(data["summary"]["total"], 3)
        self.assertEqual(data["summary"]["episodes"], 14)
        previous = self.client.get("/api/anime/?scope=season&season=2026-04").json()
        self.assertEqual(previous["summary"]["episodes"], 12)
        self.assertEqual(previous["sections"], ["原创"])
        AnimeEntry.objects.update(is_public=False)
        empty = self.client.get("/api/anime/?scope=season").json()
        self.assertEqual(empty["summary"]["episodes"], 0)
        self.assertEqual(empty["seasons"], [])
        self.assertEqual(empty["section_counts"], {})

    def test_old_progress_and_undo_cannot_overwrite_a_newer_edit(self):
        url = f"/api/owner/anime/{self.item.pk}/"
        first = self.owner.get(url).json()["updated_at"]
        change = {"progress": 3, "status": "completed", "expected_version": first}
        self.assertEqual(self.client.patch(url, change, format="json").status_code, 403)
        saved = self.owner.patch(url, change, format="json")
        self.assertEqual(saved.status_code, 200)
        second = saved.json()["updated_at"]
        self.assertEqual(self.owner.patch(url, change, format="json").status_code, 409)
        newer = self.owner.patch(url, {"is_public": False, "expected_version": second}, format="json")
        self.assertEqual(newer.status_code, 200)
        undo = {"status": "watching", "progress": 2, "expected_version": second}
        self.assertEqual(self.owner.patch(url, undo, format="json").status_code, 409)
        self.item.refresh_from_db()
        self.assertFalse(self.item.is_public)
        self.assertEqual(self.item.progress, 3)
