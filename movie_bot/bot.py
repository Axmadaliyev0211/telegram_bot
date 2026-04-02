import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

from config import BOT_TOKEN, ADMIN_IDS
import movies as db
import channels as ch

bot = telebot.TeleBot(BOT_TOKEN, parse_mode="HTML")
admin_state = {}


# ══════════════════════════════════════════════
#  YORDAMCHI FUNKSIYALAR
# ══════════════════════════════════════════════

def is_admin(uid): return uid in ADMIN_IDS


def check_subscriptions(uid):
    not_subbed = []
    for channel in ch.get_channels():
        try:
            m = bot.get_chat_member(channel["chat_id"], uid)
            if m.status in ("left", "kicked"):
                not_subbed.append(channel)
        except Exception:
            pass
    return not_subbed


def subscribe_keyboard(not_subbed):
    kb = InlineKeyboardMarkup(row_width=1)
    for c in not_subbed:
        kb.add(InlineKeyboardButton(f"📢 {c['title']}", url=c["url"]))
    kb.add(InlineKeyboardButton("✅ Obuna bo'ldim", callback_data="check_sub"))
    return kb


def require_sub(uid, chat_id):
    ns = check_subscriptions(uid)
    if ns:
        bot.send_message(chat_id, "📢 Botdan foydalanish uchun quyidagi kanallarga obuna bo'ling:",
                         reply_markup=subscribe_keyboard(ns))
        return False
    return True


def stars_text(avg, count):
    if count == 0:
        return "⭐ Baholanmagan"
    filled = round(avg)
    return "⭐" * filled + "☆" * (5 - filled) + f"  {avg}/5 ({count} ta)"


def build_parts_keyboard(code, uid=None):
    movie = db.get_movie(code)
    avg, cnt = db.get_rating(code)
    favs = db.get_favorites(uid) if uid else []
    fav_icon = "❤️" if code in favs else "🤍"

    kb = InlineKeyboardMarkup(row_width=3)
    buttons = []
    for i, part in enumerate(movie["parts"]):
        if part["available"]:
            buttons.append(InlineKeyboardButton(f"▶️ {part['label']}", callback_data=f"part:{code}:{i}"))
        else:
            buttons.append(InlineKeyboardButton(f"🔒 {part['label']}", callback_data=f"offline:{code}:{i}"))
    kb.add(*buttons)
    kb.row(
        InlineKeyboardButton(f"{fav_icon} Sevimli", callback_data=f"fav:{code}"),
        InlineKeyboardButton("⭐ Baho ber", callback_data=f"rate:{code}"),
    )
    return kb, stars_text(avg, cnt)


def send_movie(chat_id, code, uid=None):
    movie = db.get_movie(code)
    kb, rating = build_parts_keyboard(code, uid)
    available = sum(1 for p in movie["parts"] if p["available"])
    total = len(movie["parts"])
    info = []
    if movie.get("year"):   info.append(f"📅 {movie['year']}")
    if movie.get("genre"):  info.append(f"🎭 {movie['genre']}")
    info_line = "  |  ".join(info) + "\n" if info else ""
    text = (
        f"🎬 <b>{movie['title']}</b>\n"
        f"{info_line}"
        f"📦 Qismlar: {available}/{total} ta mavjud\n"
        f"{rating}\n\n"
        f"Qaysi qismni ko'rmoqchisiz?"
    )
    if movie.get("poster"):
        bot.send_photo(chat_id, movie["poster"], caption=text, reply_markup=kb)
    else:
        bot.send_message(chat_id, text, reply_markup=kb)


def main_menu():
    kb = InlineKeyboardMarkup(row_width=2)
    kb.add(
        InlineKeyboardButton("🔍 Qidirish", callback_data="menu:search"),
        InlineKeyboardButton("❤️ Sevimlilar", callback_data="menu:favs"),
        InlineKeyboardButton("🎬 Barcha kinolar", callback_data="menu:all"),
        InlineKeyboardButton("ℹ️ Yordam", callback_data="menu:help"),
    )
    return kb


# ══════════════════════════════════════════════
#  FOYDALANUVCHI HANDLERLARI
# ══════════════════════════════════════════════

