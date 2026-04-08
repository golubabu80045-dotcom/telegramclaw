#!/usr/bin/env python3
"""
Smart Hindi/English Chatbot for Telegram
Features: Multi-language, Auto-reply, Conversation memory, Menu buttons
24/7 running on Railway (free tier)
"""

import os
import json
import re
import random
import logging
from datetime import datetime
from typing import Optional

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    CallbackQueryHandler, ContextTypes, filters, ConversationHandler
)

# ============ CONFIG ============
BOT_TOKEN = os.environ.get("BOT_TOKEN", "8784846127:AAG2qTwAgN3BvpgV4hKdfR99ocoJFm_Kuxw")

# ============ LOGGING ============
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ============ STATES ============
(
    AWAIT_NAME, AWAIT_EMAIL, AWAIT_FEEDBACK,
    AWAIT_QUESTION, AWAIT_REVIEW
) = range(5)

# ============ USER DATA (SQLite-like JSON store) ============
DATA_FILE = "./user_data.json"

def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE) as f:
            return json.load(f)
    return {}

def save_data(data):
    with open(DATA_FILE, 'w') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def get_user(user_id: int) -> dict:
    data = load_data()
    if str(user_id) not in data:
        data[str(user_id)] = {
            "name": None,
            "language": "hi",  # default Hindi
            "step": None,
            "history": [],
            "created_at": datetime.now().isoformat(),
        }
        save_data(data)
    return data[str(user_id)]

def update_user(user_id: int, **kwargs):
    data = load_data()
    uid = str(user_id)
    if uid not in data:
        get_user(user_id)
    data[uid].update(kwargs)
    save_data(data)

# ============ LANGUAGE DETECTION ============
def detect_language(text: str) -> str:
    """Simple Hindi/English detection based on Hindi character range"""
    hindi_chars = re.findall(r'[\u0900-\u097F]', text)
    if len(hindi_chars) > len(text) * 0.3:
        return "hi"
    return "en"

# ============ SMART REPLIES ============
GREETINGS_HI = [
    "नमस्ते! 🙏 कैसे हैं आप?",
    "हेलो! 👋 क्या मैं आपकी मदद कर सकता हूँ?",
    "जय हिंद! 🙏 आज मैं आपके लिए क्या करूं?",
]
GREETINGS_EN = [
    "Hey! 👋 How are you doing?",
    "Hi there! 🙏 What can I help you with today?",
    "Hello! 😊 How can I assist you?",
]

CAPABILITIES_HI = """
🎯 *मैं ये कर सकता हूँ:*

🔹 बातचीत — Hindi और English दोनों में
🔹 जानकारी देना — सवाल पूछो
🔹 मदद — किसी भी topic पर
🔹 याद रखना — तुम्हारी पिछली बातें
🔹 मज़ाक — थोड़ी हल्की-फुल्की

बस पूछो! 😊
"""

CAPABILITIES_EN = """
🎯 *Here's what I can do:*

🔹 Chat — in Hindi and English
🔹 Answer questions — ask me anything
🔹 Help — with any topic
🔹 Memory — I remember our conversation
🔹 Humor — light and fun

Just ask! 😊
"""

FAQ_HI = {
    r"क्या|कौन|कहाँ|कैसे|कब": "बताओ क्या पूछना है — जवाब दूंगा! 😊",
    r"मदद|help": "तुम मुझसे कुछ भी पूछ सकते हो! मैं जानकारी दे सकता हूँ, मदद कर सकता हूँ।",
    r"धन्यवाद|thanks": "कोई बात नहीं! 🙏 और कुछ पूछना हो तो बताना।",
    r"नमस्ते|हेलो|hi|hello": None,  # handled by greeting
    r"bye|जाऊं|बाय": "अच्छा जा रहे हो! फिर मिलेंगे 👋।闲",
}

FAQ_EN = {
    r"what|who|where|when|how": "Ask me anything! I'll do my best to answer 😊",
    r"help": "I'm here to help! Just tell me what you need.",
    r"thanks|thank you": "You're welcome! 🙏 Feel free to ask more.",
    r"hi|hello|hey": None,  # handled by greeting
    r"bye|goodbye|see ya": "See you later! 👋 Take care!",
}

SMART_REPLIES_HI = {
    "बुरा": "कोई बात नहीं! आज शाम को फोन करना — मैं हूं ना 😊",
    "भूख": "खाना खाओ! 🍕 क्या खाना है?",
    "थका": "आराम करो! 💤 कल फिर शुरू करना।",
    "खुश": "अच्छा लगा! 😊 और क्या हुआ?",
    "परेशान": "बताओ क्या हुआ — साथ हूं मैं। 🤝",
}

SMART_REPLIES_EN = {
    "tired": "Rest up! 💤 Tomorrow's a new day.",
    "hungry": "Go eat something! 🍕 Your body needs fuel.",
    "happy": "That's awesome! 😊 What's making you happy?",
    "sad": "I'm here for you. 🤝 What's going on?",
    "bored": "Tell me something interesting — let's talk! 💬",
}

