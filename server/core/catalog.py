"""Read-only metadata previews. Only explicit identifiers go to fixed public endpoints."""
from datetime import date
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
from unicodedata import normalize
from urllib.parse import quote, urlsplit
import re

import httpx
from django.conf import settings
from django.core.cache import cache
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework import serializers
from rest_framework.exceptions import APIException, NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from .permissions import IsOwner

HEADER = {"User-Agent": "Asitakawa/self_blog/0.1 (https://github.com/Asitakawa/self_blog)", "Accept": "application/json"}
MOE = "https://zh.moegirl.org.cn"
BGM = "https://api.bgm.tv/v0/subjects/"
BGM_SEARCH = "https://api.bgm.tv/v0/search/subjects"
BGM_DATA = "https://raw.githubusercontent.com/bangumi-data/bangumi-data/master/dist/data.json"
BGM_DATA_FALLBACK = "https://cdn.jsdelivr.net/npm/bangumi-data@latest/dist/data.json"
BGM_DOWN = "catalog:bgm-down"


class Unavailable(APIException):
    status_code = 503
    default_detail = "资料源暂不可用，可稍后重试或手动填写。"


def fetch(url, params=None):
    try:
        response = httpx.get(url, params=params, headers=HEADER, timeout=3 if url.startswith(BGM) else 6, follow_redirects=False)
        if response.status_code == 404:
            raise NotFound("没有找到对应条目。")
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload,dict) or payload.get("error"):
            raise Unavailable()
        return payload
    except (httpx.HTTPError, ValueError):
        raise Unavailable() from None


def search_anime(keyword):
    if cache.get(BGM_DOWN):
        return search_anime_dataset(keyword)
    try:
        response = httpx.post(BGM_SEARCH, json={"keyword": keyword, "filter": {"type": [2], "nsfw": False}},
                             params={"limit": 10, "offset": 0}, headers=HEADER, timeout=3,
                             follow_redirects=False)
        response.raise_for_status()
        payload = response.json()
        rows = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(rows, list):
            raise Unavailable()
    except (httpx.HTTPError, ValueError, Unavailable):
        cache.set(BGM_DOWN, True, 120)
        return search_anime_dataset(keyword)
    results = []
    for item in rows[:10]:
        if (not isinstance(item, dict) or item.get("type") != 2 or item.get("nsfw")
                or type(item.get("id")) is not int or not 1 <= item["id"] <= 2147483647):
            continue
        if not item.get("name_cn") and not item.get("name"):
            continue
        row = anime_fields(item)
        row.update(original=str(item.get("name") or "")[:180], platform=str(item.get("platform") or "")[:40])
        results.append(row)
    return results


def dataset_items():
    cached = cache.get("catalog:bangumi-data")
    if cached is not None:
        return cached
    result = []
    for item in load_dataset():
        if isinstance(item, dict) and item.get("type") in {"tv", "web", "movie", "ova", "oad"}:
            row = dataset_fields(item)
            if row:
                result.append(row)
    cache.set("catalog:bangumi-data", result, 6 * 3600)
    return result


def load_dataset():
    configured = settings.MINGRI_BANGUMI_DATA_FILE
    if configured:
        try:
            with Path(configured).open(encoding="utf-8") as stream:
                items = json.load(stream).get("items")
            if isinstance(items, list) and items:
                return items
        except (OSError, ValueError, AttributeError):
            pass
    for url in (BGM_DATA, BGM_DATA_FALLBACK):
        try:
            response = httpx.get(url, headers=HEADER, timeout=7, follow_redirects=False)
            response.raise_for_status()
            items = response.json().get("items")
            if isinstance(items, list) and items:
                return items
        except (httpx.HTTPError, ValueError, AttributeError):
            continue
    raise Unavailable()