@bot.message_handler(commands=["start"])
def start(message):
    uid = message.from_user.id
    args = message.text.split()
    code = args[1] if len(args) > 1 else None

    if not require_sub(uid, message.chat.id):
        return

    if code:
        movie = db.get_movie(code)
        if movie:
            send_movie(uid, code, uid)
        else:
            bot.send_message(uid, "❌ Bunday kodli kino topilmadi.")
        return

    bot.send_message(
        uid,
        "🎬 <b>Kino botga xush kelibsiz!</b>\n\n"
        "Kino kodini yuboring yoki quyidagi menyudan foydalaning:",
        reply_markup=main_menu()
    )


@bot.callback_query_handler(func=lambda c: c.data == "check_sub")
def check_sub(call):
    ns = check_subscriptions(call.from_user.id)
    if ns:
        bot.answer_callback_query(call.id, "❌ Hali barcha kanallarga obuna bo'lmadingiz!", show_alert=True)
        bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id,
                                      reply_markup=subscribe_keyboard(ns))
    else:
        bot.answer_callback_query(call.id, "✅ Rahmat!")
        bot.delete_message(call.message.chat.id, call.message.message_id)
        bot.send_message(call.message.chat.id, "🎬 Kino kodini yuboring yoki menyudan tanlang:",
                         reply_markup=main_menu())


@bot.callback_query_handler(func=lambda c: c.data.startswith("menu:"))
def menu_handler(call):
    uid = call.from_user.id
    action = call.data.split(":")[1]

    if action == "search":
        admin_state[uid] = {"step": "user_search"}
        bot.answer_callback_query(call.id)
        bot.send_message(call.message.chat.id, "🔍 Kino nomini yozing:")

    elif action == "favs":
        bot.answer_callback_query(call.id)
        favs = db.get_favorites(uid)
        if not favs:
            bot.send_message(call.message.chat.id, "❤️ Sevimlilar ro'yxati bo'sh.")
            return
        kb = InlineKeyboardMarkup(row_width=1)
        for code in favs:
            m = db.get_movie(code)
            if m:
                kb.add(InlineKeyboardButton(f"🎬 {m['title']} ({code})", callback_data=f"open:{code}"))
        bot.send_message(call.message.chat.id, "❤️ <b>Sevimli kinolar:</b>", reply_markup=kb)

    elif action == "all":
        bot.answer_callback_query(call.id)
        all_movies = db.get_all()
        if not all_movies:
            bot.send_message(call.message.chat.id, "Hozircha kino yo'q.")
            return
        kb = InlineKeyboardMarkup(row_width=1)
        for code, m in sorted(all_movies.items()):
            avail = sum(1 for p in m["parts"] if p["available"])
            kb.add(InlineKeyboardButton(
                f"🎬 {m['title']} ({avail}/{len(m['parts'])} qism)",
                callback_data=f"open:{code}"
            ))
        bot.send_message(call.message.chat.id, "🎬 <b>Barcha kinolar:</b>", reply_markup=kb)

    elif action == "help":
        bot.answer_callback_query(call.id)
        bot.send_message(
            call.message.chat.id,
            "ℹ️ <b>Yordam:</b>\n\n"
            "• Kino kodini yuboring — kinoni oching\n"
            "• 🔍 Qidirish — nom bo'yicha qidiring\n"
            "• ❤️ Sevimlilar — saqlangan kinolar\n"
            "• ▶️ — mavjud qism\n"
            "• 🔒 — hali yuklanmagan qism\n"
            "• ⭐ — kinoga baho bering"
        )


@bot.callback_query_handler(func=lambda c: c.data.startswith("open:"))
def open_movie(call):
    if not require_sub(call.from_user.id, call.message.chat.id):
        bot.answer_callback_query(call.id)
        return
    code = call.data.split(":")[1]
    bot.answer_callback_query(call.id)
    send_movie(call.message.chat.id, code, call.from_user.id)


@bot.callback_query_handler(func=lambda c: c.data.startswith("part:"))
def send_part(call):
    if not require_sub(call.from_user.id, call.message.chat.id):
        bot.answer_callback_query(call.id)
        return
    _, code, idx = call.data.split(":")
    movie = db.get_movie(code)
    if not movie:
        bot.answer_callback_query(call.id, "Kino topilmadi!", show_alert=True)
        return
    part = movie["parts"][int(idx)]
    bot.answer_callback_query(call.id, f"⏳ {part['label']} yuklanmoqda...")
    bot.send_video(call.message.chat.id, part["file_id"],
                   caption=f"🎬 <b>{movie['title']}</b> — {part['label']}")


