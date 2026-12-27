from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from .models import AnimeEntry, ExternalSyncSnapshot
from .bangumi import episode_state


class CollectionTests(TestCase):
    def setUp(self):
        cache.clear()
        self.owner = APIClient()
        self.owner.force_authenticate(user=get_user_model().objects.create_superuser("controller"))
        self.item = AnimeEntry.objects.create(title="测试",source_id="73",rating="6.5",review="本地",progress=3)
        self.url = f"/api/owner/anime/{self.item.pk}/compare/"
        self.remote = {"subject_id":73,"subject_type":2,"type":3,"rate":8,"comment":"外部",
                       "ep_status":42,"private":False}

    def compare(self, **kwargs):
        return self.owner.post(self.url, {"snapshot":self.remote,**kwargs},format="json")

    def test_preview_is_private_and_read_only(self):
        self.assertEqual(APIClient().post(self.url,{},format="json").status_code,403)
        resp = self.compare()
        self.assertEqual(resp.status_code,200)
        self.assertIn("no-store", resp["Cache-Control"])
        self.assertEqual([f["change"] for f in resp.json()["fields"]],["first"]*3)
        self.assertFalse(ExternalSyncSnapshot.objects.exists())
        self.item.refresh_from_db()
        self.assertEqual(self.item.progress,3)
        self.assertEqual(self.item.status,"planned")

    def test_conflicts_and_privacy(self):
        self.remote["private"]=True
        first = self.compare().json()
        args = {"action":"apply","version":first["version"],"previous":first["previous"],"preview":first["preview"]}
        self.assertEqual(self.compare(**args,choices={}).status_code,400)
        choices = {"review":"remote","status":"remote","rating":"local"}
        self.assertEqual(self.compare(**args,choices=choices).status_code,200)
        self.item.refresh_from_db()
        self.assertFalse(self.item.is_public)
        self.assertEqual(self.item.status,"watching")
        self.assertEqual(self.item.progress,3)
        self.assertEqual(self.item.review,"外部")
        self.assertEqual(float(self.item.rating),6.5)
        saved = ExternalSyncSnapshot.objects.get()
        self.assertIsNone(saved.last_pushed_at)
        self.assertNotIn("rating",saved.baseline)
        self.assertEqual(self.compare(**args,choices=choices).status_code,409)
        self.item.review = "站内新短评"
        self.item.save()
        self.remote["comment"]="站外新短评"
        self.remote["type"]=2
        result = {r["key"]:r["change"] for r in self.compare().json()["fields"]}
        self.assertEqual(result,{"review":"conflict","status":"remote","rating":"first"})

    def test_reject_wrong_subject_and_preserve_unmentioned_fields(self):
        self.remote = {"subject_id":74,"subject_type":2,"type":3,"private":False}
        self.assertEqual(self.compare().status_code,400)
        self.remote["subject_id"]=73
        self.assertEqual(len(self.compare().json()["fields"]),1)
        self.remote["subject_type"]=1
        self.assertEqual(self.compare().status_code,400)

    def test_apply_needs_the_previewed_snapshot_including_privacy(self):
        first = self.compare().json()
        args = {k: first[k] for k in ("preview", "version", "previous")}
        choices = {"status": "local", "rating": "local", "review": "remote"}
        for changed in ({"private": True}, {"comment": "预览后修改"}, {"rate": 7}):
            snapshot = {**self.remote, **changed}
            response = self.compare(action="apply", snapshot=snapshot, choices=choices, **args)
            self.assertEqual(response.status_code, 409)
        self.assertFalse(ExternalSyncSnapshot.objects.exists())
        self.item.refresh_from_db()
        self.assertEqual(self.item.review, "本地")
        self.assertTrue(self.item.is_public)

    def test_empty_values_are_explicit_and_do_not_change_other_fields(self):
        self.remote.update(type=1, rate=0, comment=None)
        first = self.compare().json()
        args = {k: first[k] for k in ("preview", "version", "previous")}
        response = self.compare(action="apply", choices={"rating": "remote", "review": "remote"}, **args)
        self.assertEqual(response.status_code, 200)
        self.item.refresh_from_db()
        self.assertIsNone(self.item.rating)
        self.assertEqual(self.item.review, "")
        self.assertEqual(self.item.progress, 3)
        self.assertTrue(self.item.is_public)

    @override_settings(BANGUMI_ACCESS_TOKEN="server-token", BANGUMI_WRITE_ENABLED=True)
    @patch("core.collection.bangumi.patch")
    @patch("core.collection.bangumi.read")
    @patch("core.collection.bangumi.account", return_value=(18, "owner"))
    def test_authorized_online_compare_can_push_only_after_confirmation(self, account, read, remote_write):
        self.item.rating = 6
        self.item.status = "watching"
        self.item.review = "本站短评"
        self.item.save()
        remote = {"subject_id": 73, "subject_type": 2, "type": 1, "rate": 4,
                  "comment": "Bangumi 短评", "private": False}
        read.side_effect = [remote, remote, {**remote, "type": 3, "rate": 6, "comment": "本站短评"}]
        url = f"/api/owner/anime/{self.item.pk}/sync/"
        self.assertEqual(APIClient().post(url, {}, format="json").status_code, 403)
        preview = self.owner.post(url, {}, format="json")
        self.assertEqual(preview.status_code, 200)
        remote_write.assert_not_called()
        self.assertTrue(preview.json()["can_push"])
        data = preview.json()
        choices = {field["key"]: "local" for field in data["fields"]}
        applied = self.owner.post(url, {"action":"apply", "version":data["version"], "previous":data["previous"],
                                   "preview":data["preview"], "choices":choices, "push":True}, format="json")
        self.assertEqual(applied.status_code, 200, applied.content)
        remote_write.assert_called_once_with("73", {"type":3, "rate":6, "comment":"本站短评"})
        self.assertEqual(applied.json()["pushed"], ["status", "rating", "review"])
        record = ExternalSyncSnapshot.objects.get(service="bangumi", external_key="18:73")
        self.assertEqual(record.baseline, {"status":"watching", "rating":6.0, "review":"本站短评"})
        self.assertIsNotNone(record.last_pushed_at)
        self.assertEqual(account.call_count, 2)

    @override_settings(BANGUMI_ACCESS_TOKEN="server-token", BANGUMI_WRITE_ENABLED=True)
    @patch("core.collection.bangumi.patch")
    @patch("core.collection.bangumi.read")
    @patch("core.collection.bangumi.account", return_value=(18, "owner"))
    def test_remote_changes_reject_stale_preview_and_unconfirmed_writes(self, account, read, remote_write):
        self.item.is_public = False
        self.item.save()
        url = f"/api/owner/anime/{self.item.pk}/sync/"
        remote = {"subject_id":73, "subject_type":2, "type":3, "rate":8, "comment":"远程", "private":False}
        read.return_value = remote
        preview = self.owner.post(url, {}, format="json").json()
        payload = {key:preview[key] for key in ("version", "previous", "preview")}
        payload.update(action="apply", choices={"status":"local","rating":"remote","review":"remote"}, push=True)
        read.return_value = {**remote, "comment":"远程已改"}
        self.assertEqual(self.owner.post(url, payload, format="json").status_code, 409)
        remote_write.assert_not_called()
        account.return_value = (19, "new-owner")
        read.return_value = remote
        self.assertEqual(self.owner.post(url, payload, format="json").status_code, 409)
        remote_write.assert_not_called()
        account.return_value = (18, "owner")
        self.assertEqual(self.owner.post(url, payload, format="json").status_code, 503)
        remote_write.assert_called_once_with("73", {"type":1,"private":True})
        self.assertFalse(ExternalSyncSnapshot.objects.exists())
        self.item.refresh_from_db()
        self.assertEqual(self.item.review, "本地")

    @override_settings(BANGUMI_ACCESS_TOKEN="server-token", BANGUMI_WRITE_ENABLED=False)
    @patch("core.collection.bangumi.patch")
    @patch("core.collection.bangumi.read")
    @patch("core.collection.bangumi.account", return_value=(18, "owner"))
    def test_online_pull_respects_read_only_and_private_collection(self, account, read, remote_write):
        url = f"/api/owner/anime/{self.item.pk}/sync/"
        read.return_value = {**self.remote, "private":True}
        preview = self.owner.post(url, {}, format="json").json()
        self.assertFalse(preview["can_push"])
        payload = {key:preview[key] for key in ("version", "previous", "preview")}
        payload.update(action="apply", choices={"status":"local","rating":"remote","review":"remote"})
        self.assertEqual(self.owner.post(url, {**payload, "push":True}, format="json").status_code, 403)
        response = self.owner.post(url, payload, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["entry"]["review"], "外部")
        self.assertFalse(response.json()["entry"]["is_public"])
        self.assertEqual(response.json()["entry"]["progress"], 3)
        self.assertFalse(ExternalSyncSnapshot.objects.get(service="bangumi").last_pushed_at)
        remote_write.assert_not_called()

    @override_settings(BANGUMI_ACCESS_TOKEN="", BANGUMI_WRITE_ENABLED=False)
    def test_online_compare_requires_server_credential(self):
        response = self.owner.post(f"/api/owner/anime/{self.item.pk}/sync/", {}, format="json")
        self.assertEqual(response.status_code, 403)

    @patch("core.bangumi.request")
    def test_episode_states_require_complete_contiguous_numbering_and_watch_history(self, remote):
        def row(index, status):
            return {"type":status, "episode":{"id":100 + index, "type":0, "ep":index}}

        remote.return_value = {"total":3, "data":[row(3,0), row(1,2), row(2,0)]}
        self.assertEqual(episode_state("73"), [(101,2), (102,0), (103,0)])
        for result in [
            {"total":4,"data":[row(1,2), row(2,0), row(3,0)]},
            {"total":3,"data":[row(1,2), row(1,0), row(3,0)]},
            {"total":3,"data":[row(1,2), row(2,0), row(3,2)]},
            {"total":3,"data":[row(1,2), row(2,1), row(3,0)]},
        ]:
            remote.return_value = result
            self.assertIsNone(episode_state("73"))

    @override_settings(BANGUMI_ACCESS_TOKEN="server-token", BANGUMI_WRITE_ENABLED=True)
    @patch("core.collection.bangumi.account", return_value=(18, "owner"))
    @patch("core.collection.bangumi.read")
    @patch("core.collection.bangumi.episode_state")
    @patch("core.collection.bangumi.change_episodes")
    def test_progress_push_validates_exact_snapshot_and_only_writes_difference(self, write, state, read, account):
        read.return_value = self.remote
        url = f"/api/owner/anime/{self.item.pk}/progress-sync/"
        initial = [(101,2),(102,0),(103,0),(104,0)]
        state.return_value = initial
        response = self.owner.post(url, {}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["progress"],1)
        preview = response.json()["preview"]
        state.return_value = [(101,2),(102,2),(103,0),(104,0)]
        payload = {"action":"apply","choice":"push","preview":preview}
        self.assertEqual(self.owner.post(url, payload, format="json").status_code, 409)
        write.assert_not_called()
        state.side_effect = [initial, [(101,2),(102,2),(103,2),(104,0)]]
        self.assertEqual(self.owner.post(url, payload, format="json").status_code, 200)
        write.assert_called_once_with("73", [102,103], 2)
        self.assertEqual(ExternalSyncSnapshot.objects.get(service="bangumi-progress").baseline, {"progress":3})

    @override_settings(BANGUMI_ACCESS_TOKEN="server-token", BANGUMI_WRITE_ENABLED=False)
    @patch("core.collection.bangumi.account", return_value=(18, "owner"))
    @patch("core.collection.bangumi.read")
    @patch("core.collection.bangumi.episode_state", return_value=[(101,2),(102,0)])
    def test_pull_private_progress_keeps_review_and_hides_record(self, state, read, account):
        read.return_value = {**self.remote, "private":True}
        url = f"/api/owner/anime/{self.item.pk}/progress-sync/"
        preview = self.owner.post(url, {}, format="json").json()
        payload = {"action":"apply","choice":"pull","preview":preview["preview"]}
        result = self.owner.post(url, payload, format="json")
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["entry"]["progress"], 1)
        self.assertEqual(result.json()["entry"]["review"], "本地")
        self.assertFalse(result.json()["entry"]["is_public"])
