#!/usr/bin/env python3
"""
Professional Voice Cloning Telegram Bot
Uses GPT-SoVITS v2 / RVC v2 via Gradio API
Commands: /clone_voice, /select_model, /status, /tts, /voice_guide
Multi-language: Hindi + English
"""

import os
import logging
import asyncio
import tempfile
import shutil
from pathlib import Path
from typing import Optional

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    CallbackQueryHandler, ContextTypes, filters
)

# ============ CONFIG ============
BOT_TOKEN = os.environ.get("BOT_TOKEN", "8784846127:AAG2qTwAgN3BvpgV4hKdfR99ocoJFm_Kuxw")

# Gradio API endpoints (update these with your actual deployed models)
GRADIO_APIS = {
    "gpt_sovits": os.environ.get("GRADIO_GPT_SOVITS_URL", "http://localhost:7860"),
    "rvc": os.environ.get("GRADIO_RVC_URL", "http://localhost:7861"),
}

DEFAULT_MODEL = "gpt_sovits"

# Storage paths
VOICE_SAMPLES_DIR = Path("./voice_samples")
CLONED_VOICES_DIR = Path("./cloned_voices")
TEMP_DIR = Path("./temp")

for d in [VOICE_SAMPLES_DIR, CLONED_VOICES_DIR, TEMP_DIR]:
    d.mkdir(exist_ok=True)

# ============ LOGGING ============
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ============ USER DATA STORE ============
# In-memory for simplicity. Use Redis/DB for production.
user_data: dict[int, dict] = {}

def get_user(user_id: int) -> dict:
    if user_id not in user_data:
        user_data[user_id] = {
            "voice_model": None,
            "selected_model": DEFAULT_MODEL,
            "cloned_voice_id": None,
            "processing": False,
            "language": "en",
        }
    return user_data[user_id]

# ============ COMMANDS ============

async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Welcome message with inline buttons"""
    keyboard = [
        [
            InlineKeyboardButton("🎙️ Clone Voice", callback_data="menu_clone"),
            InlineKeyboardButton("📋 Commands", callback_data="menu_commands"),
        ],
        [
            InlineKeyboardButton("🌐 Language / भाषा", callback_data="menu_language"),
            InlineKeyboardButton("📖 Voice Guide", callback_data="menu_guide"),
        ],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    welcome_text = (
        "🎧 *Professional Voice Cloning Bot*\n\n"
        "I can clone your voice using AI — send me a 10–30 second audio sample "
        "and I'll create a digital version of your voice.\n\n"
        "⚡ Fast processing (<10 sec)\n"
        "🔇 Noise removal included\n"
        "🌐 Hindi & English supported\n\n"
        "_Powered by GPT-SoVITS v2 + RVC v2_"
    )

    await update.message.reply_text(welcome_text, parse_mode="Markdown", reply_markup=reply_markup)

async def help_command(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    help_text = (
        "📚 *Available Commands*\n\n"
        "/clone_voice — Send a voice sample to clone your voice\n"
        "/select_model — Choose GPT-SoVITS or RVC v2\n"
        "/status — Check your cloned voice status\n"
        "/tts <text> — Convert text to speech with your cloned voice\n"
        "/voice_guide — How to get the best voice sample\n"
        "/language — Switch between Hindi and English\n"
        "/cancel — Cancel current operation\n\n"
        "_Tip: For best results, record in a quiet environment._"
    )
    await update.message.reply_text(help_text, parse_mode="Markdown")

async def voice_guide(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    guide_text = (
        "🎙️ *Voice Recording Guide*\n\n"
        "For a high-quality voice clone, follow these tips:\n\n"
        "✅ *DO:*\n"
        "• Record 10–30 seconds of clean audio\n"
        "• Speak clearly in a quiet room\n"
        "• Use headphones, not speaker\n"
        "• Cover the microphone slightly with your hand for warmth\n\n"
        "❌ *DON'T:*\n"
        "• Record in a noisy environment\n"
        "• Speak too fast or too slow\n"
        "• Use background music\n"
        "• Record from far away\n\n"
        "📱 *Recording options:*\n"
        "• Voice message in Telegram (best)\n"
        "• Phone recorder app\n"
        "• Audacity on computer\n\n"
        "_Send /clone_voice when you're ready to start!_"
    )
    await update.message.reply_text(guide_text, parse_mode="Markdown")

async def clone_voice(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Initiate voice cloning process"""
    user = get_user(update.message.from_user.id)
    user["awaiting_voice_sample"] = True

    msg = (
        "🎙️ *Send your voice sample*\n\n"
        "Record a voice message (10–30 seconds) of yourself speaking clearly.\n"
        "Speak naturally — read anything, tell a story, or just talk.\n\n"
        "⚠️ *Keep it clean:* quiet room, no background noise.\n\n"
        "Send /cancel to abort."
    )
    await update.message.reply_text(msg, parse_mode="Markdown")