@bot.callback_query_handler(func=lambda c: c.data.startswith("offline:"))
def offline_part(call):
    _, code, idx = call.data.split(":")
    movie = db.get_movie(code)
    part = movie["parts"][int(idx)]
    bot.answer_callback_query(
        call.id,
        f"🔒 {part['label']} hali yuklanmagan.\nTez orada qo'shiladi!",
        show_alert=True
    )


@bot.callback_query_handler(func=lambda c: c.data.startswith("fav:"))
def toggle_fav(call):
    code = call.data.split(":")[1]
    added = db.toggle_favorite(call.from_user.id, code)
    bot.answer_callback_query(
        call.id,
        "❤️ Sevimlilarga qo'shildi!" if added else "💔 Sevimlilardan olib tashlandi!"
    )
    # Keyboard yangilash
    kb, _ = build_parts_keyboard(code, call.from_user.id)
    try:
        bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=kb)
    except Exception:
        pass


@bot.callback_query_handler(func=lambda c: c.data.startswith("rate:"))
def rate_movie(call):
    code = call.data.split(":")[1]
    kb = InlineKeyboardMarkup(row_width=5)
    kb.add(*[InlineKeyboardButton(f"{'⭐'*i}", callback_data=f"stars:{code}:{i}") for i in range(1, 6)])
    bot.answer_callback_query(call.id)
    bot.send_message(call.message.chat.id, "⭐ Kinoga baho bering:", reply_markup=kb)


@bot.callback_query_handler(func=lambda c: c.data.startswith("stars:"))
def give_stars(call):
    _, code, stars = call.data.split(":")
    db.add_rating(code, call.from_user.id, int(stars))
    avg, cnt = db.get_rating(code)
    bot.answer_callback_query(call.id, f"✅ Bahoyingiz saqlandi: {'⭐'*int(stars)}", show_alert=True)
    bot.delete_message(call.message.chat.id, call.message.message_id)


# ══════════════════════════════════════════════
#  ADMIN HANDLERLARI
# ══════════════════════════════════════════════

@bot.message_handler(commands=["list"])
def list_movies(message):
    if not is_admin(message.from_user.id): return
    all_movies = db.get_all()
    if not all_movies:
        bot.send_message(message.chat.id, "Hozircha kino yo'q."); return
    lines = [f"<b>{c}</b> — {m['title']} ({len(m['parts'])} qism)" for c, m in sorted(all_movies.items())]
    bot.send_message(message.chat.id, "🎬 <b>Kinolar:</b>\n\n" + "\n".join(lines))


@bot.message_handler(commands=["stats"])
def stats(message):
    if not is_admin(message.from_user.id): return
    all_movies = db.get_all()
    total = sum(len(m["parts"]) for m in all_movies.values())
    offline = sum(1 for m in all_movies.values() for p in m["parts"] if not p["available"])
    bot.send_message(message.chat.id,
        f"📊 <b>Statistika:</b>\n\n"
        f"🎬 Kinolar: <b>{len(all_movies)}</b>\n"
        f"📹 Jami qismlar: <b>{total}</b>\n"
        f"🔒 Offline qismlar: <b>{offline}</b>\n"
        f"📢 Kanallar: <b>{len(ch.get_channels())}/5</b>")


@bot.message_handler(commands=["delete"])
def delete_movie(message):
    if not is_admin(message.from_user.id): return
    args = message.text.split()
    if len(args) < 2:
        bot.send_message(message.chat.id, "Ishlatish: /delete <kod>"); return
    code = args[1].strip()
    movie = db.get_movie(code)
    if not movie:
        bot.send_message(message.chat.id, f"❌ <b>{code}</b> topilmadi."); return
    kb = InlineKeyboardMarkup()
    kb.row(InlineKeyboardButton("✅ Ha", callback_data=f"confirm_del:{code}"),
           InlineKeyboardButton("❌ Yo'q", callback_data="cancel"))
    bot.send_message(message.chat.id, f"⚠️ <b>{movie['title']}</b> o'chirilsinmi?", reply_markup=kb)


