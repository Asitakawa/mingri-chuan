"""Bounded WebP encoding and foreground extraction for the owner image library."""
from functools import lru_cache
from io import BytesIO
import logging
from threading import BoundedSemaphore
from uuid import uuid4

from django.conf import settings
from django.core.files.base import ContentFile
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps, UnidentifiedImageError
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
        log.warning("Foreground model could not load.")
        return None


def box_mean(values, radius):
    import numpy as np

    size = radius * 2 + 1
    padded = np.pad(values, radius, mode="edge")
    integral = np.pad(padded, ((1, 0), (1, 0))).cumsum(axis=0).cumsum(axis=1)
    return (integral[size:, size:] - integral[:-size, size:]
            - integral[size:, :-size] + integral[:-size, :-size]) / size**2


def refine_model_edges(photo, prediction):
    """Follow image edges at a finer scale than the model's mask."""
    import numpy as np

    grayscale = photo.convert("L")
    grayscale.thumbnail((768, 768), Image.Resampling.BILINEAR)
    guide = np.asarray(grayscale, dtype=np.float64) / 255
    matte = np.asarray(prediction.resize(grayscale.size, Image.Resampling.BILINEAR), dtype=np.float64) / 255
    radius = max(2, round(max(grayscale.size) / 128))
    guide_mean = box_mean(guide, radius)
    matte_mean = box_mean(matte, radius)
    covariance = box_mean(guide * matte, radius) - guide_mean * matte_mean
    variance = box_mean(guide * guide, radius) - guide_mean**2
    slope = covariance / (variance + .0025)
    offset = matte_mean - slope * guide_mean
    refined = box_mean(slope, radius) * guide + box_mean(offset, radius)
    # Use the local correction near the boundary and retain confident source predictions.
    refined = np.where((matte < .05) | (matte > .95), matte, refined)
    alpha = np.clip((refined - .12) / .72, 0, 1)
    return Image.fromarray(np.uint8(alpha * 255)).resize(photo.size, Image.Resampling.BILINEAR)


def ai_mask(photo, session):
    import numpy as np

    rgb = photo.convert("RGB")
    rgb.thumbnail((320, 320), Image.Resampling.BILINEAR)
    left, top = (320 - rgb.width) // 2, (320 - rgb.height) // 2
    pixels = np.asarray(rgb, dtype=np.float32) / 255
    pixels = np.pad(pixels, ((top, 320 - rgb.height - top), (left, 320 - rgb.width - left), (0, 0)), mode="edge")
    pixels = (pixels - np.array([.485, .456, .406], dtype=np.float32)) / np.array([.229, .224, .225], dtype=np.float32)
    name = session.get_inputs()[0].name
    output = session.run([session.get_outputs()[0].name], {name: pixels.transpose(2, 0, 1)[None, ...]})[0][0, 0]
    output = output[top:top + rgb.height, left:left + rgb.width]
    if not np.isfinite(output).all() or float(np.max(output) - np.min(output)) < .05:
        return None
    prediction = Image.fromarray(np.uint8(np.clip(output, 0, 1) * 255))
    return refine_model_edges(photo, prediction)


def simple_mask(photo):
    """Remove nearly solid backgrounds connected to the outside of the image."""
    rgb = photo.convert("RGB")
    width, height = rgb.size
    if min(width, height) < 8:
        return None
    sides = ((0, 0, width, 1), (0, height - 1, width, height),
             (0, 0, 1, height), (width - 1, 0, width, height))
    edges = [pixel for side in sides for pixel in rgb.crop(side).get_flattened_data()]
    background = tuple(sorted(channel)[len(edges) // 2] for channel in zip(*edges))
    red, green, blue = ImageChops.difference(rgb, Image.new("RGB", rgb.size, background)).split()
    distance = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    threshold = 16
    edge_matches = sum(sum(distance.crop(side).histogram()[:threshold + 1]) for side in sides)
    if edge_matches < .72 * len(edges):
        return None
    candidates = ImageOps.expand(distance.point(lambda value: 255 if value <= threshold else 0), border=1, fill=255)
    ImageDraw.floodfill(candidates, (0, 0), 128)
    alpha = candidates.crop((1, 1, width + 1, height + 1)).point(lambda value: 0 if value == 128 else 255)
    # Soften only the two-pixel fringe. Matching colors inside the figure stay opaque.
    fringe = ImageChops.subtract(alpha, alpha.filter(ImageFilter.MinFilter(5)))
    edge_alpha = distance.point(lambda value: max(0, min(255, (value - threshold) * 255 // 24)))
    return Image.composite(edge_alpha, alpha, fringe)


def usable_alpha(alpha):
    if alpha is None:
        return False
    histogram = alpha.histogram()
    pixels = alpha.width * alpha.height
    return histogram[0] > 0 and sum(histogram[:20]) >= .02 * pixels and sum(histogram[150:]) >= .01 * pixels


def foreground(source):
    if not SLOT.acquire(blocking=False):
        raise ForegroundBusy()
    try:
        photo = decode(source)
        photo.thumbnail((1500, 1500), Image.Resampling.LANCZOS)
        photo = photo.convert("RGBA")
        alpha = photo.getchannel("A")
        if alpha.getextrema() == (255, 255):
            alpha = simple_mask(photo)
            if not usable_alpha(alpha):
                session = model_session(settings.MINGRI_FOREGROUND_MODEL)
                try:
                    alpha = ai_mask(photo, session) if session is not None else None
                except Exception:
                    log.warning("Foreground model could not process an image.")
                    alpha = None
        if not usable_alpha(alpha):
            raise ValidationError({"detail": "背景较复杂，无法可靠抠图。请上传透明 PNG 或 WebP 作为看板图。"})
        photo.putalpha(alpha)
        left, top, right, bottom = alpha.getbbox()
        margin = max(2, round(max(right - left, bottom - top) * .01))
        bounds = (max(0, left - margin), max(0, top - margin),
                  min(photo.width, right + margin), min(photo.height, bottom + margin))
        return webp(photo.crop(bounds), 1400, 400 * 1024)
    finally:
        SLOT.release()
