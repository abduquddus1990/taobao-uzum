# Suhbat 07 (2026-11-23) — ✨ Reklama to'plami (Foto studiya 2.0)

**Muammo (Quddusxon):** oq fondagi kartochka va shaffof PNG xaridorni jalb qilmaydi; tovar haqidagi
ma'lumot (matn) ham tayyorlanishi kerak.

## Nima qilindi
- `bot/promo.py` — rasm + Gemini JSON -> 4 ta rasm (Pillow, Segoe UI shrifti):
  1. asosiy 1080×1440: katta sarlavha (asosiy foyda), tovar + soya/yorug'lik, 3 ta ✓ afzallik;
  2. afzalliklar 1080×1440: 4 ta raqamli plitka (sarlavha + izoh);
  3. xususiyatlar 1080×1440: jadval (2+ fakt bo'lsa);
  4. banner 1080×1080 (Telegram/Instagram): to'q fon, sarlavha, ✓ ro'yxat, «Uzum'da buyurtma bering» tugmasi.
  Ranglar tovarning o'z rangidan (HSV gistogramma); rangsiz tovar — to'q ko'k-binafsha.
  Fon olinmagan bo'lsa — tovar yumaloq oq panelda.
- Matn: UZ/RU sarlavha, UZ/RU tavsif, afzalliklar, xususiyatlar, kimga mos, qidiruv so'zlari,
  "sotuvchidan aniqlang" ro'yxati. `gemini.PROMO_PROMPT` — 1 ta so'rov (~30 s).
- Rasm izohiga (caption) sotuvchi faktlarini yozsa — matn aniqroq.
- Qoidalar promptda: rasmlarda narx/telefon/link/"eng yaxshi"/"№1" yo'q; raqam va foiz faqat manbadan
  (sinovda Gemini "99%" to'qidi — taqiqlandi), noaniq fakt -> [TEKSHIRING].
- Toza oq kartochka (Uzum 1-rasmi) avvalgidek darhol yuboriladi, reklama to'plami undan keyin.
- `tests/test_promo.py` — 10 ta test. Jami 63.

## Keyingi g'oyalar
- Shablon tanlash (minimal / yorqin / premium), logotip yoki do'kon nomi.
- Bir nechta rasm -> afzalliklar plitkalarida tovarning turli burchaklari.
- Kartochka matnini «💾 Tovarlarim» dagi tovarga biriktirib saqlash.