@bot.message_handler(commands=["edit"])
def edit_movie(message):
    if not is_admin(message.from_user.id): return
    args = message.text.split(maxsplit=2)
    if len(args) < 3:
        bot.send_message(message.chat.id, "Ishlatish: /edit <kod> <yangi nom>"); return
    code, new_title = args[1].strip(), args[2].strip()
    if not db.get_movie(code):
        bot.send_message(message.chat.id, f"❌ <b>{code}</b> topilmadi."); return
    db.update_title(code, new_title)
    bot.send_message(message.chat.id, f"✅ Nom yangilandi: <b>{new_title}</b>")


@bot.message_handler(commands=["poster"])
def set_poster(message):
    if not is_admin(message.from_user.id): return
    args = message.text.split()
    if len(args) < 2:
        bot.send_message(message.chat.id, "Ishlatish: /poster <kod>"); return
    code = args[1].strip()
    if not db.get_movie(code):
        bot.send_message(message.chat.id, f"❌ <b>{code}</b> topilmadi."); return
    admin_state[message.from_user.id] = {"step": "waiting_poster", "code": code}
    bot.send_message(message.chat.id, f"🖼 <b>{code}</b> uchun poster rasmini yuboring:")


@bot.message_handler(commands=["info"])
def set_info(message):
    """Kino yil va janrini o'rnatish: /info 001 2023 | Jangari"""
    if not is_admin(message.from_user.id): return
    args = message.text.split(maxsplit=2)
    if len(args) < 3:
        bot.send_message(message.chat.id, "Ishlatish: /info <kod> <yil> | <janr>\nMasalan: /info 001 2023 | Jangari"); return
    code = args[1].strip()
    if not db.get_movie(code):
        bot.send_message(message.chat.id, f"❌ <b>{code}</b> topilmadi."); return
    parts = args[2].split("|")
    year = parts[0].strip() if len(parts) > 0 else None
    genre = parts[1].strip() if len(parts) > 1 else None
    db.update_info(code, year=year, genre=genre)
    bot.send_message(message.chat.id, f"✅ <b>{code}</b> ma'lumotlari yangilandi.")


@bot.message_handler(commands=["offline"])
def add_offline(message):
    """Offline (hali yuklanmagan) qism qo'shish: /offline <kod>"""
    if not is_admin(message.from_user.id): return
    args = message.text.split()
    if len(args) < 2:
        bot.send_message(message.chat.id, "Ishlatish: /offline <kod>"); return
    code = args[1].strip()
    movie = db.get_movie(code)
    if not movie:
        bot.send_message(message.chat.id, f"❌ <b>{code}</b> topilmadi."); return
    part_num = db.add_offline_part(code)
    bot.send_message(message.chat.id,
        f"🔒 <b>{movie['title']}</b> ga {part_num}-qism (offline) qo'shildi.\n"
        f"Video tayyor bo'lganda uni yuboring va <b>{part_num-1}</b>-indeks uchun aktivlashtiring.")


@bot.message_handler(commands=["activate"])
def activate_part(message):
    """Offline qismni aktivlashtirish: /activate <kod> <qism_indeks(0 dan)>"""
    if not is_admin(message.from_user.id): return
    args = message.text.split()
    if len(args) < 3:
        bot.send_message(message.chat.id, "Ishlatish: /activate <kod> <indeks>\nMasalan: /activate 001 2"); return
    code, idx = args[1].strip(), int(args[2].strip())
    movie = db.get_movie(code)
    if not movie:
        bot.send_message(message.chat.id, f"❌ <b>{code}</b> topilmadi."); return
    admin_state[message.from_user.id] = {"step": "waiting_activate", "code": code, "idx": idx}
    bot.send_message(message.chat.id, f"📹 <b>{code}</b> — {idx+1}-qism uchun videoni yuboring:")


@bot.message_handler(commands=["channels"])
def show_channels(message):
    if not is_admin(message.from_user.id): return
    channels = ch.get_channels()
    if not channels:
        bot.send_message(message.chat.id, "Kanal yo'q.\n/addchannel bilan qo'shing."); return
    kb = InlineKeyboardMarkup(row_width=1)
    lines = []
    for i, c in enumerate(channels):
        lines.append(f"{i+1}. <b>{c['title']}</b> — {c['url']}")
        kb.add(InlineKeyboardButton(f"🗑 {c['title']}", callback_data=f"del_ch:{i}"))
    bot.send_message(message.chat.id, f"📢 <b>Kanallar ({len(channels)}/5):</b>\n\n" + "\n".join(lines), reply_markup=kb)


