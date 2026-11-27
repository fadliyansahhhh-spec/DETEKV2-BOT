# bot.py
# Bot Telegram Simulasi "NELPI DETECTOR V2"
# Fitur: Admin Panel "Cek Antrean ACC VIP", Fitur ACC via Panel Admin.

import os
import re
import logging
import random
import asyncio
from datetime import date, datetime, timedelta
from dotenv import load_dotenv
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes, CallbackQueryHandler

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID"))
CHANNEL_ID = os.getenv("CHANNEL_ID") 
CHANNEL_LINK = os.getenv("CHANNEL_LINK") 

user_db = {}
bot_data = {"qris_photo_id": None}
pending_vip = {} # Menyimpan data user yang nunggu ACC {uid: {"paket": "...", "bukti_msg_id": 123}}

logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)

# ==========================================
# FUNGSI UTILITY & UI
# ==========================================
def get_main_keyboard(uid):
    if uid == ADMIN_ID:
        return ReplyKeyboardMarkup([
            [KeyboardButton("🎯 Mulai Deteksi"), KeyboardButton("⭐ Upgrade VIP")],
            [KeyboardButton("⏳ Cek Antrean VIP")]
        ], resize_keyboard=True, is_persistent=True)
    
    if uid in pending_vip:
        return ReplyKeyboardMarkup([
            [KeyboardButton("🎯 Mulai Deteksi"), KeyboardButton("⏳ Menunggu ACC VIP")]
        ], resize_keyboard=True, is_persistent=True)
    
    return ReplyKeyboardMarkup([
        [KeyboardButton("🎯 Mulai Deteksi"), KeyboardButton("⭐ Upgrade VIP")]
    ], resize_keyboard=True, is_persistent=True)

def get_cancel_keyboard():
    return InlineKeyboardMarkup([[InlineKeyboardButton("✖ Batalkan", callback_data="cancel")]])

def get_join_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📢 Join Channel", url=CHANNEL_LINK)],
        [InlineKeyboardButton("✅ Cek Kembali", callback_data="check_join")]
    ])

async def check_user_join(bot, user_id):
    if not CHANNEL_ID:
        return True
    try:
        member = await bot.get_chat_member(chat_id=CHANNEL_ID, user_id=user_id)
        if member.status in ['left', 'kicked']:
            return False
        return True
    except Exception as e:
        logging.error(f"Error cek join: {e}")
        return False

# ==========================================
# HANDLER USER & ADMIN MENU
# ==========================================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    uid = user.id
    
    if not await check_user_join(context.bot, uid):
        return await update.message.reply_text(
            "<b>AKSES DITOLAK</b>\n\nAnda harus bergabung ke channel kami terlebih dahulu.",
            reply_markup=get_join_keyboard(),
            parse_mode="HTML"
        )

    today_str = str(date.today())
    if uid not in user_db or user_db[uid].get('last_scan') != today_str:
        if uid in user_db:
            is_vip = user_db[uid].get("is_vip", False)
            vip_until = user_db[uid].get("vip_until", None)
        else:
            is_vip = False
            vip_until = None
            
        user_db[uid] = {
            "total_scan_hari_ini": 0, 
            "last_scan": today_str, 
            "is_vip": is_vip, 
            "vip_until": vip_until
        }
    
    is_user_vip = user_db[uid].get("is_vip", False)
    status_akun = "VIP Premium" if is_user_vip else "Free Tier"
    limit_text = "Unlimited" if is_user_vip else "50 / Hari"
    
    teks = (
        "╭───────────────────╮\n"
        "   <b>NELPI DETECTOR V2</b>\n"
        "   <i>Global Server Node</i>\n"
        "╰───────────────────╯\n\n"
        "˹ ɪɴꜰᴏʀᴍᴀꜱɪ ᴀᴋᴜɴ ˼\n"
        "<blockquote>▸ <b>Nama</b> : " + user.first_name + "\n"
        f"▸ <b>ID</b> : <code>{uid}</code>\n"
        f"▸ <b>Limit</b> : {limit_text}\n"
        f"▸ <b>Status</b> : {status_akun}</blockquote>\n\n"
        "Silakan pilih menu di bawah ini."
    )
    await update.message.reply_text(teks, parse_mode="HTML", reply_markup=get_main_keyboard(uid))

