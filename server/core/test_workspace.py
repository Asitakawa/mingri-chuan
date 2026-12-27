"""Search is private, paginated, and kept separate from the record editor."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from .models import AnimeEntry, Bookmark, Character, ContentItem, Postcard, TravelPlace


class WorkspaceTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser("river")
        self.owner = APIClient()
        self.owner.force_authenticate(self.admin)
        self.client = APIClient()

    def test_search_requires_owner_and_csrf(self):
        guest = APIClient()
        staff = APIClient()
        staff.force_authenticate(get_user_model().objects.create_user("staff", is_staff=True))
        session = APIClient(enforce_csrf_checks=True)
        session.force_login(self.admin)
        csrf = session.get("/api/session/").json()["csrf"]
        for name in ["content", "anime", "postcards", "characters", "places", "bookmarks"]:
            path = f"/api/owner/{name}/search/"
            for who in [guest, staff, session]:
                self.assertEqual(who.post(path, {}, format="json").status_code, 403, name)
            result = session.post(path, {}, format="json", HTTP_X_CSRFTOKEN=csrf)
            self.assertEqual(result.status_code, 200, name)
            self.assertIn("no-store", result["Cache-Control"])
            self.assertEqual(self.owner.get(path).status_code, 405)
        self.assertEqual(self.owner.post("/api/owner/postcards/", {}, format="json").status_code, 405)

    def test_private_terms_stay_in_body_and_vault_is_explicit(self):
        for i in range(18):
            ContentItem.objects.create(kind="journal", slug=f"item-{i}", title=f"文章{i}",
                                       body="时光的注脚", visibility="draft")
        ContentItem.objects.create(kind="vault", slug="secret", title="密信", body="时光的注脚",
                                   visibility="private")
        root = "/api/owner/content/search/"
        body = {"q": "时光的注脚"}
        page = self.owner.post(root + "?page=2&size=15", body, format="json").json()
        self.assertEqual(page["count"], 18)
        self.assertEqual(len(page["results"]), 3)
        self.assertNotIn("q=", page["previous"])
        self.assertNotIn("body", page["results"][0])
        vault = self.owner.post(root + "?kind=vault", body, format="json").json()
        self.assertEqual([row["title"] for row in vault["results"]], ["密信"])
        self.assertNotIn("时光的注脚", str(vault))
        self.assertEqual(self.client.get("/api/timeline/").json()["count"], 0)

    def test_filters_apply_before_page_and_do_not_reveal_details(self):
        Bookmark.objects.create(title="书签", group="清单", url="https://example.org/secret")
        Bookmark.objects.create(title="公开书签", group="清单", url="https://example.org/", is_public=True)
        Character.objects.create(name="小蓝", personal_note="特别喜欢", is_public=False)
        TravelPlace.objects.create(name="家", level="world", note="住过", is_public=False)
        Postcard.objects.create(nickname="小鱼", message="寄给你")
        Postcard.objects.create(nickname="月亮", message="寄给你", is_approved=True)
        AnimeEntry.objects.create(title="夏天", is_public=False, status="watching", review="晚风")
        for path, params, term, key, value, hidden in [
            ("bookmarks", "is_public=false", "清单", "title", "书签", "url"),
            ("places", "level=world&is_public=false", "住过", "name", "家", "note"),
            ("characters", "is_public=false", "喜欢", "name", "小蓝", "personal_note"),
            ("postcards", "is_approved=false", "寄给你", "nickname", "小鱼", "message"),
            ("anime", "status=watching&is_public=false", "晚风", "title", "夏天", "review"),
        ]:
            with self.subTest(path=path):
                data = self.owner.post(f"/api/owner/{path}/search/?{params}", {"q": term}, format="json").json()
                self.assertEqual(data["count"], 1)
                self.assertEqual(data["results"][0][key], value)
                self.assertNotIn(hidden, data["results"][0])

    def test_invalid_filters_do_not_raise_server_errors(self):
        for path in ["content/search/?visibility=secret", "postcards/search/?is_approved=oops",
                     "anime/search/?status=other", "places/search/?level=unknown",
                     "characters/search/?is_public=1", "content/search/?kind=other"]:
            self.assertEqual(self.owner.post(f"/api/owner/{path}", {}, format="json").status_code, 400)
        result = self.owner.post("/api/owner/content/search/", {"q": "x" * 101}, format="json")
        self.assertEqual(result.status_code, 400)

    def test_navigation_returns_only_private_links_with_search_in_body(self):
        Bookmark.objects.create(title="公开", url="https://example.org/key", is_public=True)
        for i in range(3):
            Bookmark.objects.create(title=f"站点{i}", url=f"https://example.org/hidden-key-{i}")
        url = "/api/owner/bookmarks/navigation/?page=2&size=1"
        body = {"q":"hidden-key"}
        self.assertEqual(self.client.post(url, body, format="json").status_code, 403)
        self.assertEqual(self.owner.get(url).status_code, 405)
        response = self.owner.post(url, body, format="json")
        self.assertIn("no-store", response["Cache-Control"])
        data = response.json()
        self.assertEqual(data["count"], 3)
        self.assertEqual(data["results"][0]["url"], "https://example.org/hidden-key-1")
        self.assertNotIn("hidden-key", data["next"])
        self.assertEqual(self.client.get("/api/bookmarks/?q=hidden-key").json()["count"], 0)

    def test_bulk_actions_are_scoped_and_explicit(self):
        first = ContentItem.objects.create(title="第一条", slug="one", kind="journal", visibility="draft")
        second = ContentItem.objects.create(title="第二条", slug="two", kind="journal", visibility="draft")
        url = "/api/owner/content/bulk/"
        self.assertEqual(self.client.post(url, {"ids":[first.pk], "operation":"publish"}, format="json").status_code, 403)
        rows = [{"id": first.pk, "updated_at": first.updated_at.isoformat()},
                {"id": second.pk, "updated_at": second.updated_at.isoformat()}]
        self.assertEqual(self.owner.post(url, {"rows":rows, "operation":"publish"}, format="json").json(), {"updated":2})
        self.assertEqual(ContentItem.objects.filter(visibility="public").count(), 2)
        self.assertEqual(self.owner.post(url, {"rows":[rows[0]], "operation":"show"}, format="json").status_code, 400)
        self.assertEqual(self.owner.post(url, {"rows":rows, "operation":"private"}, format="json").status_code, 409)
        self.assertEqual(ContentItem.objects.filter(visibility="public").count(), 2)
        vault = ContentItem.objects.create(title="保密记录", slug="secret", kind="vault", visibility="private")
        self.assertEqual(self.owner.post(url, {"rows":[{"id":vault.pk,"updated_at":vault.updated_at.isoformat()}],
                                               "operation":"publish"}, format="json").status_code, 400)
        self.assertEqual(self.client.get("/api/timeline/").json()["count"], 2)