@bot.message_handler(commands=["addchannel"])
def add_channel_cmd(message):
    if not is_admin(message.from_user.id): return
    if len(ch.get_channels()) >= 5:
        bot.send_message(message.chat.id, "❌ Maksimal 5 ta kanal. Avval birini o'chiring."); return
    admin_state[message.from_user.id] = {"step": "waiting_channel_title"}
    bot.send_message(message.chat.id, "📢 Kanal nomini yozing:")


# ══════════════════════════════════════════════
#  VIDEO, RASM, MATN HANDLERLARI
# ══════════════════════════════════════════════

@bot.message_handler(content_types=["video"])
def handle_video(message):
    if not is_admin(message.from_user.id):
        bot.send_message(message.chat.id, "⛔ Sizda ruxsat yo'q."); return
    uid = message.from_user.id
    file_id = message.video.file_id
    state = admin_state.get(uid, {})

    # Offline qismni aktivlashtirish
    if state.get("step") == "waiting_activate":
        db.set_part_available(state["code"], state["idx"], file_id)
        movie = db.get_movie(state["code"])
        bot.send_message(message.chat.id,
            f"✅ <b>{movie['title']}</b> — {state['idx']+1}-qism aktivlashtirildi!")
        admin_state.pop(uid, None)
        return

    admin_state[uid] = {"file_id": file_id, "step": "choose_action"}
    kb = InlineKeyboardMarkup()
    kb.row(InlineKeyboardButton("➕ Yangi kino", callback_data="admin:new"),
           InlineKeyboardButton("📎 Qism qo'shish", callback_data="admin:add_part"))
    bot.send_message(message.chat.id, "📹 Video qabul qilindi. Nima qilmoqchisiz?", reply_markup=kb)


@bot.message_handler(content_types=["photo"])
def handle_photo(message):
    if not is_admin(message.from_user.id): return
    state = admin_state.get(message.from_user.id, {})
    if state.get("step") != "waiting_poster": return
    db.update_poster(state["code"], message.photo[-1].file_id)
    bot.send_message(message.chat.id, f"✅ <b>{state['code']}</b> kinoga poster qo'shildi.")
    admin_state.pop(message.from_user.id, None)


@bot.message_handler(content_types=["text"])
def handle_text(message):
    uid = message.from_user.id
    state = admin_state.get(uid, {})
    step = state.get("step")

    if step == "user_search":
        results = db.search_movies(message.text.strip())
        admin_state.pop(uid, None)
        if not results:
            bot.send_message(message.chat.id, "🔍 Hech narsa topilmadi."); return
        kb = InlineKeyboardMarkup(row_width=1)
        for code, m in results.items():
            kb.add(InlineKeyboardButton(f"🎬 {m['title']} ({code})", callback_data=f"open:{code}"))
        bot.send_message(message.chat.id, f"🔍 <b>{len(results)} ta natija:</b>", reply_markup=kb)
        return

    if step == "waiting_channel_title":
        admin_state[uid]["channel_title"] = message.text.strip()
        admin_state[uid]["step"] = "waiting_channel_url"
        bot.send_message(message.chat.id, "🔗 Kanal havolasini yuboring (https://t.me/...):")
        return

    if step == "waiting_channel_url":
        admin_state[uid]["channel_url"] = message.text.strip()
        admin_state[uid]["step"] = "waiting_channel_chatid"
        bot.send_message(message.chat.id, "📌 Kanal @username ini yuboring:")
        return

    if step == "waiting_channel_chatid":
        chat_id = message.text.strip()
        if not chat_id.startswith("@"): chat_id = "@" + chat_id
        result = ch.add_channel(title=state["channel_title"], url=state["channel_url"], chat_id=chat_id)
        if result == "ok":
            bot.send_message(message.chat.id,
                f"✅ Kanal qo'shildi!\n📢 <b>{state['channel_title']}</b>\n"
                f"Jami: {len(ch.get_channels())}/5")
        elif result == "exists":
            bot.send_message(message.chat.id, "⚠️ Bu kanal allaqachon bor.")
        else:
            bot.send_message(message.chat.id, "❌ Maksimal 5 ta kanal.")
        admin_state.pop(uid, None)
        return

    if step == "waiting_title":
        title = message.text.strip()
        code = db.add_movie(title=title, file_id=state["file_id"])
        deep_link = f"https://t.me/{bot.get_me().username}?start={code}"
        bot.send_message(message.chat.id,
            f"✅ Kino qo'shildi!\n📌 Kod: <b>{code}</b>\n🎬 Nom: <b>{title}</b>\n🔗 {deep_link}")
        admin_state.pop(uid, None)
        return

    if step == "waiting_part_code":
        code = message.text.strip()
        movie = db.get_movie(code)
        if not movie:
            bot.send_message(message.chat.id, "❌ Kod topilmadi. Qaytadan yozing:"); return
        part_num = db.add_part(code=code, file_id=state["file_id"])
        bot.send_message(message.chat.id,
            f"✅ {part_num}-qism qo'shildi!\n📌 Kod: <b>{code}</b> — <b>{movie['title']}</b>")
        admin_state.pop(uid, None)
        return

    # Foydalanuvchi kino kodi
    if not require_sub(uid, message.chat.id): return
    code = message.text.strip()
    movie = db.get_movie(code)
    if not movie:
        bot.send_message(message.chat.id, "❌ Bunday kodli kino topilmadi."); return
    send_movie(message.chat.id, code, uid)


