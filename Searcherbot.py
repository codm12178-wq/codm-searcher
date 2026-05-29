import os
import json
import random
import asyncio
import re
from datetime import datetime, timedelta
import requests
from io import BytesIO
from PIL import Image
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, InputFile
from telegram.constants import ChatAction
from telegram.ext import Application, CommandHandler, CallbackContext, CallbackQueryHandler, MessageHandler, filters

TOKEN = "8284987936:AAEgRW6e9d2E2caFbW9AH4k3N2MzNXHM3a8"
ADMIN_ID = 7579217441
KEYS_FILE = "keys.json"
DATABASE_FILES = ["0VAGADB"]
USED_ACCOUNTS_FILE = "used_accounts.txt"
REFERRAL_FILE = "referrals.json"
ALL_USERS_FILE = "all_users.json"
MAINTENANCE_MODE = False
MAINTENANCE_MESSAGE = "🛠️ MiyamuraSearcher is currently in maintenancee.\nPlease try again later."
DOMAINS = []
CHECK_KEYWORDS = ["100082", "garena", "authgop", "100055", "mobilelegends", "gaslite"]

user_states = {}
feedback_users = set()
conversation_map = {}
used_accounts_write_lock = asyncio.Lock()
WAITING_FOR_REDEEM_KEY = "waiting_for_redeem_key"
WAITING_FOR_SEARCH_KEYWORD = "waiting_for_search_keyword"
WAITING_FOR_URL_PREFERENCE = "waiting_for_url_preference"
WAITING_FOR_KEY_COUNT = "waiting_for_key_count"
WAITING_FOR_KEY_DURATION = "waiting_for_key_duration"
def load_used_accounts_blocking():
    try:
        with open(USED_ACCOUNTS_FILE, "r", encoding="utf-8", errors="ignore") as f:
            return set(f.read().splitlines())
    except FileNotFoundError:
        return set()
    except Exception as e:
        print(f"Error loading used accounts file: {e}")
        return set()

def append_used_accounts_blocking(raw_lines_to_append):
    try:
        with open(USED_ACCOUNTS_FILE, "a", encoding="utf-8", errors="ignore") as f:
            for line in raw_lines_to_append:
                f.write(line + "\n")
    except Exception as e:
        print(f"Error writing to used accounts file: {e}")
async def _run_search_safe(*args, **kwargs):
    try:
        await perform_search_logic(*args, **kwargs)
    except Exception as e:
        print(f"[Error] Search task failed: {e}")