async def on_check_join(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if await check_user_join(context.bot, query.from_user.id):
        await query.message.delete()
        class FakeUpdate:
            def __init__(self, user):
                self.effective_user = user
                self.message = query.message
        await start(FakeUpdate(query.from_user), context) 
    else:
        await query.answer("❌ Anda belum bergabung ke channel!", show_alert=True)

async def handle_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not await check_user_join(context.bot, user_id):
        return await update.message.reply_text("Anda harus join channel dulu.", reply_markup=get_join_keyboard())

    text = update.message.text
    
    # -- MENU ADMIN: CEK ANTREAN VIP --
    if text == "⏳ Cek Antrean VIP" and user_id == ADMIN_ID:
        if not pending_vip:
            return await update.message.reply_text("📭 Tidak ada antrean VIP saat ini.")
            
        teks = "📋 <b>DAFTAR ANTREAN VIP</b>\n\n"
        for uid, data in pending_vip.items():
            teks += f"👤 ID: <code>{uid}</code>\n"
            teks += f"📸 <a href='tg://user?id={uid}'>Klik untuk lihat profil</a>\n\n"
            
        await update.message.reply_text(teks, parse_mode="HTML", reply_markup=get_main_keyboard(user_id))
        await update.message.reply_text("Silakan cek bukti transfer di chat pribadi Admin.", reply_markup=get_main_keyboard(user_id))
        return

    # -- MENU USER --
    if text == "🎯 Mulai Deteksi":
        if user_id in pending_vip:
            return await update.message.reply_text("Anda sedang dalam antrean ACC VIP.", reply_markup=get_main_keyboard(user_id))

        is_user_vip = user_db.get(user_id, {}).get("is_vip", False)
        limit_info = "• Limit harian: <b>Unlimited (VIP)</b>.\n" if is_user_vip else "• Limit harian: <b>50 nomor</b>.\n"

        await update.message.reply_text(
            "─── <b>ꜱɪꜱᴛᴇᴍ ᴅᴇᴛᴇᴋꜱɪ</b> ───\n\n"
            "<blockquote>Silakan kirimkan daftar nomor yang akan dipindai.\n\n"
            "• Maksimal <b>5 nomor</b> per pengecekan.\n"
            f"{limit_info}"
            "• Pisahkan dengan <i>enter</i> (baris baru).</blockquote>\n\n"
            "<i>Format contoh:</i>\n"
            "<code>+6283849406431\n+6217376364747</code>",
            parse_mode="HTML",
            reply_markup=get_cancel_keyboard()
        )
        context.user_data['waiting_for_number'] = True
        
    elif text == "⭐ Upgrade VIP":
        # --- PERUBAHAN TEKS UPGRADE VIP DI SINI ---
        teks_upgrade = (
            "╭───────────────────╮\n"
            "   <b>LAYANAN PREMIUM VIP</b>\n"
            "╰───────────────────╯\n\n"
            "Buka semua batasan dan nikmati akses tanpa henti.\n\n"
            "˹ ꜰɪᴛᴜʀ ᴠɪᴘ ˼\n"
            "<blockquote>▸ Unlimited Deteksi\n"
            "▸ Bebas Cooldown\n"
            "▸ Prioritas Server</blockquote>\n\n"
            "˹ ᴅᴀꜰᴛᴀʀ ʜᴀʀɢᴀ ˼\n"
            "<blockquote>▸ 1 Hari : Rp 3.000\n"
            "▸ 7 Hari : Rp 5.000\n"
            "▸ 1 Bulan: Rp 15.000</blockquote>\n\n"
            "<i>Scan QRIS di bawah, lalu kirim bukti transfer ke lobby chat ini.</i>"
        )
        
        qris_id = bot_data.get("qris_photo_id")
        if qris_id:
            try:
                await update.message.reply_photo(photo=qris_id, caption=teks_upgrade, parse_mode="HTML", reply_markup=get_main_keyboard(user_id))
            except Exception:
                await update.message.reply_text(f"{teks_upgrade}\n\n<i>(Gagal memuat QRIS)</i>", parse_mode="HTML", reply_markup=get_main_keyboard(user_id))
        else:
            await update.message.reply_text(f"{teks_upgrade}\n\n<i>(QRIS belum diatur)</i>", parse_mode="HTML", reply_markup=get_main_keyboard(user_id))
            
    elif text == "⏳ Menunggu ACC VIP":
        await update.message.reply_text("Silakan tunggu, Admin sedang memverifikasi bukti transfer Anda.", reply_markup=get_main_keyboard(user_id))

async def process_detection(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id in pending_vip:
        return await update.message.reply_text("Anda sedang dalam antrean ACC VIP.", reply_markup=get_main_keyboard(user_id))

    if not context.user_data.get('waiting_for_number'):
        return
    if not await check_user_join(context.bot, user_id):
        return

    text = update.message.text.strip()
    raw_numbers = [n.strip() for n in text.replace(',', '\n').split('\n') if n.strip()]
    
    valid_numbers = []
    for n in raw_numbers:
        if re.match(r'^[\+\-\s0-9]+$', n):
            valid_numbers.append(n)
        else:
            await update.message.reply_text(f"❌ Input <code>{n}</code> bukan nomor yang valid. Dilewati.", parse_mode="HTML")
            
    numbers = valid_numbers

    if not numbers:
        return await update.message.reply_text("Tidak ada nomor valid.", reply_markup=get_main_keyboard(user_id))
    
    if len(numbers) > 5:
        return await update.message.reply_text("<b>Batas Request Terlampaui!</b>\nMaksimal 5 nomor.", parse_mode="HTML")

    today_str = str(date.today())
    if user_db[user_id].get('last_scan') != today_str:
        user_db[user_id] = {"total_scan_hari_ini": 0, "last_scan": today_str, "is_vip": user_db[user_id].get('is_vip', False), "vip_until": user_db[user_id].get('vip_until')}
        
    is_user_vip = user_db[user_id].get("is_vip", False)
    
    if not is_user_vip:
        sisa_limit = 50 - user_db[user_id]["total_scan_hari_ini"]
        if sisa_limit <= 0:
            return await update.message.reply_text("<b>Limit Harian Habis!</b>\nSilakan upgrade VIP untuk akses tanpa batas.", parse_mode="HTML")
            
        if len(numbers) > sisa_limit:
            numbers = numbers[:sisa_limit]
            await update.message.reply_text(f"⚠️ Sisa limit {sisa_limit}. Memproses {sisa_limit} nomor...", parse_mode="HTML")

    context.user_data['waiting_for_number'] = False
    siap_digunakan, tidak_clone = [], []

    msg_status = await update.message.reply_text("<b>Mengecek Nomor...</b>", parse_mode="HTML")
    await asyncio.sleep(2)

    for idx, num in enumerate(numbers, 1):
        for percent in range(0, 101, 25): 
            teks_loading = (
                f"⚡ <b>ᴍᴇᴍɪɴᴅᴀɪ ꜱᴇʀᴠᴇʀ...</b>\n\n"
                f"🎯 Target : <code>{num}</code>\n"
                f"📊 Progres : <b>{percent}%</b>\n"
                "<blockquote>⚙️ Status : Sedang melakukan pengecekan...</blockquote>\n"
                f"<i>(Nomor {idx} dari {len(numbers)})</i>"
            )
            try: await msg_status.edit_text(teks_loading, parse_mode="HTML")
            except: pass
            await asyncio.sleep(1.2)

        teks_delay = (
            f"⚡ <b>ᴍᴇᴍɪɴᴅᴀɪ ꜱᴇʀᴠᴇʀ...</b>\n\n"
            f"🎯 Target : <code>{num}</code>\n"
            f"📊 Progres : <b>100%</b>\n"
            "<blockquote>⏳ Status : Sedang melakukan pengecekan...</blockquote>\n"
            f"<i>(Nomor {idx} dari {len(numbers)})</i>"
        )
        try: await msg_status.edit_text(teks_delay, parse_mode="HTML")
        except: pass
        await asyncio.sleep(8) 

        roll = random.randint(1, 10)
        if roll <= 8: siap_digunakan.append(num)
        else: tidak_clone.append(num)
        
        if not is_user_vip:
            user_db[user_id]["total_scan_hari_ini"] += 1

        if idx < len(numbers):
            await asyncio.sleep(2)

    laporan_teks = "✅ <b>ʟᴀᴘᴏʀᴀɴ ʜᴀꜱɪʟ</b>\n\n"
    if siap_digunakan:
        laporan_teks += "˹ ʀᴇᴀᴅʏ ᴛᴏ ᴜꜱᴇ ˼\n<blockquote>"
        for n in siap_digunakan: laporan_teks += f"<code>{n}</code>\n"
        laporan_teks += "</blockquote>\n\n"
    if tidak_clone:
        laporan_teks += "˹ ɴᴏᴛ ꜱᴜᴘᴘᴏʀᴛ ᴄʟᴏɴᴇ ˼\n<blockquote>"
        for n in tidak_clone: laporan_teks += f"<code>{n}</code>\n"
        laporan_teks += "</blockquote>\n\n"
    laporan_teks += f"<i>Selesai memindai {len(numbers)} nomor.</i>\n"
    
    if not is_user_vip:
        laporan_teks += f"<i>Sisa limit Anda: {50 - user_db[user_id]['total_scan_hari_ini']} nomor.</i>"
    else:
        laporan_teks += f"<i>Status VIP Anda aktif. Tanpa batas.</i>"

    try: await msg_status.edit_text(laporan_teks, parse_mode="HTML")
    except: pass
    
    await update.message.reply_text("Pilih menu kembali:", reply_markup=get_main_keyboard(user_id))

# ==========================================
# HANDLER FOTO (BUKTI TF & QRIS)
# ==========================================
async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    photo_id = update.message.photo[-1].file_id
    
    if user_id == ADMIN_ID:
        bot_data["qris_photo_id"] = photo_id
        return await update.message.reply_text("✅ Gambar QRIS berhasil diperbarui.")
    
    if user_id in pending_vip:
        return await update.message.reply_text("Anda sudah mengirim bukti transfer. Mohon tunggu ACC.", reply_markup=get_main_keyboard(user_id))

    pending_vip[user_id] = {"bukti_msg_id": update.message.message_id}
    
    await update.message.reply_text(
        "✅ <b>Bukti transfer diterima!</b>\n\n"
        "Silakan tunggu Admin memverifikasi pembayaran Anda.",
        parse_mode="HTML",
        reply_markup=get_main_keyboard(user_id)
    )
    
    await context.bot.send_photo(
        chat_id=ADMIN_ID,
        photo=photo_id,
        caption=(
            f"🔔 <b>BUKTI TF BARU MASUK</b>\n\n"
            f"👤 User ID : <code>{user_id}</code>\n"
            f"👤 Nama : {update.effective_user.first_name}\n\n"
            f"<i>Silakan pilih paket ACC.</i>"
        ),
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("✅ ACC 1 Hari", callback_data=f"accvip_{user_id}_1")],
            [InlineKeyboardButton("✅ ACC 7 Hari", callback_data=f"accvip_{user_id}_7")],
            [InlineKeyboardButton("✅ ACC 1 Bulan", callback_data=f"accvip_{user_id}_30")]
        ])
    )