def dataset_fields(item):
    sites = {site["site"]:str(site.get("id", "")) for site in item.get("sites", [])
             if isinstance(site, dict) and isinstance(site.get("site"), str)}
    bangumi_id = sites.get("bangumi", "")
    if not re.fullmatch(r"[1-9][0-9]{0,9}", bangumi_id):
        return None
    if not bangumi_id:
        return None
    translations = item.get("titleTranslate") or {}
    translated = translations.get("zh-Hans") or translations.get("zh-Hant") or []
    title = translated[0] if translated else item.get("title")
    if not title:
        return None
    output = {"source":"Bangumi", "title":str(title)[:180], "original":str(item.get("title") or "")[:180],
              "source_id":bangumi_id, "source_url":"https://bgm.tv/subject/" + bangumi_id,
              "dataset":True, "mal_id":sites.get("mal", ""),
              "names": [str(item.get("title") or ""), *(str(v) for titles in translations.values() for v in titles)]}
    try:
        premiere = date.fromisoformat(str(item.get("begin") or "")[:10])
        output["season"] = f"{premiere.year:04d}-{((premiere.month - 1)//3)*3+1:02d}"
        output["premiere"] = premiere.isoformat()
        output["weekday"] = premiere.isoweekday()
    except ValueError:
        pass
    return output


def search_anime_dataset(keyword):
    needle = title_key(keyword)
    if not needle:
        return []
    matches = []
    for row in dataset_items():
        positions = [title_key(name).find(needle) for name in row["names"]]
        starts = [p for p in positions if p >= 0]
        if starts:
            score = 0 if any(needle == title_key(name) for name in row["names"]) else 1 + min(starts)
            matches.append((score, row["title"].casefold(), row["source_id"], row))
    results = [item[-1] for item in sorted(matches, key=lambda item:item[:3])[:10]]
    return [dataset_preview(row, get_cover=False) for row in results]


def title_key(value):
    return " ".join(normalize("NFKC", value).casefold().split())


class CoverMetadata(HTMLParser):
    cover = ""

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "meta" and values.get("property") == "og:image":
            self.cover = values.get("content", "")


def alternative_cover(mal_id):
    if not re.fullmatch(r"[1-9][0-9]{0,9}", mal_id):
        return ""
    try:
        with httpx.stream("GET", "https://myanimelist.net/anime/" + mal_id, timeout=4,
                          follow_redirects=False, headers=HEADER) as response:
            response.raise_for_status()
            metadata = CoverMetadata()
            size = 0
            for chunk in response.iter_text():
                metadata.feed(chunk)
                if metadata.cover:
                    cover = image_url(metadata.cover, {"cdn.myanimelist.net", "images.cdn.myanimelist.net"})
                    if cover:
                        return cover
                    break
                size += len(chunk)
                if size >= 350000:
                    break
    except (httpx.HTTPError, ValueError):
        pass
    try:
        response = httpx.get("https://api.jikan.moe/v4/anime/" + mal_id, timeout=5,
                             follow_redirects=False, headers=HEADER)
        response.raise_for_status()
        payload = response.json()
        cover = ((payload.get("data") or {}).get("images") or {}).get("jpg", {}).get("image_url", "")
        return image_url(cover, {"cdn.myanimelist.net", "images.cdn.myanimelist.net"})
    except (httpx.HTTPError, ValueError, AttributeError):
        return ""


def image_url(value, hosts):
    try:
        url = urlsplit(value or "")
        if url.scheme == "http" and url.hostname in hosts:
            url = url._replace(scheme="https")
        if (url.scheme == "https" and url.hostname in hosts and url.port in (None,443)
                and url.username is None and url.password is None and len(url.geturl()) <= 500):
            return url.geturl()
    except (ValueError, TypeError):
        pass
    return ""


def dataset_preview(row, get_cover=True):
    output = {key:value for key,value in row.items() if key not in {"mal_id", "names"}}
    if get_cover:
        cover = alternative_cover(row["mal_id"])
        output["cover_url"] = cover or BGM + row["source_id"] + "/image?type=medium"
        output["cover_source"] = "MyAnimeList（条目匹配）" if cover else "Bangumi"
    return output