def load_all_users():
    if os.path.exists(ALL_USERS_FILE):
        try:
            with open(ALL_USERS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except:
            return []
    return []

def save_all_users(users):
    with open(ALL_USERS_FILE, "w", encoding="utf-8") as f:
        json.dump(users, f, indent=4)

all_users = load_all_users()
def register_user(chat_id):
    if chat_id not in all_users:
        all_users.append(chat_id)
        save_all_users(all_users)
def load_keys():
    if os.path.exists(KEYS_FILE):
        try:
            with open(KEYS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if "search_cooldown_seconds" not in data or not isinstance(data["search_cooldown_seconds"], dict):
                    data["search_cooldown_seconds"] = {"min": 0, "max": 0}
                if "user_last_search_time" not in data:
                    data["user_last_search_time"] = {}
                return data
        except json.JSONDecodeError as e:
            print(f"Error decoding JSON from {KEYS_FILE}: {e}")
            print(f"Attempting to read content of {KEYS_FILE} for diagnosis:")
            try:
                with open(KEYS_FILE, "r", encoding="utf-8") as f_diag:
                    print(f_diag.read())
            except Exception as read_e:
                print(f"Could not read content of {KEYS_FILE}: {read_e}")
            print("Reinitializing keys data due to corruption.")
            return {"keys": {}, "user_keys": {}, "logs": {}, "search_cooldown_seconds": {"min": 0, "max": 0}, "user_last_search_time": {}}
        except Exception as e:
            print(f"An unexpected error occurred while loading {KEYS_FILE}: {e}")
            print("Reinitializing keys data due to unexpected error.")
            return {"keys": {}, "user_keys": {}, "logs": {}, "search_cooldown_seconds": {"min": 0, "max": 0}, "user_last_search_time": {}}
    return {"keys": {}, "user_keys": {}, "logs": {}, "search_cooldown_seconds": {"min": 0, "max": 0}, "user_last_search_time": {}}
def save_keys(data):
    try:
        with open(KEYS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)
    except Exception as e:
        print(f"Error saving keys to {KEYS_FILE}: {e}")
keys_data = load_keys()
def to_small_caps(text):
    """Converts a string to a Unicode small-caps representation where possible."""
    mapping = {
        'a': 'ᴀ', 'b': 'ʙ', 'c': 'ᴄ', 'd': 'ᴅ', 'e': 'ᴇ', 'f': 'ғ', 'g': 'ɢ', 'h': 'ʜ',
        'i': 'ɪ', 'j': 'ᴊ', 'k': 'ᴋ', 'l': 'ʟ', 'm': 'ᴍ', 'n': 'ɴ', 'o': 'ᴏ', 'p': 'ᴘ',
        'q': 'ǫ', 'r': 'ʀ', 's': 's', 't': 'ᴛ', 'u': 'ᴜ', 'v': 'ᴠ', 'w': 'ᴡ', 'x': 'x',
        'y': 'ʏ', 'z': 'ᴢ',
        'A': 'ᴀ', 'B': 'ʙ', 'C': 'ᴄ', 'D': 'ᴅ', 'E': 'ᴇ', 'F': 'ғ', 'G': 'ɢ', 'H': 'ʜ',
        'I': 'ɪ', 'J': 'ᴊ', 'K': 'ᴋ', 'L': 'ʟ', 'M': 'ᴍ', 'N': 'ɴ', 'O': 'ᴏ', 'P': 'ᴘ',
        'Q': 'ǫ', 'R': 'ʀ', 'S': 's', 'T': 'ᴛ', 'U': 'ᴜ', 'V': 'ᴠ', 'W': 'ᴡ', 'X': 'x',
        'Y': 'ʏ', 'Z': 'ᴢ',
    }
    return ''.join(mapping.get(char, char) for char in text)
def remove_url_and_keep_user_pass(line):
    """
    Removes URLs and extracts only the username:password part from a string.
    Works even if there are multiple colons or URLs.
    """
    no_url = re.sub(r'https?://\S+', '', line)

    parts = no_url.strip().split(':')

    parts = [p for p in parts if p]
    if len(parts) >= 2:
        username = parts[-2].strip()
        password = parts[-1].strip()
        return f"{username}:{password}"

    return None
def check_user_access(chat_id):
    if chat_id not in keys_data["user_keys"]:
        return False
    expiry = keys_data["user_keys"][chat_id]
    if not isinstance(expiry, (float, type(None))):
        print(f"Warning: Invalid expiry type for user {chat_id}. Value: {expiry} (Type: {type(expiry)})")
        del keys_data["user_keys"][chat_id]
        save_keys(keys_data)
        return False
    if expiry is not None and datetime.now().timestamp() > expiry:
        del keys_data["user_keys"][chat_id]  
        save_keys(keys_data)
        return False
    return True
def load_referrals():
    if os.path.exists(REFERRAL_FILE):
        try:
            with open(REFERRAL_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except:
            return {}
    return {}

def save_referrals(data):
    with open(REFERRAL_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)

referrals_data = load_referrals()    
async def scan_database_files(selected_domain, lines_to_send, keep_url, used_accounts, scanning_msg):
    found_matches = []
    processed_total = 0

    for db_index, db_file in enumerate(DATABASE_FILES, start=1):
        try:
            with open(db_file, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    processed_total += 1
                    stripped_line = line.strip()

                    if selected_domain in stripped_line.lower() and stripped_line not in used_accounts:
                        cleaned_line = stripped_line if keep_url else remove_url_and_keep_user_pass(stripped_line)
                        if cleaned_line and cleaned_line not in {c for c, _ in found_matches}:
                            found_matches.append((cleaned_line, stripped_line))

                            if len(found_matches) >= lines_to_send:
                                random.shuffle(found_matches)
                                selected_pairs = found_matches[:lines_to_send]
                                return {c for c, _ in selected_pairs}, [r for _, r in selected_pairs]

                    if processed_total % 100000 == 0:
                        try:
                            await scanning_msg.edit_text(
                                to_small_caps(
                                    f"🔍 Scanning {db_file} ({db_index}/{len(DATABASE_FILES)})...\n"
                                    f"📊 Processed lines: {processed_total:,}\n"
                                    f"✅ Found so far: {len(found_matches)}"
                                ),
                                parse_mode="Markdown"
                            )
                        except:
                            pass

            await scanning_msg.edit_text(
                to_small_caps(
                    f"✅ Finished scanning {db_file} ({db_index}/{len(DATABASE_FILES)})!\n"
                    f"📊 Total found so far: {len(found_matches)}"
                ),
                parse_mode="Markdown"
            )

            if len(found_matches) >= lines_to_send:
                random.shuffle(found_matches)
                selected_pairs = found_matches[:lines_to_send]
                return {c for c, _ in selected_pairs}, [r for _, r in selected_pairs]

        except Exception as e:
            print(f"Error reading {db_file}: {e}")

    random.shuffle(found_matches)
    selected_pairs = found_matches[:lines_to_send]
    return {c for c, _ in selected_pairs}, [r for _, r in selected_pairs]

async def generate_menu(update: Update, context: CallbackContext):
    if await check_maintenance(update):
        return
        
    chat_id = str(update.message.chat_id)
    register_user(chat_id)
    if not check_user_access(chat_id):
        return await update.message.reply_text("🚫 *Access Denied!* ʏᴏᴜ ɴᴇᴇᴅ ᴀ ᴠᴀʟɪᴅ ᴋᴇʏ ᴛᴏ ɢᴇɴᴇʀᴀᴛᴇ. ɢᴇᴛ ᴏɴᴇ ɴᴏᴡ! 🔑", parse_mode="Markdown")
    keyboard = [[InlineKeyboardButton(domain, callback_data=f"generate_{domain}")] for domain in DOMAINS]
    await update.message.reply_text("✨ *Choose your desired domain from the list below:* ✨", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
async def perform_search_logic(update: Update, context: CallbackContext, selected_domain: str, lines_to_send: int, keep_url: bool):
    user = update.effective_user
    chat_id = str(update.effective_chat.id)

    admin_notification_lines = [
        to_small_caps("╔════════════════════════════╗"),
        to_small_caps("║ 🔍 ɴᴇᴡ sᴇᴀʀᴄʜ ᴀʟᴇʀᴛ"),
        to_small_caps("╠════════════════════════════╣"),
        f"║ 👤 ɴᴀᴍᴇ: `{user.first_name} {user.last_name or ''}`",
        f"║ 🆔 ɪᴅ: `{user.id}`",
        f"║ 💬 ᴜsᴇʀɴᴀᴍᴇ: `@{user.username or 'ɴ/ᴀ'}`",
        to_small_caps("╠────────────────────────────╣"),
        to_small_caps(f"║ 🔍 ᴅᴏᴍᴀɪɴ: {selected_domain}"),
        to_small_caps(f"║ 🔢 ʟɪɴᴇꜱ ʀᴇǫᴜᴇsᴛᴇᴅ: {lines_to_send}"),
        to_small_caps(f"║ 🔗 ᴋᴇᴇᴘ ᴜʀʟ: {'ʏᴇs' if keep_url else 'ɴᴏ'}"),
        to_small_caps("╚════════════════════════════╝")
    ]
    try:
        await context.bot.send_message(chat_id=ADMIN_ID, text="\n".join(admin_notification_lines), parse_mode="Markdown")
    except:
        pass

    scanning_msg = await update.effective_message.reply_text(
        to_small_caps("🔍 Scanning for duplicates... This might take a moment! ⏳"),
        parse_mode="Markdown"
    )

    used_accounts = await asyncio.to_thread(load_used_accounts_blocking)

    unique_matched_lines, raw_lines_to_append = await scan_database_files(
        selected_domain, lines_to_send, keep_url, used_accounts, scanning_msg
    )

    await scanning_msg.edit_text(
        to_small_caps("🔍 Filtering accounts for you... This might take a moment! ⏳"),
        parse_mode="Markdown"
    )

    if not unique_matched_lines:
        await scanning_msg.edit_text(
            to_small_caps(f"😔 No accounts found for '{selected_domain}' at the moment. Please try again later! 🔄"),
            parse_mode="Markdown"
        )
        return

    if len(unique_matched_lines) < lines_to_send:
        await update.effective_message.reply_text(
            to_small_caps(
                f"⚠️ Only {len(unique_matched_lines)} fresh accounts available for '{selected_domain}'."
            ),
            parse_mode="Markdown"
        )

    async with used_accounts_write_lock:
        new_unique_lines = [line for line in raw_lines_to_append if line not in used_accounts]
        if new_unique_lines:
            await asyncio.to_thread(append_used_accounts_blocking, new_unique_lines)
            used_accounts.update(new_unique_lines)

    unique_id = datetime.now().strftime("%Y%m%d%H%M%S%f")
    filename = f"Search_Result_{selected_domain}_{unique_id}.txt"
    await asyncio.to_thread(
        lambda: open(filename, "w", encoding="utf-8").write("\n".join(list(unique_matched_lines)))
    )

    await asyncio.sleep(1)
    await scanning_msg.delete()
    file_size_bytes = os.path.getsize(filename)
    if file_size_bytes < 1024:
        file_size = f"{file_size_bytes} B"
    elif file_size_bytes < 1024 * 1024:
        file_size = f"{file_size_bytes / 1024:.2f} KB"
    else:
        file_size = f"{file_size_bytes / (1024 * 1024):.2f} MB"

    caption = (
        f"🎉 *Here is your fresh batch!*\n\n"
        f"📂 *Domain:* `{selected_domain}`\n"
        f"🍀 *Rows:* `{lines_to_send}`\n"
        f"🔗 *Format:* `User:Pass`\n"
        f"📦 *File Size:* `{file_size}`\n"
        f"🕒 *Generated on:* `{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}`\n"
        f"⏳ *Next generation available in:* `5 minutes`\n\n"
        f"*ᴛʜᴀɴᴋ ʏᴏᴜ ꜰᴏʀ ᴜꜱɪɴɢ ᴍɪʏᴀᴍᴜʀᴀ ꜱᴇᴀʀᴄʜᴇʀ ʙᴏᴛ!*\n"
        f"➤*ᴄʜᴀɴɴᴇʟ:* `https://t.me/MiyamuraaOfficial`\n"
        f"➤*ᴄᴏɴᴛᴀᴄᴛ:* @Otonashiiii ɪꜰ ʏᴏᴜ ᴡᴀɴᴛ ᴛᴏ ʙᴜʏ ᴀ ᴋᴇʏ ᴏʀ ʙᴏᴛ ꜱᴏᴜʀᴄᴇ\n"
        f"➤*ʙᴏᴛ:* `@miyamura_searcher_bot`"
    )

    keyboard = [
        [InlineKeyboardButton("Free TxT Click here", url="https://t.me/MoonSearcher_bot?start=ref-7730729650")],
        [
            InlineKeyboardButton("💬 Send Feedback", url="https://t.me/vagaaa1"),
            InlineKeyboardButton("🎯 Bot Feedback", url="https://t.me/feedbacksabotkoo"),
        ]
    ]

    try:
        with open(filename, "rb") as f:
            await update.effective_message.reply_document(
                document=InputFile(f, filename=filename),
                caption=caption,
                parse_mode="Markdown",
                reply_markup=InlineKeyboardMarkup(keyboard)
            )
    except Exception as e:
        await update.effective_message.reply_text(
            to_small_caps(f"🚨 Error sending file: {str(e)}"),
            parse_mode="Markdown"
        )

    os.remove(filename)
async def search_command(update: Update, context: CallbackContext):
    if await check_maintenance(update):
        return
        
    chat_id = str(update.message.chat_id)
    register_user(chat_id)
    if not check_user_access(chat_id):
        return await update.message.reply_text("🔒 *Permission Denied!* ʏᴏᴜ ɴᴇᴇᴅ ᴀ ᴠᴀʟɪᴅ ᴋᴇʏ ᴛᴏ ᴜsᴇ ᴛʜɪs ᴄᴏᴍᴍᴀɴᴅ. 🗝️", parse_mode="Markdown")
    min_cooldown = keys_data["search_cooldown_seconds"].get("min", 0)
    max_cooldown = keys_data["search_cooldown_seconds"].get("max", 0)
    current_search_cooldown = 0
    if min_cooldown > 0 or max_cooldown > 0: 
        if min_cooldown == max_cooldown: 
            current_search_cooldown = min_cooldown
        else: 
            current_search_cooldown = random.uniform(min_cooldown, max_cooldown)
    if current_search_cooldown > 0:
        user_last_search = keys_data["user_last_search_time"].get(chat_id)
        if user_last_search:
            time_elapsed = datetime.now().timestamp() - user_last_search
            if time_elapsed < current_search_cooldown:
                remaining_time = int(current_search_cooldown - time_elapsed)
                minutes, seconds_rem = divmod(remaining_time, 60)
                hours, minutes_rem = divmod(minutes, 60)
                if hours > 0:
                    wait_time_str = f"{hours}h {minutes_rem}m {seconds_rem}s"
                elif minutes > 0:
                    wait_time_str = f"{minutes}m {seconds_rem}s"
                else:
                    wait_time_str = f"{seconds_rem}s"
                return await update.message.reply_text(to_small_caps(f"⏳ Cooldown active! Please wait {wait_time_str} before searching again."), parse_mode="Markdown")
    keys_data["user_last_search_time"][chat_id] = datetime.now().timestamp()
    save_keys(keys_data)
    user_states[chat_id] = WAITING_FOR_SEARCH_KEYWORD
    await update.message.reply_text(to_small_caps("🔎 What domain do you want to search for?"), parse_mode="Markdown")
async def generate_key(update: Update, context: CallbackContext):
    chat_id = str(update.message.chat_id)
    if chat_id != str(ADMIN_ID):
        return await update.message.reply_text("🚫 *Unauthorized Access!* ʏᴏᴜ ᴀʀᴇ ɴᴏᴛ ᴘᴇʀᴍɪᴛᴛᴇᴅ ᴛᴏ ɢᴇɴᴇʀᴀᴛᴇ ᴋᴇʏs. 🛑", parse_mode="Markdown")
    user_states[chat_id] = WAITING_FOR_KEY_COUNT
    keyboard = [
        [InlineKeyboardButton("1", callback_data="genkey_count_1"),
         InlineKeyboardButton("5", callback_data="genkey_count_5"),
         InlineKeyboardButton("10", callback_data="genkey_count_10")],
        [InlineKeyboardButton("15", callback_data="genkey_count_15"),
         InlineKeyboardButton("20", callback_data="genkey_count_20"),
         InlineKeyboardButton("25", callback_data="genkey_count_25")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text(to_small_caps("ɴᴜᴍʙᴇʀ ᴏғ ᴋᴇʏs ᴛᴏ ɢᴇɴ:"), reply_markup=reply_markup, parse_mode="Markdown")
async def genkey_count_callback(update: Update, context: CallbackContext):
    query = update.callback_query
    await query.answer()
    chat_id = str(query.message.chat_id)
    if chat_id != str(ADMIN_ID):
        await query.edit_message_text("🚫 *Unauthorized Access!*", parse_mode="Markdown")
        return
    try:
        key_count = int(query.data.replace("genkey_count_", ""))
        context.user_data[chat_id] = {'key_count': key_count}
        user_states[chat_id] = WAITING_FOR_KEY_DURATION
        keyboard = [
            [InlineKeyboardButton("1m", callback_data="genkey_duration_1m"),
             InlineKeyboardButton("5m", callback_data="genkey_duration_5m"),
             InlineKeyboardButton("10m", callback_data="genkey_duration_10m")],
            [InlineKeyboardButton("1h", callback_data="genkey_duration_1h"),
             InlineKeyboardButton("1d", callback_data="genkey_duration_1d"),
             InlineKeyboardButton("3d", callback_data="genkey_duration_3d")],
            [InlineKeyboardButton("5d", callback_data="genkey_duration_5d"),
             InlineKeyboardButton("Lifetime", callback_data="genkey_duration_lifetime")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await query.edit_message_text(to_small_caps("ᴇxᴘɪʀᴀᴛɪᴏɴ ᴏғ ᴛʜᴇ ᴋᴇʏs:"), reply_markup=reply_markup, parse_mode="Markdown")
    except ValueError:
        await query.edit_message_text(to_small_caps("❌ ɪɴᴠᴀʟɪᴅ ᴋᴇʏ ᴄᴏᴜɴᴛ. ᴘʟᴇᴀsᴇ ᴛʀʏ ᴀɢᴀɪɴ."), parse_mode="Markdown")
        if chat_id in user_states: del user_states[chat_id]
        if chat_id in context.user_data: del context.user_data[chat_id]
    except Exception as e:
        await query.edit_message_text(to_small_caps(f"🚨 ᴀɴ ᴇʀʀᴏʀ ᴏᴄᴄᴜʀʀᴇᴅ: {e}"), parse_mode="Markdown")
        if chat_id in user_states: del user_states[chat_id]
        if chat_id in context.user_data: del context.user_data[chat_id]
async def genkey_duration_callback(update: Update, context: CallbackContext):
    query = update.callback_query
    await query.answer()
    chat_id = str(query.message.chat_id)
    if chat_id != str(ADMIN_ID):
        await query.edit_message_text("🚫 *Unauthorized Access!*", parse_mode="Markdown")
        return
    if chat_id not in context.user_data or 'key_count' not in context.user_data[chat_id]:
        await query.edit_message_text(to_small_caps("❌ ᴇʀʀᴏʀ! ᴘʟᴇᴀsᴇ sᴛᴀʀᴛ ᴋᴇʏ ɢᴇɴᴇʀᴀᴛɪᴏɴ ᴀɢᴀɪɴ ᴡɪᴛʜ `/genkey`."), parse_mode="Markdown")
        if chat_id in user_states: del user_states[chat_id]
        if chat_id in context.user_data: del context.user_data[chat_id]
        return
    key_count = context.user_data[chat_id]['key_count']
    duration = query.data.replace("genkey_duration_", "")
    generated_keys_list = []
    for _ in range(key_count):
        new_key = "MiyamuraSearcher-" + ''.join(random.choices("0123456789", k=5)) 
        expiry = None
        if duration != "lifetime":
            seconds = {
                "1m": 60, "5m": 300, "10m": 600, "1h": 3600,
                "1d": 86400, "3d": 259200, "5d": 432000
            }.get(duration)
            if seconds is not None:
                expiry = (datetime.now() + timedelta(seconds=seconds)).timestamp()
            else:
                await query.edit_message_text(to_small_caps("❌ ɪɴᴠᴀʟɪᴅ ᴅᴜʀᴀᴛɪᴏɴ. ᴘʟᴇᴀsᴇ ᴛʀʏ ᴀɢᴀɪɴ."), parse_mode="Markdown")
                if chat_id in user_states: del user_states[chat_id]
                if chat_id in context.user_data: del context.user_data[chat_id]
                return
        keys_data["keys"][new_key] = expiry
        generated_keys_list.append(new_key)
    save_keys(keys_data)
    if chat_id in user_states: del user_states[chat_id]
    if chat_id in context.user_data: del context.user_data[chat_id]
    keys_formatted_for_display = "\n".join(f"`{key}`" for key in generated_keys_list)
    final_message = (
        to_small_caps("🀀━━━━━━━━━━━━━━━━━━🀀\n") +
        to_small_caps("✅ sᴜᴄᴄᴇssғᴜʟ ɢᴇɴᴇʀᴀᴛᴇᴅ ᴋᴇʏs\n") +
        to_small_caps("ᴍᴏᴅɪ ʙʏ: ᴠᴀɢᴀ ꜱᴇᴀʀᴄʜᴇʀ ʙᴏᴛ\n\n") +
        to_small_caps("*ʜᴇʀᴇ ᴀʀᴇ ᴛʜᴇ ᴋᴇʏs:*\n") +
        f"{keys_formatted_for_display}\n\n" + 
        to_small_caps(f"ᴠᴀʟɪᴅɪᴛʏ: {duration.upper()}\n") +
        to_small_caps("Use /redeem to redeem the key.\n") +
        f"ʙᴏᴛ `@CRESSSSSSS_BOT`\n" +
        to_small_caps("🀀━━━━━━━━━━━━━━━━━━🀀\n") +
        to_small_caps("ɴᴏᴛᴇ: ᴜsᴇ ᴛʜɪs ᴋᴇʏ ᴡɪsᴇʟʏ.\n") +
        to_small_caps("🀀━━━━━━━━━━━━━━━━━━🀀")
    )

    buttons = InlineKeyboardMarkup([
        [InlineKeyboardButton("Redeem Here", url="https://t.me/@CRESSSSSSS_BOT")],
        [
            InlineKeyboardButton("💬 Feedback", url="https://t.me/vagaaa1"),
            InlineKeyboardButton("📢 Channel", url="https://t.me/Bannedulitold")
        ]
    ])

    await query.edit_message_text(
        final_message,
        parse_mode="Markdown",
        reply_markup=buttons
    )
async def redeem(update: Update, context: CallbackContext, entered_key=None):
    if await check_maintenance(update):
        return
        
    chat_id = str(update.effective_chat.id) 
    register_user(chat_id)
    if entered_key is None: 
        if len(context.args) != 1:
            return await update.message.reply_text("⚠️ *Incorrect Usage!* ᴘʟᴇᴀsᴇ ᴜsᴇ: `/redeem <ʏᴏᴜʀ_ᴋᴇʏ>`", parse_mode="Markdown")
        entered_key = context.args[0]
    if chat_id in user_states:
        del user_states[chat_id]
    if entered_key not in keys_data["keys"]:
        return await update.effective_message.reply_text(to_small_caps("😔 Key Not Found! This key might be expired or already used. Please double-check! 🔄"), parse_mode="Markdown")
    expiry = keys_data["keys"][entered_key]
    if expiry is not None and datetime.now().timestamp() > expiry:
        del keys_data["keys"][entered_key]
        save_keys(keys_data)
        return await update.effective_message.reply_text(to_small_caps("😔 Key Expired! This key is no longer valid. ⏰"), parse_mode="Markdown")
    keys_data["user_keys"][chat_id] = expiry
    del keys_data["keys"][entered_key]
    save_keys(keys_data)
    await update.effective_message.reply_text(
        to_small_caps("✅ ᴋᴇʏ ʀᴇᴅᴇᴇᴍᴇᴅ sᴜᴄᴄᴇssғᴜʟʟʏ!\n") +
        to_small_caps("🎉 ᴜsᴇ `/ʜᴇʟᴘ` ᴛᴏ sᴇᴇ ᴛʜᴇ ғᴇᴀᴛᴜʀᴇs\n") +
        to_small_caps("ᴇɴᴊᴏʏʏ."),
        parse_mode="Markdown"
    )
    redeemed_by_name = update.effective_user.full_name
    if not redeemed_by_name:
        redeemed_by_name = update.effective_user.username
    if not redeemed_by_name: redeemed_by_name = str(chat_id) 
    redemption_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if expiry is None:
        expiration_info = "Lifetime"
    else:
        expiration_time_dt = datetime.fromtimestamp(expiry)
        expiration_info = expiration_time_dt.strftime("%Y-%m-%d %H:%M:%S")
    admin_notification_message = (
        to_small_caps("✅ ᴀ ᴋᴇʏ ᴡᴀs sᴜᴄᴄᴇssғᴜʟʟʏ ʀᴇᴅᴇᴇᴍᴇᴅ!\n") +
        to_small_caps(f"ʀᴇᴅᴇᴇᴍᴇᴅ ʙʏ: `{redeemed_by_name}`\n") +
        to_small_caps(f"ᴅᴀᴛᴇ ᴏғ ʀᴇᴅᴇᴍᴘᴛɪᴏɴ: {redemption_date}\n") +
        to_small_caps(f"ᴇxᴘɪʀᴀᴛɪᴏɴ: {expiration_info}\n") +
        to_small_caps(f"ᴜsᴇʀ ɪᴅ: `{chat_id}`")
    )
    await context.bot.send_message(chat_id=ADMIN_ID, text=admin_notification_message, parse_mode="Markdown")
async def delete_user_key(update: Update, context: CallbackContext):
    if update.message.chat_id != ADMIN_ID:
        return await update.message.reply_text("🚫 *Unauthorized Access!* ʏᴏᴜ ᴀʀᴇ ɴᴏᴛ ᴘᴇʀᴍɪᴛᴛᴇᴅ ᴛᴏ ᴜsᴇ ᴛʜɪs ᴄᴏᴍᴍᴀɴᴅ. 🛑", parse_mode="Markdown")
    if len(context.args) != 1:
        return await update.message.reply_text("⚠️ *Incorrect Usage!* ᴘʟᴇᴀsᴇ ᴜsᴇ: `/delete <ᴜsᴇʀ_ɪᴅ>`", parse_mode="Markdown")
    user_id = context.args[0]
    if user_id not in keys_data["user_keys"]:
        return await update.message.reply_text(to_small_caps("❌ User Not Found! The specified user does not have a valid key. 🕵️‍♂️"), parse_mode="Markdown")
    del keys_data["user_keys"][user_id]
    save_keys(keys_data)
    await update.message.reply_text(to_small_caps(f"✅ Key Cleared! The key for user `{user_id}` has been successfully removed. 🗑️"), parse_mode="Markdown")
async def extend_key(update: Update, context: CallbackContext):
    if update.message.chat_id != ADMIN_ID:
        return await update.message.reply_text("🚫 *Unauthorized Access!* ʏᴏᴜ ᴀʀᴇ ɴᴏᴛ ᴘᴇʀᴍɪᴛᴛᴇᴅ ᴛᴏ ᴜsᴇ ᴛʜɪs ᴄᴏᴍᴍᴀɴᴅ. 🛑", parse_mode="Markdown")
    if len(context.args) != 2:
        return await update.message.reply_text("⚠️ *Incorrect Usage!* ᴘʟᴇᴀsᴇ ᴜsᴇ: `/extend <ᴜsᴇʀ_ɪᴅ> <ᴅᴜʀᴀᴛɪᴏɴ>`\n_Example: /extend 123456789 5m_", parse_mode="Markdown")
    user_id, duration = context.args
    if user_id not in keys_data["user_keys"]:
        return await update.message.reply_text(to_small_caps("❌ User Not Found! The specified user does not have a valid key. 🕵️‍♂️"), parse_mode="Markdown")
    if duration not in ["1m", "5m", "1h", "1d", "3d", "7d", "lifetime"]:
        return await update.message.reply_text("⚠️ *Invalid Duration!* ᴘʟᴇᴀsᴇ ᴜsᴇ: `1m, 5m, 1h, 1d, 3d, 7d, lifetime`", parse_mode="Markdown")
    current_expiry = keys_data["user_keys"].get(user_id) 
    now = datetime.now().timestamp()
    if duration == "lifetime":
        new_expiry = None
    else:
        seconds = {"1m": 60, "5m": 300, "1h": 3600, "1d": 86400, "3d": 259200, "7d": 604800}[duration]
        if current_expiry is None: 
            return await update.message.reply_text(to_small_caps("🚫 Cannot Extend! This user already has a lifetime key. ♾️"), parse_mode="Markdown")
        new_expiry = max(current_expiry, now) + seconds
    keys_data["user_keys"][user_id] = new_expiry
    save_keys(keys_data)
    await update.message.reply_text(to_small_caps(f"✅ Key Extended! The key for user `{user_id}` has been successfully extended to `{duration}`. ⏱️"), parse_mode="Markdown")
async def status(update: Update, context: CallbackContext):
    if await check_maintenance(update):
        return
        
    chat_id = str(update.message.chat_id)
    register_user(chat_id)
    if not check_user_access(chat_id):
        return await update.message.reply_text("🚫 *Access Denied!* ʏᴏᴜ ɴᴇᴇᴅ ᴀ ᴠᴀʟɪᴅ ᴋᴇʏ ᴛᴏ ᴄʜᴇᴄᴋ sᴛᴀᴛᴜs. 🔑", parse_mode="Markdown")
    expiry = keys_data["user_keys"].get(chat_id, None)
    if expiry == None:
        return await update.message.reply_text(to_small_caps("✅ Key Status: You have a Lifetime Key! No expiration! 🌟"), parse_mode="Markdown")
    expiration_time = datetime.fromtimestamp(expiry).strftime("%Y-%m-%d %H:%M:%S")
    await update.message.reply_text(to_small_caps(f"⏳ Key Status:\n- Expires On: `{expiration_time}` 🗓️"), parse_mode="Markdown")
async def help_command(update: Update, context: CallbackContext):
    if await check_maintenance(update):
        return
        
    chat_id = str(update.message.chat_id)
    register_user(chat_id)
    if chat_id == str(ADMIN_ID):
        help_text = (
            to_small_caps("👑 Admin Commands:\n") +
            "• `/genkey` - " + to_small_caps("Generate new keys interactively.\n") +
            "• `/delete <user_id>` - " + to_small_caps("Delete a user's key\n") +
            "• `/extend <user_id> <duration>` - " + to_small_caps("Extend a user's key\n") +
            "• `/status` - " + to_small_caps("View your key's expiration status\n") +
            "• `/search` - " + to_small_caps("Initiate a search for a specific domain.\n") +
            "• `/announce` - " + to_small_caps("Sent announcement for users.\n") +
            "• `/removeduplicate` - " + to_small_caps("Remove duplicate user:pass entries from database files and get a list of removed entries.\n") +
            "• `/genlogo <text>` - " + to_small_caps("Generate a logo based on your text.\n") +
            "• `/checklineskeywords` - " + to_small_caps("Check line counts for specific keywords in database files.\n") +
            "• `/setcooldown <min_duration> <max_duration>` - " + to_small_caps("Set a random cooldown range for search command (e.g., `30s 1m`, `1h 2h`, `60 120`).\n") +
            "_ᴜsᴇ ᴛʜᴇsᴇ ᴄᴏᴍᴍᴀɴᴅs ᴡɪsᴇʟʏ!_ ✨"
        )
    else:
        help_text = (
            to_small_caps("🌟 Available Commands:\n") +
            "• `/status` - " + to_small_caps("View the expiration status of your key\n") +
            "• `/search` - " + to_small_caps("Initiate a search for a specific domain.\n") +
            "• `/genlogo <text>` - " + to_small_caps("Generate a logo based on your text.\n") +
            "• `/referral` - " + to_small_caps("👥 Share your referral link to earn points!\n") +
            "_ɴᴇᴇᴅ ᴍᴏʀᴇ ʜᴇʟᴘ? ᴄᴏɴᴛᴀᴄᴛ ᴀɴ ᴀᴅᴍɪɴ! @Otonashiiii_ 🤝"
        )
    await update.message.reply_text(help_text, parse_mode="Markdown")
async def add_referral(inviter_id, new_user, context):
    if await check_maintenance(update):
        return
        
    inviter_id = str(inviter_id)
    if inviter_id not in referrals_data:
        referrals_data[inviter_id] = {"count": 0, "history": []}

    if any(h["user_id"] == str(new_user.id) for h in referrals_data[inviter_id]["history"]):
        return

    referrals_data[inviter_id]["count"] += 1
    referrals_data[inviter_id]["history"].append({
        "user_id": str(new_user.id),
        "username": new_user.username or new_user.full_name
    })
    save_referrals(referrals_data)

    try:
        await context.bot.send_message(
            chat_id=inviter_id,
            text=to_small_caps(f"🎉 Someone new joined using your referral.: {new_user.username or new_user.full_name}\n📊 Total invites: {referrals_data[inviter_id]['count']}")
        )
    except:
        pass

    try:
        await context.bot.send_message(
            chat_id=ADMIN_ID,
            text=to_small_caps(f"📢 Referral Alert!\nInviter: {inviter_id}\nNew User: {new_user.username or new_user.full_name}")
        )
    except:
        pass

    if referrals_data[inviter_id]["count"] >= 5:
        new_key = "Miyamura-" + ''.join(random.choices("0123456789", k=5))
        expiry = (datetime.now() + timedelta(minutes=30)).timestamp()
        keys_data["user_keys"][inviter_id] = expiry
        save_keys(keys_data)

        referrals_data[inviter_id]["count"] = 0 
        save_referrals(referrals_data)

        await context.bot.send_message(
            chat_id=inviter_id,
            text=to_small_caps(f"🏆 Congrats! You've referred 5 users!\n🎁 Reward: 30 minutes key\n🔑 Key activated!")
        )

        await context.bot.send_message(
            chat_id=ADMIN_ID,
            text=to_small_caps(f"✅ Referral reward given to {inviter_id} (30 minutes key).")
        )    
async def start(update: Update, context: CallbackContext):
    if await check_maintenance(update):
        return
        
    chat_id = str(update.message.chat_id)
    register_user(chat_id)
    if chat_id not in all_users:
        all_users.append(chat_id)
        save_all_users(all_users)
    args = context.args
    if args and args[0].startswith("ref"):
        inviter_id = args[0][3:]
        if inviter_id != chat_id:
            await add_referral(inviter_id, update.effective_user, context)
        message = (
            to_small_caps("👋 ᴡᴇʟᴄᴏᴍᴇ ᴛᴏ ᴍɪʏᴀᴍᴜʀᴀ ꜱᴇᴀʀᴄʜᴇʀ ʙᴏᴛ!\n\n") +
            to_small_caps("➤ ᴜsᴇ `/sᴇᴀʀᴄʜ` ᴛᴏ sᴛᴀʀᴛ ᴀ sᴇᴀʀᴄʜ, ᴛʜᴇɴ sᴇɴᴅ ʏᴏᴜʀ ᴋᴇʏᴡᴏʀᴅs.\n\n") +
            to_small_caps("➤ ᴇxᴀᴍᴘʟᴇ ᴋᴇʏᴡᴏʀᴅs:\n") +
            to_small_caps("• 100082.connect.garena.com\n") +
            to_small_caps("• com.garena.gaslite\n") +
            to_small_caps("• authgop.garena.com\n") +
            to_small_caps("• mtacc.mobilelegends.com\n") +
            to_small_caps("• mobilelegends.com\n") +
            to_small_caps("• ᴀɴᴅ ᴍᴏʀᴇ.....\n\n") +
            to_small_caps("➤ ɴᴏᴛᴇ: sᴇᴀʀᴄʜ ᴀ ᴠᴀʟɪᴅ ᴋᴇʏᴡᴏʀᴅs ᴛᴏ ɢᴇᴛ ᴛʜᴇ ʀᴇsᴜʟᴛs.")
        )
        await update.message.reply_photo(photo=photo_url, caption=message, parse_mode="Markdown")

    else:
        photo_url =
        message = (
            to_small_caps("✨ ᴡᴇʟᴄᴏᴍᴇ ᴛᴏ ᴍɪʏᴀᴍᴜʀᴀ ꜱᴇᴀʀᴄʜᴇʀ ʙᴏᴛ! ✨\n\n") +
            to_small_caps("➤ ᴘʀᴇss ᴏɴᴇ ᴏғ ᴛʜᴇ ʙᴜᴛᴛᴏɴs ʙᴇʟᴏᴡ ᴛᴏ ɢᴇᴛ sᴛᴀʀᴛᴇᴅ:\n\n") +
            to_small_caps("➤ ʜᴏᴡ ɪᴛ ᴡᴏʀᴋs:\n") +
            to_small_caps("➤ ɪғ ʏᴏᴜ ʜᴀᴠᴇ ᴀ ᴠᴀʟɪᴅ ᴋᴇʏ, ᴘʀᴇss \"ʀᴇᴅᴇᴇᴍ\" ᴀɴᴅ sᴇɴᴅ ʏᴏᴜʀ ᴋᴇʏ.\n") +
            to_small_caps("➤ ɪғ ʏᴏᴜ ᴅᴏɴ'ᴛ ʜᴀᴠᴇ ᴀ ᴋᴇʏ, ᴘʀᴇss \"ɢᴇᴛ ᴋᴇʏ\" ᴛᴏ ɢᴏ ᴛᴏ ᴛʜᴇ ᴀᴅᴍɪɴ ᴘʀᴏғɪʟᴇ ᴀɴᴅ ʙᴜʏ ᴀ ᴠᴀʟɪᴅ ᴋᴇʏ.\n") +
            to_small_caps("➤ ᴄʟɪᴄᴋ ᴏɴ ᴛʜᴇ ʀᴇꜰᴇʀʀᴀʟ ʟɪɴᴋ ᴀɴᴅ ᴄᴏʟʟᴇᴄᴛ 5 ᴘᴏɪɴᴛꜱ ᴛᴏ ɢᴇᴛ ᴀ 30 ᴍɪɴᴜᴛᴇꜱ ᴋᴇʏ.\n") +
            to_small_caps("➤ ᴜsᴇ `/sᴇᴀʀᴄʜ` ᴛᴏ sᴛᴀʀᴛ ᴀ sᴇᴀʀᴄʜ, ᴛʜᴇɴ sᴇɴᴅ ʏᴏᴜʀ ᴋᴇʏᴡᴏʀᴅs.\n\n") +
            to_small_caps("➤ ᴇxᴀᴍᴘʟᴇ ᴋᴇʏᴡᴏʀᴅs:\n") +
            to_small_caps("• 100082.connect.garena.com\n") +
            to_small_caps("• com.garena.gaslite\n") +
            to_small_caps("• authgop.garena.com\n") +
            to_small_caps("• mtacc.mobilelegends.com\n") +
            to_small_caps("• mobilelegends.com\n") +
            to_small_caps("• ᴀɴᴅ ᴍᴏʀᴇ.....\n\n") +
            to_small_caps("➤ ɴᴏᴛᴇ: sᴇᴀʀᴄʜ ᴀ ᴠᴀʟɪᴅ ᴋᴇʏᴡᴏʀᴅs ᴛᴏ ɢᴇᴛ ᴛʜᴇ ʀᴇsᴜʟᴛs.")
        )
        keyboard = [
            [InlineKeyboardButton("Get a key", url=f"tg://user?id={ADMIN_ID}")],
            [InlineKeyboardButton("Redeem", callback_data="redeem_button")],
            [InlineKeyboardButton("🔗 My Referral Link", callback_data="show_referral_link")],
            [
                InlineKeyboardButton("📢 Channel", url="https://t.me/MiyamuraaOfficial"),
                InlineKeyboardButton("🎯 Bot Feedback", url="https://t.me/miyamurabotfeedbackk"),
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_photo(
            photo=photo_url,
            caption=message,
            reply_markup=reply_markup,
            parse_mode="Markdown"
        )
async def button_callback(update: Update, context: CallbackContext):
    if await check_maintenance(update):
        return
        
    query = update.callback_query
    await query.answer() 
    chat_id = str(query.message.chat_id)
    if query.data == "redeem_button":
        user_states[chat_id] = WAITING_FOR_REDEEM_KEY
        try:
            if query.message.text:
                await query.edit_message_text(
                    to_small_caps("➡️ Send your key:"),
                    parse_mode="Markdown"
                )
            else:
                await query.edit_message_caption(
                    caption=to_small_caps("➡️ Send your key:"),
                    parse_mode="Markdown"
                )
        except Exception as e:
            print(f"Error editing message in redeem_button: {e}")
            await context.bot.send_message(
                chat_id=chat_id,
                text=to_small_caps("➡️ Send your key:"),
                parse_mode="Markdown"
            )
async def search_callback(update: Update, context: CallbackContext):
    if await check_maintenance(update):
        return
        
    query = update.callback_query
    await query.answer()
    chat_id = str(query.message.chat_id)
    if chat_id not in context.user_data or 'domain' not in context.user_data[chat_id]:
        await query.edit_message_text(to_small_caps("❌ Error! Please start your search again with `/search`."), parse_mode="Markdown")
        if chat_id in user_states:
            del user_states[chat_id]
        return
    selected_domain = context.user_data[chat_id]['domain']
    lines_to_send = random.randint(500, 1000)
    keep_url = (query.data == "keep_url_yes")
    if chat_id in user_states:
        del user_states[chat_id]
    if chat_id in context.user_data:
        del context.user_data[chat_id]
    
    asyncio.create_task(_run_search_safe(update, context, selected_domain, lines_to_send, keep_url))
async def handle_message(update: Update, context: CallbackContext):
    if await check_maintenance(update):
        return
        
    chat_id = str(update.message.chat_id)
    if chat_id not in all_users:
        all_users.append(chat_id)
        save_all_users(all_users)
    if chat_id in user_states:
        current_state = user_states[chat_id]
        if current_state == WAITING_FOR_REDEEM_KEY:
            entered_key = update.message.text.strip()
            await redeem(update, context, entered_key=entered_key)
        elif current_state == WAITING_FOR_SEARCH_KEYWORD:
            selected_domain = update.message.text.strip().lower()
            lines_to_send = random.randint(500, 1000)
            keep_url_preference = False
            await update.message.reply_text(to_small_caps(f"🔎 Searching for '{selected_domain}'..."), parse_mode="Markdown")
  
            asyncio.create_task(_run_search_safe(update, context, selected_domain, lines_to_send, keep_url=keep_url_preference))
            
            if chat_id in user_states:
                del user_states[chat_id]
            if chat_id in context.user_data:
                del context.user_data[chat_id]
async def remove_duplicates_command(update: Update, context: CallbackContext):
    if update.message.chat_id != ADMIN_ID:
        return await update.message.reply_text("🚫 *Unauthorized Access!* ʏᴏᴜ ᴀʀᴇ ɴᴏᴛ ᴘᴇʀᴍɪᴛᴛᴇᴅ ᴛᴏ ᴜsᴇ ᴛʜɪs ᴄᴏᴍᴍᴀɴᴅ. 🛑", parse_mode="Markdown")
    await update.message.reply_text(to_small_caps("Cleaning database files for duplicates... This might take a moment! 🧹"), parse_mode="Markdown")
    total_removed = 0
    all_removed_lines = [] 
    for db_file in DATABASE_FILES:
        try:
            with open(db_file, "r", encoding="utf-8", errors="ignore") as f:
                original_lines_raw = f.readlines()
            original_count = len(original_lines_raw)
            seen_user_pass = set() 
            lines_to_keep = []    
            for line_raw in original_lines_raw:
                stripped_line = line_raw.strip()
                processed_user_pass = remove_url_and_keep_user_pass(stripped_line)
                if processed_user_pass: 
                    if processed_user_pass not in seen_user_pass:
                        seen_user_pass.add(processed_user_pass)
                        lines_to_keep.append(stripped_line) 
                    else:
                        all_removed_lines.append(stripped_line) 
                else: 
                    if stripped_line not in seen_user_pass: 
                        seen_user_pass.add(stripped_line) 
                        lines_to_keep.append(stripped_line)
                    else:
                        all_removed_lines.append(stripped_line) 
            with open(db_file, "w", encoding="utf-8") as f:
                for line in lines_to_keep:
                    f.write(line + "\n")
            removed_from_file_count = original_count - len(lines_to_keep)
            total_removed += removed_from_file_count
            await update.message.reply_text(to_small_caps(f"✅ Cleaned `{db_file}`: Removed {removed_from_file_count} duplicates."), parse_mode="Markdown")
        except FileNotFoundError:
            await update.message.reply_text(to_small_caps(f"⚠️ Warning: Database file `{db_file}` not found. Skipping."), parse_mode="Markdown")
        except Exception as e:
            await update.message.reply_text(to_small_caps(f"❌ Error cleaning `{db_file}`: {str(e)}"), parse_mode="Markdown")
    await update.message.reply_text(to_small_caps(f"✨ Duplicate removal complete! Total duplicates removed across all files: {total_removed}."), parse_mode="Markdown")
    if all_removed_lines:
        removed_filename = "removed_duplicates.txt"
        try:
            with open(removed_filename, "w", encoding="utf-8", errors="ignore") as f:
                f.writelines("\n".join(all_removed_lines))
            with open(removed_filename, "rb") as f:
                await update.message.reply_document(
                    document=InputFile(f, filename=removed_filename),
                    caption=to_small_caps(f"🗑️ Here's a list of {len(all_removed_lines)} lines that were removed as duplicates."),
                    parse_mode="Markdown"
                )
        except Exception as e:
            await update.message.reply_text(to_small_caps(f"🚨 Error sending removed duplicates file: {str(e)}"), parse_mode="Markdown")
        finally:
            if os.path.exists(removed_filename):
                os.remove(removed_filename) 
async def gen_logo_command(update: Update, context: CallbackContext):
    if await check_maintenance(update):
        return
        
    user = update.effective_user
    chat_id = str(update.effective_chat.id) 
    if not check_user_access(chat_id):
        return await update.message.reply_text(to_small_caps("🚫 You can't use this command. Get a valid key first from admin."), parse_mode="Markdown")
    if not context.args:
        await update.message.reply_text(to_small_caps("ℹ️ ᴜsᴀɢᴇ: `/genlogo ʏᴏᴜʀ ᴛᴇxᴛ ʜᴇʀᴇ`"), parse_mode="Markdown")
        return
    prompt = " ".join(context.args).strip()
    admin_notification_lines = []
    admin_notification_lines.append(to_small_caps("╔════════════════════════════╗"))
    admin_notification_lines.append(to_small_caps("║ 🖼️ ʟᴏɢᴏ ɢᴇɴᴇʀᴀᴛɪᴏɴ ᴀʟᴇʀᴛ"))
    admin_notification_lines.append(to_small_caps("╠════════════════════════════╣"))
    admin_notification_lines.append(f"║ 👤 ɴᴀᴍᴇ: `{user.first_name} {user.last_name or ''}`")
    admin_notification_lines.append(f"║ 🆔 ɪᴅ: `{user.id}`")
    admin_notification_lines.append(f"║ 💬 ᴜsᴇʀɴᴀᴍᴇ: `@{user.username or 'ɴ/ᴀ'}`")
    admin_notification_lines.append(to_small_caps("╠────────────────────────────╣"))
    admin_notification_lines.append(to_small_caps("║ 📝 ᴘʀᴏᴍᴘᴛ:"))
    for chunk in prompt.split('\n'):
        admin_notification_lines.append(to_small_caps(f"║ {chunk}"))
    admin_notification_lines.append(to_small_caps("╚════════════════════════════╝"))

    try:
        await context.bot.send_message(
            chat_id=ADMIN_ID,
            text="\n".join(admin_notification_lines),
            parse_mode="Markdown"
        )
    except Exception as e:
        print(f"Error sending admin notification for /genlogo: {e}")
    progress_message = await update.message.reply_text(to_small_caps("🎨 ɢᴇɴᴇʀᴀᴛɪɴɢ ʏᴏᴜʀ ʟᴏɢᴏ...\n\n[                    ] 0%"), parse_mode="Markdown")
    try:
        encoded_prompt = requests.utils.quote(prompt)
        image_url = f"https://image.pollinations.ai/prompt/{encoded_prompt}"
        def fetch_image_blocking():
            r = requests.get(image_url)
            r.raise_for_status()
            return r.content
        def process_image_blocking(image_bytes):
            image = Image.open(BytesIO(image_bytes)).convert("RGBA")
            width, height = image.size
            cropped_image = image.crop((0, 0, width, height - 80)) 
            output = BytesIO()
            cropped_image.save(output, format="PNG")
            output.seek(0)
            return output
        async def update_progress(progress_msg, duration=10, steps=20): 
            for i in range(steps + 1):
                percent = int(i * 100 / steps)
                bars = '█' * i + ' ' * (steps - i)
                spinner = ['-', '\\', '|', '/'][i % 4]
                text = to_small_caps(f"🎨 ɢᴇɴᴇʀᴀᴛɪɴɢ ʏᴏᴜʀ ʟᴏɢᴏ...\n\n[{bars}] {percent}% {spinner}")
                try:
                    await progress_msg.edit_text(text, parse_mode="Markdown")
                except Exception as edit_e:
                    if "Message to edit not found" not in str(edit_e):
                        print(f"Error editing progress message: {edit_e}")
                await asyncio.sleep(duration / steps)
        progress_task = asyncio.create_task(update_progress(progress_message))
        image_bytes = await asyncio.to_thread(fetch_image_blocking)
        output_image_bytesio = await asyncio.to_thread(process_image_blocking, image_bytes)
        if not progress_task.done():
            progress_task.cancel()
            try:
                await progress_task 
            except asyncio.CancelledError:
                pass
        await context.bot.send_chat_action(chat_id=chat_id, action=ChatAction.UPLOAD_PHOTO)
        await progress_message.edit_text(to_small_caps(f"✅ ʟᴏɢᴏ ɢᴇɴᴇʀᴀᴛᴇᴅ ғᴏʀ: {prompt}"), parse_mode="Markdown")
        await update.message.reply_photo(photo=InputFile(output_image_bytesio, filename="logo.png"), caption=to_small_caps(f"✅ ʟᴏɢᴏ ғᴏʀ: {prompt}"), parse_mode="Markdown")
    except requests.exceptions.RequestException as req_e:
        await progress_message.edit_text(to_small_caps(f"❌ ɴᴇᴛᴡᴏʀᴋ ᴇʀʀᴏʀ ᴅᴜʀɪɴɢ ʟᴏɢᴏ ɢᴇɴᴇʀᴀᴛɪᴏɴ: {req_e}"), parse_mode="Markdown")
    except Image.UnidentifiedImageError:
        await progress_message.edit_text(to_small_caps("❌ ғᴀɪʟᴇᴅ ᴛᴏ ɢᴇɴᴇʀᴀᴛᴇ ʟᴏɢᴏ. ᴛʜᴇ ᴀɪ ᴍɪɢʜᴛ ʜᴀᴠᴇ ʀᴇᴛᴜʀɴᴇᴅ ᴀɴ ɪɴᴠᴀʟɪᴅ ɪᴍᴀɢᴇ. ᴛʀʏ ᴀ ᴅɪғғᴇʀᴇɴᴛ ᴘʀᴏᴍᴘᴛ."), parse_mode="Markdown")
    except Exception as e:
        await progress_message.edit_text(to_small_caps(f"❌ ᴀɴ ᴜɴᴇxᴘᴇᴄᴛᴇᴅ ᴇʀʀᴏʀ ᴏᴄᴄᴜʀʀᴇᴅ: {e}"), parse_mode="Markdown")
async def check_lines_keywords_command(update: Update, context: CallbackContext):
    if await check_maintenance(update):
        return
        
    chat_id = str(update.message.chat_id)
    if not check_user_access(chat_id):
        return await update.message.reply_text(to_small_caps("🚫 You can't use this command. Get a valid key first from admin."), parse_mode="Markdown")
    processing_msg = await update.message.reply_text(to_small_caps("ᴄᴏᴜɴᴛɪɴɢ ʀᴇᴍᴀɪɴɪɴɢ ʟɪɴᴇs ғᴏʀ ᴋᴇʏᴡᴏʀᴅs... ⏳"), parse_mode="Markdown")
    keyword_counts = {keyword.lower(): 0 for keyword in CHECK_KEYWORDS} 
    try:
        try:
            with open(USED_ACCOUNTS_FILE, "r", encoding="utf-8", errors="ignore") as f:
                used_accounts = set(f.read().splitlines())
        except FileNotFoundError:
            used_accounts = set() 
        except Exception as e:
            print(f"Error loading used accounts file for check_lines_keywords: {e}")
            used_accounts = set() 
        for db_file in DATABASE_FILES:
            try:
                with open(db_file, "r", encoding="utf-8", errors="ignore") as f:
                    for line in f:
                        stripped_line = line.strip()
                        if stripped_line not in used_accounts:
                            line_lower = stripped_line.lower()
                            for keyword in CHECK_KEYWORDS:
                                if keyword.lower() in line_lower: 
                                    keyword_counts[keyword.lower()] += 1
            except FileNotFoundError:
                print(f"Warning: Database file not found: {db_file}")
            except Exception as e:
                print(f"Error reading database file {db_file}: {e}")
    finally:
        try:
            await processing_msg.delete()
        except Exception as delete_e:
            print(f"Error deleting processing message: {delete_e}")
    output_lines = [to_small_caps("ᴅᴀᴛᴀʙᴀsᴇ ʟɪɴᴇs sᴛᴀᴛᴜs (ᴜɴᴜsᴇᴅ)")]
    for keyword in CHECK_KEYWORDS:
        output_lines.append(to_small_caps(f"{keyword.capitalize()} = {keyword_counts[keyword.lower()]}"))
    final_message = "\n".join(output_lines)
    await update.message.reply_text(final_message, parse_mode="Markdown")
def parse_duration(duration_str):
    duration_str = duration_str.lower()
    if duration_str.endswith('s'):
        try:
            return float(duration_str[:-1])
        except ValueError:
            return None
    elif duration_str.endswith('m'):
        try:
            return float(duration_str[:-1]) * 60
        except ValueError:
            return None
    elif duration_str.endswith('h'):
        try:
            return float(duration_str[:-1]) * 3600
        except ValueError:
            return None
    elif duration_str.endswith('d'):
        try:
            return float(duration_str[:-1]) * 86400
        except ValueError:
            return None
    else: 
        try:
            return float(duration_str)
        except ValueError:
            return None 
async def set_cooldown_command(update: Update, context: CallbackContext):
    chat_id = str(update.message.chat_id)
    if chat_id != str(ADMIN_ID):
        return await update.message.reply_text(to_small_caps("🚫 Unauthorized Access! You are not permitted to set cooldowns. 🛑"), parse_mode="Markdown")
    if not context.args or len(context.args) not in [1, 2]:
        return await update.message.reply_text(to_small_caps("⚠️ Incorrect Usage! Please use:\n`/setcooldown <duration>"), parse_mode="Markdown")
    min_duration_str = context.args[0]
    min_seconds = parse_duration(min_duration_str)
    if min_seconds is None:
        return await update.message.reply_text(to_small_caps("❌ Invalid Minimum Duration Format! Please use formats like `30s`, `5m`, `1h`, `1d`, or a raw number in seconds."), parse_mode="Markdown")
    max_seconds = min_seconds 
    if len(context.args) == 2:
        max_duration_str = context.args[1]
        max_seconds = parse_duration(max_duration_str)
        if max_seconds is None:
            return await update.message.reply_text(to_small_caps("❌ Invalid Maximum Duration Format! Please use formats like `30s`, `5m`, `1h`, `1d`, or a raw number in seconds."), parse_mode="Markdown")
        if min_seconds > max_seconds:
            return await update.message.reply_text(to_small_caps("❌ Error: Minimum duration cannot be greater than maximum duration."), parse_mode="Markdown")
    global keys_data
    keys_data["search_cooldown_seconds"] = {"min": min_seconds, "max": max_seconds}
    save_keys(keys_data)
    if min_seconds == max_seconds:
        await update.message.reply_text(to_small_caps(f"✅ Search cooldown set to fixed {min_duration_str} ({int(min_seconds)} seconds)."), parse_mode="Markdown")
    else:
        await update.message.reply_text(to_small_caps(f"✅ Search cooldown set to random between {min_duration_str} and {max_duration_str} (between {int(min_seconds)} and {int(max_seconds)} seconds)."), parse_mode="Markdown")
async def referral_command(update: Update, context: CallbackContext):
    if await check_maintenance(update):
        return
        
    chat_id = str(update.effective_chat.id)
    register_user(chat_id)
    bot_username = (await context.bot.get_me()).username
    link = f"https://t.me/{bot_username}?start=ref{chat_id}"

    count = referrals_data.get(chat_id, {}).get("count", 0)
    history = referrals_data.get(chat_id, {}).get("history", [])

    history_text = "\n".join(
        [f"- {h['username']} ({h['user_id']})" for h in history[-5:]]
    ) or "No invites yet."

    message = (
        f"🎁 *Referral Program*\n"
        f"╰ Invite friends, earn rewards!\n\n"
        f"🔗 *Referral Link:* `{link}`\n\n"
        f"👥 Share your referral link to earn points!\n"
        f"💠 *5 points = 30 minutes access*\n"
        f"👥 *Total referrals:* {count}\n"
        f"💰 *Total earned:*\n"
        f"{history_text}"
    )

    share_text = f"{link}\nJoin now and earn together with me!"
    share_url = f"https://t.me/share/url?url={share_text.replace(' ', '%20')}"

    keyboard = [
        [InlineKeyboardButton("📤 Share Referral Link", url=share_url)]
    ]

    await update.message.reply_photo(
        photo=
        caption=message,
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )
async def show_referral_link_callback(update: Update, context: CallbackContext):
    query = update.callback_query
    await query.answer()

    chat_id = str(update.effective_chat.id)
    bot_username = (await context.bot.get_me()).username
    referral_link = f"https://t.me/{bot_username}?start=ref{chat_id}"
    
    count = referrals_data.get(chat_id, {}).get("count", 0)
    history = referrals_data.get(chat_id, {}).get("history", [])

    history_text = "\n".join(
        [f"- {h['username']} ({h['user_id']})" for h in history[-5:]]
    ) or "No invites yet."

    message = (
        f"🎁 *Referral Program*\n"
        f"╰ Invite friends, earn rewards!\n\n"
        f"🔗 *Here's your referral link:* `{referral_link}`\n\n"
        f"👥 *Share your referral link to earn points!*\n"
        f"💠 *5 points = 30 minutes access*\n"
        f"👥 *Total referrals:* {count}\n"
        f"💰 *Total earned:*\n"
        f"{history_text}"
    )

    share_text = f"{referral_link}\nJoin now and earn together with me!"
    share_url = f"https://t.me/share/url?url={share_text.replace(' ', '%20')}"

    keyboard = [[InlineKeyboardButton("📤 Share Referral Link", url=share_url)]]

    await query.edit_message_caption(
        caption=message,
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )
async def feedback_button_handler(update: Update, context: CallbackContext):
    if await check_maintenance(update):
        return
        
    query = update.callback_query
    user_id = query.from_user.id
    feedback_users.add(user_id)

    await query.answer()
    await query.message.reply_text(
        "💬 Send your /feedback <message> or photo, video, or any file.\n"
        "This will be sent directly to the admin."
    )

async def feedback_message_handler(update: Update, context: CallbackContext):
    if await check_maintenance(update):
        return
        
    user_id = update.message.from_user.id
    if user_id in feedback_users or user_id in conversation_map:
        user_name = update.message.from_user.full_name
        msg = update.message

        if user_id not in conversation_map:
            info_msg = await context.bot.send_message(
                chat_id=ADMIN_ID,
                text=f"📩 *New Feedback Received!*\n\n"
                     f"👤 From: [{user_name}](tg://user?id={user_id})\n"
                     f"🆔 ID: `{user_id}`",
                parse_mode="Markdown"
            )

            forwarded = await msg.forward(chat_id=ADMIN_ID)
            conversation_map[user_id] = forwarded.message_id
            conversation_map[forwarded.message_id] = user_id
            feedback_users.remove(user_id)

            await msg.reply_text("✅ Your feedback has been sent to the admin. Thank you!")

        else:
            forwarded = await msg.forward(chat_id=ADMIN_ID)

            conversation_map[forwarded.message_id] = user_id

            await msg.reply_text("✅ Sent to admin.")

async def admin_reply_handler(update: Update, context: CallbackContext):
    if update.message.chat_id == ADMIN_ID and update.message.reply_to_message:
        replied_msg_id = update.message.reply_to_message.message_id
        if replied_msg_id in conversation_map:
            user_id = conversation_map[replied_msg_id]

            try:
                await update.message.copy(chat_id=user_id)
            except Exception as e:
                await update.message.reply_text(f"❌ Failed to send reply: {e}")

async def user_reply_handler(update: Update, context: CallbackContext):
    if await check_maintenance(update):
        return
        
    user_id = update.message.from_user.id
    if user_id in conversation_map:
        try:
            await update.message.forward(chat_id=ADMIN_ID)
        except Exception as e:
            print(f"Failed to forward user reply: {e}")

async def announce_command(update: Update, context: CallbackContext):
    chat_id = str(update.message.chat_id)
    if chat_id != str(ADMIN_ID):
        return await update.message.reply_text(
            "🚫 *Unauthorized Access!* Only the admin can send announcements.",
            parse_mode="Markdown"
        )

    if not context.args and not update.message.reply_to_message:
        return await update.message.reply_text(
            "⚠️ Usage:\n`/announce <message>`\n\n"
            "Or reply to a photo/video/sticker/file/gif with:\n`/announce <caption>`",
            parse_mode="Markdown"
        )

    caption = " ".join(context.args) if context.args else ""
    user_list = all_users
    total_users = len(user_list)

    if total_users == 0:
        return await update.message.reply_text(
            to_small_caps("❌ No users found."),
            parse_mode="Markdown"
        )

    progress_msg = await update.message.reply_text(
        to_small_caps(f"📢 Sending announcement to {total_users} users...\nProgress: 0/{total_users}"),
        parse_mode="Markdown"
    )

    sent_count = 0
    failed_count = 0

    feedback_markup = InlineKeyboardMarkup([
        [InlineKeyboardButton("💬 Send Feedback", callback_data="send_feedback")]
    ])

    for idx, user_id in enumerate(user_list, start=1):
        try:
            if update.message.reply_to_message:
                reply_msg = update.message.reply_to_message

                if reply_msg.photo:
                    await context.bot.send_photo(chat_id=user_id, photo=reply_msg.photo[-1].file_id, caption=caption, parse_mode="Markdown", reply_markup=feedback_markup)
                elif reply_msg.video:
                    await context.bot.send_video(chat_id=user_id, video=reply_msg.video.file_id, caption=caption, parse_mode="Markdown", reply_markup=feedback_markup)
                elif reply_msg.animation:
                    await context.bot.send_animation(chat_id=user_id, animation=reply_msg.animation.file_id, caption=caption, parse_mode="Markdown", reply_markup=feedback_markup)
                elif reply_msg.sticker:
                    await context.bot.send_sticker(chat_id=user_id, sticker=reply_msg.sticker.file_id)
                elif reply_msg.document:
                    await context.bot.send_document(chat_id=user_id, document=reply_msg.document.file_id, caption=caption, parse_mode="Markdown", reply_markup=feedback_markup)
                elif reply_msg.audio:
                    await context.bot.send_audio(chat_id=user_id, audio=reply_msg.audio.file_id, caption=caption, parse_mode="Markdown", reply_markup=feedback_markup)
                elif reply_msg.voice:
                    await context.bot.send_voice(chat_id=user_id, voice=reply_msg.voice.file_id, caption=caption, parse_mode="Markdown", reply_markup=feedback_markup)
                else:
                    await context.bot.send_message(chat_id=user_id, text=caption or "📢 ᴀɴɴᴏᴜɴᴄᴇᴍᴇɴᴛ", parse_mode="Markdown", reply_markup=feedback_markup)
            else:
                await context.bot.send_message(
                    chat_id=user_id,
                    text=(f"📢 ᴀɴɴᴏᴜɴᴄᴇᴍᴇɴᴛ 📢\n\n{caption}"),
                    parse_mode="Markdown",
                    reply_markup=feedback_markup
                )
            sent_count += 1
        except Exception as e:
            print(f"Failed to send announcement to {user_id}: {e}")
            failed_count += 1

        progress_bar = "█" * int((idx / total_users) * 20) + "░" * (20 - int((idx / total_users) * 20))
        try:
            await progress_msg.edit_text(
                to_small_caps(
                    f"📢 Sending announcement...\n[{progress_bar}] {idx}/{total_users} ({int((idx / total_users) * 100)}%)\n"
                    f"✅ Sent: {sent_count} | ❌ Failed: {failed_count}"
                ),
                parse_mode="Markdown"
            )
        except Exception as edit_e:
            print(f"Progress update failed: {edit_e}")

    await progress_msg.edit_text(
        to_small_caps(f"✅ Announcement complete!\n📤 Sent: {sent_count}\n❌ Failed: {failed_count}"),
        parse_mode="Markdown"
    )
async def reply_command(update: Update, context: CallbackContext):
    chat_id = str(update.message.chat_id)
    if chat_id != str(ADMIN_ID):
        return await update.message.reply_text(
            "🚫 *Unauthorized Access!* Only the admin can reply to feedback.",
            parse_mode="Markdown"
        )

    if len(context.args) < 2 and not update.message.reply_to_message:
        return await update.message.reply_text(
            "⚠️ Usage:\n`/reply <user_id> <message>`\n\n"
            "Or reply to a media with:\n`/reply <user_id> <caption>`",
            parse_mode="Markdown"
        )

    try:
        target_user_id = int(context.args[0]) if context.args else None
        message_text = " ".join(context.args[1:]) if len(context.args) > 1 else ""

        if update.message.reply_to_message:
            reply_msg = update.message.reply_to_message

            if reply_msg.photo:
                await context.bot.send_photo(chat_id=target_user_id, photo=reply_msg.photo[-1].file_id, caption=message_text or None, parse_mode="Markdown")
            elif reply_msg.video:
                await context.bot.send_video(chat_id=target_user_id, video=reply_msg.video.file_id, caption=message_text or None, parse_mode="Markdown")
            elif reply_msg.animation:
                await context.bot.send_animation(chat_id=target_user_id, animation=reply_msg.animation.file_id, caption=message_text or None, parse_mode="Markdown")
            elif reply_msg.sticker:
                await context.bot.send_sticker(chat_id=target_user_id, sticker=reply_msg.sticker.file_id)
            elif reply_msg.document:
                await context.bot.send_document(chat_id=target_user_id, document=reply_msg.document.file_id, caption=message_text or None, parse_mode="Markdown")
            elif reply_msg.audio:
                await context.bot.send_audio(chat_id=target_user_id, audio=reply_msg.audio.file_id, caption=message_text or None, parse_mode="Markdown")
            elif reply_msg.voice:
                await context.bot.send_voice(chat_id=target_user_id, voice=reply_msg.voice.file_id, caption=message_text or None, parse_mode="Markdown")
            else:
                await context.bot.send_message(chat_id=target_user_id, text=message_text, parse_mode="Markdown")
        else:
            await context.bot.send_message(chat_id=target_user_id, text=message_text, parse_mode="Markdown")

        await update.message.reply_text(f"✅ Reply sent to user `{target_user_id}`", parse_mode="Markdown")

    except Exception as e:
        await update.message.reply_text(f"❌ Failed to send reply: {e}")    
async def forward_feedback(update: Update, context: CallbackContext, text=None, message=None):
    user = update.message.from_user
    user_info = f"📝 *Feedback from* [{user.first_name}](tg://user?id={user.id}) (`{user.id}`):\n\n"

    if text:
        await context.bot.send_message(
            chat_id=ADMIN_ID,
            text=user_info + text,
            parse_mode="Markdown"
        )
    elif message:
        await message.forward(chat_id=ADMIN_ID)
        await context.bot.send_message(
            chat_id=ADMIN_ID,
            text=f"ℹ️ From: [{user.first_name}](tg://user?id={user.id}) (`{user.id}`)",
            parse_mode="Markdown"
        )
async def feedback_command(update: Update, context: CallbackContext):
    feedback_text = " ".join(context.args) if context.args else ""

    if not feedback_text and not update.message.reply_to_message:
        return await update.message.reply_text(
            "✍️ Type your feedback after /feedback or reply with media/text."
        )

    if feedback_text:
        await forward_feedback(update, context, feedback_text)
        await update.message.reply_text("✅ Feedback sent to admin!")
    elif update.message.reply_to_message:
        await forward_feedback(update, context, None, update.message.reply_to_message)
        await update.message.reply_text("✅ Feedback (media) sent to admin!")
async def handle_feedback_message(update: Update, context: CallbackContext):
    if update.message.text and update.message.text.startswith("/"):
        return
    if update.message.text:
        await forward_feedback(update, context, update.message.text)
    else:
        await forward_feedback(update, context, None, update.message)
    await update.message.reply_text("⚠️ Sent Alert!")  
async def check_maintenance(update: Update):
    """Check if maintenance mode is active for non-admins."""
    global MAINTENANCE_MODE
    try:
        user_id = str(update.effective_chat.id)
    except:
        user_id = None

    if MAINTENANCE_MODE and user_id != str(ADMIN_ID):
        try:
            await update.message.reply_text(MAINTENANCE_MESSAGE)
        except:
            try:
                await update.callback_query.message.reply_text(MAINTENANCE_MESSAGE)
            except:
                pass
        return True
    return False

async def maintenance_command(update: Update, context: CallbackContext):
    global MAINTENANCE_MODE
    chat_id = str(update.message.chat_id)

    if chat_id != str(ADMIN_ID):
        return await update.message.reply_text("🚫 Unauthorized Access!", parse_mode="Markdown")
    
    if not context.args:
        return await update.message.reply_text(
            f"🛠️ Maintenance mode is currently {'ON' if MAINTENANCE_MODE else 'OFF'}.\n"
            f"Use `/maintenance on` or `/maintenance off`",
            parse_mode="Markdown"
        )
    
    option = context.args[0].lower()
    if option in ["on", "true", "enable"]:
        MAINTENANCE_MODE = True
        await update.message.reply_text("✅ Maintenance mode is now ON. All non-admin users will see the maintenance notice.")
    elif option in ["off", "false", "disable"]:
        MAINTENANCE_MODE = False
        await update.message.reply_text("✅ Maintenance mode is now OFF. Bot is back to normal operation.")
    else:
        await update.message.reply_text("⚠️ Invalid option! Use `/maintenance on` or `/maintenance off`", parse_mode="Markdown")    
def main():
    app = Application.builder().token(TOKEN).build()

    # ===== Command Handlers =====
    app.add_handler(CommandHandler("search", search_command))
    app.add_handler(CommandHandler("genkey", generate_key))
    app.add_handler(CommandHandler("redeem", redeem))
    app.add_handler(CommandHandler("delete", delete_user_key))
    app.add_handler(CommandHandler("extend", extend_key))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("referral", referral_command))
    app.add_handler(CommandHandler("removeduplicate", remove_duplicates_command))
    app.add_handler(CommandHandler("genlogo", gen_logo_command))
    app.add_handler(CommandHandler("checklineskeywords", check_lines_keywords_command))
    app.add_handler(CommandHandler("setcooldown", set_cooldown_command))
    app.add_handler(CommandHandler("announce", announce_command))
    app.add_handler(CommandHandler("maintenance", maintenance_command))
    app.add_handler(CommandHandler("reply", reply_command))
    app.add_handler(CommandHandler("feedback", feedback_command))

    # ===== CallbackQuery Handlers =====
    app.add_handler(CallbackQueryHandler(show_referral_link_callback, pattern="show_referral_link"))
    app.add_handler(CallbackQueryHandler(button_callback, pattern="redeem_button"))
    app.add_handler(CallbackQueryHandler(search_callback, pattern="^keep_url_(yes|no)$"))
    app.add_handler(CallbackQueryHandler(genkey_count_callback, pattern="^genkey_count_"))
    app.add_handler(CallbackQueryHandler(genkey_duration_callback, pattern="^genkey_duration_"))
    
    # ===== Generic Message Handler =====
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    app.add_handler(MessageHandler(filters.ALL & ~filters.COMMAND, handle_feedback_message))

    # ===== Feedback System =====
    app.add_handler(CallbackQueryHandler(feedback_button_handler, pattern="^send_feedback$"))

    # ===== Feedback messages from users =====
    app.add_handler(MessageHandler(
        (filters.ALL & ~filters.COMMAND) & ~filters.Chat(ADMIN_ID),
        feedback_message_handler
    ))

    # ===== Replies from admin sa feedback =====
    app.add_handler(MessageHandler(
        filters.REPLY & filters.Chat(ADMIN_ID),
        admin_reply_handler
    ))

    # ===== Replies from users back to admin =====
    app.add_handler(MessageHandler(
        (filters.ALL & ~filters.COMMAND) & ~filters.Chat(ADMIN_ID),
        user_reply_handler
    ))

    print("🤖 Bot is running...")
    app.run_polling()
if __name__ == "__main__":
    main()