from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.db.models import Q
from django.db.models.functions import Coalesce
from django.utils import timezone


class Visibility(models.TextChoices):
    PUBLIC = "public", "公开"
    PRIVATE = "private", "仅自己可见"
    DRAFT = "draft", "草稿"
    SCHEDULED = "scheduled", "定时发布"


class SiteSettings(models.Model):
    name = models.CharField(max_length=80, default="明日川")
    signature = models.CharField(max_length=120, default="Asitakawa")
    subtitle = models.CharField(max_length=200, default="沿着晚霞，那是汇入我们的川流不息")
    intro = models.TextField(default="你好，我是 Asitakawa。这里有我的生活手记、追番清单和旅行足迹。逛累了，也可以去妙妙屋玩一会儿。")
    theme_primary = models.CharField(max_length=20, default="#2563eb")
    theme_secondary = models.CharField(max_length=20, default="#c2e9fb")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = verbose_name_plural = "站点设置"

    def __str__(self):
        return f"{self.name} · {self.signature}"


class ContentQuerySet(models.QuerySet):
    def public(self):
        now = timezone.now()
        return self.filter(
            Q(visibility=Visibility.PUBLIC, publish_at=None)
            | Q(visibility__in=[Visibility.PUBLIC, Visibility.SCHEDULED], publish_at__lte=now)
        ).exclude(kind="vault").filter(
            Q(place_id=None) | Q(place_id__in=TravelPlace.objects.public().values("pk"))
        )

    def recent(self):
        return self.order_by(Coalesce("publish_at","created_at").desc(), "-pk")


class ContentItem(models.Model):
    class Kind(models.TextChoices):
        BLOG = "blog", "博客"
        JOURNAL = "journal", "生活手记"
        ANIME = "anime", "追番感想"
        TRAVEL = "travel", "旅行记录"
        VAULT = "vault", "私密空间"

    objects = ContentQuerySet.as_manager()
    title = models.CharField("标题", max_length=180)
    slug = models.SlugField("链接名", max_length=180, unique=True)
    kind = models.CharField("栏目", max_length=20, choices=Kind.choices)
    place = models.ForeignKey("TravelPlace", related_name="stories", on_delete=models.PROTECT,
                              blank=True, null=True, verbose_name="旅行地点")
    category = models.CharField("分类", max_length=80, blank=True)
    tags = models.CharField("标签", max_length=320, blank=True)
    summary = models.TextField("摘要", blank=True, max_length=1000)
    body = models.TextField("正文", blank=True, max_length=150000)
    cover = models.ImageField("封面", upload_to="content/%Y/%m/", blank=True)
    visibility = models.CharField("可见性", max_length=20, choices=Visibility.choices, default=Visibility.PUBLIC)
    publish_at = models.DateTimeField("发布时间", null=True, blank=True)
    is_featured = models.BooleanField("推荐",default=False)
    external_source = models.URLField(blank=True)
    legacy_app = models.CharField(max_length=80, blank=True)
    legacy_pk = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = verbose_name_plural = "文章与手记"
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["kind", "visibility"])]
        constraints = [
            models.UniqueConstraint(fields=["legacy_app","legacy_pk"],name="unique_content_source"),
            models.CheckConstraint(condition=~Q(visibility="scheduled")|Q(publish_at__isnull=False),name="scheduled_has_date"),
            models.CheckConstraint(condition=~Q(kind="vault")|Q(visibility="private"),name="vault_is_private"),
            models.CheckConstraint(condition=Q(place=None) | Q(kind="travel"), name="only_travel_has_place"),
        ]

    def clean(self):
        if self.visibility == Visibility.SCHEDULED and not self.publish_at:
            raise ValidationError({"publish_at":"请选择发布时间。"})
        if self.kind == self.Kind.VAULT and self.visibility != Visibility.PRIVATE:
            raise ValidationError({"visibility":"私密空间只允许自己查看。"})

    def __str__(self):
        return self.title


class Attachment(models.Model):
    item = models.ForeignKey(ContentItem, related_name="attachments", on_delete=models.CASCADE)
    file = models.FileField(upload_to="attachments/%Y/%m")
    label = models.CharField(max_length=150)
    inline = models.BooleanField(default=False)