# ══════════════════════════════════════════════
#  QOLGAN CALLBACK HANDLERLARI
# ══════════════════════════════════════════════

@bot.callback_query_handler(func=lambda c: c.data.startswith("admin:"))
def admin_callback(call):
    uid = call.from_user.id
    if not is_admin(uid):
        bot.answer_callback_query(call.id, "⛔ Ruxsat yo'q!", show_alert=True); return
    if call.data == "admin:new":
        admin_state[uid]["step"] = "waiting_title"
        bot.answer_callback_query(call.id)
        bot.send_message(call.message.chat.id, "🎬 Kino nomini yozing:")
    elif call.data == "admin:add_part":
        admin_state[uid]["step"] = "waiting_part_code"
        bot.answer_callback_query(call.id)
        bot.send_message(call.message.chat.id, "📌 Qaysi kinoga? Kodini yozing:")


@bot.callback_query_handler(func=lambda c: c.data.startswith("confirm_del:"))
def confirm_delete(call):
    if not is_admin(call.from_user.id): return
    code = call.data.split(":")[1]
    db.delete_movie(code)
    bot.answer_callback_query(call.id, "✅ O'chirildi!")
    bot.edit_message_text(f"🗑 <b>{code}</b> o'chirildi.", call.message.chat.id, call.message.message_id)


@bot.callback_query_handler(func=lambda c: c.data.startswith("del_ch:"))
def delete_channel(call):
    if not is_admin(call.from_user.id): return
    ch.remove_channel(int(call.data.split(":")[1]))
    bot.answer_callback_query(call.id, "✅ Kanal o'chirildi.")
    channels = ch.get_channels()
    if not channels:
        bot.edit_message_text("Kanallar ro'yxati bo'sh.", call.message.chat.id, call.message.message_id); return
    kb = InlineKeyboardMarkup(row_width=1)
    lines = []
    for i, c in enumerate(channels):
        lines.append(f"{i+1}. <b>{c['title']}</b> — {c['url']}")
        kb.add(InlineKeyboardButton(f"🗑 {c['title']}", callback_data=f"del_ch:{i}"))
    bot.edit_message_text(f"📢 <b>Kanallar ({len(channels)}/5):</b>\n\n" + "\n".join(lines),
                          call.message.chat.id, call.message.message_id, reply_markup=kb)


@bot.callback_query_handler(func=lambda c: c.data == "cancel")
def cancel_action(call):
    bot.answer_callback_query(call.id, "Bekor qilindi.")
    bot.delete_message(call.message.chat.id, call.message.message_id)


if __name__ == "__main__":
    print("🤖 Bot ishga tushdi...")
    bot.infinity_polling()
