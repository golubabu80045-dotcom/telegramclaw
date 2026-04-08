# Smart Hindi/English Chatbot — Telegram Bot

A 24/7 smart chat bot that speaks in Hindi and English, detects language automatically, and responds to mood/emotion keywords.

---

## Features

- ✅ **Auto language detection** — Hindi/English mix seamlessly
- ✅ **Smart replies** — Detects mood (tired, hungry, happy, sad, angry, bored) and responds naturally
- ✅ **Menu buttons** — Greet, Ask, Feedback, Language, About
- ✅ **Conversation memory** — Remembers user preferences (JSON-based)
- ✅ **24/7 online** — Free deployment on Railway
- ✅ **Keyword FAQ** — Answers common patterns intelligently
- ✅ **Mood detection** — Responds to emotional cues with empathy

---

## Commands

| Command | Description |
|---------|-------------|
| `/start` | Welcome message |
| `/help` | Show all capabilities |
| `/menu` | Open main menu |

---

## Bot Token
Already set: `8784846127:AAG2qTwAgN3BvpgV4hKdfR99ocoJFm_Kuxw`

---

## Deploy on Railway (Free)

1. **Push code to GitHub**
   ```bash
   cd jay_bot
   git init
   git add .
   git commit -m "Smart chatbot v1.0"
   git remote add origin https://github.com/YOUR_USERNAME/chatbot.git
   git push -u origin main
   ```

2. **Setup Railway**
   - Go to [railway.app](https://railway.app)
   - Sign in → New Project → Connect GitHub repo
   - Add environment variable:
     ```
     BOT_TOKEN = 8784846127:AAG2qTwAgN3BvpgV4hKdfR99ocoJFm_Kuxw
     ```
   - Deploy — Railway auto-detects Python

3. **Done!** Bot will be live 24/7 on free tier.

---

## Run Locally

```bash
cd jay_bot
pip install -r requirements.txt
export BOT_TOKEN="8784846127:AAG2qTwAgN3BvpgV4hKdfR99ocoJFm_Kuxw"
python smart_chatbot.py
```

---

## Bot Capabilities

### Hindi
- नमस्ते, कैसे हैं आप, etc.
- Mood detection: बुरा, भूख, थका, खुश, परेशान, उदास

### English
- Hi, hello, how are you, etc.
- Mood detection: bad, hungry, tired, happy, sad, angry, bored

### Auto Language Detection
Bot automatically detects whether user is typing in Hindi or English and responds in the same language.

---

## File Structure

```
jay_bot/
├── smart_chatbot.py   # Main bot code
├── requirements.txt   # Dependencies
└── README.md          # This file
```