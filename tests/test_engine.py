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

    def test_all_modes_and_shapes_export_rgba(self):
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
        self.assertEqual(result.getchannel("A").getbbox(), None)

    def test_transparent_noise_is_ignored(self):
        source = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
        px = source.load()
        for y in range(0, 128, 8):
            for x in range(0, 128, 8):
                px[x, y] = (255, 255, 255, 12)
        result = make_halftone(source, shirt_rgb=(0, 0, 0))
        self.assertEqual(result.getchannel("A").getbbox(), None)

    def test_white_detail_is_kept_on_black_garment(self):
        source = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
        for y in range(32, 96):
            for x in range(32, 96):
                source.putpixel((x, y), (255, 255, 255, 255))
        result = make_halftone(source, shirt_rgb=(0, 0, 0))
        self.assertIsNotNone(result.getchannel("A").getbbox())

    def test_invalid_hex_rejected(self):
        with self.assertRaises(ValueError):
            hex_to_rgb("no-es-color")


if __name__ == "__main__":
    unittest.main()