async def acc_vip_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if query.from_user.id != ADMIN_ID:
        return await query.answer("Akses ditolak.", show_alert=True)
        
    await query.answer()
    data = query.data.split("_") 
    target_uid = int(data[1])
    days = int(data[2])
    
    if target_uid not in pending_vip:
        return await query.edit_message_caption(caption="❌ User ini sudah di-ACC atau tidak dalam antrean.", parse_mode="HTML")
        
    del pending_vip[target_uid]
    
    if target_uid not in user_db:
        user_db[target_uid] = {"total_scan_hari_ini": 0, "last_scan": str(date.today())}
        
    user_db[target_uid]["is_vip"] = True
    vip_expired = datetime.now() + timedelta(days=days)
    user_db[target_uid]["vip_until"] = vip_expired.strftime("%Y-%m-%d %H:%M")
    
    await query.edit_message_caption(
        caption=f"✅ <b>VIP DIAKTIFKAN</b>\nUser ID: <code>{target_uid}</code>\nPaket: {days} Hari\nSampai: {user_db[target_uid]['vip_until']}",
        parse_mode="HTML"
    )
    
    try:
        await context.bot.send_message(
            chat_id=target_uid,
            text=(
                f"🎉 <b>VIP BERHASIL DIAKTIFKAN</b>\n\n"
                f"Paket: {days} Hari\n"
                f"Aktif hingga: {user_db[target_uid]['vip_until']}\n\n"
                f"Limit Anda sekarang <b>Unlimited</b>. Silakan gunakan Deteksi!"
            ),
            parse_mode="HTML",
            reply_markup=get_main_keyboard(target_uid)
        )
    except Exception as e:
        logging.error(f"Gagal kirim pesan ke {target_uid}: {e}")

# ==========================================
# MAIN
# ==========================================
if __name__ == '__main__':
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(on_check_join, pattern="^check_join$"))
    app.add_handler(CallbackQueryHandler(acc_vip_callback, pattern="^accvip_"))
    
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND & filters.Regex("^(🎯 Mulai Deteksi|⭐ Upgrade VIP|⏳ Menunggu ACC VIP|⏳ Cek Antrean VIP)$"), handle_menu))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, process_detection))
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    
    print("Bot NELPI DETECTOR V2 berjalan...")
    app.run_polling()
