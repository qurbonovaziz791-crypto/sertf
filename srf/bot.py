"""
CEFR Certificate Telegram Bot
Foydalanish: PDF yuboring → havola + QR kod olasiz
"""
import asyncio
import io
import logging
import os
import sys

from dotenv import load_dotenv

# .env faylini yuklash (Django setup DAN OLDIN)
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env'))

# ── Django sozlamasi (bot bilan bir serverda) ────────────────────────────────
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

import django
django.setup()

from asgiref.sync import sync_to_async
from django.core.files.base import ContentFile

import qrcode
import qrcode.constants
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, BufferedInputFile, InlineKeyboardMarkup, InlineKeyboardButton

from certificates.models import Certificate

# ── Konfiguratsiya ────────────────────────────────────────────────────────────
BOT_TOKEN = os.environ.get('BOT_TOKEN', '')
SITE_URL   = os.environ.get('SITE_URL', 'http://localhost:8000').rstrip('/')

# Admin Telegram ID lari (bo'sh qolsa — hamma yuklashi mumkin)
ADMIN_IDS: set[int] = set(
    int(x) for x in os.environ.get('ADMIN_IDS', '').split(',') if x.strip().isdigit()
)

MAX_PDF_MB = 20

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
)
log = logging.getLogger(__name__)

bot = Bot(token=BOT_TOKEN)
dp  = Dispatcher()


# ── Yordamchi funksiyalar ─────────────────────────────────────────────────────

def is_allowed(user_id: int) -> bool:
    return not ADMIN_IDS or user_id in ADMIN_IDS


def build_qr_bytes(url: str) -> bytes:
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=4,
    )
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color='black', back_color='white')
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    buf.seek(0)
    return buf.read()


@sync_to_async
def create_certificate(title: str, pdf_bytes: bytes) -> Certificate:
    """Django ORM ni async kontekstdan xavfsiz chaqirish."""
    cert = Certificate(title=title)
    cert.save()                                         # UUID olinadi
    cert.file.save(f'{cert.uuid}.pdf', ContentFile(pdf_bytes), save=True)
    return cert


@sync_to_async
def get_recent_certs(limit: int = 10):
    return list(
        Certificate.objects
        .only('uuid', 'title', 'uploaded_at', 'download_count')
        [:limit]
    )


# ── Handlerlar ────────────────────────────────────────────────────────────────

@dp.message(CommandStart())
async def cmd_start(message: Message):
    await message.answer(
        "👋 <b>CEFR Sertifikat botiga xush kelibsiz!</b>\n\n"
        "📄 PDF fayl yuboring — men sizga:\n"
        "  • Yuklab olish havolasini\n"
        "  • QR kodini\n"
        "qaytaraman.\n\n"
        "<i>Maksimal fayl hajmi: 20 MB</i>",
        parse_mode='HTML',
    )


@dp.message(Command('help'))
async def cmd_help(message: Message):
    await message.answer(
        "<b>Buyruqlar:</b>\n"
        "/start — Botni ishga tushirish\n"
        "/list  — So'nggi 10 ta sertifikat\n"
        "/help  — Yordam\n\n"
        "<b>Foydalanish:</b>\n"
        "Shunchaki PDF fayl yuboring, qolganini bot qiladi.",
        parse_mode='HTML',
    )


@dp.message(Command('list'))
async def cmd_list(message: Message):
    if not is_allowed(message.from_user.id):
        await message.answer("❌ Ruxsat yo'q.")
        return

    certs = await get_recent_certs(10)
    if not certs:
        await message.answer("📭 Hech qanday sertifikat yo'q.")
        return

    lines = ["<b>So'nggi sertifikatlar:</b>\n"]
    for i, c in enumerate(certs, 1):
        title = c.title or str(c.uuid)[:8] + '…'
        url   = f"{SITE_URL}/cefr/certificates/{c.uuid}/"
        lines.append(f"{i}. <a href='{url}'>{title}</a> — {c.download_count}↓")

    await message.answer('\n'.join(lines), parse_mode='HTML', disable_web_page_preview=True)


@dp.message(F.document)
async def handle_pdf(message: Message):
    if not is_allowed(message.from_user.id):
        await message.answer("❌ Ruxsat yo'q.")
        return

    doc = message.document

    # Fayl turini tekshirish
    is_pdf = (
        (doc.file_name or '').lower().endswith('.pdf')
        or doc.mime_type == 'application/pdf'
    )
    if not is_pdf:
        await message.answer("⚠️ Faqat <b>PDF</b> fayl yuboring.", parse_mode='HTML')
        return

    # Hajmini tekshirish
    if doc.file_size > MAX_PDF_MB * 1024 * 1024:
        await message.answer(f"⚠️ Fayl hajmi <b>{MAX_PDF_MB} MB</b> dan oshmasligi kerak.", parse_mode='HTML')
        return

    wait = await message.answer("⏳ Yuklanmoqda…")

    try:
        # Telegramdan PDF yuklab olish
        file_info  = await bot.get_file(doc.file_id)
        file_stream = await bot.download_file(file_info.file_path)
        pdf_bytes  = file_stream.read()

        # Sarlavha = fayl nomi (kengaytmasiz)
        title = (doc.file_name or 'Sertifikat').rsplit('.', 1)[0].strip()[:255]

        # Django orqali saqlash
        cert = await create_certificate(title, pdf_bytes)

        # URL lar
        download_url = f"{SITE_URL}/cefr/certificates/{cert.uuid}.pdf"
        detail_url   = f"{SITE_URL}/cefr/certificates/{cert.uuid}/"

        # QR kod generatsiya
        qr_bytes = build_qr_bytes(download_url)
        qr_file  = BufferedInputFile(qr_bytes, filename=f"qr-{cert.uuid}.png")

        # Inline tugmalar
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="📄 PDF ochish",    url=download_url),
                InlineKeyboardButton(text="🔍 Detail sahifa", url=detail_url),
            ]
        ])

        await bot.delete_message(message.chat.id, wait.message_id)

        await message.answer_photo(
            qr_file,
            caption=(
                f"✅ <b>Sertifikat saqlandi!</b>\n\n"
                f"📎 <b>Havola:</b>\n"
                f"<code>{download_url}</code>\n\n"
                f"🆔 <b>UUID:</b>\n"
                f"<code>{cert.uuid}</code>\n\n"
                f"<i>QR kodni skan qiling — PDF avtomatik yuklanadi</i>"
            ),
            parse_mode='HTML',
            reply_markup=keyboard,
        )

        log.info("Certificate created: %s | user: %s", cert.uuid, message.from_user.id)

    except Exception as e:
        log.exception("Error processing PDF from user %s", message.from_user.id)
        await bot.delete_message(message.chat.id, wait.message_id)
        await message.answer("❌ Xatolik yuz berdi. Qaytadan urinib ko'ring.")


@dp.message(F.photo | F.video | F.audio | F.voice)
async def handle_wrong_type(message: Message):
    await message.answer("📄 Faqat <b>PDF fayl</b> yuboring (rasm, video emas).", parse_mode='HTML')


@dp.message()
async def handle_text(message: Message):
    await message.answer("📄 PDF fayl yuboring yoki /help buyrug'ini ko'ring.")


# ── Ishga tushirish ───────────────────────────────────────────────────────────

async def main():
    if not BOT_TOKEN:
        log.error("BOT_TOKEN topilmadi! .env fayliga BOT_TOKEN qo'shing.")
        return

    log.info("Bot ishga tushdi. SITE_URL: %s", SITE_URL)
    await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())


if __name__ == '__main__':
    asyncio.run(main())
