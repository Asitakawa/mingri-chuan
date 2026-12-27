import uuid
from urllib.parse import urlsplit

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify
from PIL import Image, ImageOps
from io import BytesIO
from rest_framework import serializers

from .models import AnimeEntry, Bookmark, Character, CharacterImage, ContentItem, Postcard, SiteSettings, TravelPlace, Visibility
from .render import render_blocks


class SafeURLSerializer(serializers.ModelSerializer):
    def validate(self, attrs):
        for key, value in attrs.items():
            if key in {"url", "source_url", "cover_url", "external_source"} and value:
                parsed = urlsplit(value)
                if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
                    raise serializers.ValidationError({key: "请填写有效的 HTTP 或 HTTPS 地址。"})
        return attrs


class PictureField(serializers.ImageField):
    """Never serialize storage locations or pass user-chosen file extensions through."""
    def __init__(self, resource, **kwargs):
        self.resource = resource
        kwargs.setdefault("required", False)
        kwargs.setdefault("allow_null", True)
        super().__init__(**kwargs)

    def to_representation(self, value):
        if not value:
            return None
        return f"/api/media/{self.resource}/{value.instance.pk}"

    def to_internal_value(self, data):
        file = super().to_internal_value(data)
        if not file:
            return file
        if file.size > 8 * 1024 * 1024:
            raise serializers.ValidationError("图片不能超过 8 MB。")
        try:
            with Image.open(file) as source:
                if source.format not in {"JPEG", "PNG", "WEBP", "GIF"} or source.width * source.height > 20000000:
                    raise serializers.ValidationError("请使用不超过 2000 万像素的 JPEG、PNG、WebP 或 GIF 图片。")
                output = BytesIO()
                photo = ImageOps.exif_transpose(source)
                photo.thumbnail((2400, 2400), Image.Resampling.LANCZOS)
                photo.convert("RGBA" if photo.has_transparency_data else "RGB").save(output, "WEBP", quality=88)
            return ContentFile(output.getvalue(), name=f"{uuid.uuid4().hex}.webp")
        except (OSError, ValueError, Image.DecompressionBombError):
            raise serializers.ValidationError("无法读取图片，请尝试其他文件。") from None


class SiteSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = SiteSettings
        fields = ["name", "signature", "subtitle", "intro", "theme_primary", "theme_secondary"]
        read_only_fields = ["theme_primary", "theme_secondary"]


class ContentPreviewSerializer(SafeURLSerializer):
    cover = PictureField("covers")
    place = serializers.SerializerMethodField()
    class Meta:
        model = ContentItem
        fields = ["id", "title", "slug", "kind", "category", "tags", "summary", "cover", "place",
                  "publish_at", "is_featured", "created_at", "updated_at"]

    def get_place(self, obj):
        return {"id": obj.place_id, "name": obj.place.name} if obj.place_id else None


class ContentDetailSerializer(ContentPreviewSerializer):
    blocks = serializers.SerializerMethodField()

    class Meta(ContentPreviewSerializer.Meta):
        fields = ContentPreviewSerializer.Meta.fields + ["external_source", "blocks"]

    def get_blocks(self, obj):
        return render_blocks(obj.body, obj.attachments.filter(inline=True).order_by("pk"))


class ContentItemSerializer(ContentPreviewSerializer):
    place = serializers.PrimaryKeyRelatedField(queryset=TravelPlace.objects.all(), allow_null=True, required=False)
    class Meta(ContentPreviewSerializer.Meta):
        fields = ContentPreviewSerializer.Meta.fields + ["body", "visibility", "external_source"]
        extra_kwargs = {"slug": {"required": False}}

    def validate(self, attrs):
        attrs = super().validate(attrs)
        kind = attrs.get("kind", getattr(self.instance, "kind", None))
        if kind != ContentItem.Kind.TRAVEL:
            if attrs.get("place"):
                raise serializers.ValidationError({"place": "仅旅行记录可以关联地点。"})
            attrs["place"] = None
        if kind == ContentItem.Kind.VAULT:
            attrs["visibility"] = Visibility.PRIVATE
            attrs["publish_at"] = None
        state = attrs.get("visibility", getattr(self.instance, "visibility", Visibility.PUBLIC))
        when = attrs.get("publish_at", getattr(self.instance, "publish_at", None))
        if state == Visibility.SCHEDULED and not when:
            raise serializers.ValidationError({"publish_at": "请选择发布时间。"})
        if self.instance and self.instance.kind == "vault" and kind != "vault":
            raise serializers.ValidationError({"kind": "请在私密空间之外另建新记录。"})
        if not self.instance and not attrs.get("slug"):
            attrs["slug"] = (slugify(attrs.get("title", ""))[:80] or kind) + "-" + uuid.uuid4().hex[:12]
        return attrs