class AnimeEntry(models.Model):
    class Status(models.TextChoices):
        PLANNED = "planned", "想看"
        WATCHING = "watching", "在看"
        COMPLETED = "completed", "看完"
        PAUSED = "paused", "搁置"
        DROPPED = "dropped", "弃番"

    title = models.CharField("作品名",max_length=180)
    legacy_key = models.CharField(max_length=120, blank=True, default="")
    source_id = models.CharField("Bangumi 编号",max_length=120, blank=True)
    source_url = models.URLField(blank=True)
    cover_url = models.URLField(blank=True,max_length=500)
    season = models.CharField("季度",max_length=30, blank=True)
    section = models.CharField("分组",max_length=30, blank=True)
    weekday = models.PositiveSmallIntegerField("每周放送日",null=True,blank=True,validators=[MinValueValidator(1),MaxValueValidator(7)])
    total_episodes = models.PositiveIntegerField("总集数", null=True, blank=True,validators=[MinValueValidator(1)])
    progress = models.PositiveIntegerField("已看集数",default=0)
    status = models.CharField("状态",max_length=20, choices=Status.choices, default=Status.PLANNED)
    rating = models.DecimalField("个人评分",max_digits=3, decimal_places=1, null=True, blank=True,validators=[MinValueValidator(1),MaxValueValidator(10)])
    review = models.TextField("短评",blank=True,max_length=4000)
    is_public = models.BooleanField("公开",default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = verbose_name_plural = "追番档案"
        ordering = ["-season","pk"]
        constraints = [
            models.UniqueConstraint(fields=["legacy_key"], condition=~Q(legacy_key=""), name="anime_source_key"),
            models.UniqueConstraint(fields=["source_id"], condition=~Q(source_id=""), name="anime_bangumi_id"),
            models.CheckConstraint(condition=Q(total_episodes=None)|Q(progress__lte=models.F("total_episodes")),name="progress_within_total"),
        ]

    def __str__(self):
        return self.title


class ExternalSyncSnapshot(models.Model):
    service = models.CharField(max_length=40)
    external_key = models.CharField(max_length=140)
    baseline = models.JSONField(default=dict)
    last_pulled_at = models.DateTimeField(null=True, blank=True)
    last_pushed_at = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(blank=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["service", "external_key"], name="unique_sync_baseline")]
    def __str__(self):
        return f"{self.service}:{self.external_key}"


class Character(models.Model):
    name = models.CharField(max_length=160)
    work = models.CharField(max_length=160, blank=True)
    source_url = models.URLField(blank=True,max_length=500)
    source_key = models.CharField(max_length=160, blank=True)
    avatar = models.ImageField(upload_to="characters/%Y/%m/", blank=True)
    cover_image = models.ForeignKey("CharacterImage", related_name="+", null=True, blank=True, on_delete=models.SET_NULL)
    guide_image = models.ForeignKey("CharacterImage", related_name="+", null=True, blank=True, on_delete=models.SET_NULL)
    source_summary = models.TextField(blank=True,max_length=4000)
    personal_note = models.TextField(blank=True,max_length=4000)
    greeting = models.CharField(max_length=200,blank=True)
    keepsake = models.CharField(max_length=280, blank=True)
    is_favorite = models.BooleanField(default=True)
    is_home_guide = models.BooleanField(default=False)
    is_public = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-is_home_guide","pk"]
        verbose_name = verbose_name_plural = "角色收藏"
        constraints = [models.UniqueConstraint(fields=["is_home_guide"], condition=Q(is_home_guide=True),name="only_one_guide")]

    def __str__(self):
        return self.name


