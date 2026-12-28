from collections import defaultdict

from django.contrib.auth import authenticate, login, logout
from django.db import transaction
from django.db.models import Count, Q, ProtectedError, Sum
from django.http import FileResponse, Http404, JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from PIL import Image
from rest_framework import generics, mixins, permissions, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .models import AnimeEntry, Attachment, Bookmark, Character, CharacterImage, ContentItem, Postcard, SiteSettings, TravelPlace, Visibility
from .permissions import IsOwner, is_owner
from .render import render_blocks
from .character_gallery import AddGalleryImages, SetGalleryImage, cutout_image
from .serializers import (
    AnimeEntrySerializer, BookmarkSerializer, CharacterImageSerializer, CharacterSerializer, ContentItemSerializer,
    ContentPreviewSerializer, ContentDetailSerializer, OwnerBookmarkSerializer, OwnerPostcardSerializer, PlaceSerializer,
    PostcardSerializer, SiteSettingsSerializer, TravelPlaceSerializer, PictureField,
)


def health(request):
    return JsonResponse({"status": "ok", "service": "mingri-chuan-api", "time": timezone.now().isoformat()})


class SiteView(APIView):
    permission_classes = [permissions.AllowAny]
    def get(self, request):
        site = SiteSettings.objects.filter(pk=1).first() or SiteSettings()
        guide = Character.objects.select_related("cover_image", "guide_image").filter(is_home_guide=True, is_public=True).first()
        return Response({"site": SiteSettingsSerializer(site).data,
                         "guide": CharacterSerializer(guide).data if guide else None})


