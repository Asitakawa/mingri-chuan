"""Compare a saved animation with a local export or an authorized Bangumi account."""
import json
from django.conf import settings

from django.core.signing import Signer
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework import serializers
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.throttling import ScopedRateThrottle

from .models import AnimeEntry, ExternalSyncSnapshot
from .permissions import IsOwner
from .serializers import AnimeEntrySerializer
from . import bangumi

STATUSES = {1: "planned", 2: "completed", 3: "watching", 4: "paused", 5: "dropped"}
REMOTE_STATUS = {value: key for key, value in STATUSES.items()}


class StalePreview(APIException):
    status_code = 409
    default_detail = "记录或对照数据已更改，请重新比较。"


class Snapshot(serializers.Serializer):
    subject_id = serializers.IntegerField(min_value=1,max_value=2147483647)
    subject_type = serializers.ChoiceField(choices=[2])
    type = serializers.ChoiceField(choices=[1,2,3,4,5])
    rate = serializers.IntegerField(min_value=0,max_value=10,required=False)
    comment = serializers.CharField(max_length=4000,allow_blank=True,allow_null=True,trim_whitespace=False,required=False)
    private = serializers.BooleanField()
    updated_at = serializers.DateTimeField(required=False,allow_null=True)

    def validate(self, attrs):
        if str(attrs["subject_id"]) != self.context["entry"].source_id:
            raise ValidationError("收藏条目与当前作品的 Bangumi 编号不一致。")
        return attrs


def compare_field(local, remote, base, exists):
    if local == remote:
        return "same"
    if not exists:
        return "first"
    if local == base:
        return "remote"
    if remote == base:
        return "local"
    return "conflict"


def compare(entry, snapshot, saved):
    baseline = saved.baseline if saved else {}
    remote = {"status":STATUSES[snapshot["type"]]}
    local = {"status":entry.status}
    # No silent rounding of the user's local 0.1-star scores.
    if "rate" in snapshot:
        remote["rating"] = float(snapshot["rate"]) or None
        local["rating"] = float(entry.rating) if entry.rating is not None else None
    if "comment" in snapshot:
        remote["review"] = snapshot["comment"] or ""
        local["review"] = entry.review
    fields = []
    for key, value in remote.items():
        fields.append({"key":key,"local":local[key],"remote":value,"base":baseline.get(key),
                       "known":key in baseline,
                       "change":compare_field(local[key],value,baseline.get(key),key in baseline)})
    return fields