def character_preview(title):
    if any(char in title for char in "|[]{}<>#") or "://" in title:
        raise ValidationError({"title": "请输入一条准确的词条名，不需要网址。"})
    result = fetch(MOE + "/api.php", {
        "action": "query", "format": "json", "formatversion": "2", "prop": "info|extracts|images|pageimages",
        "exintro": 1, "explaintext": 1, "exchars": 700, "redirects": 1, "titles": title,
        "imlimit": 24, "pithumbsize": 480,
    })
    query = result.get("query")
    pages = query.get("pages") if isinstance(query, dict) else None
    if not pages or not isinstance(pages, list):
        raise Unavailable()
    page = pages[0]
    if not isinstance(page, dict):
        raise Unavailable()
    if page.get("missing") or page.get("invalid") or page.get("ns") != 0 or not page.get("pageid"):
        raise NotFound("没有找到这个词条，请使用萌娘百科上的完整标题。")
    name = str(page.get("title", title))
    images = []
    for image in page.get("images", [])[:24]:
        image_title = str(image.get("title") or "")
        if not re.search(r"\.(?:jpe?g|png|webp|gif)$", image_title, re.I):
            continue
        file_name = image_title.split(":", 1)[-1]
        path = quote(file_name.replace(" ", "_"), safe="")
        if len(path) > 700:
            continue
        images.append({"title": file_name[:160], "url": MOE + "/Special:FilePath/" + path,
                       "source_page": MOE + "/File:" + path})
    thumbnail = image_url((page.get("thumbnail") or {}).get("source", ""), {"storage.moegirl.org.cn"})
    if thumbnail and images:
        images[0]["preview"] = thumbnail
    return {"title": name[:160], "source_key": "moegirl:" + str(page["pageid"]) + ":" + str(page.get("lastrevid", "")),
            "source_url": MOE + "/" + quote(name.replace(" ", "_"), safe=":()"),
            "source_summary": str(page.get("extract") or "")[:1000],
            "images": images,
            "revision": page.get("lastrevid"), "source":"萌娘百科"}


def anime_preview(key):
    if not re.fullmatch(r"[1-9][0-9]{0,9}", key) or int(key) > 2147483647:
        raise ValidationError({"title": "请输入有效的 Bangumi 条目数字编号。"})
    try:
        if cache.get(BGM_DOWN):
            raise Unavailable()
        result = fetch(BGM+key)
    except Unavailable:
        cache.set(BGM_DOWN, True, 120)
        row = next((item for item in dataset_items() if item["source_id"] == key), None)
        if not row:
            raise
        return dataset_preview(row)
    if result.get("type") != 2 or result.get("id") != int(key):
        raise NotFound("请确认该编号对应的是动画条目。")
    return anime_fields(result)


def anime_fields(result):
    key = str(result["id"])
    name = result.get("name_cn") or result.get("name")
    if not name:
        raise Unavailable()
    images = result.get("images") if isinstance(result.get("images"), dict) else {}
    cover = next((url for size in ("medium", "large", "common", "small")
                  if (url := image_url(images.get(size), {"lain.bgm.tv", "lain.bangumi.tv"}))), "")
    output = {"source":"Bangumi","title":str(name)[:180],"source_id":key,"source_url":"https://bgm.tv/subject/"+key,
              "cover_url":cover or BGM + key + "/image?type=medium","cover_source":"Bangumi"}
    length = result.get("eps")
    if type(length) is int and 0 < length <= 99999:
        output["total_episodes"] = length
    try:
        premiere = date.fromisoformat(result.get("date") or "")
        month = ((premiere.month - 1)//3)*3+1
        output["season"] = f"{premiere.year:04d}-{month:02d}"
        output["premiere"] = premiere.isoformat()
        output["weekday"] = premiere.isoweekday()
    except (TypeError, ValueError):
        pass
    return output


@method_decorator(never_cache, name="dispatch")
class CatalogLookup(APIView):
    permission_classes = [IsOwner]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "lookup"
    service = "characters"

    def get(self, request):
        # Retain the old exact lookup API. Interactive searches use POST to keep names out of access logs.
        return self.lookup(request.query_params.get("title"))

    def post(self, request):
        if not isinstance(request.data, dict):
            raise ValidationError({"detail": "请输入一个条目。"})
        return self.lookup(request.data.get("title"), request.data.get("mode") == "search")

    def lookup(self, title, search=False):
        name = serializers.CharField(max_length=250, allow_blank=False).run_validation(title)
        if self.service == "anime":
            match = re.fullmatch(r"https?://(?:bgm\.tv|bangumi\.tv|chii\.in)/subject/([0-9]+)(?:[/?#].*)?", name)
            if match:
                name, search = match[1], False
        search = search and self.service == "anime"
        key = f"catalog:{self.service}:{search}:" + sha256(name.encode()).hexdigest()
        result = cache.get(key)
        if result is None:
            if search:
                result = {"results": search_anime(name)}
            else:
                result = character_preview(name) if self.service == "characters" else anime_preview(name)
            cache.set(key, result, 600 if search else 3600)
        return Response(result)
