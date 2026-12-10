
"""Localization catalog for Ambagiorgis Town Water Telegram Bot."""

MESSAGES = {
    "en": {
        "welcome": (
            "💧 *AMBAGIORGIS WATER*\n"
            "_Town Water Office · Customer Service_\n\n"
            "Welcome! Your water account, bills, and payment updates are just a tap away.\n\n"
            "Choose a service below, or type /help."
        ),
        "not_linked": (
            "🔐 *Link your customer account first*\n\n"
            "Ask the Water Office for a one-time linking code, then choose *Link Account*."
        ),
        "register_prompt": (
            "🔗 *Secure account linking*\n\n"
            "Send your Customer ID and 6-digit OTP in one message, separated by a space:\n\n"
            "`ATW-00001 482910`\n\n"
            "Your OTP is private. Never share it."
        ),
        "register_invalid_format": (
            "⚠️ *Invalid format*\n\n"
            "Send your Customer ID and 6-digit OTP separated by a space:\n"
            "`ATW-00001 482910`"
        ),
        "register_success": (
            "✅ *Account linked successfully*\n\n"
            "Welcome, *{name}*!\nCustomer ID: `{code}`"
        ),
        "register_error": "❌ Account linking failed: {error}",
        "register_cancelled": "Account linking cancelled.",
        "payment_instructions": (
            "💳 *How to pay your water bill*\n\n"
            "1. Pay at an authorized bank branch or mobile banking app.\n"
            "2. Keep your bank transaction reference number.\n"
            "3. Present the reference to the Water Office for verification.\n"
            "4. You will receive an update after verification."
        ),
        "help": (
            "📖 *YOUR WATER SERVICES*\n\n"
            "🔗 /register — Link your account\n"
            "🧾 /mybill — View your latest bill\n"
            "💧 /usage — Check water consumption\n"
            "💳 /payment — Payment information\n"
            "📚 /history — Previous bills and payments\n"
            "📝 /complaint — Report a problem\n"
            "📋 /complaints — Check complaint status\n"
            "🌐 /language — Change language\n\n"
            "Choose a button below to get started."
        ),

        # Main menu
        "menu_mybill": "🧾 My Bill",
        "menu_usage": "💧 Water Usage",
        "menu_payment": "💳 Payments",
        "menu_history": "📚 History",
        "menu_register": "🔗 Link Account",
        "menu_complaint": "📝 Submit Complaint",
        "menu_complaints": "📋 Complaint Status",
        "menu_language": "🌐 Language",
        "menu_help": "❓ Help",

        # General
        "cancel": "❌ Cancel",
        "back_menu": "🏠 Main Menu",
        "unknown": "I didn't understand that. Please choose a menu option or type /help.",
        "error_generic": "⚠️ Something went wrong. Please try again later.",
        "no_customer": "No linked customer account was found.",
        "no_bill": "📭 You do not have any bills yet.",

        # Bills
        "bill_title": "🧾 *LATEST WATER BILL*",
        "bill_customer": "Customer",
        "bill_customer_id": "Customer ID",
        "bill_number": "Bill Number",
        "bill_period": "Billing Period",
        "bill_consumption": "Consumption",
        "bill_total": "Total Amount",
        "bill_paid": "Amount Paid",
        "bill_balance": "Outstanding Balance",
        "bill_due": "Due Date",
        "bill_status": "Status",
        "bill_not_available": "No bill information is currently available.",

        # Water usage
        "usage_title": "💧 *RECENT WATER USAGE*",
        "usage_none": "No water meter readings are available yet.",
        "usage_period": "Period",
        "usage_date": "Reading Date",
        "usage_previous": "Previous Reading",
        "usage_current": "Current Reading",
        "usage_consumption": "Consumption",

        # Payments
        "payment_title": "💳 *RECENT PAYMENTS*",
        "payment_none": "No payment transactions were found.",
        "payment_bank": "Bank",
        "payment_reference": "Reference",
        "payment_amount": "Amount",
        "payment_status": "Status",

        # History
        "history_title": "📚 *ACCOUNT HISTORY*",
        "history_bills": "*Recent Bills*",
        "history_payments": "*Recent Payments*",
        "history_no_bills": "No previous bills found.",
        "history_no_payments": "No previous payments found.",

        # Complaints
        "complaint_title": "📝 *SUBMIT A COMPLAINT*",
        "complaint_choose_category": "Please choose the complaint category:",
        "complaint_description": "Please describe your problem in a message.",
        "complaint_submitted": (
            "✅ *Complaint submitted successfully*\n\n"
            "Complaint Number: `{number}`\nStatus: {status}"
        ),
        "complaint_cancelled": "Complaint submission cancelled.",
        "complaint_none": "You have no recorded complaints.",
        "complaints_title": "📋 *YOUR RECENT COMPLAINTS*",
        "complaint_status": "Status",
        "complaint_category": "Category",
        "complaint_date": "Submitted",
        "complaint_invalid_category": "Please choose a valid complaint category.",
        "complaint_empty": "Please enter a description of your problem.",

        # Language
        "language_title": "🌐 *Choose your language*",
        "language_english": "🇬🇧 English",
        "language_amharic": "🇪🇹 አማርኛ",
        "language_saved": "✅ Language changed to English.",
    },

    "am": {
        "welcome": (
            "💧 *አምባጊዮርጊስ ውሃ*\n"
            "_የከተማ ውሃ ጽ/ቤት · የደንበኛ አገልግሎት_\n\n"
            "እንኳን ደህና መጡ! የውሃ ሂሳብዎን፣ ፍጆታዎን እና የክፍያ መረጃዎን በቀላሉ ይመልከቱ።\n\n"
            "ከታች ያለውን አገልግሎት ይምረጡ ወይም /help ይጠቀሙ።"
        ),
        "not_linked": (
            "🔐 *የደንበኛ መለያዎን ያገናኙ*\n\n"
            "ከውሃ ጽ/ቤቱ የአንድ ጊዜ ማረጋገጫ ኮድ ይጠይቁ፣ "
            "ከዚያ *መለያ አገናኝ* የሚለውን ይምረጡ።"
        ),
        "register_prompt": (
            "🔗 *ደህንነቱ የተጠበቀ የመለያ ማገናኛ*\n\n"
            "የደንበኛ መለያ ቁጥርዎን እና ባለ 6-አሃዝ OTP በክፍተት ይላኩ፦\n\n"
            "`ATW-00001 482910`\n\n"
            "OTPዎን ለማንም አያጋሩ።"
        ),
        "register_invalid_format": (
            "⚠️ *የላኩት ቅርጸት ትክክል አይደለም*\n\n"
            "የደንበኛ መለያ ቁጥርዎን እና ባለ 6-አሃዝ OTP በክፍተት ይላኩ፦\n"
            "`ATW-00001 482910`"
        ),
        "register_success": (
            "✅ *መለያዎ በተሳካ ሁኔታ ተገናኝቷል*\n\n"
            "እንኳን ደህና መጡ *{name}*!\nየደንበኛ ቁጥር፦ `{code}`"
        ),
        "register_error": "❌ መለያውን ማገናኘት አልተቻለም፦ {error}",
        "register_cancelled": "የመለያ ማገናኘት ተሰርዟል።",
        "payment_instructions": (
            "💳 *የውሃ ሂሳብ ክፍያ*\n\n"
            "1. በተፈቀደ ባንክ ወይም በሞባይል ባንክ ይክፈሉ።\n"
            "2. የባንክ ግብይት ማጣቀሻ ቁጥሩን ይያዙ።\n"
            "3. ቁጥሩን ለውሃ ጽ/ቤት ለማረጋገጫ ያቅርቡ።\n"
            "4. ክፍያዎ ሲረጋገጥ በቴሌግራም መልዕክት ይደርስዎታል።"
        ),
        "help": (
            "📖 *የውሃ አገልግሎቶች*\n\n"
            "🔗 /register — መለያ ያገናኙ\n"
            "🧾 /mybill — የቅርብ ጊዜ ሂሳብ\n"
            "💧 /usage — የውሃ ፍጆታ\n"
            "💳 /payment — የክፍያ መረጃ\n"
            "📚 /history — ያለፉ ሂሳቦችና ክፍያዎች\n"
            "📝 /complaint — ችግር ሪፖርት ያድርጉ\n"
            "📋 /complaints — የቅሬታ ሁኔታ ይመልከቱ\n"
            "🌐 /language — ቋንቋ ይቀይሩ\n\n"
            "ከታች አገልግሎት ይምረጡ።"
        ),

        # Main menu
        "menu_mybill": "🧾 የእኔ ሂሳብ",
        "menu_usage": "💧 የውሃ ፍጆታ",
        "menu_payment": "💳 ክፍያዎች",
        "menu_history": "📚 ታሪክ",
        "menu_register": "🔗 መለያ አገናኝ",
        "menu_complaint": "📝 ቅሬታ ያቅርቡ",
        "menu_complaints": "📋 የቅሬታ ሁኔታ",
        "menu_language": "🌐 ቋንቋ",
        "menu_help": "❓ እገዛ",

        # General
        "cancel": "❌ ሰርዝ",
        "back_menu": "🏠 ዋና ምናሌ",
        "unknown": "ይቅርታ፣ ይህን መልዕክት አልተረዳሁም። ከምናሌው ይምረጡ ወይም /help ይጠቀሙ።",
        "error_generic": "⚠️ ችግር ተፈጥሯል። እባክዎ ቆይተው እንደገና ይሞክሩ።",
        "no_customer": "የተገናኘ የደንበኛ መለያ አልተገኘም።",
        "no_bill": "📭 እስካሁን ሂሳብ የለዎትም።",

        # Bills
        "bill_title": "🧾 *የቅርብ ጊዜ የውሃ ሂሳብ*",
        "bill_customer": "ደንበኛ",
        "bill_customer_id": "የደንበኛ መለያ",
        "bill_number": "የሂሳብ ቁጥር",
        "bill_period": "የሂሳብ ወቅት",
        "bill_consumption": "የውሃ ፍጆታ",
        "bill_total": "ጠቅላላ መጠን",
        "bill_paid": "የተከፈለ መጠን",
        "bill_balance": "ያልተከፈለ ቀሪ ሂሳብ",
        "bill_due": "የመክፈያ የመጨረሻ ቀን",
        "bill_status": "ሁኔታ",
        "bill_not_available": "በአሁኑ ጊዜ የሂሳብ መረጃ የለም።",

        # Water usage
        "usage_title": "💧 *የቅርብ ጊዜ የውሃ ፍጆታ*",
        "usage_none": "እስካሁን የውሃ ቆጣሪ ንባብ አልተመዘገበም።",
        "usage_period": "ወቅት",
        "usage_date": "የንባብ ቀን",
        "usage_previous": "ያለፈው ንባብ",
        "usage_current": "የአሁኑ ንባብ",
        "usage_consumption": "ፍጆታ",

        # Payments
        "payment_title": "💳 *የቅርብ ጊዜ ክፍያዎች*",
        "payment_none": "ምንም የክፍያ ግብይት አልተገኘም።",
        "payment_bank": "ባንክ",
        "payment_reference": "የግብይት ማጣቀሻ",
        "payment_amount": "መጠን",
        "payment_status": "ሁኔታ",

        # History
        "history_title": "📚 *የመለያ ታሪክ*",
        "history_bills": "*የቅርብ ጊዜ ሂሳቦች*",
        "history_payments": "*የቅርብ ጊዜ ክፍያዎች*",
        "history_no_bills": "ያለፉ ሂሳቦች አልተገኙም።",
        "history_no_payments": "ያለፉ ክፍያዎች አልተገኙም።",

        # Complaints
        "complaint_title": "📝 *ቅሬታ ያቅርቡ*",
        "complaint_choose_category": "እባክዎ የቅሬታውን ምድብ ይምረጡ፦",
        "complaint_description": "እባክዎ ችግሩን በመልዕክት ይግለጹ።",
        "complaint_submitted": (
            "✅ *ቅሬታዎ በተሳካ ሁኔታ ተመዝግቧል*\n\n"
            "የቅሬታ ቁጥር፦ `{number}`\nሁኔታ፦ {status}"
        ),
        "complaint_cancelled": "ቅሬታ ማቅረብ ተሰርዟል።",
        "complaint_none": "ምንም የተመዘገበ ቅሬታ የለዎትም።",
        "complaints_title": "📋 *የቅርብ ጊዜ ቅሬታዎች*",
        "complaint_status": "ሁኔታ",
        "complaint_category": "ምድብ",
        "complaint_date": "የቀረበበት ቀን",
        "complaint_invalid_category": "እባክዎ ትክክለኛ የቅሬታ ምድብ ይምረጡ።",
        "complaint_empty": "እባክዎ የችግሩን መግለጫ ያስገቡ።",

        # Language
        "language_title": "🌐 *ቋንቋዎን ይምረጡ*",
        "language_english": "🇬🇧 English",
        "language_amharic": "🇪🇹 አማርኛ",
        "language_saved": "✅ ቋንቋው ወደ አማርኛ ተቀይሯል።",
    },
}


def msg(key: str, lang: str = "en", **kwargs) -> str:
    """Return a translated message, falling back to English when needed."""
    language = lang if lang in MESSAGES else "en"
    template = MESSAGES[language].get(key, MESSAGES["en"].get(key, key))
    return template.format(**kwargs) if kwargs else template