@method_decorator(never_cache, name="dispatch")
class CollectionComparison(APIView):
    permission_classes = [IsOwner]
    online = False

    def get(self, request, pk):
        if not self.online:
            return self.http_method_not_allowed(request, pk=pk)
        return Response({"connected": bool(settings.BANGUMI_ACCESS_TOKEN),
                         "can_push": bool(settings.BANGUMI_ACCESS_TOKEN and settings.BANGUMI_WRITE_ENABLED)})

    @transaction.atomic
    def post(self,request,pk):
        entry = get_object_or_404(AnimeEntry.objects.select_for_update(),pk=pk)
        if not entry.source_id or not entry.source_id.isascii() or not entry.source_id.isdecimal():
            raise ValidationError({"detail":"请先保存作品的 Bangumi 编号。"})
        if not isinstance(request.data, dict):
            raise ValidationError({"detail":"请提交单条收藏对象。"})
        if self.online:
            if not settings.BANGUMI_ACCESS_TOKEN:
                raise PermissionDenied("尚未在服务器设置 Bangumi 访问凭证。")
            account_id, username = bangumi.account()
            source = {"comment": "", **bangumi.read(username, entry.source_id)}
            key = {"service":"bangumi", "external_key": f"{account_id}:{entry.source_id}"}
        else:
            source = request.data.get("snapshot")
            key = {"service":"bangumi-local-comparison", "external_key": entry.source_id}
        form = Snapshot(data=source,context={"entry":entry})
        if not form.is_valid():
            if self.online:
                raise bangumi.ConnectionUnavailable("Bangumi 返回的收藏资料不完整。")
            raise ValidationError({"detail":"请检查编号和收藏数据。需要动画条目的 subject_id、subject_type、type 和 private。"})
        snapshot = form.validated_data
        saved = ExternalSyncSnapshot.objects.select_for_update().filter(**key).first()
        fields = compare(entry,snapshot,saved)
        private = snapshot["private"]
        version = entry.updated_at.isoformat()
        last = saved.last_pulled_at if saved else None
        previous = last.isoformat() if last else ""
        # Bind the decision to precisely the data shown on screen. A changed
        # comment or privacy flag must trigger a new preview even if keys match.
        preview = Signer(salt="core.collection.preview").signature(json.dumps(
            [key, entry.pk, version, previous, form.data], sort_keys=True, ensure_ascii=False
        ))
        if request.data.get("action") != "apply":
            return Response({"fields":fields,"private":private,"version":version,
                             "previous":previous,"source_time":snapshot.get("updated_at"),"preview":preview,
                             "can_push": self.online and settings.BANGUMI_WRITE_ENABLED,
                             "requires_private_push": self.online and not private and not entry.is_public})
        submitted = request.data.get("preview")
        if (request.data.get("version") != version or request.data.get("previous") != previous
                or not isinstance(submitted, str) or not constant_time_compare(submitted, preview)):
            raise StalePreview()
        choices = request.data.get("choices")
        required = {item["key"] for item in fields if item["change"] != "same"}
        if not isinstance(choices,dict) or required != set(choices) or any(v not in ("local","remote") for v in choices.values()):
            raise ValidationError({"detail":"请逐项选择保留本站或采用收藏数据。"})
        changes = {item["key"]:item["remote"] for item in fields if choices.get(item["key"]) == "remote"}
        serializer = None
        if changes:
            if private:
                changes["is_public"] = False
            serializer = AnimeEntrySerializer(entry, data=changes, partial=True)
            serializer.is_valid(raise_exception=True)
        push = {}
        if self.online and request.data.get("push") is True:
            if not settings.BANGUMI_WRITE_ENABLED:
                raise PermissionDenied("服务器当前未启用 Bangumi 写回。")
            push = {item["key"]: item["local"] for item in fields if choices.get(item["key"]) == "local"}
            if push:
                push_fields(entry, username, snapshot, push)
        if serializer is not None:
            entry = serializer.save()
        # Only genuinely equal fields establish a common baseline. A local preference is not a push.
        baseline = dict(saved.baseline) if saved else {}
        for item in fields:
            if item["key"] in push:
                baseline[item["key"]] = item["local"]
            elif item["change"] == "same" or choices.get(item["key"]) == "remote":
                baseline[item["key"]] = item["remote"]
        updates = {"baseline": baseline, "last_pulled_at": timezone.now()}
        if push:
            updates["last_pushed_at"] = timezone.now()
        ExternalSyncSnapshot.objects.update_or_create(**key, defaults=updates)
        return Response({"entry":AnimeEntrySerializer(entry).data,"applied":list(changes),"pushed":list(push)})


def push_fields(entry, username, snapshot, selected):
    values = {}
    if "status" in selected:
        values["type"] = REMOTE_STATUS[selected["status"]]
    if "rating" in selected:
        rating = selected["rating"] or 0
        if int(rating) != rating:
            raise ValidationError({"detail": "Bangumi 评分只接受整数。请采用外部评分或只在本站保存本次选择。"})
        values["rate"] = int(rating)
    if "review" in selected:
        values["comment"] = selected["review"]
    if not entry.is_public or snapshot["private"]:
        values["private"] = True
    bangumi.patch(entry.source_id, values)
    # Never advance the baseline until the provider returns the written values.
    reply = Snapshot(data={"comment": "", **bangumi.read(username, entry.source_id)}, context={"entry": entry})
    expected = {key: value for key, value in snapshot.items() if key not in {"updated_at", "comment"}}
    expected.update(comment=snapshot.get("comment") or "")
    expected.update(values)
    if reply.is_valid():
        observed = {**reply.validated_data, "comment": reply.validated_data.get("comment") or ""}
    else:
        observed = {}
    if any(observed.get(key) != value for key, value in expected.items()):
        raise bangumi.ConnectionUnavailable("Bangumi 写回结果尚未确认。请刷新对比后检查双方数据。")


