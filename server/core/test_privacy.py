from datetime import timedelta
from io import BytesIO
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from .models import AnimeEntry, Bookmark, Character, CharacterImage, ContentItem, Postcard, TravelPlace
from .render import render_blocks


def photo():
    out = BytesIO()
    Image.new("RGB", (40, 36), "orange").save(out, "PNG")
    return SimpleUploadedFile("river.png", out.getvalue(), "image/png")


def transparent_photo():
    out = BytesIO()
    image = Image.new("RGBA", (60, 60), (0, 0, 0, 0))
    for x in range(10, 50):
        for y in range(10, 50):
            image.putpixel((x, y), (40, 120, 220, 255))
    image.save(out, "PNG")
    return SimpleUploadedFile("character.png", out.getvalue(), "image/png")

def manual_cutout_photo():
    out = BytesIO()
    image = Image.new("RGBA", (64, 80), (0, 0, 0, 0))
    for x in range(12, 52):
        for y in range(8, 72):
            image.putpixel((x, y), (220, 80, 120, 255))
    image.save(out, "PNG")
    return SimpleUploadedFile("manual-cutout.png", out.getvalue(), "image/png")


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class PermissionTests(TestCase):
    def setUp(self):
        self.media = TemporaryDirectory()
        self.addCleanup(self.media.cleanup)
        self.enterContext(override_settings(MEDIA_ROOT=self.media.name))
        cache.clear()
        self.guest = APIClient()
        self.owner = APIClient()
        self.admin = get_user_model().objects.create_superuser("owner", password="test-owner-only")
        self.owner.force_authenticate(user=self.admin)

    def test_login_csrf_rotation_and_logout(self):
        client = APIClient(enforce_csrf_checks=True)
        payload = {"username": self.admin.username, "password": "test-owner-only"}
        url = "/api/session/"
        self.assertEqual(client.post(url, payload, format="json").status_code, 403)
        initial = client.get(url)
        self.assertFalse(initial.json()["owner"])
        self.assertIn("no-store", initial["Cache-Control"])
        token = initial.json()["csrf"]
        signed = client.post(url, payload, format="json", HTTP_X_CSRFTOKEN=token)
        self.assertEqual(signed.status_code, 200)
        self.assertTrue(signed.json()["owner"])
        self.assertIn("mingri_session", client.cookies)
        self.assertNotEqual(token, signed.json()["csrf"])
        self.assertEqual(client.get("/api/owner/content/").status_code, 200)
        self.assertEqual(client.post("/api/owner/content/", {"title": "bad", "kind":"blog"}, format="json",
                                     HTTP_X_CSRFTOKEN=token).status_code, 403)
        quit_response = client.delete(url, HTTP_X_CSRFTOKEN=signed.json()["csrf"])
        self.assertFalse(quit_response.json()["owner"])
        self.assertEqual(client.get("/api/owner/content/").status_code, 403)

    def test_staff_is_not_owner(self):
        staff = get_user_model().objects.create_user("staff", password="staff-only", is_staff=True)
        client = APIClient()
        token = client.get("/api/session/").json()["csrf"]
        self.assertEqual(client.post("/api/session/", {"username":"staff","password":"staff-only"},
                                     format="json", HTTP_X_CSRFTOKEN=token).status_code, 403)
        client.force_authenticate(user=staff)
        for resource in ["content","bookmarks","anime","places","characters","postcards","site"]:
            for who in (client, self.guest):
                with self.subTest(resource=resource):
                    self.assertEqual(who.get(f"/api/owner/{resource}/").status_code, 403)

    def test_default_publish_vault_and_schedule(self):
        root = "/api/owner/content/"
        created = self.owner.post(root, {"title":"日记","kind":"journal"}, format="json")
        self.assertEqual(created.status_code, 201, created.content)
        record = created.json()
        self.assertEqual(record["visibility"], "public")
        self.assertTrue(record["slug"])
        private = self.owner.post(root, {"title":"秘密","kind":"vault","visibility":"public"}, format="json")
        self.assertEqual(private.json()["visibility"], "private")
        self.assertEqual(self.owner.patch(root + str(private.json()["id"]) + "/",
                                          {"kind":"blog"}, format="json").status_code, 400)
        self.assertEqual(self.guest.get("/api/content/" + private.json()["slug"] + "/").status_code, 404)
        self.assertEqual(self.owner.post(root, {"title":"未定","kind":"blog","visibility":"scheduled"},
                                         format="json").status_code, 400)
        for days in (-1,1):
            self.owner.post(root, {"title":str(days),"kind":"blog","visibility":"scheduled",
                                    "publish_at":(timezone.now()+timedelta(days=days)).isoformat()}, format="json")
        feed = self.guest.get("/api/timeline/").json()
        self.assertEqual([s["title"] for s in feed["results"]], ["日记","-1"])
        self.assertEqual(self.guest.get("/api/blog/").json()["count"],1)
        self.assertEqual(self.guest.get("/api/owner/content/").status_code,403)
        self.assertNotIn("body",feed["results"][0])
        self.assertNotIn("visibility",feed["results"][0])
        self.assertEqual(self.owner.get(root+"?kind=vault").json()["count"],1)
        self.assertEqual(self.owner.get(root+"?kind=regular").json()["count"],3)

    def test_owner_lists_support_search_and_status_filters(self):
        self.owner.post("/api/owner/content/", {"title":"河边草稿", "kind":"journal", "visibility":"draft",
                                                "body":"蓝色晚霞"}, format="json")
        self.owner.post("/api/owner/content/", {"title":"公开手记", "kind":"journal"}, format="json")
        content = self.owner.post("/api/owner/content/search/?kind=regular&visibility=draft",
                                  {"q": "晚霞"}, format="json").json()
        self.assertEqual([row["title"] for row in content["results"]], ["河边草稿"])

        self.owner.post("/api/owner/anime/", {"title":"河岸动画", "status":"watching"}, format="json")
        self.owner.post("/api/owner/anime/", {"title":"另一部", "status":"planned"}, format="json")
        anime = self.owner.post("/api/owner/anime/search/?status=watching", {"q": "河岸"}, format="json").json()
        self.assertEqual([row["title"] for row in anime["results"]], ["河岸动画"])

    def test_picture_requires_public_item_at_read_time(self):
        created = self.owner.post("/api/owner/content/", {"title":"图文","kind":"blog","cover":photo()}, format="multipart")
        self.assertEqual(created.status_code,201,created.content)
        post = created.json()
        link = "/api/owner/content/" + str(post["id"]) + "/"
        added = self.owner.post(link+"attachments/", {"image":photo(),"label":"海边"}, format="multipart")
        self.assertEqual(added.status_code,201,added.content)
        detail = self.guest.get("/api/content/"+post["slug"]+"/").json()
        self.assertEqual(detail["blocks"], [{"image":added.json()["image"], "alt":"海边"}])
        for url in (post["cover"],added.json()["image"]):
            res = self.guest.get(url+"/")
            self.assertEqual(res.status_code,200)
            self.assertIn("no-store",res["Cache-Control"])
            self.assertEqual(res["Content-Type"],"image/webp")
            # Consuming the iterator closes it through Django's test client.
            # An extra close emits request_finished outside its transaction guard.
            self.assertTrue(b"".join(res.streaming_content))
            self.assertTrue(res.closed)
        self.owner.patch(link, {"visibility":"private"}, format="json")
        self.assertEqual(self.guest.get("/api/content/"+post["slug"]+"/").status_code,404)
        for url in (post["cover"],added.json()["image"]):
            self.assertEqual(self.guest.get(url+"/").status_code,404)
            browser = APIClient()
            browser.force_login(self.admin)
            original = browser.get(url+"/")
            self.assertEqual(original.status_code,200)
            self.assertTrue(b"".join(original.streaming_content))
            self.assertTrue(original.closed)
        self.assertEqual(self.guest.get("/protected-media/"+ContentItem.objects.get().cover.name).status_code,404)

    def test_only_reviewed_cards_show_and_only_owner_can_reply(self):
        data = {"nickname":"路过","message":"你好","is_approved":True,"reply":"冒名","template_key":"peach"}
        card = self.guest.post("/api/postcards/",data,format="json").json()
        self.assertEqual(card["reply"],"")
        self.assertFalse(Postcard.objects.get().is_approved)
        url = "/api/owner/postcards/" + str(card["id"]) + "/"
        self.assertEqual(self.guest.patch(url, {"is_approved":True}, format="json").status_code,403)
        self.assertEqual(self.guest.get("/api/postcards/").json()["count"],0)
        approval = self.owner.patch(url, {"reply":"欢迎","is_approved":True,"message":"改写"}, format="json").json()
        self.assertEqual(approval["message"],"你好")
        self.assertTrue(approval["replied_at"])
        self.assertEqual(self.guest.get("/api/postcards/").json()["results"][0]["reply"],"欢迎")
        self.owner.patch(url, {"is_approved":False}, format="json")
        self.assertEqual(self.guest.get("/api/postcards/").json()["count"],0)

    def test_limit_submissions_but_not_reading(self):
        for i in range(6):
            self.assertEqual(self.guest.post("/api/postcards/", {"nickname":"用户","message":str(i)}, format="json").status_code,201)
        self.assertEqual(self.guest.post("/api/postcards/", {"nickname":"用户","message":"七"}, format="json").status_code,429)
        self.assertEqual(self.guest.get("/api/postcards/").status_code,200)

    def test_private_parent_hides_public_descendants_and_cannot_create_loop(self):
        root = TravelPlace.objects.create(name="世界", level="world")
        secret = TravelPlace.objects.create(name="未公开的国家",level="country",is_public=False,parent=root)
        TravelPlace.objects.create(name="隐藏的地名",level="region",parent=secret)
        public = self.guest.get("/api/places/")
        self.assertEqual(public.json()["results"][0]["children"],[])
        self.assertEqual(self.owner.patch(f"/api/owner/places/{root.pk}/",{"parent":root.pk},format="json").status_code,400)
        self.assertEqual(self.owner.delete(f"/api/owner/places/{root.pk}/").status_code,400)
        self.assertEqual(self.owner.post("/api/owner/places/",{"name":"城市","level":"city","parent":root.pk},format="json").status_code,400)

    def test_travel_records_follow_public_place_and_owner_place_filter(self):
        world = TravelPlace.objects.create(name="地球", level="world")
        country = TravelPlace.objects.create(name="晴岛", level="country", parent=world, visited_at="2026-07-01", stamp="coast")
        city = TravelPlace.objects.create(name="蓝湾", level="city", parent=TravelPlace.objects.create(
            name="南岸", level="region", parent=country))
        public = self.owner.post("/api/owner/content/", {
            "title": "蓝湾散步", "kind": "travel", "place": city.pk, "body": "海风", "cover": photo()
        }, format="multipart")
        self.assertEqual(public.status_code, 201, public.content)
        self.assertEqual(public.json()["place"], city.pk)
        post_path = f"/api/owner/content/{public.json()['id']}/"
        inline = self.owner.post(post_path + "attachments/", {"image":photo(), "label":"海"}, format="multipart")
        self.assertEqual(inline.status_code, 201)
        ContentItem.objects.create(title="未关联", slug="free", kind="travel")
        self.assertEqual(self.owner.delete(f"/api/owner/places/{city.pk}/").status_code, 400)
        self.assertEqual(self.guest.get(f"/api/content/?place={country.pk}").json()["count"], 1)
        self.assertEqual(self.guest.get(f"/api/content/{public.json()['slug']}/").json()["place"]["name"], "蓝湾")
        rows = self.owner.post(f"/api/owner/content/search/?kind=travel&place={country.pk}", {"q": ""}, format="json").json()
        self.assertEqual([row["title"] for row in rows["results"]], ["蓝湾散步"])
        self.owner.patch(f"/api/owner/places/{country.pk}/", {"is_public": False}, format="json")
        self.assertEqual(self.guest.get(f"/api/content/?place={country.pk}").json()["count"], 0)
        self.assertEqual(self.guest.get("/api/content/" + public.json()["slug"] + "/").status_code, 404)
        for resource in [public.json()["cover"], inline.json()["image"]]:
            self.assertEqual(self.guest.get(resource + "/").status_code, 404)
        self.assertEqual(self.guest.get("/api/timeline/").json()["count"], 1)
        self.assertEqual(self.owner.post(f"/api/owner/content/search/?kind=regular&place={country.pk}",
                                         {"q":""}, format="json").json()["count"], 1)
        self.assertIsNone(self.owner.patch(post_path, {"kind":"blog"}, format="json").json()["place"])

    def test_invalid_stamp_non_travel_pin_and_invalid_filter_fail(self):
        place = TravelPlace.objects.create(name="世界", level="world")
        url = f"/api/owner/places/{place.pk}/"
        self.assertEqual(self.owner.patch(url, {"stamp":"river"}, format="json").status_code, 400)
        added = self.owner.patch(url, {"stamp":"river","visited_at":"2026-04-02"}, format="json")
        self.assertEqual(added.status_code, 200)
        self.assertEqual(self.owner.patch(url, {"visited_at":None}, format="json").status_code, 400)
        self.assertEqual(self.owner.post("/api/owner/content/", {
            "title":"随笔", "kind":"journal", "place":place.pk
        }, format="json").status_code, 400)
        for value in ["bad", "-1", "999999999999999999999"]:
            self.assertEqual(self.guest.get("/api/content/?place="+value).status_code, 400)

    def test_bookmarks_are_private_by_default(self):
        self.owner.post("/api/owner/bookmarks/",{"title":"笔记","url":"https://example.com"},format="json")
        self.assertFalse(Bookmark.objects.get().is_public)
        self.assertEqual(self.guest.get("/api/bookmarks/").json()["count"],0)
        self.assertEqual(self.owner.post("/api/owner/bookmarks/",{"title":"文件","url":"ftp://example.com/"},format="json").status_code,400)

    def test_public_bookmark_search_runs_before_pagination(self):
        for i in range(25):
            Bookmark.objects.create(title=f"链接{i}", url=f"https://example.org/{i}", is_public=True)
        Bookmark.objects.create(title="河畔日记", group="生活", description="蓝色晚霞", url="https://example.org/river", is_public=True)
        response = self.guest.get("/api/bookmarks/?q=晚霞&size=1")
        self.assertEqual(response.json()["count"], 1)
        self.assertEqual(response.json()["results"][0]["title"], "河畔日记")

    def test_only_one_public_guide(self):
        url = "/api/owner/characters/"
        for name in ("角色甲","角色乙"):
            res = self.owner.post(url, {"name":name, "is_home_guide":True}, format="json")
            self.assertEqual(res.status_code,201,res.content)
        active = Character.objects.get(is_home_guide=True)
        self.assertEqual(active.name,"角色乙")
        self.assertEqual(self.guest.get("/api/site/").json()["guide"]["name"],"角色乙")
        self.owner.patch(f"{url}{active.id}/",{"is_public": False},format="json")
        self.assertIsNone(self.guest.get("/api/site/").json()["guide"])
        self.assertEqual(self.guest.get("/api/characters/").json()["count"],1)

    def test_character_gallery_compresses_images_and_sets_cover_and_cutout_guide(self):
        character = self.owner.post("/api/owner/characters/", {"name":"画廊角色"}, format="json").json()
        url = f"/api/owner/characters/{character['id']}/images/"
        uploaded = self.owner.post(url, {"image":transparent_photo(), "label":"透明角色"}, format="multipart")
        self.assertEqual(uploaded.status_code, 201, uploaded.content)
        image = uploaded.json()[0]
        self.assertTrue(image["url"].startswith("/api/media/character-images/"))
        self.assertIsNone(image["cutout_url"])
        cutout = self.owner.post(url + str(image["id"]) + "/", format="json")
        self.assertEqual(cutout.status_code, 200, cutout.content)
        image = cutout.json()
        self.assertTrue(image["cutout_url"])
        linked = self.owner.post(url, {"source_url":"https://storage.moegirl.org.cn/moegirl/commons/9/9d/89841511_p0.jpg",
                                       "source_page":"https://zh.moegirl.org.cn/File:89841511_p0.jpg"}, format="json")
        self.assertEqual(linked.status_code, 201)
        set_cover = self.owner.post(url + str(image["id"]) + "/set/", {"target":"cover"}, format="json")
        self.assertEqual(set_cover.status_code, 200)
        self.owner.patch(f"/api/owner/characters/{character['id']}/", {"is_home_guide":True}, format="json")
        set_guide = self.owner.post(url + str(image["id"]) + "/set/", {"target":"guide"}, format="json")
        self.assertEqual(set_guide.status_code, 200)
        public = self.guest.get("/api/characters/").json()["results"][0]
        self.assertTrue(public["avatar"].startswith("/api/media/character-images/"))
        self.assertIn("?variant=cutout&v=", public["guide"])
        for image_url in (public["avatar"], public["guide"]):
            response = self.guest.get(image_url)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response["Content-Type"], "image/webp")
            self.assertTrue(b"".join(response.streaming_content))
        self.owner.patch(f"/api/owner/characters/{character['id']}/", {"is_public":False}, format="json")
        for image_url in (public["avatar"], public["guide"]):
            self.assertEqual(self.guest.get(image_url).status_code, 404)

    def test_manual_transparent_cutout_can_replace_experimental_result(self):
        character = self.owner.post("/api/owner/characters/", {"name":"手动看板"}, format="json").json()
        url = f"/api/owner/characters/{character['id']}/images/"
        uploaded = self.owner.post(url, {"image":transparent_photo()}, format="multipart").json()[0]
        image_url = url + str(uploaded["id"]) + "/"
        original = self.owner.post(image_url, format="json").json()["cutout_url"]
        self.assertEqual(self.guest.post(image_url, {"preview": True}, format="json").status_code, 403)
        preview = self.owner.post(image_url, {"preview": True}, format="json")
        self.assertEqual(preview.status_code, 200)
        self.assertEqual(preview["Content-Type"], "image/webp")
        self.assertIn("no-store", preview["Cache-Control"])
        with Image.open(BytesIO(b"".join(preview.streaming_content))) as picture:
            self.assertEqual(picture.mode, "RGBA")
        self.assertEqual(CharacterImage.objects.get(pk=uploaded["id"]).url("cutout"), original)
        invalid = self.owner.post(image_url, {"cutout":photo()}, format="multipart")
        self.assertEqual(invalid.status_code, 400)
        response = self.owner.post(image_url, {"cutout":manual_cutout_photo(), "expected_cutout":original}, format="multipart")
        self.assertEqual(response.status_code, 200, response.content)
        replacement = response.json()["cutout_url"]
        self.assertNotEqual(replacement, original)
        stale = self.owner.post(image_url, {"cutout":manual_cutout_photo(), "expected_cutout":original}, format="multipart")
        self.assertEqual(stale.status_code, 409)
        stored = CharacterImage.objects.get(pk=uploaded["id"])
        self.assertEqual(stored.url("cutout"), replacement)
        with stored.cutout.open("rb") as source, Image.open(source) as cutout:
            self.assertEqual(cutout.size, (64, 80))
            self.assertEqual(cutout.getpixel((32, 71))[3], 255)
            self.assertEqual(cutout.getpixel((0, 79))[3], 0)

    def test_anime_validation_filters_and_duplicated_source(self):
        url = "/api/owner/anime/"
        entry = {"title":"新剧","section":"原创","season":"2026-07","total_episodes":3,"progress":2,"source_id":"123"}
        self.assertEqual(self.owner.post(url,entry,format="json").status_code,201)
        self.assertEqual(self.owner.post(url,entry,format="json").status_code,400)
        details = url + str(AnimeEntry.objects.get().id) + "/"
        self.assertEqual(self.owner.patch(details,{"progress":4},format="json").status_code,400)
        self.assertEqual(self.owner.patch(details,{"total_episodes":1},format="json").status_code,400)
        self.assertEqual(self.guest.get("/api/anime/?status=planned&section=原创").json()["count"],1)
        self.owner.patch(details,{"is_public":False},format="json")
        self.assertEqual(self.guest.get("/api/anime/").json()["seasons"],[])
        self.assertEqual(self.guest.get("/api/anime/").json()["count"],0)

    def test_markup_is_inert_and_external_images_are_not_loaded(self):
        blocks = render_blocks("**安全**\n\n<script>bad()</script>\n\n![外部](https://example.com/test.jpg)\n\n[[image:77]]",[])
        html = "".join(block["html"] for block in blocks)
        self.assertIn("<strong>安全</strong>",html)
        self.assertNotIn("<script",html)
        self.assertNotIn("<img",html)
        self.assertIn("插图 77 暂缺",html)

    def test_preview_never_publishes_a_draft(self):
        url = "/api/owner/content/preview/"
        form = {"body": "**仅作预览**\n\n<script>bad()</script>\n\n[[image:1]]"}
        self.assertEqual(self.guest.post(url, form, format="json").status_code, 403)
        result = self.owner.post(url, form, format="json")
        self.assertEqual(result.status_code, 200)
        self.assertIn("no-store", result["Cache-Control"])
        self.assertEqual(result.json()["blocks"], render_blocks(form["body"], []))
        self.assertFalse(ContentItem.objects.exists())
        self.assertEqual(self.owner.post(url, {"body":"x" * 150001}, format="json").status_code, 400)

    def test_preview_private_image_and_protect_newer_edits(self):
        item = ContentItem.objects.create(kind="vault", slug="note", visibility="private", title="备忘")
        path = f"/api/owner/content/{item.pk}/"
        before = self.owner.get(path).json()["updated_at"]
        upload = self.owner.post(path + "attachments/", {
            "expected_version": before, "image": photo(), "label": "私密插图",
        }, format="multipart")
        self.assertEqual(upload.status_code, 201)
        body = "**尚未发布**\n\n[[image:1]]"
        preview = self.owner.post("/api/owner/content/preview/", {
            "item_id": item.pk, "body": body,
        }, format="json")
        self.assertEqual(preview.json()["blocks"][1]["image"], upload.json()["image"])
        self.assertEqual(self.guest.get(upload.json()["image"] + "/").status_code, 404)
        payload = {"body": body, "expected_version": before}
        self.assertEqual(self.owner.patch(path, payload, format="json").status_code, 409)
        self.assertEqual(self.owner.post(path + "attachments/", {
            "expected_version": before, "image": photo(), "label": "过期插图",
        }, format="multipart").status_code, 409)
        item.refresh_from_db()
        self.assertEqual(item.body, "[[image:1]]")
        self.assertEqual(item.attachments.count(), 1)
        payload["expected_version"] = upload.json()["updated_at"]
        self.assertEqual(self.owner.patch(path, payload, format="json").status_code, 200)
        self.assertEqual(self.guest.get("/api/timeline/").json()["count"], 0)
