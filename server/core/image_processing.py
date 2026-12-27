"""Bounded WebP encoding and foreground extraction for the owner image library."""
from collections import deque
from functools import lru_cache
from io import BytesIO
import logging
from threading import BoundedSemaphore
from uuid import uuid4

from django.conf import settings
from django.core.files.base import ContentFile
from PIL import Image, ImageOps, UnidentifiedImageError
from rest_framework.exceptions import APIException, ValidationError

MAX_UPLOAD = 8 * 1024 * 1024
MAX_PIXELS = 20_000_000
FORMATS = {"JPEG", "PNG", "WEBP", "GIF"}
SLOT = BoundedSemaphore(1)
log = logging.getLogger(__name__)


class ForegroundBusy(APIException):
    status_code = 429
    default_detail = "正在处理另一张图片，请稍后再试。"


def decode(source, formats=FORMATS):
    try:
        with Image.open(source) as original:
            if original.format not in formats or original.width * original.height > MAX_PIXELS:
                allowed = "PNG、WebP" if formats != FORMATS else "JPEG、PNG、WebP 或 GIF"
                raise ValidationError({"detail": f"请选择不超过 2000 万像素的 {allowed}。"})
            photo = ImageOps.exif_transpose(original)
            return photo.convert("RGBA" if photo.has_transparency_data else "RGB")
    except (OSError, ValueError, Image.DecompressionBombError, UnidentifiedImageError):
        raise ValidationError({"detail": "无法读取这张图片。"}) from None


def webp(photo, edge, budget):
    """Resize progressively under a storage target without keeping original bytes."""
    photo = photo.copy()
    photo.thumbnail((edge, edge), Image.Resampling.LANCZOS)
    for quality in (84, 75, 66, 58):
        output = BytesIO()
        photo.save(output, "WEBP", quality=quality, method=4, exact=False)
        if output.tell() <= budget:
            return ContentFile(output.getvalue(), name=f"{uuid4().hex}.webp")
        photo.thumbnail((max(1, int(photo.width * .84)), max(1, int(photo.height * .84))), Image.Resampling.LANCZOS)
    raise ValidationError({"detail": "图片压缩后仍过大，请选用尺寸较小的图片。"})


def gallery_image(source):
    return webp(decode(source), 1200, 280 * 1024)


def manual_foreground(source):
    if source.size > MAX_UPLOAD:
        raise ValidationError({"detail": "透明看板图不能超过 8 MB。"})
    photo = decode(source, {"PNG", "WEBP"}).convert("RGBA")
    faint, solid = photo.getchannel("A").getextrema()
    if faint != 0 or solid < 128:
        raise ValidationError({"detail": "请上传带透明背景的 PNG 或 WebP，并保留可见的人物。"})
    return webp(photo, 1400, 400 * 1024)


@lru_cache(maxsize=1)
def model_session(path):
    if not path.is_file():
        return None
    try:
        import onnxruntime as ort

        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        return ort.InferenceSession(str(path), sess_options=options, providers=["CPUExecutionProvider"])
    except Exception:
        log.warning("Foreground model could not load. Using simple background removal.")
        return None


def ai_mask(photo, session):
    import numpy as np

    rgb = photo.convert("RGB").resize((320, 320), Image.Resampling.BILINEAR)
    pixels = np.asarray(rgb, dtype=np.float32) / 255
    pixels = (pixels - np.array([.485, .456, .406], dtype=np.float32)) / np.array([.229, .224, .225], dtype=np.float32)
    name = session.get_inputs()[0].name
    output = session.run([session.get_outputs()[0].name], {name: pixels.transpose(2, 0, 1)[None, ...]})[0][0, 0]
    if not np.isfinite(output).all() or float(np.max(output) - np.min(output)) < .05:
        return None
    mask = np.clip((output - .13) / .80, 0, 1)
    return Image.fromarray(np.uint8(mask * 255)).resize(photo.size, Image.Resampling.LANCZOS)


def simple_mask(photo):
    """Remove a nearly uniform border, leaving complex scenery to the model."""
    width, height = photo.size
    samples = photo.convert("RGB").resize((min(width, 320), min(height, 320)), Image.Resampling.BILINEAR)
    w, h = samples.size
    if min(w, h) < 8:
        return None
    rgb = list(samples.getdata())
    edges = list(dict.fromkeys([*range(w), *range((h-1)*w, h*w), *(y*w for y in range(h)), *(y*w+w-1 for y in range(h))]))
    background = tuple(sorted(rgb[i][channel] for i in edges)[len(edges)//2] for channel in range(3))

    def similar(index):
        return sum((a-b)**2 for a,b in zip(rgb[index], background)) < 38**2

    near_edge = [index for index in edges if similar(index)]
    if len(near_edge) < .74 * len(edges):
        return None

    alpha = bytearray([255]) * (w*h)
    queue = deque(near_edge)
    while queue:
        i = queue.popleft()
        if not alpha[i] or not similar(i):
            continue
        alpha[i] = 0
        x, y = i % w, i // w
        if x:
            queue.append(i-1)
        if x+1 < w:
            queue.append(i+1)
        if y:
            queue.append(i-w)
        if y+1 < h:
            queue.append(i+w)

    return Image.frombytes("L", (w, h), bytes(alpha)).resize(photo.size, Image.Resampling.BILINEAR)


def foreground(source):
    if not SLOT.acquire(blocking=False):
        raise ForegroundBusy()
    try:
        photo = decode(source)
        photo.thumbnail((1500, 1500), Image.Resampling.LANCZOS)
        photo = photo.convert("RGBA")
        alpha = photo.getchannel("A")
        if alpha.getextrema() == (255, 255):
            session = model_session(settings.MINGRI_FOREGROUND_MODEL)
            try:
                alpha = ai_mask(photo, session) if session is not None else None
            except Exception:
                log.warning("Foreground model could not process an image.")
                alpha = None
            if alpha is None:
                alpha = simple_mask(photo)
        if alpha is None:
            raise ValidationError({"detail": "背景较复杂，无法可靠抠图。请上传透明 PNG 或 WebP 作为看板图。"})
        histogram = alpha.histogram()
        pixels = photo.width * photo.height
        if sum(histogram[:20]) < .03 * pixels or sum(histogram[150:]) < .03 * pixels:
            raise ValidationError({"detail": "没有识别到清晰的人物轮廓。可改用已有透明背景的图片。"})
        photo.putalpha(alpha.point(lambda value: 0 if value < 10 else value))
        bounds = photo.getbbox()
        return webp(photo.crop(bounds), 1150, 330 * 1024)
    finally:
        SLOT.release()