class OnlineCollection(CollectionComparison):
    online = True
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "lookup"


@method_decorator(never_cache, name="dispatch")
class OnlineProgress(APIView):
    permission_classes = [IsOwner]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "lookup"

    @transaction.atomic
    def post(self, request, pk):
        if not settings.BANGUMI_ACCESS_TOKEN:
            raise PermissionDenied("尚未在服务器设置 Bangumi 访问凭证。")
        if not isinstance(request.data, dict):
            raise ValidationError({"detail": "请提交有效的同步操作。"})
        entry = get_object_or_404(AnimeEntry.objects.select_for_update(), pk=pk)
        subject = entry.source_id
        if not subject or not subject.isascii() or not subject.isdecimal():
            raise ValidationError({"detail": "请先保存作品的 Bangumi 编号。"})
        account_id, username = bangumi.account()
        collection = Snapshot(data=bangumi.read(username, subject), context={"entry": entry})
        if not collection.is_valid():
            raise bangumi.ConnectionUnavailable("Bangumi 返回的收藏资料不完整。")
        remote_private = collection.validated_data["private"]
        state = bangumi.episode_state(subject)
        if state is None:
            raise ValidationError({"detail": "这条收藏的正片编号或观看状态无法对应到连续集数，请在两站分别管理进度。"})
        progress = sum(status == 2 for _, status in state)
        total = len(state)
        key = {"service": "bangumi-progress", "external_key": f"{account_id}:{subject}"}
        saved = ExternalSyncSnapshot.objects.select_for_update().filter(**key).first()
        base = saved.baseline.get("progress") if saved else None
        previous = saved.last_pulled_at.isoformat() if saved and saved.last_pulled_at else ""
        signature = Signer(salt="core.collection.progress").signature(
            json.dumps([key, entry.pk, entry.updated_at.isoformat(), previous, remote_private, state],
                       separators=(",", ":"))
        )
        may_push = settings.BANGUMI_WRITE_ENABLED and (entry.is_public or remote_private)
        may_pull = entry.total_episodes is None or progress <= entry.total_episodes
        response = {"progress":progress, "total":total, "local":entry.progress, "base":base,
                    "change":compare_field(entry.progress, progress, base, base is not None),
                    "preview":signature, "remote_private":remote_private, "can_pull":may_pull,
                    "can_push":may_push and entry.progress <= total}
        if request.data.get("action") != "apply":
            return Response(response)
        supplied_signature = request.data.get("preview")
        if not isinstance(supplied_signature, str) or not constant_time_compare(supplied_signature, signature):
            raise StalePreview()
        choice = request.data.get("choice")
        if choice not in ("pull", "push"):
            raise ValidationError({"detail": "请选择采用 Bangumi 进度或写回本站进度。"})
        updated = {"last_pulled_at": timezone.now()}
        if choice == "pull":
            if not may_pull:
                raise ValidationError({"detail": "Bangumi 进度超过本站总集数，请先核对作品资料。"})
            entry.progress = progress
            if remote_private:
                entry.is_public = False
            entry.save(update_fields=["progress", "is_public", "updated_at"])
        else:
            if not may_push:
                raise PermissionDenied("写回尚未启用，或私密作品对应的 Bangumi 收藏仍公开。")
            target = entry.progress
            if target > total:
                raise ValidationError({"detail": "本站进度超过 Bangumi 已登记的正片章节数。"})
            if target != progress:
                start, stop = sorted((target, progress))
                new_status = 2 if target > progress else 0
                bangumi.change_episodes(subject, [item[0] for item in state[start:stop]], new_status)
                expected = [(item[0], 2 if i < target else 0) for i, item in enumerate(state)]
                if bangumi.episode_state(subject) != expected:
                    raise bangumi.ConnectionUnavailable("Bangumi 写回后的观看进度尚未确认，请重新读取。")
                updated["last_pushed_at"] = timezone.now()
                progress = target
        updated["baseline"] = {"progress": progress}
        ExternalSyncSnapshot.objects.update_or_create(**key, defaults=updated)
        return Response({"entry": AnimeEntrySerializer(entry).data, "progress": progress})