# ============ KEYBOARDS ============
def main_menukeyboard(lang: str = "hi"):
    if lang == "hi":
        keyboard = [
            [InlineKeyboardButton("🙏 नमस्ते", callback_data="menu_greet")],
            [InlineKeyboardButton("❓ पूछो", callback_data="menu_ask")],
            [InlineKeyboardButton("📝 Feedback", callback_data="menu_feedback")],
            [InlineKeyboardButton("🌐 Language", callback_data="menu_lang")],
            [InlineKeyboardButton("ℹ️ About", callback_data="menu_about")],
        ]
    else:
        keyboard = [
            [InlineKeyboardButton("🙏 Greet Me", callback_data="menu_greet")],
            [InlineKeyboardButton("❓ Ask Me Anything", callback_data="menu_ask")],
            [InlineKeyboardButton("📝 Give Feedback", callback_data="menu_feedback")],
            [InlineKeyboardButton("🌐 भाषा / Language", callback_data="menu_lang")],
            [InlineKeyboardButton("ℹ️ About", callback_data="menu_about")],
        ]
    return InlineKeyboardMarkup(keyboard)

def language_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🇮🇳 हिंदी", callback_data="lang_hi")],
        [InlineKeyboardButton("🇬🇧 English", callback_data="lang_en")],
    ])

# ============ COMMAND HANDLERS ============

async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user = get_user(update.message.from_user.id)
    lang = user.get("language", "hi")

    # Detect language from first message
    detected = detect_language(update.message.text or "")
    if detected == "en":
        lang = "en"

    welcome = (
        "नमस्ते! 🙏\n\n"
        "मैं तुम्हारा Smart Chatbot हूं।\n"
        "बात करो, पूछो, मदद लो — मैं हूं ना! 😊"
        if lang == "hi" else
        "Hey! 👋\n\n"
        "I'm your Smart Chatbot.\n"
        "Chat with me, ask questions, get help — I'm here for you! 😊"
    )

    await update.message.reply_text(
        welcome,
        parse_mode="Markdown",
        reply_markup=main_menukeyboard(lang)
    )

async def help_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user = get_user(update.message.from_user.id)
    lang = user.get("language", "hi")
    text = CAPABILITIES_HI if lang == "hi" else CAPABILITIES_EN
    await update.message.reply_text(text, parse_mode="Markdown", reply_markup=main_menukeyboard(lang))

async def menu_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user = get_user(update(update.message.from_user.id).message.from_user.id)
    lang = user.get("language", "hi")
    await update.message.reply_text(
        "📋 *Main Menu*",
        parse_mode="Markdown",
        reply_markup=main_menukeyboard(lang)
    )

# ============ CALLBACK HANDLERS ============

async def menu_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    user = get_user(query.from_user.id)
    lang = user.get("language", "hi")
    data = query.data

    handlers = {
        "menu_greet": (lambda: random.choice(GREETINGS_HI if lang == "hi" else GREETINGS_EN), None),
        "menu_ask": ("❓ *Ask me anything!*\n\n"
                     "Type your question and I'll answer it. 😊", None),
        "menu_feedback": ("📝 *Feedback*\n\n"
                          "Tell me — what did you like? What can I improve?\n\n"
                          "Type your feedback and send it!", None),
        "menu_lang": ("🌐 *Select Language / भाषा चुनें*", language_keyboard()),
        "menu_about": ("ℹ️ *About This Bot*\n\n"
                       "🤖 Smart Chatbot v1.0\n"
                       "🌐 Hindi + English\n"
                       "⏰ 24/7 Available\n\n"
                       "Built with ❤️ for Jay Dev",
                       None),
    }

    if data in handlers:
        text, keyboard = handlers[data]
        if keyboard:
            await query.edit_message_text(text, parse_mode="Markdown", reply_markup=keyboard)
        elif text:
            await query.edit_message_text(text, parse_mode="Markdown", reply_markup=main_menukeyboard(lang))

async def language_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    user = get_user(query.from_user.id)
    lang_map = {"lang_hi": "hi", "lang_en": "en"}
    new_lang = lang_map.get(query.data, "hi")

    update_user(query.from_user.id, language=new_lang)

    lang_texts = {
        "hi": "✅ भाषा हिंदी में सेट हो गई! अब मैं तुमसे हिंदी में बात करूंगा।",
        "en": "✅ Language set to English! I'll chat with you in English now.",
    }

    await query.edit_message_text(
        lang_texts[new_lang],
        parse_mode="Markdown",
        reply_markup=main_menukeyboard(new_lang)
    )

# ============ MESSAGE HANDLER ============