class CharacterImage(models.Model):
    character = models.ForeignKey(Character, related_name="images", on_delete=models.CASCADE)
    file = models.ImageField(upload_to="characters/gallery/%Y/%m/", blank=True)
    cutout = models.ImageField(upload_to="characters/cutouts/%Y/%m/", blank=True)
    source_url = models.URLField(blank=True, max_length=1000)
    source_page = models.URLField(blank=True, max_length=1000)
    size = models.PositiveIntegerField(default=0)
    cutout_size = models.PositiveIntegerField(default=0)
    label = models.CharField(max_length=160, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        constraints = [
            models.CheckConstraint(condition=~Q(file="") | ~Q(source_url=""), name="character_image_has_source"),
        ]

    @property
    def public_url(self):
        if self.file:
            return f"/api/media/character-images/{self.pk}/"
        return self.source_url

    def url(self, variant="original"):
        if variant == "cutout" and self.cutout:
            version = self.cutout.name.rsplit("/", 1)[-1].split(".")[0]
            return f"/api/media/character-images/{self.pk}/?variant=cutout&v={version}"
        return self.public_url


class TravelPlaces(models.QuerySet):
    def public(self):
        # Require an unbroken public path to a world. Fail closed on malformed or cyclic imports.
        visible = Q()
        levels = TravelPlace.Level.values
        for depth in range(len(levels)):
            path = {"parent__" * depth + "parent__isnull": True}
            for offset in range(depth + 1):
                prefix = "parent__" * offset
                path[prefix + "level"] = levels[depth - offset]
                path[prefix + "is_public"] = True
            visible |= Q(**path)
        return self.filter(visible)

    def within(self, pk):
        return self.filter(Q(pk=pk) | Q(parent_id=pk) | Q(parent__parent_id=pk) |
                           Q(parent__parent__parent_id=pk))


class TravelPlace(models.Model):
    objects = TravelPlaces.as_manager()
    class Level(models.TextChoices):
        WORLD = "world","世界"
        COUNTRY = "country","国家"
        REGION = "region","地区"
        CITY = "city","城市"
    name = models.CharField(max_length=140)
    level = models.CharField(max_length=20, choices=Level.choices)
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="children")
    note = models.TextField(blank=True,max_length=4000)
    visited_at = models.DateField(null=True, blank=True)
    stamp = models.CharField("纪念邮戳", max_length=16, blank=True, choices=[
        ("river", "河畔"), ("mountain", "山野"), ("coast", "海边"), ("city", "街巷"),
    ])
    is_public = models.BooleanField(default=True)
    x = models.FloatField(default=50,validators=[MinValueValidator(0), MaxValueValidator(100)])
    y = models.FloatField(default=50,validators=[MinValueValidator(0), MaxValueValidator(100)])
    updated_at = models.DateTimeField(auto_now=True)

    def clean(self):
        levels = self.Level.values
        order = levels.index(self.level)
        if order == 0 and self.parent_id or order and (not self.parent_id or self.parent.level != levels[order-1]):
            raise ValidationError({"parent":"请按世界、国家、地区、城市的顺序选择上级。"})
        if self.pk and self.children.exists() and TravelPlace.objects.filter(pk=self.pk).exclude(level=self.level).exists():
            raise ValidationError({"level":"已有下级地点，不能修改层级。"})

    class Meta:
        ordering = ["pk"]
        verbose_name = verbose_name_plural = "旅行地点"

    def __str__(self):
        return self.name


class Postcard(models.Model):
    nickname = models.CharField("署名",max_length=40)
    message = models.TextField("留言",max_length=500)
    template_key = models.CharField("卡面",max_length=40, choices=[("sunset-blue","晴空"),("peach","晚霞"),("mint","新绿")], default="sunset-blue")
    reply = models.TextField("回信",blank=True,max_length=1000)
    is_approved = models.BooleanField("审核通过",default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    replied_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = verbose_name_plural = "明信片"
        ordering = ["-created_at","-pk"]

    def save(self,*args,**kwargs):
        if not self.reply:
            self.replied_at = None
        elif not self.replied_at or not Postcard.objects.filter(pk=self.pk,reply=self.reply).exists():
            self.replied_at = timezone.now()
        super().save(*args,**kwargs)

    def __str__(self):
        return self.nickname


class Bookmark(models.Model):
    title = models.CharField(max_length=100)
    url = models.URLField(max_length=500)
    description = models.CharField(max_length=250, blank=True)
    group = models.CharField(max_length=60,blank=True)
    is_public = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = verbose_name_plural = "友链与私人导航"
        ordering = ["group","title","pk"]

    def __str__(self):
        return self.title
