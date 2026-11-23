"""✨ Reklama to'plami: Gemini JSON o'qish, matn va kartochkalar chizish."""
import io
import json
import unittest

from PIL import Image, ImageDraw

from bot.promo import (BANNER, CARD, DEFAULT_HUE, fit, gemini_jpeg, palette_for, parse_promo, promo_text,
                       render_all, _rgb)

FULL = {
    "headline": "Quyosh va yomg'irdan himoya",
    "benefits": [{"title": "UV himoya", "text": "UPF 50+"}, {"title": "250 gramm", "text": "Sumkaga sig'adi"},
                 {"title": "Shamolga chidamli", "text": "8 ta sim"}, {"title": "Tez quriydi", "text": ""}],
    "specs": [["Material", "Poliester"], ["Vazni", "250 g"], ["Diametri", "[TEKSHIRING]"]],
    "banner_cta": "Uzum'da buyurtma bering",
    "title_uz": "Mini soyabon UV himoya", "title_ru": "Мини зонт", "desc_uz": "Tavsif <b>", "desc_ru": "Описание",
    "audience": "Ayollar", "keywords": ["soyabon", "зонт"], "check": ["UPF sertifikati bormi?"],
}


def product(color=(214, 40, 90)) -> Image.Image:
    img = Image.new("RGBA", (500, 700), (0, 0, 0, 0))
    ImageDraw.Draw(img).ellipse((50, 50, 450, 650), fill=color + (255,))
    return img


class ParseTest(unittest.TestCase):
    def test_full_json_in_code_block(self):
        info = parse_promo("Mana:\n```json\n" + json.dumps(FULL, ensure_ascii=False) + "\n```")
        self.assertEqual(info.headline, "Quyosh va yomg'irdan himoya")
        self.assertEqual(len(info.benefits), 4)
        self.assertEqual(info.benefits[3], ("Tez quriydi", ""))
        self.assertEqual(info.specs[0], ("Material", "Poliester"))
        self.assertEqual(info.keywords, ["soyabon", "зонт"])

    def test_variants_and_limits(self):
        info = parse_promo(json.dumps({"benefits": ["Yengil", "Arzon emas, sifatli"],
                                       "specs": {"Rang": "qizil", "Vazn": "1 kg"},
                                       "headline": "X" * 300}))
        self.assertLessEqual(len(info.headline), 40)
        self.assertTrue(info.headline.endswith("…"))
        self.assertEqual(info.benefits[0], ("Yengil", ""))
        self.assertEqual(info.specs, [("Rang", "qizil"), ("Vazn", "1 kg")])
        self.assertEqual(info.banner_cta, "Uzum'da buyurtma bering")      # standart chaqiriq

    def test_headline_from_benefit(self):
        info = parse_promo('{"benefits": [{"title": "Suv o\'tkazmaydi"}]}')
        self.assertEqual(info.headline, "Suv o'tkazmaydi")

    def test_bad_answers(self):
        for raw in ("", "⏳ Gemini hozir javob bermadi", "{buzuq json", "[]", '{"desc_uz": "faqat tavsif"}'):
            self.assertIsNone(parse_promo(raw), raw)

    def test_text_is_escaped(self):
        text = promo_text(parse_promo(json.dumps(FULL)))
        self.assertIn("Tavsif &lt;b&gt;", text)
        self.assertIn("UPF sertifikati", text)
        self.assertIn("<code>soyabon, зонт</code>", text)


class RenderTest(unittest.TestCase):
    def test_all_cards(self):
        cards = render_all(product(), parse_promo(json.dumps(FULL)), cutout=True)
        self.assertEqual([n for n, _ in cards],
                         ["1_asosiy.jpg", "2_afzalliklar.jpg", "3_xususiyatlar.jpg", "4_banner_1x1.jpg"])
        sizes = [Image.open(io.BytesIO(b)).size for _, b in cards]
        self.assertEqual(sizes, [CARD, CARD, CARD, BANNER])

    def test_minimal_info_and_flat_photo(self):
        # afzallik 1 ta, xususiyat yo'q -> faqat asosiy + banner; fon olinmagan rasm ham chiziladi
        info = parse_promo('{"headline": "' + "Juda uzun sarlavha " * 10 + '", "benefits": ["Bitta"]}')
        flat = Image.new("RGBA", (900, 500), (230, 230, 230, 255))
        cards = render_all(flat, info, cutout=False)
        self.assertEqual([n for n, _ in cards], ["1_asosiy.jpg", "4_banner_1x1.jpg"])

    def test_palette(self):
        red = palette_for(product((220, 30, 40)))
        self.assertGreater(red.accent[0], red.accent[2])                  # qizil tovar -> qizg'ish
        gray = palette_for(product((128, 128, 128)))
        self.assertEqual(gray.accent, _rgb(DEFAULT_HUE, 0.78, 0.42))      # rangsiz -> standart

    def test_fit_shrinks_and_cuts(self):
        d = ImageDraw.Draw(Image.new("RGB", (10, 10)))
        f, lines = fit(d, "so'z " * 60, 400, 2, 80, 30)
        self.assertEqual(f.size, 30)
        self.assertEqual(len(lines), 2)
        self.assertTrue(lines[-1].endswith("…"))
        self.assertTrue(all(d.textlength(ln, font=f) <= 400 for ln in lines))

    def test_gemini_jpeg(self):
        b = io.BytesIO()
        Image.new("RGBA", (3000, 1500), (0, 0, 0, 0)).save(b, "PNG")
        img = Image.open(io.BytesIO(gemini_jpeg(b.getvalue())))
        self.assertEqual((img.format, img.size), ("JPEG", (1600, 800)))


if __name__ == "__main__":
    unittest.main()