async def handle_message(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    user = get_user(user_id)
    lang = user.get("language", detect_language(update.message.text or ""))

    # Update language from incoming message
    detected_lang = detect_language(update.message.text or "")
    if detected_lang == "en":
        lang = "en"
    elif detected_lang == "hi":
        lang = "hi"

    text = update.message.text.strip()
    text_lower = text.lower()

    # --- Check FAQ patterns ---
    faq = FAQ_HI if lang == "hi" else FAQ_EN

    for pattern, response in faq.items():
        if re.search(pattern, text_lower):
            if response:
                await update.message.reply_text(response, parse_mode="Markdown")
                return
            else:
                # Greeting detected
                greeting = random.choice(GREETINGS_HI if lang == "hi" else GREETINGS_EN)
                await update.message.reply_text(
                    greeting,
                    parse_mode="Markdown",
                    reply_markup=main_menukeyboard(lang)
                )
                return

    # --- Check smart replies ---
    smart = SMART_REPLIES_HI if lang == "hi" else SMART_REPLIES_EN

    # Keyword matching for mood/emotion
    mood_map_hi = {
        "बुरा": "बुरा लगा। कोई बात नहीं — सब ठीक हो जाएगा! 😊",
        "भूख": "जल्दी से खाना खाओ! 🍕",
        "थका": "आराम करो 💤, 내일 फिर से लड़ना!",
        "खुश": "खुशी में रहो! 😊 क्या खुश किया?",
        "परेशान": "बताओ क्या हुआ — साथ हूं। 🤝",
        "उदास": "हौसला रखो! 💪 कल बेहतर होगा।",
    }
    mood_map_en = {
        "bad": "Sorry to hear that. It'll get better! 😊",
        "hungry": "Go eat! 🍕 Don't skip meals.",
        "tired": "Rest up! 💤 You've got this.",
        "happy": "That's wonderful! 😊 What made you happy?",
        "sad": "Stay strong! 💪 Tomorrow will be better.",
        "angry": "Take a breath. 🙏 It's okay to feel frustrated.",
        "bored": "Let's talk! 💬 What do you want to discuss?",
    }

    found_mood = False
    if lang == "hi":
        for mood, reply in mood_map_hi.items():
            if mood in text_lower:
                await update.message.reply_text(reply, parse_mode="Markdown")
                found_mood = True
                break
    else:
        for mood, reply in mood_map_en.items():
            if mood in text_lower:
                await update.message.reply_text(reply, parse_mode="Markdown")
                found_mood = True
                break

    if found_mood:
        return

    # --- Fallback: smart conversational reply ---
    fallback_hi = [
        "Hmm, interesting! 😊 और बताओ — क्या और पूछना है?",
        "Samajh gaya! 🤔 Kya aur help chahiye?",
        "Achha! 👍 Tumhein aur kya patana hai?",
        "Theek hai! 😊 Bolo, sunta hoon.",
        "Interesting point! 💡 Aurora kya soch rahe ho?",
    ]
    fallback_en = [
        "Got it! 😊 Anything else you'd like to know?",
        "Interesting! 🤔 What else can I help you with?",
        "Makes sense! 👍 Ask me anything more.",
        "I see! 💡 What would you like to explore next?",
        "Okay! 😊 So what's on your mind?",
    ]

    # Detect question vs statement
    is_question = any(text_lower.startswith(p) for p in ["what", "who", "where", "when", "how", "why", "is", "are", "can", "do", "does", "kya", "kaun", "kahan", "kaise", "kyu", "kya"])

    if is_question:
        response = (
            "Interesting question! 🤔 Let me think about that.\n\n"
            "Right now I can have basic conversations. For complex questions, "
            "I do my best to give helpful answers based on what I know.\n\n"
            "What else would you like to ask? 😊"
            if lang == "en" else
            "दिलचस्प सवाल! 🤔 मैं सोचता हूं...\n\n"
            "मैं अभी basic बातचीत कर सकता हूं। complex सवालों पर "
            "कोशिश करता हूं best जवाब देने की।\n\n"
            "और कुछ पूछना हो तो बताना! 😊"
        )
    else:
        reply = random.choice(fallback_en if lang == "en" else fallback_hi)
        response = f"{reply}\n\n📋 Use the menu below for quick actions!"

    await update.message.reply_text(
        response,
        parse_mode="Markdown",
        reply_markup=main_menukeyboard(lang)
    )

# ============ ERROR HANDLER ============

async def error_handler(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    logger.error(f"Update {update} caused error {ctx.error}")

# ============ MAIN ============

def main():
    app = Application.builder().token(BOT_TOKEN).build()

    # Commands
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("menu", menu_cmd))

    # Callbacks
    app.add_handler(CallbackQueryHandler(menu_callback, pattern="^menu_"))
    app.add_handler(CallbackQueryHandler(language_callback, pattern="^lang_"))

    # Messages
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    # Errors
    app.add_error_handler(error_handler)

    logger.info("🤖 Smart Chatbot starting — 24/7 mode")
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()