class PublicContentList(generics.ListAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = ContentPreviewSerializer
    kind = None

    def get_queryset(self):
        qs = ContentItem.objects.public().recent().select_related("place").defer("body")
        params = self.request.query_params
        kind = self.kind or params.get("kind")
        if kind:
            qs = qs.filter(kind=kind)
        if place := params.get("place"):
            place_id = serializers.IntegerField(min_value=1, max_value=2**53 - 1).run_validation(place)
            qs = qs.filter(kind="travel", place__in=TravelPlace.objects.within(place_id))
        query = params.get("q", "").strip()[:100]
        if query:
            qs = qs.filter(Q(title__icontains=query) | Q(tags__icontains=query) |
                           Q(summary__icontains=query) | Q(category__icontains=query))
        return qs


class ContentDetail(generics.RetrieveAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = ContentDetailSerializer
    lookup_field = "slug"
    def get_queryset(self):
        return ContentItem.objects.public().select_related("place")


class AnimeList(generics.ListAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = AnimeEntrySerializer

    def get_queryset(self):
        params = self.request.query_params
        public = AnimeEntry.objects.filter(is_public=True)
        self.seasons = list(public.exclude(season="").order_by("-season").values_list("season", flat=True).distinct())
        self.season = params.get("season", "")[:30]
        if params.get("scope") == "season" and self.season not in self.seasons:
            self.season = self.seasons[0] if self.seasons else ""
        self.collection = public.filter(season=self.season) if self.season else public
        qs = self.collection
        for field in ("section", "status"):
            val = params.get(field)
            if val:
                qs = qs.filter(**{field: val[:40]})
        query = params.get("q", "").strip()[:100]
        if query:
            qs = qs.filter(Q(title__icontains=query) | Q(review__icontains=query))
        if params.get("order") == "recent":
            qs = qs.order_by("-updated_at", "-pk")
        return qs

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        # Scope the totals to the chosen public collection, independent of the
        # current page and search. No private season, grouping or count leaks.
        groups = self.collection.exclude(section="").values("section").annotate(n=Count("pk")).order_by("section")
        counts = {row["section"]: row["n"] for row in groups}
        summary = self.collection.aggregate(
            total=Count("pk"), episodes=Sum("progress", default=0),
            **{name: Count("pk", filter=Q(status=name)) for name in AnimeEntry.Status.values},
        )
        response.data.update(seasons=self.seasons, season=self.season, sections=list(counts),
                             section_counts=counts, summary=summary)
        return response


class CharacterList(generics.ListAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = CharacterSerializer
    def get_queryset(self):
        qs = Character.objects.filter(is_public=True).select_related("cover_image", "guide_image")
        query = self.request.query_params.get("q", "").strip()[:100]
        if query:
            qs = qs.filter(Q(name__icontains=query) | Q(work__icontains=query))
        return qs

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        response.data["has_public"] = bool(response.data["count"]) or Character.objects.filter(is_public=True).exists()
        return response


class TravelList(APIView):
    permission_classes = [permissions.AllowAny]
    def get(self, request):
        # Only descend from public roots. Private branches must stay invisible.
        children = defaultdict(list)
        for place in TravelPlace.objects.public():
            children[place.parent_id].append(place)
        roots = children.get(None, [])
        return Response({"count": len(roots), "results": TravelPlaceSerializer(
            roots, many=True, context={"children": children}).data})


def filter_bookmarks(qs, query):
    if query:
        return qs.filter(Q(title__icontains=query) | Q(group__icontains=query) |
                         Q(description__icontains=query) | Q(url__icontains=query))
    return qs


class BookmarkList(generics.ListAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = BookmarkSerializer

    def get_queryset(self):
        qs = Bookmark.objects.filter(is_public=True)
        query = self.request.query_params.get("q", "").strip()[:100]
        return filter_bookmarks(qs, query)


class PublicPostcardList(generics.ListCreateAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = PostcardSerializer
    throttle_scope = "postcards"
    queryset = Postcard.objects.filter(is_approved=True)
    def get_throttles(self):
        return [ScopedRateThrottle()] if self.request.method == "POST" else []
    def perform_create(self, serializer):
        serializer.save(is_approved=False, reply="")


@never_cache
def picture(request, resource, pk):
    owner = is_owner(request.user)
    posts = ContentItem.objects.all() if owner else ContentItem.objects.public()
    if resource == "covers":
        obj = get_object_or_404(posts, pk=pk).cover
    elif resource == "attachments":
        obj = get_object_or_404(Attachment, pk=pk, item__in=posts, inline=True).file
    elif resource == "characters":
        profiles = Character.objects.all() if owner else Character.objects.filter(is_public=True)
        obj = get_object_or_404(profiles, pk=pk).avatar
    elif resource == "character-images":
        image = get_object_or_404(CharacterImage.objects.select_related("character"), pk=pk)
        cutout = request.GET.get("variant") == "cutout"
        character = image.character
        published = character.is_public and (
            character.guide_image_id == image.pk and character.is_home_guide if cutout else character.cover_image_id == image.pk
        )
        if not owner and not published:
            raise Http404
        obj = image.cutout if cutout else image.file
    else:
        raise Http404
    if not obj:
        raise Http404
    try:
        source = obj.open("rb")
        with Image.open(source) as im:
            mime = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp", "GIF": "image/gif"}.get(im.format)
        if not mime:
            source.close()
            raise Http404
        source.seek(0)
    except (OSError, ValueError, Image.DecompressionBombError):
        obj.close()
        raise Http404 from None
    response = FileResponse(source, content_type=mime, filename="picture." + mime.split("/")[1])
    response["X-Content-Type-Options"] = "nosniff"
    response["Cross-Origin-Resource-Policy"] = "same-origin"
    return response


def session_info(request):
    return Response({"owner": is_owner(request.user), "csrf": get_token(request)})


class Credentials(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(max_length=1024, trim_whitespace=False, write_only=True)


@method_decorator(never_cache, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
class SessionView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_scope = "login"

    def get_throttles(self):
        return [ScopedRateThrottle()] if self.request.method == "POST" else []

    def get(self, request):
        return session_info(request)

    def post(self, request):
        form = Credentials(data=request.data)
        form.is_valid(raise_exception=True)
        user = authenticate(request=request, **form.validated_data)
        if user is None or not is_owner(user):
            return Response({"detail": "账号或密码不正确。"}, status=403)
        login(request, user)
        request.user = user
        return session_info(request)

    def delete(self, request):
        logout(request)
        return session_info(request)


class SearchInput(serializers.Serializer):
    q = serializers.CharField(max_length=100, allow_blank=True, default="")


class BatchRow(serializers.Serializer):
    id = serializers.IntegerField(min_value=1, max_value=2**53 - 1)
    updated_at = serializers.DateTimeField()


class BatchInput(serializers.Serializer):
    operation = serializers.CharField(max_length=12)
    rows = BatchRow(many=True, allow_empty=False, max_length=100)


class ChangedArticle(APIException):
    status_code = 409
    default_detail = "另一处已保存了更新。请先复制需要保留的文字，再重新读取该记录。"


class ChangedBatch(ChangedArticle):
    default_detail = "所选记录已更新，请重新读取列表后再选择。"


def check_record_version(item, request, conflict=ChangedArticle):
    if not isinstance(request.data, dict):
        raise ValidationError({"detail": "请提交记录对象。"})
    expected = request.data.get("expected_version")
    if expected is None:
        return
    try:
        parsed = parse_datetime(str(expected))
    except ValueError:
        parsed = None
    if parsed != item.updated_at:
        raise conflict()


@method_decorator(never_cache, name="dispatch")
class OwnerRecords(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.UpdateModelMixin,
                   mixins.DestroyModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsOwner]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]
    search_fields = ()
    filter_fields = ()
    index_fields = ()
    bulk_operations = {}
    version_conflict = ChangedArticle

    @action(detail=False, methods=["post"])
    def search(self, request):
        # Keep private queries out of request URLs, access logs and pagination links.
        form = SearchInput(data=request.data)
        form.is_valid(raise_exception=True)
        qs = self.get_queryset()
        query = form.validated_data["q"]
        if query:
            terms = Q()
            for field in self.search_fields:
                terms |= Q(**{f"{field}__icontains": query})
            qs = qs.filter(terms)
        # No bodies, private URLs or media paths in the sidebar. Read details on selection.
        rows = qs.values("id", "updated_at", *self.index_fields)
        return self.get_paginated_response(self.paginate_queryset(rows))

    @action(detail=False, methods=["post"])
    @transaction.atomic
    def bulk(self, request):
        form = BatchInput(data=request.data)
        form.is_valid(raise_exception=True)
        operation = form.validated_data["operation"]
        if operation not in self.bulk_operations:
            raise ValidationError({"operation": "请选择当前栏目支持的批量操作。"})
        versions = {row["id"]: row["updated_at"] for row in form.validated_data["rows"]}
        if len(versions) != len(form.validated_data["rows"]):
            raise ValidationError({"detail": "请移除重复选择的记录。"})
        qs = self.get_queryset().filter(pk__in=versions)
        rows = list(qs.order_by("pk").select_for_update())
        if len(rows) != len(versions) or any(row.updated_at != versions[row.pk] for row in rows):
            raise ChangedBatch()
        self.apply_bulk(qs, rows, operation)
        return Response({"updated": len(rows)})

    def apply_bulk(self, qs, rows, operation):
        qs.update(**self.bulk_operations[operation], updated_at=timezone.now())

    def get_queryset(self):
        qs = super().get_queryset()
        if self.action in {"partial_update", "destroy"}:
            return qs.select_for_update()
        if self.action not in {"list", "search"}:
            return qs
        params = self.request.query_params
        for field in self.filter_fields:
            value = params.get(field)
            if value in {None, ""}:
                continue
            if field.startswith("is_"):
                if value not in {"true", "false"}:
                    raise ValidationError({field: "请选择有效的筛选条件。"})
                value = value == "true"
            elif value not in dict(qs.model._meta.get_field(field).choices):
                raise ValidationError({field: "请选择有效的筛选条件。"})
            qs = qs.filter(**{field: value})
        return qs

    @transaction.atomic
    def partial_update(self, request, *args, **kwargs):
        return super().partial_update(request, *args, **kwargs)

    def perform_update(self, serializer):
        check_record_version(serializer.instance, self.request, self.version_conflict)
        serializer.save()

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        return super().destroy(request, *args, **kwargs)

    def perform_destroy(self, instance):
        check_record_version(instance, self.request, self.version_conflict)
        try:
            instance.delete()
        except ProtectedError:
            raise ValidationError({"detail": "请先移动下级地点或解除旅行记录的关联。"}) from None


class OwnerViewSet(mixins.CreateModelMixin, OwnerRecords):
    """Only resources created by the owner expose a create action."""


class OwnerVisibility(OwnerViewSet):
    bulk_operations = {"show": {"is_public": True}, "hide": {"is_public": False}}


class OwnerContent(OwnerViewSet):
    serializer_class = ContentItemSerializer
    queryset = ContentItem.objects.all().order_by("-updated_at", "-pk")
    search_fields = ("title", "category", "tags", "summary", "body")
    index_fields = ("title", "kind", "visibility", "publish_at")
    filter_fields = ("visibility",)
    bulk_operations = {"publish": {"visibility": Visibility.PUBLIC}, "private": {"visibility": Visibility.PRIVATE}}

    def apply_bulk(self, qs, rows, operation):
        if any(row.kind == ContentItem.Kind.VAULT for row in rows):
            raise ValidationError({"detail": "私密空间记录的可见性固定。"})
        if operation == "publish":
            qs.filter(publish_at__gt=timezone.now()).update(publish_at=None)
        super().apply_bulk(qs, rows, operation)

    def get_queryset(self):
        qs = super().get_queryset()
        if self.action in {"list", "search"}:
            kind = self.request.query_params.get("kind")
            if kind == "regular" or (self.action == "search" and not kind):
                qs = qs.exclude(kind="vault")
            elif kind:
                if kind not in ContentItem.Kind.values:
                    raise ValidationError({"kind": "请选择有效的栏目。"})
                qs = qs.filter(kind=kind)
            if place := self.request.query_params.get("place"):
                place_id = serializers.IntegerField(min_value=1, max_value=2**53 - 1).run_validation(place)
                qs = qs.filter(kind="travel", place__in=TravelPlace.objects.within(place_id))
        return qs

class PreviewInput(serializers.Serializer):
    body = serializers.CharField(max_length=150000, allow_blank=True, trim_whitespace=False)
    item_id = serializers.IntegerField(min_value=1, required=False)


@method_decorator(never_cache, name="dispatch")
class OwnerPreview(APIView):
    """Render unsaved Markdown without creating a post or publishing media."""
    permission_classes = [IsOwner]

    def post(self, request):
        form = PreviewInput(data=request.data)
        form.is_valid(raise_exception=True)
        item_id = form.validated_data.get("item_id")
        pictures = []
        if item_id:
            item = get_object_or_404(ContentItem, pk=item_id)
            pictures = item.attachments.filter(inline=True).order_by("pk")
        return Response({"blocks": render_blocks(form.validated_data["body"], pictures)})


class ChangedAnime(APIException):
    status_code = 409
    default_detail = "另一处已更新这部动画。本次更改没有保存，请先核对最新进度。"


class OwnerAnime(OwnerVisibility):
    serializer_class = AnimeEntrySerializer
    queryset = AnimeEntry.objects.all()
    search_fields = ("title", "section", "season", "review", "source_id")
    index_fields = ("title", "status", "progress", "is_public")
    filter_fields = ("status", "is_public")

    version_conflict = ChangedAnime


class OwnerCharacters(OwnerVisibility):
    serializer_class = CharacterSerializer
    queryset = Character.objects.all()
    search_fields = ("name", "work", "source_summary", "personal_note", "keepsake")
    index_fields = ("name", "is_home_guide", "is_public")
    filter_fields = ("is_public",)
    bulk_operations = {**OwnerVisibility.bulk_operations, "hide": {"is_public": False, "is_home_guide": False}}

    @action(detail=True, methods=["get", "post"], url_path="images")
    def images(self, request, pk=None):
        character = self.get_object()
        if request.method == "GET":
            images = CharacterImageSerializer(character.images.all(), many=True).data
            return Response({"images": images, "cover": character.cover_image_id, "guide": character.guide_image_id})
        form = AddGalleryImages(data=request.data, context={"request": request})
        form.is_valid(raise_exception=True)
        images = form.store(character)
        return Response(CharacterImageSerializer(images, many=True).data, status=201)

    @action(detail=True, methods=["post"], url_path=r"images/(?P<image_pk>[0-9]+)/set")
    @transaction.atomic
    def set_image(self, request, pk=None, image_pk=None):
        character = get_object_or_404(Character.objects.select_for_update(), pk=pk)
        image = get_object_or_404(character.images, pk=image_pk)
        form = SetGalleryImage(data=request.data)
        form.is_valid(raise_exception=True)
        check_record_version(character, request)
        field = form.validated_data["target"] + "_image"
        if field == "guide_image" and not image.cutout:
            raise ValidationError({"detail": "请先为这张图片生成透明看板图。"})
        setattr(character, field, image)
        character.save(update_fields=[field, "updated_at"])
        return Response(CharacterSerializer(character).data)

    @action(detail=True, methods=["post", "delete"], url_path=r"images/(?P<image_pk>[0-9]+)")
    def gallery_image(self, request, pk=None, image_pk=None):
        if request.method == "POST":
            if request.data.get("preview") is True:
                result = cutout_image(pk, image_pk, preview=True)
                response = FileResponse(result, content_type="image/webp")
                response["Cache-Control"] = "private, no-store"
                return response
            manual = request.FILES.get("cutout")
            expected = request.data.get("expected_cutout") if manual is not None else None
            result = cutout_image(pk, image_pk, manual, expected_cutout=expected)
            return Response(CharacterImageSerializer(result).data)
        with transaction.atomic():
            character = get_object_or_404(Character.objects.select_for_update(), pk=pk)
            check_record_version(character, request)
            image = get_object_or_404(character.images, pk=image_pk)
            image.delete()
            character.refresh_from_db()
            character.save(update_fields=["updated_at"])
            return Response(CharacterSerializer(character).data)


class OwnerPostcards(OwnerRecords):
    serializer_class = OwnerPostcardSerializer
    queryset = Postcard.objects.all()
    search_fields = ("nickname", "message", "reply")
    index_fields = ("nickname", "is_approved", "replied_at", "created_at")
    filter_fields = ("is_approved",)
    bulk_operations = {"approve": {"is_approved": True}, "reject": {"is_approved": False}}


class OwnerBookmarks(OwnerVisibility):
    serializer_class = OwnerBookmarkSerializer
    queryset = Bookmark.objects.all()
    search_fields = ("title", "url", "description", "group")
    index_fields = ("title", "is_public", "group")
    filter_fields = ("is_public",)

    @action(detail=False, methods=["post"])
    def navigation(self, request):
        form = SearchInput(data=request.data)
        form.is_valid(raise_exception=True)
        private = filter_bookmarks(Bookmark.objects.filter(is_public=False), form.validated_data["q"])
        rows = self.paginate_queryset(private)
        return self.get_paginated_response(BookmarkSerializer(rows, many=True).data)


class OwnerPlaces(OwnerVisibility):
    serializer_class = PlaceSerializer
    queryset = TravelPlace.objects.all()
    search_fields = ("name", "note")
    index_fields = ("name", "level", "is_public")
    filter_fields = ("level", "is_public")


class Illustration(serializers.Serializer):
    image = PictureField("attachments", required=True, allow_null=False)
    label = serializers.CharField(max_length=150)


@method_decorator(never_cache, name="dispatch")
class OwnerAttachments(APIView):
    permission_classes = [IsOwner]

    @transaction.atomic
    def post(self, request, pk):
        item = get_object_or_404(ContentItem.objects.select_for_update(), pk=pk)
        check_record_version(item, request)
        form = Illustration(data=request.data)
        form.is_valid(raise_exception=True)
        index = item.attachments.filter(inline=True).count() + 1
        body = (item.body + f"\n\n[[image:{index}]]").strip()
        if len(body) > ContentItem._meta.get_field("body").max_length:
            raise ValidationError({"detail": "正文已达字数上限，请先精简正文再插入图片。"})
        attachment = item.attachments.create(inline=True, label=form.validated_data["label"], file=form.validated_data["image"])
        item.body = body
        item.save(update_fields=["body", "updated_at"])
        return Response({"body": item.body, "updated_at": item.updated_at,
                         "image": f"/api/media/attachments/{attachment.id}"}, status=201)


@method_decorator(never_cache, name="dispatch")
class OwnerSite(generics.RetrieveUpdateAPIView):
    permission_classes = [IsOwner]
    serializer_class = SiteSettingsSerializer

    def get_object(self):
        return SiteSettings.objects.get_or_create(pk=1)[0]
