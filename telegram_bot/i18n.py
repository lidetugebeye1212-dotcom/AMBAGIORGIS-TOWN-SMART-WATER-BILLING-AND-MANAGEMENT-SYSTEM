"""Localization catalog for Telegram Bot (English and Amharic-ready)."""

MESSAGES = {
    "en": {
        "welcome": (
            "Welcome to *Ambagiorgis Town Water Office* Smart Bot!\n\n"
            "Available commands:\n"
            "/register - Link your customer account with an OTP\n"
            "/mybill - View your latest water bill\n"
            "/usage - View recent water consumption & readings\n"
            "/payment - View payment status & bank payment instructions\n"
            "/history - View previous bills & payment history\n"
            "/complaint - Submit a complaint or check complaint status\n"
            "/help - Show help information"
        ),
        "not_linked": (
            "Your Telegram account is not linked to a verified customer account.\n"
            "Please obtain a linking OTP from Ambagiorgis Town Water Office and run /register."
        ),
        "register_prompt": (
            "To link your account, send your *Customer ID* and *6-digit OTP* separated by a space.\n"
            "Example: `ATW-00001 482910`"
        ),
        "register_invalid_format": "Invalid format. Please send: `CUSTOMER_ID OTP` (e.g. `ATW-00001 482910`).",
        "register_success": "Your Telegram account has been securely linked to *{name}* ({code}).",
        "payment_instructions": (
            "*Official Bank Payment Instructions*\n"
            "1. Pay your bill at an authorized bank branch or mobile banking app.\n"
            "2. Keep your bank transaction reference number.\n"
            "3. Submit or present the reference at Ambagiorgis Town Water Office for verification.\n"
            "4. You will receive a Telegram confirmation once verified."
        ),
        "help": (
            "*Ambagiorgis Town Water Office Bot Help*\n\n"
            "Use /register to link your account.\n"
            "Use /mybill to check your latest bill.\n"
            "Use /usage to see recent meter readings.\n"
            "Use /payment for payment status and instructions.\n"
            "Use /history for past bills and payments.\n"
            "Use /complaint to report an issue or check complaint status."
        ),
    },
    "am": {
        "welcome": (
            "እንኳን ወደ *አምባጊዮርጊስ ከተማ ውሃ ጽ/ቤት* ቴሌግራም ቦት በደህና መጡ!\n\n"
            "የሚገኙ ትዕዛዞች:\n"
            "/register - መለያዎን በOTP ያገናኙ\n"
            "/mybill - የቅርብ ጊዜ የውሃ ሂሳብዎን ይመልከቱ\n"
            "/usage - የውሃ ፍጆታ ታሪክዎን ይመልከቱ\n"
            "/payment - የክፍያ ሁኔታ እና መመሪያ\n"
            "/history - ያለፉ ሂሳቦች እና ክፍያዎች\n"
            "/complaint - ቅሬታ ያቅርቡ\n"
            "/help - እገዛ"
        ),
        "not_linked": "የቴሌግራም መለያዎ ገና ከደንበኛ መለያ ጋር አልተገናኘም። እባክዎ /register ይጠቀሙ።",
        "register_prompt": "መለያዎን ለማገናኘት የደንበኛ መለያ ቁጥርዎን እና ባለ 6-አሃዝ OTP በክፍተት ይላኩ (ለምሳሌ: `ATW-00001 482910`)።",
        "register_invalid_format": "የተሳሳተ ቅርጸት። እባክዎ `CUSTOMER_ID OTP` ይላኩ።",
        "register_success": "የቴሌግራም መለያዎ ከ *{name}* ({code}) ጋር በተሳካ ሁኔታ ተገናኝቷል።",
        "payment_instructions": "እባክዎ ክፍያዎን በተፈቀደ ባንክ ይፈጽሙ እና የግብይት ማጣቀሻ ቁጥሩን ለውሃ ጽ/ቤት ያቅርቡ።",
        "help": "ለእገዛ /mybill, /usage, /payment, /history ወይም /complaint ይጠቀሙ።",
    },
}


def msg(key: str, lang: str = "en", **kwargs) -> str:
    catalog = MESSAGES.get(lang, MESSAGES["en"])
    template = catalog.get(key, MESSAGES["en"].get(key, ""))
    return template.format(**kwargs) if kwargs else template
