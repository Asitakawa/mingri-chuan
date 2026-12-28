"""Owner-only gallery writes, bounded image downloads, and disk cleanup."""
from io import BytesIO
from ipaddress import ip_address
from urllib.parse import urljoin, urlsplit

import httpx
from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.exceptions import APIException, ValidationError

from .image_processing import MAX_UPLOAD, foreground, gallery_image, manual_foreground
from .models import Character, CharacterImage

MAX_IMAGES = 40


def validate_url(value):
    if not value:
        return value
    try:
        url = urlsplit(value)
        if (url.scheme != "https" or not url.hostname or "." not in url.hostname
                or url.username is not None or url.password is not None or url.port not in (None, 443)
                or url.hostname.endswith((".local", ".localhost", ".internal"))):
            raise ValueError
        try:
            address = ip_address(url.hostname)
        except ValueError:
            pass
        else:
            if not address.is_global:
                raise ValueError
    except ValueError:
        raise ValidationError("请输入一个公开的 HTTPS 图片地址。") from None
    return value


def remote_kind(url):
    parsed = urlsplit(url)
    host = parsed.hostname
    if host == "zh.moegirl.org.cn" and parsed.path.startswith(("/Special:", "/特殊:", "/%E7%89%B9")):
        return "moe"
    if host == "storage.moegirl.org.cn" and parsed.path.startswith("/moegirl/"):
        return "moe"
    if host == "api.bgm.tv" and parsed.path.startswith("/v0/subjects/") and parsed.path.rstrip("/").endswith("/image"):
        return "bgm"
    if host == "lain.bgm.tv" and parsed.path.startswith("/pic/cover/"):
        return "bgm"
    return None


def download_image(source, provider):
    """Only fetch known provider image paths. Validate each redirect before requesting it."""
    url = source
    headers = {"User-Agent": "Asitakawa/self_blog/0.1 (https://github.com/Asitakawa/self_blog)",
               "Accept": "image/webp,image/png,image/jpeg,image/gif,image/*"}
    if provider == "moe":
        headers["Referer"] = "https://zh.moegirl.org.cn/"
    try:
        with httpx.Client(timeout=5, follow_redirects=False, trust_env=False, headers=headers) as client:
            for _ in range(5):
                validate_url(url)
                if remote_kind(url) != provider:
                    raise ValidationError({"detail": "图片跳转到了未支持的来源。"})
                with client.stream("GET", url) as response:
                    if response.is_redirect and response.headers.get("location"):
                        url = urljoin(url, response.headers["location"])
                        continue
                    response.raise_for_status()
                    if not response.headers.get("content-type", "").lower().startswith("image/"):
                        raise ValidationError({"detail": "资料源没有返回图片。"})
                    image = BytesIO()
                    for chunk in response.iter_bytes(chunk_size=65536):
                        if image.tell() + len(chunk) > MAX_UPLOAD:
                            raise ValidationError({"detail": "资料源图片超过 8 MB，请选择小图或上传压缩后的版本。"})
                        image.write(chunk)
                    image.seek(0)
                    return image
    except httpx.HTTPError:
        raise ValidationError({"detail": "暂时无法从资料源下载图片。可保存网络地址或上传图片文件。"}) from None
    raise ValidationError({"detail": "图片跳转次数过多。"})


class AddGalleryImages(serializers.Serializer):
    source_url = serializers.URLField(required=False, allow_blank=True, max_length=1000, validators=[validate_url])
    source_page = serializers.URLField(required=False, allow_blank=True, max_length=1000, validators=[validate_url])
    mode = serializers.ChoiceField(choices=["link", "copy"], default="link")
    label = serializers.CharField(required=False, allow_blank=True, max_length=160)

    def store(self, character):
        files = self.context["request"].FILES.getlist("image")
        url = self.validated_data.get("source_url", "")
        if bool(files) == bool(url):
            raise ValidationError({"detail": "请选择图片文件或网络图片地址其中一项。"})
        if len(files) > 8 or any(source.size > MAX_UPLOAD for source in files):
            raise ValidationError({"detail": "每张图片最多 8 MB，一次最多 8 张。"})
        if character.images.count() + max(len(files), 1) > MAX_IMAGES:
            raise ValidationError({"detail": "此角色的图片库最多保存 40 张图片，请先移除不用的图片。"})

        data = {"source_url": url, "source_page": self.validated_data.get("source_page", ""),
                "label": self.validated_data.get("label", "")}
        if files:
            items = [{**data, "file": gallery_image(source), "label": (data["label"] or source.name)[:160]}
                     for source in files]
        elif self.validated_data["mode"] == "copy":
            items = [{**data, "file": gallery_image(download_image(url, "moe"))}]
        else:
            items = [data]

        stored = []
        try:
            with transaction.atomic():
                character = Character.objects.select_for_update().get(pk=character.pk)
                if character.images.count() + len(items) > MAX_IMAGES:
                    raise ValidationError({"detail": "此角色的图片库已经满了。"})
                for fields in items:
                    image = CharacterImage(character=character, size=fields["file"].size if "file" in fields else 0, **fields)
                    stored.append(image)
                    image.save()
        except Exception:
            for image in stored:
                if image.file and image.file._committed:
                    image.file.storage.delete(image.file.name)
            raise
        return stored


class SetGalleryImage(serializers.Serializer):
    target = serializers.ChoiceField(choices=["cover", "guide"])


class CutoutChanged(APIException):
    status_code = 409
    default_detail = "透明图已更新，请重新生成预览再保存。"


def generate_cutout(image):
    if image.file:
        with image.file.open("rb") as source:
            return foreground(source)
    if remote_kind(image.source_url) == "moe":
        return foreground(download_image(image.source_url, "moe"))
    raise ValidationError({"detail": "请上传这张图片的本地文件，再生成透明看板图。"})


def cutout_image(character_id, image_id, manual=None, *, preview=False, expected_cutout=None):
    image = get_object_or_404(CharacterImage, character_id=character_id, pk=image_id)
    if preview:
        return generate_cutout(image)
    if image.cutout and manual is None:
        return image
    cutout = manual_foreground(manual) if manual is not None else generate_cutout(image)
    with transaction.atomic():
        image = get_object_or_404(CharacterImage.objects.select_for_update(), character_id=character_id, pk=image_id)
        current_url = image.url("cutout") if image.cutout else ""
        if expected_cutout is not None and expected_cutout != current_url:
            raise CutoutChanged()
        if manual is not None or not image.cutout:
            previous = image.cutout
            image.cutout = cutout
            image.cutout_size = cutout.size
            try:
                image.save(update_fields=["cutout", "cutout_size"])
            except Exception:
                if image.cutout._committed:
                    image.cutout.storage.delete(image.cutout.name)
                raise
            if previous:
                transaction.on_commit(lambda: previous.storage.delete(previous.name), robust=True)
    return image


@receiver(post_delete, sender=CharacterImage)
def remove_gallery_files(sender, instance, **kwargs):
    for field in (instance.file, instance.cutout):
        if field:
            transaction.on_commit(lambda storage=field.storage, name=field.name: storage.delete(name), robust=True)
