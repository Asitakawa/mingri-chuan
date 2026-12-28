from io import BytesIO
from unittest.mock import patch

from django.test import SimpleTestCase
from PIL import Image, ImageDraw

from .image_processing import foreground, simple_mask


class ForegroundTests(SimpleTestCase):
    def test_flat_background_keeps_pale_clothing_and_dark_legs_at_image_edge(self):
        for background in ((255, 255, 255), (62, 112, 142)):
            with self.subTest(background=background):
                photo = Image.new("RGB", (200, 300), background)
                drawing = ImageDraw.Draw(photo)
                drawing.rectangle((55, 50, 145, 220), fill=(249, 248, 246), outline="black", width=3)
                drawing.rectangle((65, 218, 94, 299), fill=(60, 44, 54))
                drawing.rectangle((105, 218, 134, 299), fill=(60, 44, 54))
                alpha = simple_mask(photo)
                self.assertEqual(alpha.getpixel((0, 0)), 0)
                self.assertEqual(alpha.getpixel((100, 100)), 255)
                self.assertEqual(alpha.getpixel((68, 299)), 255)
                self.assertEqual(alpha.getpixel((128, 299)), 255)
                self.assertEqual(alpha.getpixel((100, 299)), 0)

                source = BytesIO()
                photo.save(source, "PNG")
                source.seek(0)
                with patch("core.image_processing.model_session") as model:
                    cutout = foreground(source)
                model.assert_not_called()
                with Image.open(cutout) as result:
                    self.assertEqual(result.getchannel("A").getextrema(), (0, 255))
                    self.assertEqual(result.getchannel("A").getbbox()[3], result.height)
