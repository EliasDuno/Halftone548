import unittest
from PIL import Image
from halftone_engine import make_halftone, hex_to_rgb


class HalftoneEngineTests(unittest.TestCase):
    def setUp(self):
        self.image = Image.new("RGBA", (160, 120), (0, 0, 0, 255))
        px = self.image.load()
        for y in range(120):
            for x in range(160):
                px[x, y] = (int(255*x/159), int(180*y/119), 80, 255)

    def test_hex(self):
        self.assertEqual(hex_to_rgb("#112233"), (17, 34, 51))

    def test_all_modes_shapes_and_methods_export_rgba(self):
        for mode in ("integrado", "eliminar"):
            for shape in ("Circular", "Cuadrado"):
                for method in ("Tamaño variable", "Tamaño uniforme"):
                    result = make_halftone(
                        self.image, (0, 0, 0), shape, 5, method, 60, 45, 35, mode
                    )
                    self.assertEqual(result.mode, "RGBA")
                    self.assertEqual(result.size, self.image.size)
                    self.assertIsNotNone(result.getchannel("A").getbbox())

    def test_exact_garment_color_produces_no_dots(self):
        source = Image.new("RGBA", (128, 128), (17, 17, 17, 255))
        result = make_halftone(source, shirt_rgb=(17, 17, 17))
        self.assertIsNone(result.getchannel("A").getbbox())

    def test_transparent_noise_is_ignored(self):
        source = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
        px = source.load()
        for y in range(0, 128, 8):
            for x in range(0, 128, 8):
                px[x, y] = (255, 255, 255, 12)
        result = make_halftone(source, shirt_rgb=(0, 0, 0))
        self.assertIsNone(result.getchannel("A").getbbox())

    def test_thin_orange_strokes_are_preserved(self):
        source = Image.new("RGBA", (128, 128), (17, 17, 17, 255))
        for y in range(20, 108):
            for x in range(62, 66):
                source.putpixel((x, y), (245, 110, 0, 255))
        result = make_halftone(source, shirt_rgb=(17, 17, 17), size=6)
        self.assertGreater(result.getchannel("A").getbbox()[3], 90)
        self.assertGreater(sum(1 for a in result.getchannel("A").getdata() if a > 0), 30)

    def test_serigrafia_dtf_profile_exports_transparent_rgba(self):
        result = make_halftone(
            self.image, shirt_rgb=(0, 0, 0), size=6,
            profile="Serigrafía DTF"
        )
        self.assertEqual(result.mode, "RGBA")
        self.assertEqual(result.size, self.image.size)
        self.assertIsNotNone(result.getchannel("A").getbbox())

    def test_invalid_hex_rejected(self):
        with self.assertRaises(ValueError):
            hex_to_rgb("no-es-color")


if __name__ == "__main__":
    unittest.main()
