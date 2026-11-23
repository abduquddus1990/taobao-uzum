"""📸 Foto studiya va 💱 /kurs."""
import asyncio
from html import escape

from aiogram import F, Router
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import BufferedInputFile, InputMediaDocument, Message

from ..keyboards import BTN_PHOTO, cancel_menu, main_menu
from ..photo import make_card, rembg_available
from ..promo import gemini_jpeg, parse_promo, promo_text, render_all
from ..rates import rates_text, update_rates
from ..render import split_text

router = Router(name="tools")
_busy = asyncio.Semaphore(1)


class PhotoFlow(StatesGroup):
    waiting = State()


PHOTO_HELP = (
    "📸 <b>Foto studiya</b>\n\n"
    "Taobao'dagi tovar rasmini yuboring. Qaytaraman:\n"
    "1) toza oq fonli <b>3:4 (1080×1440)</b> kartochka + shaffof PNG;\n"
    "2) ✨ <b>reklama to'plami</b>: sarlavhali asosiy kartochka, afzalliklar, xususiyatlar jadvali, "
    "Telegram/Instagram uchun 1:1 banner;\n"
    "3) 📝 Uzum uchun <b>tayyor matn</b>: o'zbekcha/ruscha sarlavha va tavsif, qidiruv so'zlari.\n\n"
    "✍️ Rasm <b>izohiga</b> tovar haqida bilganingizni yozing (nomi, material, o'lcham, komplekt) — "
    "matn shunchalik aniq chiqadi.\n"
    "💡 Sifat uchun rasmni <b>fayl</b> qilib yuboring (📎 → Fayl), oddiy rasm Telegramda siqiladi.\n"
    "💡 Faqat bitta tovar ko'ringan, xitoycha yozuvsiz rasm tanlang. Matnli rasmlarni ishlatmang.\n"
    "Bir nechta rasmni ketma-ket yuborsangiz bo'ladi. Tugatish: «Bekor qilish»."
)


@router.message(F.text == BTN_PHOTO)
@router.message(Command("foto"))
async def photo_start(message: Message, state: FSMContext) -> None:
    await state.set_state(PhotoFlow.waiting)
    note = "" if rembg_available() else (
        "\n\n⚠️ <b>rembg o'rnatilmagan</b> — fon olinmaydi, faqat kartochkaga moslanadi.\n"
        "O'rnatish: <code>pip install \"rembg[cpu]\"</code> va botni qayta ishga tushiring.")
    await message.answer(PHOTO_HELP + note, reply_markup=cancel_menu())


@router.message(PhotoFlow.waiting, F.photo | F.document)
async def photo_process(message: Message, gemini=None) -> None:
    if message.document and not (message.document.mime_type or "").startswith("image/"):
        await message.answer("Bu rasm emas. JPG/PNG/WEBP yuboring.")
        return
    file = message.document or message.photo[-1]
    if (file.file_size or 0) > 20 * 1024 * 1024:
        await message.answer("Fayl 20 MB dan katta — Telegram bot uni yuklay olmaydi.")
        return
    wait = await message.answer("⏳ Ishlanmoqda... (birinchi marta model yuklanadi, 1–2 daqiqa)")
    data = (await message.bot.download(file)).read()
    async with _busy:
        try:
            res = await asyncio.to_thread(make_card, data)
        except Exception as exc:
            await message.answer(f"❌ Rasmni o'qib bo'lmadi: {escape(str(exc))}")
            return
        finally:
            try:
                await message.bot.delete_message(message.chat.id, wait.message_id)
            except Exception:
                pass
    n = message.message_id
    w, h = res.src_size
    cap = (f"✅ Uzum kartochkasi 1080×1440 (asl rasm {w}×{h})"
           + ("" if res.bg_removed else "\n⚠️ Fon olinmadi — oq kartochkaga moslandi."))
    if w < 800 or h < 800:
        cap += "\n⚠️ Asl rasm kichik — kartochka xira chiqishi mumkin. Sotuvchidan katta rasm so'rang."
    await message.answer_document(BufferedInputFile(res.jpg, f"uzum_{n}.jpg"), caption=cap)
    if res.png:
        await message.answer_document(BufferedInputFile(res.png, f"tovar_{n}_shaffof.png"),
                                      caption="Shaffof fonli tovar — Canva/banner uchun.")
    await _promo(message, gemini, data, res)


async def _promo(message: Message, gemini, data: bytes, res) -> None:
    """✨ Reklama to'plami: 1 ta Gemini so'rovi -> 3–4 infografika + Uzum matni."""
    if gemini is None or not getattr(gemini, "client", None):
        await message.answer("ℹ️ Reklama to'plami va matn uchun Gemini kaliti kerak (.env → GEMINI_API_KEY).")
        return
    wait = await message.answer("✨ Reklama kartochkalari va matn tayyorlanmoqda... (30–60 soniya)")
    try:
        img = await asyncio.to_thread(gemini_jpeg, data)
        raw = await gemini.promo_info(img, message.caption or "")
        info = parse_promo(raw)
        if not info:
            note = raw[:300] if raw.startswith(("⏳", "Gemini")) else "AI javobini o'qib bo'lmadi."
            await message.answer(f"⚠️ Reklama to'plami chiqmadi: {escape(note)}\nRasmni qayta yuborib ko'ring.")
            return
        cards = await asyncio.to_thread(render_all, res.cut, info, res.bg_removed)
    finally:
        try:
            await message.bot.delete_message(message.chat.id, wait.message_id)
        except Exception:
            pass
    n = message.message_id
    media = [InputMediaDocument(media=BufferedInputFile(jpg, f"{n}_{name}")) for name, jpg in cards]
    media[-1].caption = ("✨ Reklama to'plami: 1–3 — Uzum kartochkasi (2–5-rasm sifatida), "
                         "oxirgisi — Telegram/Instagram e'loni.")
    await message.answer_media_group(media)
    for part in split_text(promo_text(info)):
        await message.answer(part)


@router.message(PhotoFlow.waiting)
async def photo_wrong(message: Message) -> None:
    await message.answer("Rasm yoki rasm-fayl yuboring. Tugatish: «Bekor qilish».")


@router.message(StateFilter(None), Command("kurs"))
async def kurs(message: Message, db) -> None:
    try:
        changed = await update_rates(db)
    except Exception as exc:
        await message.answer(f"❌ {escape(str(exc))}\nKursni qo'lda: ⚙️ Sozlamalar.", reply_markup=main_menu())
        return
    text = rates_text(changed, await db.get_settings())
    await message.answer(text + ("" if changed else "\n(o'zgarish yo'q)"), reply_markup=main_menu())