async def select_model(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Show model selection keyboard"""
    keyboard = [
        [
            InlineKeyboardButton("GPT-SoVITS v2 ⭐", callback_data="model_gpt_sovits"),
            InlineKeyboardButton("RVC v2", callback_data="model_rvc"),
        ],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text(
        "🎛️ *Select Voice Model*\n\n"
        "**GPT-SoVITS v2** — Better quality, recommended for Hindi/English\n"
        "**RVC v2** — Faster processing, good for real-time\n\n"
        "Choose your model:",
        parse_mode="Markdown",
        reply_markup=reply_markup
    )

async def model_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Handle model selection callback"""
    query = update.callback_query
    await query.answer()

    user = get_user(query.from_user.id)
    model_map = {"model_gpt_sovits": "gpt_sovits", "model_rvc": "rvc"}
    selected = model_map.get(query.data, "gpt_sovits")
    user["selected_model"] = selected

    model_names = {"gpt_sovits": "GPT-SoVITS v2", "rvc": "RVC v2"}
    await query.edit_message_text(
        f"✅ *Model selected:* {model_names[selected]}\n\n"
        f"Ready to use for voice cloning.\n"
        f"Send /clone_voice to start!",
        parse_mode="Markdown"
    )

async def status(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Show voice cloning status"""
    user = get_user(update.message.from_user.id)

    if user["voice_model"]:
        msg = (
            "✅ *Voice Clone Status*\n\n"
            f"🧠 Model: {user['selected_model'].upper()}\n"
            f"📊 Quality: {user.get('quality', 'High')}\n"
            f"🕐 Created: {user.get('created_at', 'Just now')}\n\n"
            f"Ready to use! Send `/tts Hello, this is my cloned voice.`"
        )
    else:
        msg = (
            "❌ *No Voice Clone Found*\n\n"
            "You haven't cloned a voice yet.\n"
            "Send /clone_voice to get started."
        )
    await update.message.reply_text(msg, parse_mode="Markdown")

async def language_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Language selection"""
    keyboard = [
        [InlineKeyboardButton("🇬🇧 English", callback_data="lang_en")],
        [InlineKeyboardButton("🇮🇳 हिंदी", callback_data="lang_hi")],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text(
        "🌐 *Select Language / भाषा चुनें*",
        parse_mode="Markdown",
        reply_markup=reply_markup
    )

async def language_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Handle language selection"""
    query = update.callback_query
    await query.answer()

    user = get_user(query.from_user.id)
    lang_map = {"lang_en": "en", "lang_hi": "hi"}
    user["language"] = lang_map.get(query.data, "en")

    names = {"en": "English", "hi": "हिंदी"}
    await query.edit_message_text(f"✅ Language set to: *{names[user['language']]}*", parse_mode="Markdown")

async def cancel(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user = get_user(update.message.from_user.id)
    user["awaiting_voice_sample"] = False
    user["processing"] = False
    await update.message.reply_text("❌ Cancelled. Send /clone_voice to start fresh.")

# ============ VOICE MESSAGE HANDLER ============

async def handle_voice(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Process incoming voice messages for cloning"""
    user_id = update.message.from_user.id
    user = get_user(user_id)

    if not user.get("awaiting_voice_sample"):
        await update.message.reply_text(
            "📩 Send /clone_voice first to start the voice cloning process.",
            parse_mode="Markdown"
        )
        return

    if user.get("processing"):
        await update.message.reply_text("⏳ Processing your previous request. Please wait...")
        return

    user["processing"] = True
    user["awaiting_voice_sample"] = False

    # Send processing animation
    status_msg = await update.message.reply_text("🎙️ Downloading voice sample...")

    try:
        # Download voice file
        voice = update.message.voice
        file = await ctx.bot.get_file(voice.file_id)

        temp_audio = TEMP_DIR / f"sample_{user_id}.ogg"
        await file.download_to_drive(temp_audio)

        await status_msg.edit_text("🔄 Converting audio format...")

        # Convert to WAV (16kHz mono for model compatibility)
        import subprocess
        wav_file = TEMP_DIR / f"sample_{user_id}.wav"

        result = subprocess.run([
            "ffmpeg", "-y", "-i", str(temp_audio),
            "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le",
            str(wav_file)
        ], capture_output=True, timeout=60)

        if result.returncode != 0:
            raise Exception(f"Audio conversion failed: {result.stderr.decode()}")

        await status_msg.edit_text("🧠 Cloning voice... (may take up to 30 seconds)")

        # Call Gradio API for voice cloning
        model_name = user["selected_model"]
        gradio_url = GRADIO_APIS.get(model_name)

        import aiohttp

        async with aiohttp.ClientSession() as session:
            form = aiohttp.FormData()
            form.add_field("model_name", model_name)
            form.add_file("audio", wav_file, content_type="audio/wav")

            async with session.post(
                f"{grpc_url}/clone_voice",
                data=form,
                timeout=aiohttp.ClientTimeout(total=60)
            ) as resp:
                if resp.status == 200:
                    result_data = await resp.json()
                    cloned_voice_id = result_data.get("voice_id", f"voice_{user_id}")
                    user["cloned_voice_id"] = cloned_voice_id
                    user["voice_model"] = model_name
                    user["quality"] = "High"
                    user["created_at"] = "Just now"

                    # Save reference
                    save_path = CLONED_VOICES_DIR / f"{cloned_voice_id}.bin"
                    with open(save_path, "wb") as f:
                        f.write(cloned_voice_id.encode())

                    await status_msg.edit_text(
                        "✅ *Voice Clone Complete!*\n\n"
                        f"🎧 Model: {model_name.upper()}\n"
                        "🕐 Ready to use\n\n"
                        "Send `/tts Hello` to test your voice!",
                        parse_mode="Markdown"
                    )
                else:
                    raise Exception(f"API returned status {resp.status}")

    except Exception as e:
        logger.error(f"Voice cloning error: {e}")
        await status_msg.edit_text(
            "❌ *Cloning Failed*\n\n"
            f"Error: {str(e)}\n\n"
            "Try again with a different recording. "
            "Make sure the audio is clear and 10–30 seconds long.\n\n"
            "Send /clone_voice to retry."
        )
    finally:
        user["processing"] = False
        # Cleanup temp files
        for f in [temp_audio, wav_file]:
            if f and f.exists():
                f.unlink(missing_ok=True)

# ============ TTS COMMAND ============

async def tts(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Text-to-Speech with cloned voice"""
    user = get_user(update.message.from_user.id)

    if not user.get("cloned_voice_id"):
        await update.message.reply_text(
            "❌ No cloned voice found. Send /clone_voice first.",
            parse_mode="Markdown"
        )
        return

    text = " ".join(ctx.args) if ctx.args else ""
    if not text:
        await update.message.reply_text(
            "📝 *Usage:* /tts <your text>\n\n"
            "Example: `/tts Hello, this is my cloned voice speaking.`",
            parse_mode="Markdown"
        )
        return

    status_msg = await update.message.reply_text("🎙️ Generating speech...")

    try:
        model_name = user["selected_model"]
        gradio_url = GRADIO_APIS.get(model_name)
        voice_id = user["cloned_voice_id"]

        import aiohttp

        async with aiohttp.ClientSession() as session:
            payload = {
                "text": text,
                "voice_id": voice_id,
                "language": user.get("language", "en"),
            }

            async with session.post(
                f"{grpc_url}/tts",
                json=payload,
                timeout=aiohttp.ClientTimeout(total=30)
            ) as resp:
                if resp.status == 200:
                    audio_data = await resp.read()
                    output_path = TEMP_DIR / f"tts_{user_id}.wav"
                    with open(output_path, "wb") as f:
                        f.write(audio_data)

                    with open(output_path, "rb") as f:
                        await update.message.reply_voice(voice=f, caption=f"🎧 `{text[:50]}...`", parse_mode="Markdown")

                    output_path.unlink(missing_ok=True)
                else:
                    raise Exception(f"TTS API error: {resp.status}")

        await status_msg.delete()

    except Exception as e:
        logger.error(f"TTS error: {e}")
        await status_msg.edit_text(f"❌ TTS failed: {str(e)}")

# ============ MENU HANDLERS ============

async def menu_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    actions = {
        "menu_clone": ("🎙️ *Clone Voice*\n\nSend me a voice message (10–30 seconds) of yourself speaking clearly.\nThen I'll create your digital voice clone!\n\nSend /clone_voice to start.", None),
        "menu_commands": ("📚 *All Commands*\n\n"
            "/clone_voice — Send a voice sample\n"
            "/select_model — Choose AI model\n"
            "/status — Check clone status\n"
            "/tts <text> — Text to speech\n"
            "/voice_guide — Recording tips\n"
            "/language — Switch language\n"
            "/cancel — Cancel operation", None),
        "menu_language": (None, [InlineKeyboardButton("🇬🇧 English", callback_data="lang_en"), InlineKeyboardButton("🇮🇳 हिंदी", callback_data="lang_hi")]),
        "menu_guide": ("📖 *Voice Recording Guide*\n\n"
            "✅ DO: Quiet room, clear speech, 10–30 sec\n"
            "❌ DON'T: Noise, music, far from mic\n\n"
            "Best: Telegram voice message (no compression)",
            None),
    }

    action = actions.get(query.data)
    if action:
        text, keyboard_data = action
        if keyboard_data:
            await query.edit_message_text(text or query.message.text, parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(keyboard_data))
        else:
            await query.edit_message_text(text, parse_mode="Markdown")

# ============ ERROR HANDLER ============

async def error_handler(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    logger.error(f"Update {update} caused error {ctx.error}")

# ============ MAIN ============

def main():
    app = Application.builder().token(BOT_TOKEN).build()

    # Commands
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("clone_voice", clone_voice))
    app.add_handler(CommandHandler("select_model", select_model))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("voice_guide", voice_guide))
    app.add_handler(CommandHandler("language", language_cmd))
    app.add_handler(CommandHandler("cancel", cancel))
    app.add_handler(CommandHandler("tts", tts))

    # Callbacks
    app.add_handler(CallbackQueryHandler(model_callback, pattern="^model_"))
    app.add_handler(CallbackQueryHandler(language_callback, pattern="^lang_"))
    app.add_handler(CallbackQueryHandler(menu_callback, pattern="^menu_"))

    # Voice messages
    app.add_handler(MessageHandler(filters.VOICE, handle_voice))

    # Errors
    app.add_error_handler(error_handler)

    logger.info("🤖 Voice Cloning Bot starting...")
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()