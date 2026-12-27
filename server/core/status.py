"""Owner-only server readings. No paths, database addresses, or credentials are exposed."""
from itertools import islice
import os
from pathlib import Path
import shutil
from time import monotonic

from django.conf import settings
from django.core.cache import cache
from django.db import DatabaseError, connection
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework.response import Response
from rest_framework.views import APIView

from .character_gallery import MAX_IMAGES
from .permissions import IsOwner

STARTED = monotonic()


def media_summary():
    cached = cache.get("owner-status:media")
    if cached is not None:
        return cached
    root = Path(settings.MEDIA_ROOT)
    counts = {"files": 0, "bytes": 0, "partial": False}
    if root.is_dir():
        files = (Path(folder) / name for folder, _, names in os.walk(root, followlinks=False) for name in names)
        for index, path in enumerate(islice(files, 10001)):
            if index == 10000:
                counts["partial"] = True
                break
            try:
                if not path.is_symlink() and path.is_file():
                    counts["bytes"] += path.stat().st_size
                    counts["files"] += 1
            except OSError:
                counts["partial"] = True
    cache.set("owner-status:media", counts, 30)
    return counts


def memory_summary():
    try:
        fields = {}
        with open("/proc/meminfo", encoding="ascii") as stats:
            for line in islice(stats, 20):
                name, value = line.split(":", 1)
                if name in {"MemTotal", "MemAvailable"}:
                    fields[name] = int(value.split()[0]) * 1024
        return {"total": fields["MemTotal"], "available": fields["MemAvailable"]}
    except (OSError, ValueError, KeyError):
        return None


@method_decorator(never_cache, name="dispatch")
class OwnerStatus(APIView):
    permission_classes = [IsOwner]

    def get(self, request):
        start = monotonic()
        database = {"available": False, "latency_ms": None}
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
            database = {"available": True, "latency_ms": round((monotonic() - start) * 1000, 1)}
        except DatabaseError:
            pass
        path = Path(settings.MEDIA_ROOT)
        while not path.exists() and path != path.parent:
            path = path.parent
        try:
            usage = shutil.disk_usage(path)
            disk = {"total": usage.total, "free": usage.free, "used": usage.used}
        except OSError:
            disk = None
        try:
            load = [round(value, 2) for value in os.getloadavg()]
        except (AttributeError, OSError):
            load = None
        return Response({
            "database": database, "disk": disk, "media": media_summary(), "memory": memory_summary(),
            "load": load, "cpu_count":os.cpu_count(), "uptime_seconds":int(monotonic()-STARTED),
            "gallery_limit_per_character":MAX_IMAGES,
            "foreground_model_present":settings.MINGRI_FOREGROUND_MODEL.is_file(), "checked_at":timezone.now(),
        })
