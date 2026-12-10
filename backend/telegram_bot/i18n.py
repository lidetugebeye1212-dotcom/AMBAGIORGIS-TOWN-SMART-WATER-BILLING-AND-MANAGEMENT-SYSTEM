# backend/telegram_bot/i18n.py
"""Localization catalog for Telegram Bot (English and Amharic-ready)."""

MESSAGES = {
    "en": {
        "welcome": (
            "💧 *AMBAGIORGIS WATER*\n"
            "_Town Water Office · Customer Service_\n\n"
            "Welcome! Your water account, bills, and payment updates are just a tap away.\n\n"
            "Choose a service below, or type /help to see all commands."
        ),
        "not_linked": (
            "🔐 *Link your customer account first*\n\n"
            "Ask the Water Office for a one-time linking code, then choose *Link account* below."
        ),
        "register_prompt": (
            "🔗 *Secure account linking*\n\n"
            "Send your Customer ID and 6-digit OTP in one message, separated by a space:\n\n"
            "`ATW-00001 482910`\n\n"
            "Your OTP is private. Never share it with anyone else."
        ),
        "register_invalid_format": (
            "⚠️ *That format doesn't look right*\n\n"
            "Send your Customer ID and 6-digit OTP separated by a space:\n"
            "`ATW-00001 482910`"
        ),
        "register_success": "✅ *Account linked successfully*\n\nWelcome, *{name}*!\nCustomer ID: `{code}`",
        "payment_instructions": (
            "💳 *How to pay your water bill*\n\n"
            "1. Pay your bill at an authorized bank branch or mobile banking app.\n"
            "2. Keep your bank transaction reference number.\n"
            "3. Submit or present the reference at Ambagiorgis Town Water Office for verification.\n"
            "4. You’ll receive a Telegram update after verification."
        ),
        "help": (
            "📖 *YOUR WATER SERVICES*\n\n"
            "🔗 /register — Link your customer account\n"
            "🧾 /mybill — View your latest bill\n"
            "💧 /usage — Check recent consumption\n"
            "💳 /payment — Payment status and instructions\n"
            "📚 /history — Previous bills and payments\n"
            "📝 /complaint — Report a water-service issue\n\n"
            "📋 /complaints — Check your complaint status\n"
            "🌐 /language — Choose English or Amharic\n\n"
            "Choose a button below to get started."
        ),
    },
    "am": {
        "welcome": (
            "💧 *አምባጊዮርጊስ ውሃ*\n"
            "_የከተማ ውሃ ጽ/ቤት · የደንበኛ አገልግሎት_\n\n"
            "እንኳን ደህና መጡ! የውሃ ሂሳብዎን፣ ፍጆታዎን እና የክፍያ መረጃዎን በቀላሉ ይመልከቱ።\n\n"
            "ከታች አገልግሎት ይምረጡ ወይም /help ይጠቀሙ።"
        ),
        "not_linked": "🔐 *መለያዎን ያገናኙ*\n\nከውሃ ጽ/ቤቱ የአንድ ጊዜ ማረጋገጫ ኮድ ይጠይቁ፣ ከዚያ *መለያ አገናኝ* የሚለውን ይምረጡ።",
        "register_prompt": "🔗 *ደህንነቱ የተጠበቀ የመለያ ማገናኛ*\n\nየደንበኛ መለያ ቁጥርዎን እና ባለ 6-አሃዝ OTP በክፍተት ይላኩ፦\n\n`ATW-00001 482910`\n\nOTPዎን ለማንም አያጋሩ።",
        "register_invalid_format": "⚠️ *ቅርጸቱ ትክክል አይደለም*\n\nየደንበኛ መለያ ቁጥርዎን እና ባለ 6-አሃዝ OTP በክፍተት ይላኩ፦\n`ATW-00001 482910`",
        "register_success": "✅ *መለያዎ ተገናኝቷል*\n\nእንኳን ደህና መጡ *{name}*!\nየደንበኛ ቁጥር፦ `{code}`",
        "payment_instructions": "💳 *የውሃ ሂሳብ ክፍያ*\n\n1. በተፈቀደ ባንክ ወይም በሞባይል ባንክ ይክፈሉ።\n2. የግብይት ማጣቀሻ ቁጥሩን ይያዙ።\n3. ቁጥሩን ለውሃ ጽ/ቤት ያቅርቡ።\n4. ክፍያዎ ሲረጋገጥ በቴሌግራም ይደርስዎታል።",
        "help": "📖 *የውሃ አገልግሎቶች*\n\n🔗 /register — መለያ ያገናኙ\n🧾 /mybill — የቅርብ ጊዜ ሂሳብ\n💧 /usage — የውሃ ፍጆታ\n💳 /payment — የክፍያ ሁኔታ\n📚 /history — ያለፉ ሂሳቦችና ክፍያዎች\n📝 /complaint — ችግር ሪፖርት ያድርጉ\n📋 /complaints — የቅሬታ ሁኔታ ይመልከቱ\n🌐 /language — እንግሊዝኛ ወይም አማርኛ ይምረጡ\n\nከታች አገልግሎት ይምረጡ።",
    },
}


def msg(key: str, lang: str = "en", **kwargs) -> str:
    catalog = MESSAGES.get(lang, MESSAGES["en"])
    template = catalog.get(key, MESSAGES["en"].get(key, ""))
    return template.format(**kwargs) if kwargs else template
