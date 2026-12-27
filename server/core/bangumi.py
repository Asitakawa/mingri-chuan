"""Account-bound Bangumi collection and episode requests. Credentials stay on the server."""
from urllib.parse import quote

from django.conf import settings
import httpx
from rest_framework.exceptions import APIException, NotFound

from .catalog import HEADER

API = "https://api.bgm.tv/v0/"


class ConnectionUnavailable(APIException):
    status_code = 503
    default_detail = "暂时无法连接 Bangumi，或访问凭证已失效。"


def request(method, path, payload=None, params=None):
    headers = {**HEADER, "Authorization": f"Bearer {settings.BANGUMI_ACCESS_TOKEN}"}
    try:
        response = httpx.request(method, API + path, headers=headers, params=params, timeout=4,
                                 follow_redirects=False, trust_env=False, json=payload)
        if response.status_code == 404:
            raise NotFound("Bangumi 中没有这部动画的收藏，请先在 Bangumi 添加。")
        response.raise_for_status()
        if method in {"PATCH", "PUT"}:
            if response.status_code != 204:
                raise ConnectionUnavailable()
            return None
        result = response.json()
        if not isinstance(result, dict):
            raise ConnectionUnavailable()
        return result
    except (httpx.HTTPError, ValueError):
        raise ConnectionUnavailable() from None


def account():
    user = request("GET", "me")
    uid, name = user.get("id"), user.get("username")
    if type(uid) is not int or not 0 < uid < 2**63 or not isinstance(name, str) or not name or len(name) > 100:
        raise ConnectionUnavailable()
    return uid, quote(name, safe="")


def read(username, subject):
    return request("GET", f"users/{username}/collections/{subject}")


def patch(subject, values):
    request("PATCH", f"users/-/collections/{subject}", values)


def episode_state(subject):
    """Return ordered (episode id, status) pairs when the regular episodes are unambiguous."""
    result = request("GET", f"users/-/collections/{subject}/episodes",
                     params={"limit": 1000, "offset": 0, "episode_type": 0})
    rows = result.get("data")
    if not isinstance(rows, list) or type(result.get("total")) is not int or result["total"] != len(rows):
        return None
    if not rows or len(rows) > 1000:
        return None
    ordered = {}
    seen_ids = set()
    for row in rows:
        episode = row.get("episode") if isinstance(row, dict) else None
        if not isinstance(episode, dict) or episode.get("type") != 0:
            return None
        status = row.get("type")
        index = episode.get("ep") or episode.get("sort")
        key = episode.get("id")
        if (type(index) not in {int, float} or not 1 <= index <= len(rows) or int(index) != index
                or index in ordered or type(key) is not int or key <= 0 or key in seen_ids
                or type(status) is not int or status not in {0, 2}):
            return None
        seen_ids.add(key)
        ordered[index] = (key, status)
    state = [ordered[index] for index in range(1, len(rows) + 1)]
    watched = sum(status == 2 for _, status in state)
    if any(status != 2 for _, status in state[:watched]):
        return None
    return state


def change_episodes(subject, ids, status):
    request("PATCH", f"users/-/collections/{subject}/episodes", {"episode_id": ids, "type": status})