class AnimeEntrySerializer(SafeURLSerializer):
    class Meta:
        model = AnimeEntry
        fields = ["id", "title", "source_id", "source_url", "cover_url", "season", "section",
                  "weekday", "total_episodes", "progress", "status", "rating", "review", "is_public", "updated_at"]
        validators = []

    def validate(self, attrs):
        attrs = super().validate(attrs)
        total = attrs.get("total_episodes", getattr(self.instance, "total_episodes", None))
        if total and attrs.get("progress", getattr(self.instance, "progress", 0)) > total:
            raise serializers.ValidationError({"progress": "已看集数不能超过总集数。"})
        key = attrs.get("source_id")
        if key:
            if not key.isascii() or not key.isdecimal() or not 0 < int(key) <= 2147483647:
                raise serializers.ValidationError({"source_id": "请使用 Bangumi 条目数字编号。"})
            key = attrs["source_id"] = str(int(key))
            if AnimeEntry.objects.filter(source_id=key).exclude(pk=getattr(self.instance,"pk",None)).exists():
                raise serializers.ValidationError({"source_id": "此条目已在番剧库内。"})
        return attrs


class CharacterSerializer(SafeURLSerializer):
    avatar = PictureField("characters")
    guide = serializers.SerializerMethodField()

    class Meta:
        model = Character
        fields = ["id", "name", "work", "source_url", "source_key", "avatar", "source_summary", "personal_note",
                  "greeting", "keepsake", "guide", "cover_image", "guide_image", "cover_credit",
                  "is_favorite", "is_home_guide", "is_public", "updated_at"]
        read_only_fields = ["cover_image", "guide_image"]
        validators = []
        extra_kwargs = {"is_home_guide": {"validators": []}}

    def validate(self, attrs):
        attrs = super().validate(attrs)
        if not attrs.get("is_public", getattr(self.instance, "is_public", True)):
            attrs["is_home_guide"] = False
        return attrs

    cover_credit = serializers.SerializerMethodField()

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if instance.cover_image and instance.cover_image.character_id == instance.pk:
            data["avatar"] = instance.cover_image.public_url
        return data

    def get_guide(self, obj):
        if obj.guide_image and obj.guide_image.character_id == obj.pk and obj.guide_image.cutout:
            return obj.guide_image.url("cutout")
        return None

    def get_cover_credit(self, obj):
        return obj.cover_image.source_page if obj.cover_image and obj.cover_image.character_id == obj.pk else ""

    @transaction.atomic
    def save(self, **kwargs):
        if self.validated_data.get("is_home_guide"):
            Character.objects.filter(is_home_guide=True).exclude(pk=getattr(self.instance, "pk", None)).update(
                is_home_guide=False, updated_at=timezone.now()
            )
        return super().save(**kwargs)


class CharacterImageSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()
    cutout_url = serializers.SerializerMethodField()

    class Meta:
        model = CharacterImage
        fields = ["id", "label", "source_url", "source_page", "url", "cutout_url", "size", "cutout_size", "created_at"]

    def get_url(self, obj):
        return obj.public_url

    def get_cutout_url(self, obj):
        return obj.url("cutout") if obj.cutout else None


class PlaceSerializer(serializers.ModelSerializer):
    class Meta:
        model = TravelPlace
        fields = ["id", "name", "level", "note", "visited_at", "stamp", "x", "y", "parent", "is_public", "updated_at"]

    def validate(self, attrs):
        from copy import copy
        instance = copy(self.instance) if self.instance else TravelPlace()
        for key, value in attrs.items():
            setattr(instance, key, value)
        if instance.stamp and not instance.visited_at:
            raise serializers.ValidationError({"visited_at": "请先填写到访日期，再选择纪念邮戳。"})
        if instance.parent_id and instance.parent_id == instance.pk:
            raise serializers.ValidationError({"parent": "地点不能以自己作为上级。"})
        try:
            instance.clean()
        except ValidationError as exc:
            raise serializers.ValidationError(exc.message_dict) from exc
        return attrs


class TravelPlaceSerializer(PlaceSerializer):
    children = serializers.SerializerMethodField()

    class Meta(PlaceSerializer.Meta):
        fields = [field for field in PlaceSerializer.Meta.fields if field != "updated_at"] + ["children"]

    def get_children(self, obj):
        return TravelPlaceSerializer(self.context["children"].get(obj.pk, []), many=True, context=self.context).data


class PostcardSerializer(serializers.ModelSerializer):
    class Meta:
        model = Postcard
        fields = ["id", "nickname", "message", "template_key", "reply", "created_at", "replied_at"]
        read_only_fields = ["reply", "created_at", "replied_at"]


class OwnerPostcardSerializer(PostcardSerializer):
    class Meta(PostcardSerializer.Meta):
        fields = PostcardSerializer.Meta.fields + ["is_approved", "updated_at"]
        read_only_fields = ["nickname", "message", "template_key", "created_at", "replied_at"]


class BookmarkSerializer(SafeURLSerializer):
    class Meta:
        model = Bookmark
        fields = ["id", "title", "url", "description", "group", "is_public"]


class OwnerBookmarkSerializer(BookmarkSerializer):
    class Meta(BookmarkSerializer.Meta):
        fields = BookmarkSerializer.Meta.fields + ["updated_at"]
