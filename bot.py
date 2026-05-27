"""
╔══════════════════════════════════════════════════════════════╗
║           Kairozen Store v7 — カイロゼン                      ║
║     Wallet · KHQR · Auto-deliver · Bulk Upload            ║
║     Compatible: Python 3.13 + Termux/Pydroid              ║
║     v5: 🔑 Bakong Relay rbk token                         ║
║         ✅ _khqr_client.check_payment()                    ║
║         🖼️  qr_image(format=bytes) official card           ║
║     v6: 🖼️  gen_qr ប្រើ qr_image ផ្ទាល់                      ║
║     v7: 📦 Auto-install pillow+qrcode ពេល start            ║
║         ✅ Official KHQR card ដូច Bakong Relay             ║
║     v8: 🎨 Beautiful PIL QR card — gradient header        ║
║         💎 Semicircle cutouts · QR border · $ shadow      ║
╚══════════════════════════════════════════════════════════════╝
"""

import json, time, threading, logging, io, os, hashlib, subprocess, sys

# ─── Load .env file (if exists) ───
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # dotenv optional — env vars can be set directly in system

# ═══ Auto-install dependencies ═══
def _ensure_deps():
    pkgs = {"PIL": "pillow", "qrcode": "qrcode"}
    for mod, pkg in pkgs.items():
        try:
            __import__(mod)
        except ImportError:
            print(f"📦 Installing {pkg}...")
            subprocess.run(
                [sys.executable, "-m", "pip", "install", pkg, "--break-system-packages", "-q"],
                check=False
            )
_ensure_deps()

import requests as http
import telebot
from telebot.types import (
    ReplyKeyboardMarkup, KeyboardButton,
    InlineKeyboardMarkup, InlineKeyboardButton
)
_khqr_client = None   # init ក្រោយ BAKONG_TOKEN load

# ═══ CONFIG ═══
TOKEN          = os.getenv("TELEGRAM_TOKEN", "")
ADMIN_ID       = int(os.getenv("ADMIN_ID", "0"))
# ═══ BAKONG CONFIG ═══
# ទទួល Token: https://bakongrelay.com → Login → Get RBK Token
BAKONG_TOKEN   = os.getenv("BAKONG_TOKEN", "")
BANK_ACCOUNT   = os.getenv("BANK_ACCOUNT", "yourname@bkrt")
MERCHANT_NAME  = "Kairozen Store"           # ← ឈ្មោះ shop
MERCHANT_CITY  = "Phnom Penh"              # ← ទីក្រុង
POLL_INTERVAL  = 3       # v119: poll រៀង 3 វិ — លឿនជាង
QR_EXPIRE_SEC  = 600     # v119: 10 នាទី — user មានពេលគ្រប់គ្រាន់
CHANNEL_ID       = int(os.getenv("CHANNEL_ID", "0"))
CHANNEL_USERNAME = os.getenv("CHANNEL_USERNAME", "@your_channel")

# ═══ AI CONFIG (Groq — Free + ខ្មែរល្អ) ═══
# ទទួល API Key ពីទីនេះ: https://console.groq.com
GROQ_API_KEY   = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL     = "llama-3.3-70b-versatile"   # ល្អបំផុតសម្រាប់ខ្មែរ (free)
GROQ_API_URL   = "https://api.groq.com/openai/v1/chat/completions"
AI_ENABLED     = GROQ_API_KEY != "YOUR_GROQ_API_KEY"

# ═══ STOCK ALERT CONFIG ═══
STOCK_ALERT_MIN = 5    # notify admin ពេល stock ≤ 5

# ═══ FILES ═══
PRODUCTS_FILE  = "shop_products.json"
ORDERS_FILE    = "shop_orders.json"
STOCK_FILE     = "shop_stock.json"
WALLETS_FILE   = "shop_wallets.json"
DEPOSITS_FILE  = "shop_deposits.json"
USERS_FILE     = "shop_users.json"
BG_FILE        = "shop_khqr_bg.jpg"
FREE_STOCK_FILE   = "shop_free_stock.json"
FREE_CLAIMED_FILE = "shop_free_claimed.json"
SETTINGS_FILE     = "shop_settings.json"
SEEN_TXN_FILE     = "shop_seen_txn.json"
REFERRAL_FILE     = "shop_referrals.json"
LANG_FILE         = "shop_lang.json"
GUIDE_FILE        = "shop_guides.json"   # { "login": "file_id", "prod_id": "file_id", ... }
ACTIVITY_FILE     = "shop_activity.json" # v92: daily active user tracking
STATS_FILE        = "shop_stats.json"    # v98: persistent sale counters
GMAIL_STOCK_FILE  = "shop_gmail_stock.json"  # v115: Gmail stock per upgrade product
# gmail_stock = { "prod_id": ["gmail1@gmail.com", "gmail2@gmail.com", ...], ... }

REFERRAL_BONUS    = 0.25   # USD ទទួលពេល refer ១ នាក់ទិញដំបូង

logging.basicConfig(format="%(asctime)s [%(levelname)s] %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)

# ═══ HELPERS ═══
def load(f, d):
    try: return json.load(open(f))
    except Exception: return d

def save(f, data):
    json.dump(data, open(f, "w"), ensure_ascii=False, indent=2)

# ═══ DEFAULT PRODUCTS & STOCK ═══
DEFAULT_PRODUCTS = [
    {
        "id":   "capcutpro",
        "name": "CapCut Pro",
        "icon": "✂️",
        "desc": "CapCut Pro · Auto Re-new · Auto-deliver",
        "plans": [
            {"label": "1 ខែ Auto Re-new", "price": 1.99},
            {"label": "35 ថ្ងៃ",          "price": 2.99},
            {"label": "6 ខែ",             "price": 14.99},
            {"label": "12 ខែ",            "price": 24.99},
        ]
    },
    {
        "id":   "fb_usa_2025",
        "name": "Facebook USA 2025",
        "icon": "📘",
        "desc": "Facebook Account USA 2025 · Auto-deliver · Format: UID|Password|Token",
        "original_price": 1.00,
        "plans": [
            {"label": "x1  — $1.00/acc",  "price": 1.00,  "qty": 1},
            {"label": "x10 — $0.80/acc ⭐","price": 0.80,  "qty": 10},
            {"label": "x20 — $0.80/acc",  "price": 0.80,  "qty": 20},
            {"label": "x30 — $0.80/acc",  "price": 0.80,  "qty": 30},
            {"label": "x40 — $0.80/acc",  "price": 0.80,  "qty": 40},
            {"label": "x50 — $0.80/acc",  "price": 0.80,  "qty": 50},
        ]
    },
]

DEFAULT_STOCK = {
    "capcutpro": [],
    "fb_usa_2025": [],
    # ← Admin upload stock តាមរយៈ bot admin panel
}

# ═══ STATE ═══
products  = load(PRODUCTS_FILE, DEFAULT_PRODUCTS)
orders    = load(ORDERS_FILE, {})
stock     = load(STOCK_FILE, DEFAULT_STOCK)
wallets   = load(WALLETS_FILE, {})
deposits  = load(DEPOSITS_FILE, {})
seen_txn  = set(load(SEEN_TXN_FILE, []))
waiting   = {}
lang_cooldown = {}   # uid -> timestamp; prevent duplicate lang-toggle spam
users_db  = load(USERS_FILE, {})
free_stock   = load(FREE_STOCK_FILE, [])
free_claimed = load(FREE_CLAIMED_FILE, [])
settings     = load(SETTINGS_FILE, {
    "channel_id":       CHANNEL_ID,
    "channel_username": CHANNEL_USERNAME,
})
referrals    = load(REFERRAL_FILE, {})
# referrals = { "uid": { "referred_by": uid, "refs": [uid,...], "rewarded": [uid,...] } }
user_lang    = load(LANG_FILE, {})
guides       = load(GUIDE_FILE, {})
# guides = { "login": "file_id_video", "capcutpro": "file_id_video", ... }
activity_log = load(ACTIVITY_FILE, {})
# activity_log = { "YYYY-MM-DD": {"active": [uid,...], "new": [uid,...]} }
shop_stats   = load(STATS_FILE, {"total_delivered": 0, "total_users_served": 0})
# shop_stats = { "total_delivered": N, "total_users_served": N }
gmail_stock  = load(GMAIL_STOCK_FILE, {})
# gmail_stock = { "prod_id": ["gmail1@gmail.com", ...], ... }

def save_seen_txn():
    save(SEEN_TXN_FILE, list(seen_txn))

# ═══ LANGUAGE ═══
STRINGS = {
    "kh": {
        "welcome": (
            "✨ <b>Kairozen Shop</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "⚡ ទទួលភ្លាម · 🔒 សុវត្ថិភាព · 24/7\n"
            "💎 ផលិតផលឌីជីថលដ៏ល្អ\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "👇 <b>ចាប់ផ្ដើម:</b>"
        ),
        "products":    "🛍️ <b>Shop</b>\n✨ ជ្រើស Product:",
        "sold_out":    "🔴 អស់ Stock",
        "wallet":      "💳 ដាក់លុយ",
        "my_orders":   "📦 ការបញ្ជាទិញ",
        "free_acc":    "🎁 Free Drop",
        "contact":     "💬 ជំនួយ",
        "about":       "ℹ️ អំពីហាង",
        "referral":    "🔗 បញ្ចូលមិត្ត",
        "lang_toggle": "🌐 EN | 中文",
        "balance_msg": "💰 Balance: <b>${:.2f}</b>",
        "cancel":      "✕ បោះបង់",
        "wallet_menu_title": (
            "💳 <b>Wallet</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "💵 Balance: <b>${:.2f}</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━"
        ),
        "deposit_choose_amt": (
            "💳 <b>ដាក់លុយ KHQR</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "⚡ ជ្រើស Amount:"
        ),
        "scan_to_pay": (
            "📲 <b>ស្កែន QR ដើម្បីបង់</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "📱 បើ App ធនាគារ → ស្កែន QR\n"
            "✅ ABA · ACLEDA · Wing · TrueMoney\n"
            "⏰ ផុតកំណត់ 5 នាទី!\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "⚡ ស្កែន <b>តែម្ដង</b> — លុយចូល Wallet ភ្លាម!"
        ),
        "pay_success": (
            "✅ <b>ការទូទាត់ជោគជ័យ!</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "💵 បន្ថែម: <b>+${:.2f}</b>\n"
            "💰 Balance: <b>${:.2f}</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "🙏 អរគុណ!"
        ),
        "buy_confirm":      "⚡ <b>ការបញ្ជាទិញបានបញ្ជាក់!</b>\n⏳ កំពុង Deliver...",
        "order_success":    "🎉 <b>Deliver បានសម្រេច!</b>",
        "insufficient_bal": "❌ Balance មិនគ្រប់: <b>${:.2f}</b>\n💡 ចុច 💳 ដាក់លុយ ដើម្បីបន្ថែម!",
    },
    "en": {
        "welcome": (
            "✨ <b>Kairozen Shop</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "⚡ Instant · 🔒 Secure · 24/7 Auto\n"
            "💎 Premium Digital Products\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "👇 <b>Get Started:</b>"
        ),
        "products":    "🛍️ <b>Shop</b>\n✨ Choose a Product:",
        "sold_out":    "🔴 Sold Out",
        "wallet":      "💳 Top Up",
        "my_orders":   "📦 My Orders",
        "free_acc":    "🎁 Free Drop",
        "contact":     "💬 Support",
        "about":       "ℹ️ About",
        "referral":    "🔗 Invite & Earn",
        "lang_toggle": "🌐 中文 | ខ្មែរ",
        "balance_msg": "💰 Balance: <b>${:.2f}</b>",
        "cancel":      "✕ Cancel",
        "wallet_menu_title": (
            "💳 <b>Wallet</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "💵 Balance: <b>${:.2f}</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━"
        ),
        "deposit_choose_amt": (
            "💳 <b>Top Up via KHQR</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "⚡ Choose Amount:"
        ),
        "scan_to_pay": (
            "📲 <b>Scan to Pay</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "📱 Open Banking App → Scan QR\n"
            "✅ ABA · ACLEDA · Wing · TrueMoney\n"
            "⏰ Expires in 5 mins!\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "⚡ Scan <b>once</b> — wallet tops up instantly!"
        ),
        "pay_success": (
            "✅ <b>Payment Success!</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "💵 Added: <b>+${:.2f}</b>\n"
            "💰 Balance: <b>${:.2f}</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "🙏 Thank you!"
        ),
        "buy_confirm":      "⚡ <b>Order Confirmed!</b>\n⏳ Delivering...",
        "order_success":    "🎉 <b>Delivered!</b>",
        "insufficient_bal": "❌ Insufficient balance: <b>${:.2f}</b>\n💡 Tap 💳 Top Up to add funds!",
    },
    "cn": {
        "welcome": (
            "✨ <b>Kairozen Shop</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "⚡ 即时 · 🔒 安全 · 24/7 自动\n"
            "💎 高品质数字产品\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "👇 <b>开始选购：</b>"
        ),
        "products":    "🛍️ <b>商城</b>\n✨ 请选择产品：",
        "sold_out":    "🔴 已售罄",
        "wallet":      "💳 充值",
        "my_orders":   "📦 我的订单",
        "free_acc":    "🎁 免费领取",
        "contact":     "💬 客服支持",
        "about":       "ℹ️ 关于我们",
        "referral":    "🔗 邀请有奖",
        "lang_toggle": "🌐 ខ្មែរ | EN",
        "balance_msg": "💰 余额：<b>${:.2f}</b>",
        "cancel":      "✕ 取消",
        "wallet_menu_title": (
            "💳 <b>钱包</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "💵 当前余额：<b>${:.2f}</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━"
        ),
        "deposit_choose_amt": (
            "💳 <b>KHQR 充值</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "⚡ 请选择充值金额："
        ),
        "scan_to_pay": (
            "📲 <b>扫码支付</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "📱 打开银行APP → 扫描 → 完成！\n"
            "✅ 支持 ABA · ACLEDA · Wing · TrueMoney\n"
            "⏰ 二维码5分钟后失效！\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "⚡ 只需扫描 <b>一次</b> — 余额立即到账！"
        ),
        "pay_success": (
            "✅ <b>充值成功！</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "💵 充值：<b>+${:.2f}</b>\n"
            "💰 余额：<b>${:.2f}</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "🙏 感谢您！"
        ),
        "buy_confirm":      "⚡ <b>订单已确认！</b>\n⏳ 正在交付...",
        "order_success":    "🎉 <b>交付成功！</b>",
        "insufficient_bal": "❌ 余额不足：<b>${:.2f}</b>\n💡 点击 💳 充值 来增加余额！",
    },
}

# ── Restore customized settings AFTER STRINGS is defined ──
if settings.get("welcome_kh"): STRINGS["kh"]["welcome"] = settings["welcome_kh"]
if settings.get("welcome_en"): STRINGS["en"]["welcome"] = settings["welcome_en"]
if settings.get("welcome_cn"): STRINGS["cn"]["welcome"] = settings["welcome_cn"]
if settings.get("qr_expire_minutes"): QR_EXPIRE_SEC = int(settings["qr_expire_minutes"]) * 60
if settings.get("stock_alert_min"):   STOCK_ALERT_MIN = int(settings["stock_alert_min"])

def get_lang(uid):
    return user_lang.get(str(uid), "kh")

def t(uid, key, *args):
    lang = get_lang(uid)
    s = STRINGS.get(lang, STRINGS["kh"]).get(key) or STRINGS["kh"].get(key, key)
    return s.format(*args) if args else s

def toggle_lang(uid):
    """Cycle: kh -> en -> cn -> kh  (3-second cooldown to prevent spam)"""
    uid_str = str(uid)
    now = time.time()
    if now - lang_cooldown.get(uid_str, 0) < 3.0:
        return False   # blocked by cooldown
    lang_cooldown[uid_str] = now
    cycle = {"kh": "en", "en": "cn", "cn": "kh"}
    user_lang[uid_str] = cycle.get(get_lang(uid), "kh")
    save(LANG_FILE, user_lang)
    return True

def lang_flag(uid):
    return {"kh": "🇰🇭 ខ្មែរ", "en": "🇬🇧 English", "cn": "🇨🇳 中文"}.get(get_lang(uid), "🇰🇭")

# ═══ REFERRAL ═══
def get_ref(uid):
    return referrals.setdefault(str(uid), {"refs": [], "rewarded": [], "referred_by": None})

def register_referral(new_uid, referrer_uid):
    """ចុះឈ្មោះ referral ពេល user ថ្មី join តាម link"""
    new_uid_str = str(new_uid)
    ref_uid_str = str(referrer_uid)
    if new_uid_str == ref_uid_str: return
    data = get_ref(new_uid)
    if data.get("referred_by"): return  # already referred
    data["referred_by"] = ref_uid_str
    save(REFERRAL_FILE, referrals)
    ref_data = get_ref(referrer_uid)
    if new_uid_str not in ref_data["refs"]:
        ref_data["refs"].append(new_uid_str)
        save(REFERRAL_FILE, referrals)

def try_reward_referrer(buyer_uid):
    """ផ្តល់ bonus ទៅ referrer ពេល buyer ទិញដំបូង"""
    buyer_str = str(buyer_uid)
    data = get_ref(buyer_uid)
    referrer_str = data.get("referred_by")
    if not referrer_str: return
    ref_data = get_ref(int(referrer_str))
    if buyer_str in ref_data.get("rewarded", []): return
    # ── Give bonus ──
    add_bal(int(referrer_str), REFERRAL_BONUS)
    ref_data.setdefault("rewarded", []).append(buyer_str)
    save(REFERRAL_FILE, referrals)
    try:
        bot.send_message(int(referrer_str),
            f"🎉 <b>Referral Bonus!</b>\n"
            f"មិត្តរបស់អ្នកទើបទិញ!\n"
            f"💰 +${REFERRAL_BONUS:.2f} ចូល Wallet ហើយ!\n"
            f"💼 Balance: <b>${bal(int(referrer_str)):.2f}</b>",
            parse_mode="HTML")
    except Exception: pass

def show_referral(uid):
    bot_info = bot.get_me()
    link = f"https://t.me/{bot_info.username}?start=ref{uid}"
    data = get_ref(uid)
    total_refs    = len(data.get("refs", []))
    total_rewarded= len(data.get("rewarded", []))
    earned        = round(total_rewarded * REFERRAL_BONUS, 2)
    lang = get_lang(uid)
    if lang == "cn":
        msg = (
            f"🔗 <b>邀请有奖计划</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"👥 邀请好友 → 获得 <b>${REFERRAL_BONUS:.2f}</b> 到钱包！\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"🔗 您的邀请链接：\n<code>{link}</code>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"👥 已邀请：<b>{total_refs}</b> 人\n"
            f"✅ 已奖励：<b>{total_rewarded}</b> 人\n"
            f"💰 已赚取：<b>${earned:.2f}</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📢 分享到 Facebook, TikTok, Telegram！"
        )
    elif lang == "en":
        msg = (
            f"🔗 <b>Referral Program</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"👥 Refer a friend → Get <b>${REFERRAL_BONUS:.2f}</b> in Wallet!\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"🔗 Your Link:\n<code>{link}</code>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"👥 Referred:  <b>{total_refs}</b>\n"
            f"✅ Rewarded:  <b>{total_rewarded}</b>\n"
            f"💰 Earned:    <b>${earned:.2f}</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📢 Share on Facebook, TikTok, Telegram!"
        )
    else:
        msg = (
            f"🔗 <b>បញ្ចូលមិត្ត — ទទួលលុយ</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"👥 Refer មិត្ត → ទទួល <b>${REFERRAL_BONUS:.2f}</b> ក្នុង Wallet!\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"🔗 Link របស់អ្នក:\n<code>{link}</code>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"👥 Referred:  <b>{total_refs}</b> នាក់\n"
            f"✅ Rewarded:  <b>{total_rewarded}</b> នាក់\n"
            f"💰 Earned:    <b>${earned:.2f}</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📢 Share link ទៅ Facebook, TikTok, Telegram!"
        )
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("📋 Copy Link", url=link)]])
    bot.send_message(uid, msg, parse_mode="HTML", reply_markup=kb)

def get_channel_id():       return settings.get("channel_id", CHANNEL_ID)
def get_channel_username(): return settings.get("channel_username", CHANNEL_USERNAME)

# ── បញ្ចូល default ប្រសិនបើ file ទទេ ──
if not products:
    products = DEFAULT_PRODUCTS
    save(PRODUCTS_FILE, products)
if not stock:
    stock = DEFAULT_STOCK
    save(STOCK_FILE, stock)

bot = telebot.TeleBot(TOKEN, parse_mode=None)

def track_user(message):
    u   = message.from_user
    uid = str(message.chat.id)
    now = int(time.time())
    existing = users_db.get(uid, {})
    is_new = uid not in users_db

    users_db[uid] = {
        "name":       u.first_name or "",
        "username":   u.username or "",
        "last_seen":  now,
        "joined":     existing.get("joined") or now,
        "joined_at":  existing.get("joined_at") or now,
        "msg_count":  existing.get("msg_count", 0) + 1,
        # preserve ban status
        "banned":     existing.get("banned", False),
        "ban_reason": existing.get("ban_reason", ""),
    }
    if not users_db[uid]["banned"]:
        users_db[uid].pop("banned", None)
        users_db[uid].pop("ban_reason", None)
    save(USERS_FILE, users_db)

    # ── v92: Daily Activity Log ──
    today = time.strftime("%Y-%m-%d", time.localtime(now))
    day   = activity_log.setdefault(today, {"active": [], "new": []})
    if uid not in day["active"]:
        day["active"].append(uid)
    if is_new and uid not in day["new"]:
        day["new"].append(uid)
    save(ACTIVITY_FILE, activity_log)

def is_banned(uid):
    return bool(users_db.get(str(uid), {}).get("banned"))

# ═══ WALLET ═══
def bal(uid): return float(wallets.get(str(uid), 0))
def add_bal(uid, amt):
    wallets[str(uid)] = round(bal(uid) + amt, 2)
    save(WALLETS_FILE, wallets)
def ded_bal(uid, amt):
    if bal(uid) < amt: return False
    wallets[str(uid)] = round(bal(uid) - amt, 2)
    save(WALLETS_FILE, wallets)
    return True

# ═══ GUIDE VIDEO (v55) ═══
def show_guide(uid):
    """បង្ហាញ guide menu — login + products"""
    btns = [[InlineKeyboardButton("🔑 របៀប Login / ដាក់លុយ", callback_data="guide:login")]]
    for p in products:
        vid = guides.get(p["id"], "")
        status = "✅" if vid else "📹"
        btns.append([InlineKeyboardButton(
            f"{status} {p['icon']} {p['name']}",
            callback_data=f"guide:prod:{p['id']}"
        )])
    bot.send_message(uid,
        "📹 <b>ណែនាំ — Tutorial Videos</b>\n"
        "━━━━━━━━━━━━━━━━━━\n"
        "ជ្រើស product ដើម្បីមើល video ណែនាំ\nរបៀប login / ប្រើ account!",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(btns))

def send_guide_video(uid, key, title):
    """ផ្ញើ guide video ឬ placeholder"""
    vid = guides.get(key, "")
    if vid:
        try:
            bot.send_video(uid, vid,
                caption=f"📹 <b>ណែនាំ: {title}</b>",
                parse_mode="HTML")
            return
        except Exception:
            pass
    # No video yet
    bot.send_message(uid,
        f"📹 <b>ណែនាំ: {title}</b>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"⏳ Video នៅមិនទាន់ upload ទេ\n"
        f"សូមចាំ ឬ ទាក់ទង Admin!",
        parse_mode="HTML")

# ── Admin: Manage Guide Videos ──
def show_guide_admin(uid):
    """Admin panel: upload/delete guide videos"""
    btns = [[InlineKeyboardButton("🔑 Login / ដាក់លុយ", callback_data="gadmin:login")]]
    for p in products:
        vid = guides.get(p["id"], "")
        status = "✅" if vid else "❌"
        btns.append([InlineKeyboardButton(
            f"{status} {p['icon']} {p['name']}",
            callback_data=f"gadmin:prod:{p['id']}"
        )])
    lines = []
    for k, v in guides.items():
        label = "Login/ដាក់លុយ" if k == "login" else next((p["name"] for p in products if p["id"] == k), k)
        lines.append(f"  {'✅' if v else '❌'} {label}")
    bot.send_message(uid,
        "📹 <b>Admin — Guide Videos</b>\n"
        "━━━━━━━━━━━━━━━━━━\n"
        + ("\n".join(lines) if lines else "  (គ្មាន)") +
        "\n━━━━━━━━━━━━━━━━━━\n"
        "ចុច button ដើម្បី upload/delete video:",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(btns))

# ═══ SETTINGS ═══
def show_settings(uid):
    ch_id  = settings.get("channel_id", "មិនទាន់កំណត់")
    ch_usr = settings.get("channel_username", "មិនទាន់កំណត់")
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("📢 កំណត់ Channel Username", callback_data="set:channel_username")],
        [InlineKeyboardButton("🆔 កំណត់ Channel ID", callback_data="set:channel_id")],
    ])
    bot.send_message(uid,
        f"⚙️ <b>Settings</b>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"📢 Channel: <b>{ch_usr}</b>\n"
        f"🆔 Channel ID: <code>{ch_id}</code>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"ជ្រើសសម្រាប់កែ:",
        parse_mode="HTML", reply_markup=kb)

# ═══ FREE ACCOUNT ═══
def is_member(uid):
    try:
        member = bot.get_chat_member(get_channel_id(), uid)
        return member.status in ("member", "administrator", "creator")
    except Exception:
        return False

def free_join_kb(uid=None):
    uname = get_channel_username().lstrip("@")
    _lang = get_lang(uid) if uid else "kh"
    if _lang == "cn":
        join_txt  = "📢 加入频道"
        check_txt = "✅ 我已加入 — 检查！"
    elif _lang == "en":
        join_txt  = "📢 Join Channel"
        check_txt = "✅ I Joined — Check!"
    else:
        join_txt  = "📢 ចូល Channel"
        check_txt = "✅ ខ្ញុំចូលហើយ — Check!"
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(join_txt,  url=f"https://t.me/{uname}")],
        [InlineKeyboardButton(check_txt, callback_data="free:check")],
    ])

def deliver_free_account(uid):
    uid_str = str(uid)
    acc = free_stock.pop(0)
    free_claimed.append(uid_str)
    save(FREE_STOCK_FILE, free_stock)
    save(FREE_CLAIMED_FILE, free_claimed)
    acc_text = "\n".join(f"  <b>{k}:</b> <code>{v}</code>" for k, v in acc.items())
    _lang = get_lang(uid)
    if _lang == "cn":
        msg = (
            f"🎁 <b>您的免费账号！</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"{acc_text}\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"⚠️ 每人仅限一次 — 请妥善使用！"
        )
    elif _lang == "en":
        msg = (
            f"🎁 <b>Your Free Account!</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"{acc_text}\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"⚠️ One per person — use it wisely!"
        )
    else:
        msg = (
            f"🎁 <b>Free Account របស់អ្នក!</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"{acc_text}\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"⚠️ ម្នាក់ 1 លើក — សូមប្រើប្រាស់ដោយប្រុងប្រយ័ត្ន!"
        )
    bot.send_message(uid, msg, parse_mode="HTML")
    try:
        bot.send_message(ADMIN_ID,
            f"🎁 Free Account ត្រូវបានទទួល\n👤 uid: <code>{uid}</code>\n📦 Free Stock នៅសល់: <b>{len(free_stock)}</b>",
            parse_mode="HTML")
    except Exception: pass

def handle_free_account(uid):
    uid_str = str(uid)
    _lang = get_lang(uid)
    if uid_str in free_claimed:
        if _lang == "cn":
            bot.send_message(uid, "❌ <b>您已领取过免费账号！</b>\n每人只能领取一次。", parse_mode="HTML")
        elif _lang == "en":
            bot.send_message(uid, "❌ <b>You've already claimed a Free Account!</b>\nOne per person only.", parse_mode="HTML")
        else:
            bot.send_message(uid, "❌ <b>អ្នកបានទទួល Free Account រួចហើយ!</b>\nម្នាក់អាចទទួលបានតែ 1 លើកប៉ុណ្ណោះ។", parse_mode="HTML")
        return
    if not free_stock:
        if _lang == "cn":
            bot.send_message(uid, "😔 <b>免费账号已领完！</b>\n请明天再来，或在 🛍️ 商城购买。", parse_mode="HTML")
        elif _lang == "en":
            bot.send_message(uid, "😔 <b>Free Accounts are all gone!</b>\nCheck back tomorrow or buy from 🛍️ Shop.", parse_mode="HTML")
        else:
            bot.send_message(uid, "😔 <b>Free Account អស់ហើយ!</b>\nសូមចាំថ្ងៃក្រោយ ឬ ទិញក្នុង 🛍️ Shop។", parse_mode="HTML")
        return
    if is_member(uid):
        deliver_free_account(uid)
        return
    # Not member yet — show join button
    if _lang == "cn":
        join_msg = (
            f"🎁 <b>免费账号</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📢 请先加入我们的频道\n"
            f"然后点击 <b>✅ 我已加入</b> 领取账号！\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📦 剩余免费账号：<b>{len(free_stock)}</b>"
        )
    elif _lang == "en":
        join_msg = (
            f"🎁 <b>Free Account</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📢 Join our Channel first\n"
            f"Then tap <b>✅ I Joined</b> to get your account!\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📦 Free Stock left: <b>{len(free_stock)}</b>"
        )
    else:
        join_msg = (
            f"🎁 <b>Free Account</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📢 សូមចូល Channel របស់យើង\n"
            f"រួចចុច <b>✅ ខ្ញុំចូលហើយ</b> ដើម្បីទទួល Account!\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📦 Free Stock នៅសល់: <b>{len(free_stock)}</b>"
        )
    bot.send_message(uid, join_msg, parse_mode="HTML", reply_markup=free_join_kb(uid))

def show_free_stock_admin(uid):
    total = len(free_stock)
    claimed = len(free_claimed)
    bot.send_message(uid,
        f"🎁 <b>Free Account Stock</b>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"📦 នៅសល់: <b>{total}</b>\n"
        f"✅ បានទទួល: <b>{claimed}</b> នាក់\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"ផ្ញើ accounts ក្នុង format:\n<code>email|password</code>\n(ច្រើនបន្ទាត់បាន)",
        parse_mode="HTML", reply_markup=cancel_kb())
    waiting[uid] = {"step": "free_stock_input"}
def main_kb(uid=None):
    kb = ReplyKeyboardMarkup(resize_keyboard=True)
    _lang = get_lang(uid) if uid else "kh"
    if _lang == "cn":
        kb.row("🛍️ 立即购买")
        kb.row("💳 充值钱包", "👤 我的资料")
        kb.row("📦 我的订单")
        kb.row("🌐 ខ្មែរ | EN")
    elif _lang == "en":
        kb.row("🛍️ Shop Now")
        kb.row("💳 Top Up", "👤 Profile")
        kb.row("📦 My Orders")
        kb.row("🌐 中文 | ខ្មែរ")
    else:  # kh
        kb.row("🛍️ ទិញឥឡូវ")
        kb.row("💳 ដាក់លុយ", "👤 គណនី")
        kb.row("📦 ការបញ្ជាទិញ")
        kb.row("🌐 EN | 中文")
    return kb

def admin_kb():
    kb = ReplyKeyboardMarkup(resize_keyboard=True)
    kb.row("🛍️ Products",      "📦 All Orders")
    kb.row("💰 Wallet",        "📊 Stats")
    kb.row("👥 Users",         "💳 Deposits")
    kb.row("📦 Stock",         "➕ Add Stock")
    kb.row("📤 Bulk Upload",   "🎁 Free Stock")
    kb.row("📧 Gmail Stock",   "🗑️ Del Product")
    kb.row("➕ Add Product",   "✏️ Edit Price")
    kb.row("💸 Add Balance",   "🖼️ QR Background")
    kb.row("📢 Broadcast",     "🎬 Guide Videos")
    kb.row("🎨 Custom Emoji",  "⚙️ Settings")
    kb.row("🤖 Admin AI",      "🔄 Refresh")
    return kb

def cancel_kb():
    kb = ReplyKeyboardMarkup(resize_keyboard=True)
    kb.row("✕ Cancel")
    return kb

def wallet_kb():
    kb = ReplyKeyboardMarkup(resize_keyboard=True)
    kb.row("💳 Deposit KHQR", "💰 Balance")
    kb.row("← Back")
    return kb

# ═══ INLINE KEYBOARDS ═══
def products_kb():
    """Product list — GenZ style v107"""
    btns = []
    for i, p in enumerate(products):
        cnt   = len(stock.get(p["id"], []))
        price = p["plans"][0]["price"] if p.get("plans") else 0
        icon  = p.get("icon", "🛍️")
        if cnt > 0:
            badge = "🟢" if cnt > 5 else "🟡"
            label = f"{icon} {p['name']}  ·  ${price:.2f}  {badge}"
        else:
            label = f"🔴 {p['name']}  ·  SOLD OUT"
        btns.append([InlineKeyboardButton(label, callback_data=f"prod:{p['id']}")])
    btns.append([InlineKeyboardButton("🔄 Refresh", callback_data="refresh:products")])
    return InlineKeyboardMarkup(btns) if btns else None

def product_icon_tag(p: dict) -> str:
    ceid = p.get("custom_emoji_id", "")
    html = fmt_custom_emoji(ceid)
    if html:
        return html
    return p.get("icon", "🛍️")

def plans_kb(pid, plans):
    btns = []
    for i, p in enumerate(plans):
        qty   = p.get("qty", 1)
        total = p["price"] * qty
        if qty > 1:
            label = f"{'🔥 ' if qty >= 10 else '✨ '}{p['label']}  —  ${total:.2f}"
        else:
            label = f"💎 {p['label']}  —  ${total:.2f}"
        btns.append([InlineKeyboardButton(label, callback_data=f"plan:{pid}:{i}")])
    btns.append([InlineKeyboardButton("← Back", callback_data="back:products")])
    return InlineKeyboardMarkup(btns)

def confirm_kb(oid, has_wal, amt, balance):
    btns = []
    if balance >= amt and amt > 0:
        btns.append([InlineKeyboardButton(f"⚡ Pay with Wallet  ${balance:.2f}", callback_data=f"payw:{oid}")])
    btns.append([InlineKeyboardButton("💳 Pay via KHQR", callback_data=f"pay:{oid}")])
    btns.append([InlineKeyboardButton("✕ Cancel",        callback_data=f"cancel:{oid}")])
    return InlineKeyboardMarkup(btns)

def qty_kb(pid, plan_idx, qty):
    prod = next((p for p in products if p["id"] == pid), None)
    if not prod or plan_idx >= len(prod.get("plans", [])):
        return InlineKeyboardMarkup([[InlineKeyboardButton("❌ Error", callback_data="noop")]])
    plan      = prod["plans"][plan_idx]
    stock_cnt = len(stock.get(pid, []))
    total     = plan["price"] * qty
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("－", callback_data=f"qty:{pid}:{plan_idx}:{max(1,qty-1)}"),
            InlineKeyboardButton(f"  {qty}  ", callback_data="noop"),
            InlineKeyboardButton("＋", callback_data=f"qty:{pid}:{plan_idx}:{min(stock_cnt,qty+1)}"),
        ],
        [InlineKeyboardButton(f"🛍️ Buy {qty}  ·  ${total:.2f}", callback_data=f"buy:{pid}:{plan_idx}:{qty}")],
        [InlineKeyboardButton("← Back", callback_data=f"prod:{pid}")],
    ])

def deposit_preset_kb():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("$1",  callback_data="depamt:1"),
         InlineKeyboardButton("$2",  callback_data="depamt:2"),
         InlineKeyboardButton("$5",  callback_data="depamt:5")],
        [InlineKeyboardButton("$10", callback_data="depamt:10"),
         InlineKeyboardButton("$20", callback_data="depamt:20"),
         InlineKeyboardButton("$50", callback_data="depamt:50")],
        [InlineKeyboardButton("✏️ Custom Amount", callback_data="depamt:custom")],
    ])

EMOJI_LIST = [
    ["🎬","📺","🎵","🎮","🎯"],
    ["🤖","🧠","💡","🔥","⚡"],
    ["🛡️","🔑","💎","🌟","👑"],
    ["📱","💻","🖥️","🗂️","📦"],
    ["🎁","🛍️","💳","💰","🏆"],
]

def emoji_kb():
    btns = [[InlineKeyboardButton(e, callback_data=f"icon:{e}") for e in row] for row in EMOJI_LIST]
    btns.append([InlineKeyboardButton("✏️ Custom", callback_data="icon:custom")])
    return InlineKeyboardMarkup(btns)

# ═══ CUSTOM EMOJI / STICKER ID HELPERS (v53) ═══
def fmt_custom_emoji(emoji_id: str) -> str:
    """HTML tag សម្រាប់ custom emoji — validate ID មុន render"""
    if not emoji_id:
        return ""
    # Valid custom emoji ID = numeric string, យ៉ាងតិច 10 digits
    eid = emoji_id.strip()
    if not eid.isdigit() or len(eid) < 10:
        return ""
    return f'<tg-emoji emoji-id="{eid}">⭐</tg-emoji>'

def get_product_icon_html(p: dict) -> str:
    """icon HTML សម្រាប់ product (custom emoji ឬ emoji ធម្មតា)"""
    ceid = p.get("custom_emoji_id", "")
    html = fmt_custom_emoji(ceid)
    if html:
        return html
    return p.get("icon", "🛍")

# ── Custom emoji ក្នុង Reply Keyboard buttons ──
# shop_btn_emoji.json → { "key": "emoji_id_or_emoji_text" }
# key: products, orders, free, wallet, referral, contact, about, lang
BTN_EMOJI_FILE = "shop_btn_emoji.json"
btn_emoji = load(BTN_EMOJI_FILE, {
    "products": "",   # custom emoji ID ឬ emoji ធម្មតា ឧ: "🛍" ឬ "5123456789012345"
    "orders":   "",
    "free":     "",
    "wallet":   "",
    "referral": "",
    "contact":  "",
    "about":    "",
})

def save_btn_emoji():
    save(BTN_EMOJI_FILE, btn_emoji)

def bicon(key: str) -> str:
    """យក custom emoji text/ID សម្រាប់ button prefix"""
    return btn_emoji.get(key, "")

# Default button labels — ត្រូវ match ក្នុង handle_message
BTN_PRODUCTS  = "🛍️ Shop Now"
BTN_ORDERS    = "📦 My Orders"
BTN_ALL_ORDERS= "📦 All Orders"
BTN_FREE      = "🎁 Free Drop"
BTN_WALLET    = "💳 Top Up"
BTN_PROFILE   = "👤 Profile"
BTN_REFERRAL  = ""
BTN_CONTACT   = "💬 Support"
BTN_ABOUT     = "ℹ️ About"
BTN_BACK      = "← Back"
BTN_CANCEL_KH = "✕ បោះបង់"
BTN_CANCEL_EN = "✕ Cancel"
BTN_GUIDE     = "🎬 How To"

def custom_btn(default_label: str, key: str) -> str:
    """
    បន្ថែម custom emoji ខាងមុខ button label
    - បើ btn_emoji[key] ជា emoji ធម្មតា → paste ផ្ទាល់
    - បើជា ID (digits) → Telegram Premium bot នឹង render ជា animated sticker
    Note: ReplyKeyboard button text ត្រូវ match ក្នុង handler — custom emoji
    animated ត្រូវការ Telegram Premium account ឬ bot ពិសេស។
    """
    val = btn_emoji.get(key, "")
    if not val:
        return default_label
    # ប្រសិនបើ val ជា ID (digits ចំបង) → use as-is prefix (Telegram handle internally)
    return f"{val} {default_label}" if val else default_label

# ═══ FIND PRODUCT ═══
def find_prod(text):
    for p in products:
        if text.startswith(f"{p['icon']} {p['name']}"): return p
    return None

# ═══ BAKONG KHQR — v119 ═══

def _init_khqr():
    """v5: Init KHQR client ជាមួយ BAKONG_TOKEN ថ្មី"""
    global _khqr_client
    try:
        from bakong_khqr import KHQR as _BK
        _khqr_client = _BK(BAKONG_TOKEN)
        logger.info(f"[khqr] ✅ bakong_khqr client OK token=...{BAKONG_TOKEN[-10:]}")
    except Exception as e:
        _khqr_client = None
        logger.warning(f"[khqr] bakong_khqr unavailable: {e}")

def gen_qr(amt, note):
    """
    v6: ប្រើ Bakong Relay API ផ្ទាល់
    1. create_qr() → qr_string
    2. generate_md5() → md5
    3. qr_image(format=bytes) → official KHQR card image
    Returns: {"txn_id": md5, "qr_string": "...", "img_buf": BytesIO} or None
    """
    global _khqr_client
    try:
        if _khqr_client is None:
            _init_khqr()
        if _khqr_client is None:
            logger.error("[gen_qr] ❌ khqr_client unavailable")
            return None

        # Step 1: Generate QR string
        qr_str = _khqr_client.create_qr(
            bank_account  = BANK_ACCOUNT,
            merchant_name = MERCHANT_NAME,
            merchant_city = MERCHANT_CITY,
            amount        = round(float(amt), 2),
            currency      = "USD",
            bill_number   = note[:25],
            static        = False,
        )
        if not qr_str:
            logger.error("[gen_qr] ❌ create_qr empty")
            return None

        # Step 2: Generate MD5
        md5_hash = _khqr_client.generate_md5(qr_str)
        logger.info(f"[gen_qr] md5={md5_hash}")

        # Step 3: Generate official KHQR card image ដូច Bakong Relay
        img_buf = None
        try:
            img_bytes = _khqr_client.qr_image(qr_str, format="bytes")
            if img_bytes:
                img_buf = io.BytesIO(img_bytes)
                img_buf.seek(0)
                img_buf.name = "khqr.png"
                logger.info("[gen_qr] ✅ official KHQR card image OK")
        except Exception as ie:
            logger.warning(f"[gen_qr] qr_image failed: {ie} — using PIL fallback")
            try:
                img_buf = make_khqr_image(qr_str, round(float(amt), 2), store_name=MERCHANT_NAME)
            except Exception as ie2:
                logger.warning(f"[gen_qr] PIL fallback also failed: {ie2}")

        logger.info(f"[gen_qr] ✅ amt={amt} img={'ok' if img_buf else 'none'}")
        return {
            "txn_id":    md5_hash,
            "qr_string": qr_str,
            "pay_url":   "",
            "img_buf":   img_buf,
        }
    except Exception as e:
        logger.error(f"[gen_qr] ❌ {e}")
        return None

def check_paid(txn_id, amt):
    """
    v5: ប្រើ _khqr_client.check_payment(md5) ពី bakong_khqr lib ផ្ទាល់
    Returns "PAID" or "UNPAID" — token pass ត្រឹមត្រូវ via client
    """
    global _khqr_client
    try:
        if _khqr_client is None:
            _init_khqr()
        if _khqr_client is None:
            logger.error("[check_paid] ❌ khqr_client unavailable")
            return False
        status = _khqr_client.check_payment(str(txn_id))
        logger.info(f"[check_paid] md5={txn_id} status={status}")
        if status == "PAID":
            logger.info(f"[check_paid] ✅ PAID!")
            return True
        return False
    except Exception as e:
        logger.warning(f"[check_paid] error: {e}")
        return False


def mask_account(value: str) -> str:
    """
    Mask account string ដូច screenshot:
    - email: ka***5@gmail.com  (3 chars ដំបូង + *** + char ចុងក្រោយ + @domain)
    - uid|pass|token: បង្ហាញ 3 char ដំបូង + ***
    - ទូទៅ: 3 char ដំបូង + ***
    """
    v = str(value).strip()
    if "@" in v:
        local, domain = v.split("@", 1)
        if len(local) <= 4:
            masked = local[0] + "***"
        else:
            masked = local[:2] + "***" + local[-1]
        return f"{masked}@{domain}"
    # uid/password/token — show first 3 chars only
    if len(v) > 4:
        return v[:3] + "***"
    return "***"

def post_sale_to_channel(uid, prod, plan, qty, accs):
    """
    ផ្ញើ sale success notification ទៅ channel
    Format ដូច screenshot — custom emoji animated + masked account + counters
    """
    global shop_stats
    try:
        channel_id = get_channel_id()
        if not channel_id:
            return

        # ── Update counters ──
        shop_stats["total_delivered"] = shop_stats.get("total_delivered", 0) + qty
        served_set = set(shop_stats.get("users_served_list", []))
        served_set.add(str(uid))
        shop_stats["users_served_list"] = list(served_set)
        shop_stats["total_users_served"] = len(served_set)
        save(STATS_FILE, shop_stats)

        total_del  = shop_stats["total_delivered"]
        total_usr  = shop_stats["total_users_served"]

        # ── Custom emoji IDs — single quote style (Telegram HTML parser) ──
        CE_PARTY   = "<tg-emoji emoji-id='5436040291507247633'>🎉</tg-emoji>"
        CE_USER    = "<tg-emoji emoji-id='5373012449597335010'>👤</tg-emoji>"
        CE_MAIL    = "<tg-emoji emoji-id='5303416490295304868'>📧</tg-emoji>"
        CE_GEM     = "<tg-emoji emoji-id='5366223171454278937'>🤑</tg-emoji>"
        CE_CHECK   = "<tg-emoji emoji-id='5377676285864595613'>✅</tg-emoji>"
        CE_PEOPLE  = "<tg-emoji emoji-id='128101'>👥</tg-emoji>"
        CE_STORE   = "<tg-emoji emoji-id='5247134066322447995'>🛍</tg-emoji>"

        # ── Build masked account display ──
        acc_lines = ""
        for acc in accs:
            display_val = None
            for key in ("email", "account", "username", "uid", "user"):
                if key in acc:
                    display_val = acc[key]
                    break
            if display_val is None and acc:
                display_val = list(acc.values())[0]
            masked = mask_account(str(display_val)) if display_val else "***"
            acc_lines += f"{CE_MAIL} Account: <b>{masked}</b>\n"

        price_label = f"{plan['price'] * qty:.2f}$" if qty == 1 else f"{plan['price']:.2f}$ × {qty}"

        msg = (
            f"{CE_PARTY} <b>Order Success!</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"{CE_USER} User ID: <code>{uid}</code>\n"
            f"{acc_lines}"
            f"{CE_GEM} Price: <b>{price_label}</b>\n"
            f"{CE_CHECK} Status: <b>100% Completed</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"{CE_PEOPLE} Total Users Served: <b>{total_usr}</b>\n"
            f"{CE_CHECK} Total {CE_STORE} {prod['name']} Successes: <b>{total_del}</b>"
        )
        bot.send_message(channel_id, msg, parse_mode="HTML")
        logger.info(f"[channel] ✅ Sale posted uid={uid} prod={prod['name']} qty={qty}")
    except Exception as e:
        err = str(e)
        if "bot is not a member" in err or "403" in err or "Forbidden" in err:
            logger.warning(f"[channel] ⚠️ Bot is not admin of channel {channel_id} — go add bot as Admin!")
        else:
            logger.warning(f"[channel] post_sale_to_channel error: {e}")


# ═══ DELIVER ═══
def deliver(uid, oid):
    order = orders.get(oid)
    if not order: return
    # ── v95 Guard: atomic status check → prevent double-deliver ──
    # Only deliver if still "awaiting_payment" or "paid_wallet"/"paid_qr".
    # Set to "delivering" immediately so a 2nd concurrent call exits.
    if order.get("status") not in ("awaiting_payment", "paid_wallet", "paid_qr"):
        logger.warning(f"[deliver] SKIP oid={oid} status={order.get('status')} (already handled)")
        return
    order["status"] = "delivering"   # lock slot — saved below
    save(ORDERS_FILE, orders)

    prod  = next((p for p in products if p["id"] == order["product_id"]), None)
    plan  = prod["plans"][order["plan_idx"]]
    qty   = order.get("qty", 1)
    slist = stock.get(order["product_id"], [])

    if len(slist) < qty:
        order["status"] = "pending_stock"
        save(ORDERS_FILE, orders)
        bot.send_message(uid, f"⚠️ Stock អស់!\n📦 Order: <code>{oid}</code>", parse_mode="HTML")
        bot.send_message(ADMIN_ID, f"🚨 Stock Empty! {prod['name']}\nOrder: {oid} | User: {uid} | Qty: {qty}")
        return

    accs = [slist.pop(0) for _ in range(qty)]
    stock[order["product_id"]] = slist
    save(STOCK_FILE, stock)
    order["status"]   = "delivered"
    order["accounts"] = accs
    save(ORDERS_FILE, orders)

    # ⚡ Post sale notification to channel
    threading.Thread(
        target=post_sale_to_channel,
        args=(uid, prod, plan, qty, accs),
        daemon=True
    ).start()

    # ⚡ Check stock alert after deliver
    threading.Thread(target=check_stock_alert, daemon=True).start()

    # Notify admin of successful sale
    try:
        user_info = users_db.get(str(uid), {})
        uname = f"@{user_info['username']}" if user_info.get("username") else f"#{uid}"
        uname_display = f"{user_info.get('name','?')} {uname}"
        remaining = len(stock.get(order["product_id"], []))
        bot.send_message(ADMIN_ID,
            f"💰 <b>Order Delivered!</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"👤 User: <b>{uname_display}</b>\n"
            f"{prod['icon']} Product: <b>{prod['name']}</b>\n"
            f"🔢 Qty: <b>{qty}</b>  💵 <b>${order['amount']:.2f}</b>\n"
            f"📦 Stock នៅសល់: <b>{remaining}</b>\n"
            f"📋 Order: <code>{oid}</code>",
            parse_mode="HTML")
    except Exception: pass

    def fmt_acc(acc, idx):
        """Format account for delivery message — Gmail-only shows clean Gmail."""
        keys = list(acc.keys())
        # Gmail-only account (single email field, no password)
        if keys == ["email"] or (len(keys) == 1 and "@" in str(list(acc.values())[0])):
            gmail = list(acc.values())[0]
            return f"\n📧 <b>#{idx} Gmail:</b>\n<code>{gmail}</code>\n"
        # email + password (2 fields)
        if set(keys) == {"email", "password"} or (len(keys) == 2 and "email" in keys):
            email = acc.get("email", list(acc.values())[0])
            pwd   = acc.get("password", list(acc.values())[1])
            return f"\n🔑 <b>#{idx}</b>\n📧 Email: <code>{email}</code>\n🔒 Password: <code>{pwd}</code>\n"
        # Generic: show all fields
        lines = "\n".join(f"  <b>{k}:</b> <code>{v}</code>" for k, v in acc.items())
        return f"\n🔑 <b>#{idx}</b>\n{lines}\n"

    accs_text = ""
    for i, acc in enumerate(accs, 1):
        accs_text += fmt_acc(acc, i)

    _lang = get_lang(uid)
    if _lang == "cn":
        header = (
            f"✅ <b>支付成功！</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"{product_icon_tag(prod)} <b>{prod['name']}</b>\n"
            f"📋 {plan['label']} × <b>{qty}</b>  💵 <b>${order['amount']:.2f}</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"{accs_text}"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📦 订单号：<code>{oid}</code>"
        )
        intro = (
            f"✅ <b>支付成功！</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"{prod['icon']} <b>{prod['name']}</b>\n"
            f"📋 {plan['label']} × <b>{qty}</b>  💵 <b>${order['amount']:.2f}</b>\n"
            f"📦 订单号：<code>{oid}</code>"
        )
    elif _lang == "en":
        header = (
            f"✅ <b>Payment Successful!</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"{product_icon_tag(prod)} <b>{prod['name']}</b>\n"
            f"📋 {plan['label']} × <b>{qty}</b>  💵 <b>${order['amount']:.2f}</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"{accs_text}"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📦 Order: <code>{oid}</code>"
        )
        intro = (
            f"✅ <b>Payment Successful!</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"{prod['icon']} <b>{prod['name']}</b>\n"
            f"📋 {plan['label']} × <b>{qty}</b>  💵 <b>${order['amount']:.2f}</b>\n"
            f"📦 Order: <code>{oid}</code>"
        )
    else:
        header = (
            f"✅ <b>បង់ប្រាក់បានសម្រេច!</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"{product_icon_tag(prod)} <b>{prod['name']}</b>\n"
            f"📋 {plan['label']} × <b>{qty}</b>  💵 <b>${order['amount']:.2f}</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"{accs_text}"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📦 Order: <code>{oid}</code>"
        )
        intro = (
            f"✅ <b>បង់ប្រាក់បានសម្រេច!</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"{prod['icon']} <b>{prod['name']}</b>\n"
            f"📋 {plan['label']} × <b>{qty}</b>  💵 <b>${order['amount']:.2f}</b>\n"
            f"📦 Order: <code>{oid}</code>"
        )
    # Split message if too long (Telegram limit: 4096 chars)
    MAX = 4000
    if len(header) <= MAX:
        bot.send_message(uid, header, parse_mode="HTML")
    else:
        bot.send_message(uid, intro, parse_mode="HTML")
        chunk = ""
        for i, acc in enumerate(accs, 1):
            acc_line = "\n".join(f"  <b>{k}:</b> <code>{v}</code>" for k, v in acc.items())
            entry = f"\n🔑 <b>#{i}</b>\n{acc_line}\n"
            if len(chunk) + len(entry) > MAX:
                bot.send_message(uid, chunk.strip(), parse_mode="HTML")
                chunk = entry
            else:
                chunk += entry
        if chunk.strip():
            bot.send_message(uid, chunk.strip(), parse_mode="HTML")

def delete_msg(uid, msg_id):
    try: bot.delete_message(chat_id=uid, message_id=msg_id)
    except Exception: pass

def make_khqr_image(qr_data: str, amount: float, store_name: str = "Kairozen Store",
                    khqr_client=None) -> io.BytesIO:
    """
    v5: ប្រើ _khqr_client.qr_image() ផ្ទាល់ — បង្កើត QR card ដូច Bakong Relay
    (ក្រហម header + KHQR logo + merchant name + amount + QR + $ icon)
    Fallback: PIL custom card
    """
    # ── Try 1: bakong_khqr official qr_image() via global _khqr_client ──
    client = khqr_client or _khqr_client
    if client is not None:
        try:
            img_bytes = client.qr_image(qr_data, format="bytes")
            if img_bytes:
                buf = io.BytesIO(img_bytes)
                buf.seek(0); buf.name = "khqr.png"
                logger.info("[make_khqr_image] ✅ bakong_khqr qr_image(bytes) used")
                return buf
        except Exception as e:
            logger.warning(f"[make_khqr_image] bakong_khqr qr_image failed: {e}, using PIL fallback")

    # ── Try 2: PIL custom KHQR card — Beautiful Design v8 ──
    try:
        from PIL import Image, ImageDraw, ImageFont, ImageFilter
        import qrcode as qrc

        # ── Canvas dimensions ──
        W      = 640
        HDR_H  = 170    # taller header
        INFO_H = 130
        SEP_H  = 20
        PAD    = 44
        QR_SZ  = W - PAD * 2
        FOOT   = 50
        H      = HDR_H + INFO_H + SEP_H + QR_SZ + FOOT

        # ── Colors ──
        RED_DARK  = (168, 8,  25)
        RED_MID   = (196, 18, 38)
        RED_LIGHT = (220, 40, 55)
        WHITE     = (255, 255, 255)
        BG        = (248, 248, 250)   # slight off-white background
        TEXT_DARK = (22,  22, 30)
        TEXT_GREY = (120, 120, 135)
        DASH_CLR  = (210, 210, 218)
        CIRCLE_BG = (18,  18, 24)

        def tfont(paths, size):
            for p in paths:
                try: return ImageFont.truetype(p, size)
                except Exception: pass
            return ImageFont.load_default()

        bold_paths = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/system/fonts/DroidSans-Bold.ttf",
            "/data/data/com.termux/files/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
            "/data/data/ru.iiec.pydroid3/files/aarch64-linux-android/lib/python3.11/site-packages/PIL/",
        ]
        reg_paths = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/system/fonts/DroidSans.ttf",
            "/data/data/com.termux/files/usr/share/fonts/TTF/DejaVuSans.ttf",
        ]

        f_logo  = tfont(bold_paths, 62)
        f_reg   = tfont(bold_paths, 20)
        f_name  = tfont(reg_paths,  26)
        f_amt   = tfont(bold_paths, 44)
        f_usd   = tfont(reg_paths,  22)
        f_dollar= tfont(bold_paths, 32)

        # ── Base card (off-white) ──
        card = Image.new("RGB", (W, H), BG)
        draw = ImageDraw.Draw(card)

        # ── Red header — gradient simulation via bands ──
        band_count = HDR_H
        for i in range(band_count):
            t = i / band_count
            r = int(RED_DARK[0] + (RED_MID[0] - RED_DARK[0]) * t)
            g = int(RED_DARK[1] + (RED_MID[1] - RED_DARK[1]) * t)
            b = int(RED_DARK[2] + (RED_MID[2] - RED_DARK[2]) * t)
            draw.line([(0, i), (W, i)], fill=(r, g, b))

        # ── White diagonal notch (right side of header) ──
        notch_w = 130
        draw.polygon([
            (W - notch_w, HDR_H),
            (W,           HDR_H - 80),
            (W,           HDR_H + 80),
        ], fill=BG)

        # ── Subtle bottom shadow line under header ──
        draw.line([(0, HDR_H), (W, HDR_H)], fill=(200, 200, 205), width=1)

        # ── KHQR logo text (white, bold) ──
        try:
            logo_x = W // 2 - 60
            draw.text((logo_x, HDR_H // 2), "KH", font=f_logo,
                      fill=WHITE, anchor="mm")
            # Draw styled Q (simulate KHQR logo style)
            kh_w = int(draw.textlength("KH", font=f_logo)) if hasattr(draw, "textlength") else 80
            draw.text((logo_x + kh_w // 2 + 18, HDR_H // 2), "QR", font=f_logo,
                      fill=(255, 220, 220), anchor="mm")
        except Exception:
            draw.text((W // 2 - 50, HDR_H // 2), "KHQR", font=f_logo,
                      fill=WHITE, anchor="mm")

        # ── ® superscript ──
        try:
            draw.text((W // 2 + 68, HDR_H // 2 - 26), "®",
                      font=tfont(reg_paths, 19), fill=(255, 200, 200), anchor="mm")
        except: pass

        # ── Merchant name ──
        iy = HDR_H + 20
        draw.text((PAD, iy), store_name, font=f_name, fill=TEXT_DARK)

        # ── Amount — large bold + USD label ──
        amt_str = f"{amount:,.2f}"
        draw.text((PAD, iy + 42), amt_str, font=f_amt, fill=TEXT_DARK)
        try:    aw = int(draw.textlength(amt_str, font=f_amt))
        except: aw = len(amt_str) * 24
        draw.text((PAD + aw + 10, iy + 60), "USD", font=f_usd, fill=TEXT_GREY)

        # ── Dashed separator (cleaner) ──
        sy = HDR_H + INFO_H
        dash_len, gap_len = 14, 6
        x = PAD
        while x < W - PAD:
            draw.rectangle([x, sy + 8, x + dash_len, sy + 11], fill=DASH_CLR)
            x += dash_len + gap_len

        # ── Semicircle cutouts on sides at separator ──
        r_cut = 14
        draw.ellipse([-r_cut, sy - r_cut + 9, r_cut, sy + r_cut + 9], fill=WHITE)
        draw.ellipse([W - r_cut, sy - r_cut + 9, W + r_cut, sy + r_cut + 9], fill=WHITE)

        # ── QR Code — high quality ──
        qr = qrc.QRCode(
            error_correction=qrc.constants.ERROR_CORRECT_M,
            box_size=11,
            border=2,
        )
        qr.add_data(qr_data)
        qr.make(fit=True)
        qr_img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
        qr_img = qr_img.resize((QR_SZ, QR_SZ), Image.LANCZOS)

        qx = PAD
        qy = sy + SEP_H

        # ── QR frame border (subtle) ──
        border_px = 3
        draw.rectangle(
            [qx - border_px, qy - border_px,
             qx + QR_SZ + border_px, qy + QR_SZ + border_px],
            outline=(220, 220, 225), width=border_px
        )

        card.paste(qr_img, (qx, qy))

        # ── Center circle with $ icon — larger, cleaner ──
        cx = W // 2
        cy = qy + QR_SZ // 2
        r_outer = 34
        r_inner = 30

        # Shadow ring
        draw.ellipse(
            [cx - r_outer - 2, cy - r_outer - 2,
             cx + r_outer + 2, cy + r_outer + 2],
            fill=(80, 80, 80)
        )
        # Main circle
        draw.ellipse(
            [cx - r_outer, cy - r_outer,
             cx + r_outer, cy + r_outer],
            fill=CIRCLE_BG
        )
        # Inner highlight ring
        draw.ellipse(
            [cx - r_inner, cy - r_inner,
             cx + r_inner, cy + r_inner],
            outline=(60, 60, 70), width=2
        )
        draw.text((cx, cy), "$", font=f_dollar, fill=WHITE, anchor="mm")

        # ── Bottom footer line ──
        fy = qy + QR_SZ + 14
        draw.line([(PAD, fy), (W - PAD, fy)], fill=DASH_CLR, width=1)

        # ── Save PNG ──
        buf = io.BytesIO()
        card.save(buf, "PNG", optimize=True)
        buf.seek(0); buf.name = "khqr.png"
        logger.info("[make_khqr_image] ✅ PIL beautiful card v8 used")
        return buf

    except Exception as e:
        logger.warning(f"[make_khqr_image] PIL also failed: {e}")
        raise

def make_qr_image(qr_data):
    try:
        import qrcode
        qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=10, border=4)
        qr.add_data(qr_data)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        buf = io.BytesIO()
        img.save(buf, "PNG")
        buf.seek(0)
        buf.name = "qr.png"
        return buf
    except Exception:
        return None

def watch_payment(uid, oid, amt, txn_id, qr_msg_id=None):
    deadline = time.time() + QR_EXPIRE_SEC + 60
    start    = time.time()
    time.sleep(1)
    while time.time() < deadline:
        if check_paid(txn_id, amt):
            if txn_id not in seen_txn:
                # ── v95 Guard: recheck order status before acting ──
                # check_paid may have returned True for a wrong txn (race/cross-match).
                # Re-read order and confirm it is still awaiting payment.
                order_now = orders.get(oid, {})
                if order_now.get("status") not in ("awaiting_payment", "paid_qr"):
                    logger.warning(f"[watch_payment] SKIP oid={oid} status={order_now.get('status')} (already handled)")
                    return
                seen_txn.add(txn_id)
                save_seen_txn()
                if qr_msg_id: delete_msg(uid, qr_msg_id)
                logger.info(f"[watch_payment] delivering oid={oid} txn={txn_id}")
                prod_obj = next((p for p in products if p["id"] == orders.get(oid, {}).get("product_id")), {})
                if prod_obj.get("upgrade"):
                    ask_gmail_for_upgrade(uid, oid)
                else:
                    deliver(uid, oid)
                threading.Thread(target=try_reward_referrer, args=(uid,), daemon=True).start()
            return
        # ⚡ INSTANT poll: 1 វិ 30 វិដំបូង → 2 វិ 2 នាទី → 5 វិ ក្រោយ
        elapsed = time.time() - start
        if   elapsed < 30:  interval = 1
        elif elapsed < 120: interval = 2
        else:               interval = POLL_INTERVAL
        time.sleep(interval)
    order = orders.get(oid)
    if order and order["status"] == "awaiting_payment":
        order["status"] = "expired"
        save(ORDERS_FILE, orders)
        if qr_msg_id: delete_msg(uid, qr_msg_id)
        kb = main_kb()
        # Offer retry button
        retry_kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("🔄 បង់ម្ដងទៀត", callback_data=f"pay:{oid}")],
            [InlineKeyboardButton("❌ បោះបង់", callback_data=f"cancel:{oid}")],
        ])
        bot.send_message(uid,
            f"⏰ <b>QR ផុតកំណត់ហើយ!</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"💵 Order: <code>{oid}</code> — ${amt:.2f}\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"👇 ចុច <b>🔄 បង់ម្ដងទៀត</b> ដើម្បី generate QR ថ្មី!",
            parse_mode="HTML", reply_markup=retry_kb)

def send_qr(uid, oid):
    order = orders.get(oid)
    prod  = next((p for p in products if p["id"] == order["product_id"]), None)
    plan  = prod["plans"][order["plan_idx"]]
    amt   = plan["price"] * order.get("qty", 1)
    result = gen_qr(amt, f"Order-{oid}")

    if not result:
        bot.send_message(uid, "❌ Error generating QR"); return

    txn_id  = result["txn_id"]
    order.update({"txn_id": txn_id, "status": "awaiting_payment"})
    save(ORDERS_FILE, orders)

    _lang = get_lang(uid)
    if _lang == "cn":
        caption = (
            f"📲 <b>扫描 KHQR 付款</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"{prod['icon']} <b>{prod['name']}</b>\n"
            f"📋 {plan['label']} — <b>${amt:.2f}</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"⏰ 二维码5分钟后失效！\n"
            f"⚠️ 只扫描 <b>一次</b> — 资金即时到账！\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📱 打开银行APP → 扫描此二维码"
        )
    elif _lang == "en":
        caption = (
            f"📲 <b>Scan KHQR to Pay</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"{prod['icon']} <b>{prod['name']}</b>\n"
            f"📋 {plan['label']} — <b>${amt:.2f}</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"⏰ QR expires in 5 minutes!\n"
            f"⚠️ Scan <b>once only</b> — funds arrive instantly!\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📱 Open banking app → Scan this QR"
        )
    else:
        caption = (
            f"💳 <b>ស្កែន KHQR ដើម្បីបង់</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"{prod['icon']} <b>{prod['name']}</b>\n"
            f"📅 {plan['label']} — <b>${amt:.2f}</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"⏰ ផុតកំណត់ 5 នាទី!\n"
            f"⚠️ ស្កែន <b>តែម្តង</b> — លុយចូល Wallet ភ្លាម!\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📲 បើ App ធនាគារ → ស្កែន QR នេះ"
        )

    qr_msg_id = None
    # ── v119: ប្រើ img_buf pre-rendered ពី gen_qr — send ភ្លាមមិន render ម្ដងទៀត ──
    img_buf = result.get("img_buf")
    if img_buf:
        img_buf.seek(0)
    try:
        buf = img_buf if img_buf else make_khqr_image(result["qr_string"], amt, store_name=MERCHANT_NAME)
        sent = bot.send_photo(uid, photo=buf, caption=caption, parse_mode="HTML")
        qr_msg_id = sent.message_id
        logger.info(f"[send_qr] ✅ KHQR card sent oid={oid}")
    except Exception as e:
        logger.warning(f"[send_qr] KHQR card failed: {e}")
        try:
            import qrcode as _qrc
            _qr = _qrc.QRCode(error_correction=_qrc.constants.ERROR_CORRECT_M, box_size=10, border=4)
            _qr.add_data(result["qr_string"]); _qr.make(fit=True)
            _buf = io.BytesIO()
            _qr.make_image(fill_color="black", back_color="white").save(_buf, "PNG")
            _buf.seek(0); _buf.name = "qr.png"
            sent = bot.send_photo(uid, photo=_buf, caption=caption, parse_mode="HTML")
            qr_msg_id = sent.message_id
        except Exception as e2:
            logger.warning(f"[send_qr] fallback failed: {e2}")
            sent = bot.send_message(uid, caption, parse_mode="HTML")
            qr_msg_id = sent.message_id

    threading.Thread(target=watch_payment, args=(uid, oid, amt, txn_id, qr_msg_id), daemon=True).start()

def _confirm_deposit(uid, dep_id, amt, txn_id, qr_msg_id=None):
    """ដំណើរការ confirm deposit — call បានពី webhook ឬ poll"""
    dep = deposits.get(dep_id)
    if not dep: return
    if dep.get("status") != "pending": return  # already handled
    if txn_id in seen_txn:
        logger.info(f"[confirm_deposit] txn_id={txn_id} already seen, skip")
        return
    seen_txn.add(txn_id)
    save_seen_txn()
    dep["status"]       = "confirmed"
    dep["confirmed_at"] = int(time.time())
    save(DEPOSITS_FILE, deposits)
    add_bal(uid, amt)
    new_bal = bal(uid)
    if qr_msg_id: delete_msg(uid, qr_msg_id)
    logger.info(f"[confirm_deposit] CONFIRMED dep_id={dep_id} uid={uid} +${amt:.2f} bal=${new_bal:.2f}")
    _lang = get_lang(uid)
    if _lang == "cn":
        _succ_msg = (
            f"✅ <b>充值成功！</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"💵 充值：<b>+${amt:.2f}</b>\n"
            f"💰 余额：<b>${new_bal:.2f}</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"⚡ 资金已即时到账！感谢您 🙏"
        )
    elif _lang == "en":
        _succ_msg = (
            f"✅ <b>Deposit Successful!</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"💵 Added: <b>+${amt:.2f}</b>\n"
            f"💰 Balance: <b>${new_bal:.2f}</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"⚡ Funds credited instantly! Thank you 🙏"
        )
    else:
        _succ_msg = (
            f"✅ <b>ដាក់លុយបានសម្រេច!</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"💵 +<b>${amt:.2f}</b>\n"
            f"💰 Balance: <b>${new_bal:.2f}</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"⚡ លុយចូល Wallet ភ្លាម! អរគុណ 🙏"
        )
    bot.send_message(uid, _succ_msg,
        parse_mode="HTML",
        reply_markup=admin_kb() if uid == ADMIN_ID else main_kb(uid))
    try:
        bot.send_message(ADMIN_ID,
            f"💰 <b>Deposit Confirmed!</b>\n"
            f"👤 uid: <code>{uid}</code>\n"
            f"💵 +${amt:.2f} | Balance: ${new_bal:.2f}\n"
            f"🔖 txn_id: <code>{txn_id}</code>",
            parse_mode="HTML")
    except Exception: pass

def watch_deposit(uid, dep_id, amt, txn_id, qr_msg_id=None):
    deadline = time.time() + QR_EXPIRE_SEC + 60
    start    = time.time()
    time.sleep(1)  # wait 1s before first check
    logger.info(f"[watch_deposit] START dep_id={dep_id} txn_id={txn_id} amt={amt} uid={uid}")
    while time.time() < deadline:
        dep = deposits.get(dep_id)
        if not dep or dep.get("status") != "pending":
            logger.info(f"[watch_deposit] stopped status={dep.get('status') if dep else 'missing'}")
            return
        paid = check_paid(txn_id, amt)
        logger.info(f"[watch_deposit] check_paid={paid}")
        if paid:
            _confirm_deposit(uid, dep_id, amt, txn_id, qr_msg_id)
            return
        # ⚡ INSTANT poll: 1 វិ 30 វិដំបូង → 2 វិ 2 នាទី → 5 វិ ក្រោយ
        elapsed = time.time() - start
        if   elapsed < 30:  interval = 1
        elif elapsed < 120: interval = 2
        else:               interval = POLL_INTERVAL
        time.sleep(interval)
    dep = deposits.get(dep_id)
    if dep and dep.get("status") == "pending":
        dep["status"] = "expired"
        save(DEPOSITS_FILE, deposits)
        if qr_msg_id: delete_msg(uid, qr_msg_id)
        _lang = get_lang(uid)
        retry_dep_kb = InlineKeyboardMarkup([
            [InlineKeyboardButton(
                "🔄 ដាក់លុយម្ដងទៀត" if _lang=="kh" else "🔄 Try Again" if _lang=="en" else "🔄 重新充值",
                callback_data=f"depamt:{amt}"
            )],
        ])
        if _lang == "cn":
            _exp_msg = "⏰ <b>二维码已过期！</b>\n🔒 请重新充值。"
        elif _lang == "en":
            _exp_msg = "⏰ <b>QR Expired!</b>\n🔒 Please try again."
        else:
            _exp_msg = "⏰ <b>QR ផុតកំណត់ហើយ!</b>\n🔒 សូម Deposit ម្ដងទៀត។"
        try:
            bot.send_message(uid, _exp_msg, parse_mode="HTML", reply_markup=retry_dep_kb)
        except Exception: pass

def send_deposit_qr(uid, dep_id, amt):
    result = gen_qr(amt, f"TopUp-{uid}-{dep_id}")
    if not result:
        _lang = get_lang(uid)
        if _lang == "cn":
            err_msg = (
                "❌ <b>无法生成支付二维码</b>\n"
                "━━━━━━━━━━━━━━━━━━\n"
                "可能原因：\n"
                "• KHPay API Key 无效或已过期\n"
                "• 网络连接问题\n"
                "━━━━━━━━━━━━━━━━━━\n"
                "请联系 Admin @smos_sne1"
            )
        elif _lang == "en":
            err_msg = (
                "❌ <b>Could not generate QR</b>\n"
                "━━━━━━━━━━━━━━━━━━\n"
                "Possible reasons:\n"
                "• KHPay API Key invalid/expired\n"
                "• Network issue\n"
                "━━━━━━━━━━━━━━━━━━\n"
                "Please contact Admin @smos_sne1"
            )
        else:
            err_msg = (
                "❌ <b>Generate QR មិនបាន</b>\n"
                "━━━━━━━━━━━━━━━━━━\n"
                "មូលហេតុអាចមាន:\n"
                "• KHPay API Key ខុស ឬ ផុតកំណត់\n"
                "• Internet មានបញ្ហា\n"
                "━━━━━━━━━━━━━━━━━━\n"
                "ទំនាក់ Admin @smos_sne1"
            )
        bot.send_message(uid, err_msg, parse_mode="HTML")
        # Notify admin
        try:
            bot.send_message(ADMIN_ID,
                f"⚠️ <b>gen_qr FAILED</b>\n"
                f"uid: <code>{uid}</code>  amt: <b>${amt:.2f}</b>\n"
                f"dep_id: <code>{dep_id}</code>\n"
                f"👉 Check KHPay API key / logs",
                parse_mode="HTML")
        except Exception: pass
        # Clean up pending deposit
        if dep_id in deposits:
            deposits[dep_id]["status"] = "error"
            save(DEPOSITS_FILE, deposits)
        return

    txn_id  = result["txn_id"]
    pay_url = result["pay_url"]
    qr_str  = result["qr_string"]
    deposits[dep_id].update({"txn_id": txn_id, "pay_url": pay_url})
    save(DEPOSITS_FILE, deposits)

    _lang = get_lang(uid)
    if _lang == "cn":
        caption = (
            f"💰 <b>充值到钱包</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"💵 金额：<b>${amt:.2f}</b>\n"
            f"⏰ 二维码5分钟后失效！\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"⚠️ 只扫描 <b>一次</b> — 支付后自动确认\n"
            f"✅ 资金即时到账钱包！"
        )
        if pay_url:
            caption += f"\n\n📱 <a href='{pay_url}'>点击打开支付页面</a>"
    elif _lang == "en":
        caption = (
            f"💰 <b>Top Up Wallet</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"💵 Amount: <b>${amt:.2f}</b>\n"
            f"⏰ QR expires in 5 minutes!\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"⚠️ Scan <b>once only</b> — auto-confirmed after payment\n"
            f"✅ Funds credited to Wallet instantly!"
        )
        if pay_url:
            caption += f"\n\n📱 <a href='{pay_url}'>Tap to open Payment Page</a>"
    else:
        caption = (
            f"💰 <b>ដាក់លុយចូល Wallet</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"💵 Amount: <b>${amt:.2f}</b>\n"
            f"⏰ ផុតកំណត់ 5 នាទី!\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"⚠️ ស្កែន <b>តែម្តង</b> — auto-confirm បន្ទាប់ពីបង់\n"
            f"✅ Balance ចូល Wallet ភ្លាម!"
        )
        if pay_url:
            caption += f"\n\n📱 <a href='{pay_url}'>ចុចបើក Payment Page</a>"

    qr_msg_id = None

    # ── v119: ប្រើ img_buf pre-rendered — send KHQR card ភ្លាម ──
    img_buf = result.get("img_buf")
    if img_buf:
        img_buf.seek(0)
    try:
        buf = img_buf if img_buf else make_khqr_image(qr_str, amt, store_name=MERCHANT_NAME)
        sent = bot.send_photo(uid, photo=buf, caption=caption, parse_mode="HTML")
        qr_msg_id = sent.message_id
        logger.info(f"[send_deposit_qr] ✅ KHQR card sent dep_id={dep_id}")
    except Exception as e1:
        logger.warning(f"[send_deposit_qr] KHQR card failed: {e1}")
        try:
            import qrcode as _qrc
            _qr = _qrc.QRCode(error_correction=_qrc.constants.ERROR_CORRECT_M, box_size=10, border=4)
            _qr.add_data(qr_str); _qr.make(fit=True)
            _buf = io.BytesIO()
            _qr.make_image(fill_color="black", back_color="white").save(_buf, "PNG")
            _buf.seek(0); _buf.name = "qr.png"
            sent = bot.send_photo(uid, photo=_buf, caption=caption, parse_mode="HTML")
            qr_msg_id = sent.message_id
            logger.info(f"[send_deposit_qr] ✅ plain QR sent dep_id={dep_id}")
        except Exception as e2:
            logger.warning(f"[send_deposit_qr] fallback failed: {e2}")
            sent = bot.send_message(uid, caption, parse_mode="HTML", disable_web_page_preview=False)
            qr_msg_id = sent.message_id

    threading.Thread(target=watch_deposit, args=(uid, dep_id, amt, txn_id, qr_msg_id), daemon=True).start()

def do_refresh():
    global products, orders, stock, wallets, deposits, seen_txn, free_stock, free_claimed, guides, shop_stats, gmail_stock
    products     = load(PRODUCTS_FILE, [])
    orders       = load(ORDERS_FILE,   {})
    stock        = load(STOCK_FILE,    {})
    wallets      = load(WALLETS_FILE,  {})
    deposits     = load(DEPOSITS_FILE, {})
    seen_txn     = set(load(SEEN_TXN_FILE, []))
    free_stock   = load(FREE_STOCK_FILE, [])
    free_claimed = load(FREE_CLAIMED_FILE, [])
    guides       = load(GUIDE_FILE, {})
    shop_stats   = load(STATS_FILE, {"total_delivered": 0, "total_users_served": 0})
    gmail_stock  = load(GMAIL_STOCK_FILE, {})

def do_broadcast(msg, reply_markup=None, media_type=None, file_id=None):
    """
    Broadcast to all users.
    media_type: None=text only | 'photo' | 'video' | 'document'
    file_id: Telegram file_id for media
    """
    sent = failed = 0
    for uid_str in list(users_db.keys()):
        try:
            if media_type == "photo" and file_id:
                bot.send_photo(int(uid_str), file_id, caption=msg, parse_mode="HTML", reply_markup=reply_markup)
            elif media_type == "video" and file_id:
                bot.send_video(int(uid_str), file_id, caption=msg, parse_mode="HTML", reply_markup=reply_markup)
            elif media_type == "document" and file_id:
                bot.send_document(int(uid_str), file_id, caption=msg, parse_mode="HTML", reply_markup=reply_markup)
            else:
                bot.send_message(int(uid_str), msg, parse_mode="HTML", reply_markup=reply_markup)
            sent += 1
            time.sleep(0.05)
        except Exception:
            failed += 1
    try: bot.send_message(ADMIN_ID, f"📢 Broadcast Done!\n✅ Sent: {sent}\n❌ Failed: {failed}")
    except Exception: pass

def notify_channel(prod, added, total):
    plans_txt = "\n".join(f"   💰 {pl['label']} — <b>${pl['price']:.2f}</b>" for pl in prod.get("plans", []))
    msg = (
        f"🔔 <b>RESTOCK ALERT!</b>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"{prod['icon']} <b>{prod['name']}</b>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"📦 Stock ថ្មី: <b>+{added}</b>\n"
        f"📊 Stock សរុប: <b>{total}</b>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"{plans_txt}\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"🛒 ចុចទិញឥឡូវ 👇"
    )
    try:
        me = bot.get_me()
        kb = InlineKeyboardMarkup([[InlineKeyboardButton(f"🛍️ ទិញ {prod['name']}", url=f"https://t.me/{me.username}?start=buy_{prod['id']}")]])
        bot.send_message(get_channel_id(), msg, parse_mode="HTML", reply_markup=kb)
    except Exception as e:
        logger.warning(f"[Channel] {e}")

# ═══ SHOW HELPERS ═══
def show_orders(message, uid):
    if uid == ADMIN_ID:
        items = sorted(orders.values(), key=lambda x: x.get("created_at",0), reverse=True)[:10]
    else:
        items = sorted([o for o in orders.values() if o.get("uid")==str(uid)], key=lambda x: x.get("created_at",0), reverse=True)[:5]
    _lang = get_lang(uid)
    if not items:
        _empty = {"cn": "📦 暂无订单", "en": "📦 No orders yet", "kh": "📦 គ្មាន orders ទេ"}.get(_lang, "📦 គ្មាន orders ទេ")
        bot.send_message(uid, _empty); return
    icons = {"delivered":"✅","awaiting_payment":"⏳","expired":"⏰","cancelled":"❌","pending_stock":"🚨","created":"🆕","paid_wallet":"💰","paid_qr":"💳","pending_gmail":"📧","pending_upgrade":"⏳","upgrade_issue":"⚠️"}
    lines = []
    for o in items:
        prod = next((p for p in products if p["id"]==o.get("product_id","")), {"icon":"?","name":"?"})
        lines.append(f"{icons.get(o['status'],'❓')} {prod['icon']} {prod['name']} — <b>${o.get('amount',0):.2f}</b>")
    _title = {"cn": "📦 <b>我的订单</b>", "en": "📦 <b>My Orders</b>", "kh": "📦 <b>ការបញ្ជាទិញ</b>"}.get(_lang, "📦 <b>Orders</b>")
    bot.send_message(uid, f"{_title}\n━━━━━━━━━━━━━━━━━━\n" + "\n".join(lines), parse_mode="HTML")

def show_stats_basic(uid):
    pass  # duplicate removed — use show_stats() below

def show_stats(uid):
    """📊 Stats លម្អិត — Today / Week / Month / All-time"""
    now    = time.time()
    t_day  = now - 86400
    t_week = now - 86400 * 7
    t_mon  = now - 86400 * 30

    delivered = [o for o in orders.values() if o.get("status") in ("delivered","paid_wallet","paid_qr")]

    def rev_in(since):
        return sum(o.get("amount",0) for o in delivered if o.get("created_at",0) >= since)
    def ord_in(since):
        return sum(1 for o in delivered if o.get("created_at",0) >= since)
    def users_in(since):
        return sum(1 for u in users_db.values() if u.get("joined_at",0) >= since)

    rev_today = rev_in(t_day);  ord_today = ord_in(t_day);  u_today = users_in(t_day)
    rev_week  = rev_in(t_week); ord_week  = ord_in(t_week); u_week  = users_in(t_week)
    rev_mon   = rev_in(t_mon);  ord_mon   = ord_in(t_mon);  u_mon   = users_in(t_mon)
    rev_all   = rev_in(0);      ord_all   = ord_in(0)

    dep_confirmed = sum(d.get("amount",0) for d in deposits.values() if d.get("status")=="confirmed")
    wal_total     = sum(float(v) for v in wallets.values())

    # ── Active users ──
    today_key  = time.strftime("%Y-%m-%d", time.localtime(now))
    dau        = len(activity_log.get(today_key, {}).get("active", []))
    new_today  = len(activity_log.get(today_key, {}).get("new", []))

    # ── 7-day DAU average ──
    dau_7 = []
    for i in range(7):
        k = time.strftime("%Y-%m-%d", time.localtime(now - 86400*i))
        dau_7.append(len(activity_log.get(k, {}).get("active", [])))
    avg_dau = sum(dau_7) / len(dau_7) if dau_7 else 0

    # ── Best selling product ──
    prod_rev = {}
    for o in delivered:
        k = o.get("product_id","?")
        prod_rev[k] = prod_rev.get(k, 0) + o.get("amount", 0)
    best     = max(prod_rev, key=prod_rev.get) if prod_rev else None
    best_prod= next((p for p in products if p["id"] == best), None)
    best_line= f"\n🥇 Best Seller: <b>{best_prod['icon']} {best_prod['name']}</b>  <code>${prod_rev[best]:.2f}</code>" if best_prod else ""

    # ── Stock overview ──
    stock_lines = "\n".join(
        f"  {'🔴' if len(stock.get(p['id'],[])) == 0 else '🟢'} {p['icon']} {p['name']}: <b>{len(stock.get(p['id'],[]))}</b>"
        for p in products
    )

    # ── Revenue bar (7-day mini chart) ──
    rev_7 = []
    for i in range(6, -1, -1):
        since = now - 86400*(i+1)
        until = now - 86400*i
        r = sum(o.get("amount",0) for o in delivered if since <= o.get("created_at",0) < until)
        rev_7.append(r)
    max_r = max(rev_7) if max(rev_7) > 0 else 1
    bars  = ["▁","▂","▃","▄","▅","▆","▇","█"]
    chart = " ".join(bars[min(7, int(r/max_r*7))] for r in rev_7)

    bot.send_message(uid,
        f"╔═══════════════════╗\n"
        f"║  📊 <b>SHOP DASHBOARD</b> ║\n"
        f"╚═══════════════════╝\n"
        f"\n"
        f"<b>👥 Users</b>\n"
        f"  👤 Total: <b>{len(users_db)}</b>  ·  🆕 Today: <b>+{new_today}</b>\n"
        f"  📱 DAU: <b>{dau}</b>  ·  📈 Avg 7d: <b>{avg_dau:.0f}</b>/day\n"
        f"\n"
        f"<b>💰 Revenue</b>\n"
        f"  Today:  <b>${rev_today:.2f}</b>  ({ord_today} orders)\n"
        f"  7 Days: <b>${rev_week:.2f}</b>  ({ord_week} orders)\n"
        f"  30 Days:<b>${rev_mon:.2f}</b>  ({ord_mon} orders)\n"
        f"  All:    <b>${rev_all:.2f}</b>  ({ord_all} delivered)\n"
        f"\n"
        f"<b>📈 Revenue (7d chart):</b>\n"
        f"  <code>{chart}</code>\n"
        f"\n"
        f"<b>🏦 Finance</b>\n"
        f"  💳 Deposits: <b>${dep_confirmed:.2f}</b>\n"
        f"  👛 Wallets:  <b>${wal_total:.2f}</b>\n"
        f"\n"
        f"<b>🗃 Stock</b>\n"
        f"{stock_lines}"
        f"{best_line}",
        parse_mode="HTML")

def show_users_dashboard(uid):
    """👥 v92: User Analytics Dashboard"""
    now   = time.time()
    today = time.strftime("%Y-%m-%d", time.localtime(now))

    # ── Basic counts ──
    total_users  = len(users_db)
    banned_count = sum(1 for u in users_db.values() if u.get("banned"))
    active_count = sum(1 for u in users_db.values()
                       if now - u.get("last_seen", 0) < 86400 * 7)  # active in 7d

    # ── DAU last 7 days ──
    dau_rows = []
    new_rows = []
    for i in range(6, -1, -1):
        k  = time.strftime("%Y-%m-%d", time.localtime(now - 86400*i))
        d  = activity_log.get(k, {})
        dau_rows.append(len(d.get("active", [])))
        new_rows.append(len(d.get("new", [])))

    # ── Chart ──
    bars = ["▁","▂","▃","▄","▅","▆","▇","█"]
    mx   = max(dau_rows) if max(dau_rows) > 0 else 1
    chart_dau = " ".join(bars[min(7,int(v/mx*7))] for v in dau_rows)
    mx2  = max(new_rows) if max(new_rows) > 0 else 1
    chart_new = " ".join(bars[min(7,int(v/mx2*7))] for v in new_rows)

    # ── Top spenders ──
    spend_map = {}
    for o in orders.values():
        if o.get("status") in ("delivered","paid_wallet","paid_qr"):
            spend_map[o["uid"]] = spend_map.get(o["uid"],0) + o.get("amount",0)
    top5 = sorted(spend_map.items(), key=lambda x: x[1], reverse=True)[:5]
    top_lines = ""
    for rank, (u_id, spent) in enumerate(top5, 1):
        u_info = users_db.get(str(u_id), {})
        uname  = f"@{u_info['username']}" if u_info.get("username") else u_info.get("name","?")
        medal  = ["🥇","🥈","🥉","4️⃣","5️⃣"][rank-1]
        top_lines += f"  {medal} {uname}: <b>${spent:.2f}</b>\n"

    # ── New users today ──
    today_new  = len(activity_log.get(today, {}).get("new", []))
    today_dau  = len(activity_log.get(today, {}).get("active", []))
    avg_dau    = sum(dau_rows) / 7 if dau_rows else 0
    total_new_7= sum(new_rows)

    # ── Retention (users who came back after day 1) ──
    retention_count = 0
    for u_id, u_info in users_db.items():
        joined = u_info.get("joined_at", u_info.get("joined", 0))
        last   = u_info.get("last_seen", 0)
        if joined and last and (last - joined) > 86400:
            retention_count += 1
    retention_pct = round(retention_count / total_users * 100) if total_users else 0

    bot.send_message(uid,
        f"╔═══════════════════╗\n"
        f"║  👥 <b>USER ANALYTICS</b> ║\n"
        f"╚═══════════════════╝\n"
        f"\n"
        f"<b>📊 Overview</b>\n"
        f"  👤 Total Users:  <b>{total_users}</b>\n"
        f"  ✅ Active (7d):  <b>{active_count}</b>\n"
        f"  🆕 New Today:    <b>+{today_new}</b>\n"
        f"  🆕 New (7d):     <b>+{total_new_7}</b>\n"
        f"  🚫 Banned:       <b>{banned_count}</b>\n"
        f"  🔄 Retention:    <b>{retention_pct}%</b>\n"
        f"\n"
        f"<b>📱 DAU Today: {today_dau}  ·  Avg: {avg_dau:.0f}/day</b>\n"
        f"\n"
        f"<b>📈 Daily Active Users (7d):</b>\n"
        f"  <code>{chart_dau}</code>\n"
        f"\n"
        f"<b>🆕 New Users (7d):</b>\n"
        f"  <code>{chart_new}</code>\n"
        f"\n"
        f"<b>🏆 Top Spenders:</b>\n"
        f"{top_lines if top_lines else '  (គ្មានទំនិញដូរ)'}",
        parse_mode="HTML")

# ═══ STOCK ALERT ═══
_alerted_low = set()   # track ដើម្បីកុំ spam

def check_stock_alert():
    """ពិនិត្យ stock ក្រោម threshold → notify admin ១ ដង"""
    global _alerted_low
    for p in products:
        pid = p["id"]
        cnt = len(stock.get(pid, []))
        if cnt <= STOCK_ALERT_MIN and pid not in _alerted_low:
            _alerted_low.add(pid)
            emoji = "🚨" if cnt == 0 else "⚠️"
            msg = (
                f"{emoji} <b>Stock Alert!</b>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"{p['icon']} <b>{p['name']}</b>\n"
                f"📦 Stock: <b>{cnt}</b> {'(អស់ហើយ!)' if cnt == 0 else f'(≤ {STOCK_ALERT_MIN})'}\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"⚡ Admin: ចូល bot ហើយ upload stock ថ្មី!"
            )
            try: bot.send_message(ADMIN_ID, msg, parse_mode="HTML")
            except Exception: pass
        elif cnt > STOCK_ALERT_MIN and pid in _alerted_low:
            _alerted_low.discard(pid)  # reset ពេល stock ត្រូវបាន refill

def stock_alert_loop():
    """Background thread — check stock រៀង 1 នាទី"""
    while True:
        try: check_stock_alert()
        except Exception: pass
        time.sleep(60)

# ═══ AI ASSISTANT (Claude) ═══
# System prompt — ដែល AI ដឹងអំពី shop
def get_ai_system_prompt():
    prod_list = "\n".join(
        f"- {p['icon']} {p['name']} — ${p['plans'][0]['price']:.2f}"
        + (f"–${p['plans'][-1]['price']:.2f}" if len(p['plans']) > 1 else "")
        for p in products
    )
    return f"""អ្នកជា AI Assistant របស់ Kairozen Store។ ឈ្មោះ: Kairozen AI 🤖

[ច្បាប់តឹងរ៉ឹង]
- ត្រូវ​ឆ្លើយ​ជា​ភាសា​ខ្មែរ​ **១០០%** — ទោះ​ user ​សួរ​ English​ ក៏​ត្រូវ​ឆ្លើយ​ខ្មែរ
- ហាម​ប្រើ​ពាក្យ​ English​ ណា​ក៏​ដោយ​ លើក​លែង​ឈ្មោះ​ Product​ និង​ Technical term
- ឆ្លើយ​ខ្លី​ ច្បាស់​ ១–៤​ ប្រយោគ​ប៉ុណ្ណោះ
- ប្រើ​ Emoji​ ល្មមៗ​ ១–២​ ត្រង់​ key point

[ផលិតផល]
{prod_list}

[ណែនាំ Login]
- Facebook: ទៅ login.facebook.com → ប្រើ UID + Password ដែលទទួលបាន
- CapCut: បើក App → Email → ប្រើ Email + Password ដែលទទួលបាន

[ណែនាំដាក់លុយ]
ចុច 💰 Wallet → ចុច Deposit KHQR → ជ្រើស Amount → Scan QR ជាមួយ ABA ឬ ACLEDA

[ករណីពិសេស]
- ជួបបញ្ហា → ណែនាំ ទំនាក់ Admin: @smos_sne1
- ចង់ទិញ → ណែនាំ ចុច 🛍 Products
- ហាម លាតត្រដាង password, API key, ព័ត៌មាន admin

[ឧទាហរណ៍ការឆ្លើយ]
User: how to login facebook?
AI: ចូលទៅ login.facebook.com 📘 បញ្ចូល UID និង Password ដែលអ្នកទទួលបាន។ បើ Login មិនបាន សូមទំនាក់ Admin @smos_sne1

User: what products do you have?
AI: Shop មានផលិតផល: {", ".join(p["name"] for p in products[:3])} និងច្រើនទៀត។ ចុច 🛍 Products ដើម្បីមើលទាំងអស់!

User: how to deposit?
AI: ចុច 💰 Wallet → Deposit KHQR → ជ្រើស Amount → Scan QR ជាមួយ ABA ឬ ACLEDA ✅
"""

def ask_ai(uid, user_message: str) -> str:
    """Call Groq API → return response text"""
    if not AI_ENABLED:
        return (
            "🤖 <b>AI មិន Active ទេ</b>\n"
            "Admin ត្រូវ set <code>GROQ_API_KEY</code> ក្នុង bot!\n"
            "ទទួល free key: https://console.groq.com"
        )
    for attempt in range(2):
        try:
            r = http.post(
                GROQ_API_URL,
                headers={
                    "Authorization": f"Bearer {GROQ_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model":       GROQ_MODEL,
                    "max_tokens":  512,
                    "temperature": 0.3,   # ទាប → ឆ្លើយ​ត្រង់​ + ខ្មែរ​ច្បាស់
                    "messages": [
                        {"role": "system", "content": get_ai_system_prompt()},
                        {"role": "user",   "content": user_message},
                    ],
                },
                timeout=25,
            )
            if r.ok:
                text = r.json()["choices"][0]["message"]["content"].strip()
                return text
            else:
                err = r.json() if r.headers.get("content-type","").startswith("application/json") else r.text
                logger.error(f"[AI/Groq] attempt={attempt} status={r.status_code} err={str(err)[:200]}")
                if r.status_code == 401:
                    return "❌ <b>Groq API Key មិន Valid</b>\nសូម Admin ប្ដូរ key ថ្មី!"
                if r.status_code == 429:
                    time.sleep(2)
                    continue
                return f"⚠️ AI error {r.status_code} — សូម try ម្ដងទៀត!"
        except http.exceptions.Timeout:
            logger.warning(f"[AI/Groq] timeout attempt={attempt}")
            if attempt == 0: time.sleep(1); continue
            return "⏳ AI យឺតពេក — សូម try ម្ដងទៀត!"
        except Exception as e:
            logger.error(f"[AI/Groq] exception: {e}")
            return f"⚠️ AI connection error — សូម try ម្ដងទៀត!\n<code>{str(e)[:80]}</code>"
    return "⚠️ AI មិនឆ្លើយ — សូម try ម្ដងទៀត!"

def handle_ai_question(uid, text):
    """ដំណើរការ AI query ក្នុង background thread"""
    bot.send_chat_action(uid, "typing")
    reply = ask_ai(uid, text)
    bot.send_message(uid,
        f"🤖 <b>Kairozen AI</b>\n━━━━━━━━━━━━━━━━━━\n{reply}\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"<i>💬 សួរបន្ថែម ឬ ចុច /stop_ai ដើម្បីបញ្ឈប់</i>",
        parse_mode="HTML",
        reply_markup=main_kb(uid))

# track users ដែលកំពុង chat ជាមួយ AI
ai_users = set()

# ═══ ADMIN AI ASSISTANT (v75) ═══
# Admin អាចវាយ natural language ហើយ AI parse → execute action ភ្លាម
admin_ai_users = set()   # admin UIDs ដែលកំពុង chat ជាមួយ Admin AI

ADMIN_AI_SYSTEM_PROMPT = """អ្នកជា Admin AI Assistant ឆ្លាត របស់ Kairozen Shop 🤖
អ្នក​យល់​ command ជា​ខ្មែរ​ធម្មតា, English, ឬ​លាយ​គ្នា — ហើយ​ return JSON action ONLY។

[ភារកិច្ច]
Parse natural language command → return 1 JSON object ជា response ។
គ្មាន explanation, គ្មាន markdown code block, គ្មាន backtick — JSON straight ប៉ុណ្ណោះ។

[ឧទាហរណ៍ Natural Language → JSON]

Admin: "ដាក់ netflix 5 account" / "add 5 netflix stock" / "netflix account 5 ដំណើរ"
→ {"action":"add_stock","product_keyword":"netflix","accounts":["email|pass"]}

Admin: "ផ្លាស់ capcut ថ្លៃ 1.50" / "capcut price change 1.50" / "capcut $1.50"
→ {"action":"edit_price","product_keyword":"capcut","plan_index":0,"new_price":1.50}

Admin: "ដាក់លុយ uid 123 ចំនួន 5$" / "add 5 dollar to user 123" / "user 123 balance +5"
→ {"action":"add_balance","uid":123,"amount":5.00}

Admin: "ប៉ុន្មាន stock" / "stock left?" / "មើល stock" / "how much stock"
→ {"action":"stock"}

Admin: "ban user 456 spam" / "ban 456" / "ហាមមិន 456"
→ {"action":"ban_user","uid":456,"reason":"spam"}

Admin: "broadcast មាន Netflix ថ្មី!" / "ផ្ញើសា Netflix ថ្មី" / "notify all Netflix restock"
→ {"action":"broadcast","message":"🔥 មាន Netflix ថ្មីហើយ!"}

Admin: "refund order ORD123" / "ORD123 refund" / "ORD123 សង" / "refund order ORD123"
→ {"action":"refund_order","order_id":"ORD123"}

Admin: "deliver order ORD123" / "force ORD123" / "ORD123 deliver ជំរុញ"
→ {"action":"force_deliver","order_id":"ORD123"}

Admin: "stats" / "report" / "ស្ថិតិ" / "income" / "revenue" / "summary"
→ {"action":"stats"}

Admin: "user info 789" / "789 ជាអ្នក ណា" / "check user 789" / "info uid 789"
→ {"action":"user_info","uid":789}

Admin: "free account ផ្ញើ 3 នាក់" / "send free 3 users" / "gift 3 random"
→ {"action":"send_free_random","count":3,"message":"🎁 Gift ពី Kairozen Shop!"}

Admin: "delete netflix" / "លុប netflix" / "remove netflix product"
→ {"action":"delete_product","product_keyword":"netflix"}

Admin: "welcome message kh: សូមស្វាគមន៍!" / "set welcome ខ្មែរ"
→ {"action":"set_welcome","lang":"kh","text":"សូមស្វាគមន៍!"}

Admin: "contact @myuser" / "set contact @admin123"
→ {"action":"set_contact","telegram":"@myuser","note":"ទំនាក់ Admin"}

Admin: "clear deposit uid 111" / "លុប deposit 111"
→ {"action":"clear_deposits","uid":111}

Admin: "unban 456" / "អនុញ្ញាត 456 វិញ"
→ {"action":"unban_user","uid":456}

Admin: "send message uid 123: Order ready" / "ផ្ញើ 123: Order ready"
→ {"action":"send_message","uid":123,"message":"Order ready"}

Admin: "list users" / "users ទាំងអស់" / "user list"
→ {"action":"list_users","search":""}

Admin: "search user sok" / "រក user sok"
→ {"action":"list_users","search":"sok"}

Admin: "list products" / "products ទាំងអស់" / "menu"
→ {"action":"list_products"}

Admin: "free stock" / "free account នៅប៉ុន្មាន" / "free left"
→ {"action":"free_stock"}

Admin: "reset free claimed" / "ឱ្យ claim free ម្ដងទៀត"
→ {"action":"reset_free_claimed","uid":0}

Admin: "reset free uid 123" / "123 claim free ម្ដងទៀត"
→ {"action":"reset_free_claimed","uid":123}

Admin: "clear netflix stock" / "លុប netflix stock ទាំងអស់" / "netflix stock 0"
→ {"action":"delete_stock","product_keyword":"netflix","count":0}

Admin: "លុប netflix stock 3" / "remove 3 netflix" / "delete 3 netflix stock"
→ {"action":"delete_stock","product_keyword":"netflix","count":3}

Admin: "settings" / "setting ទាំងអស់" / "view settings"
→ {"action":"view_settings"}

Admin: "stock alert 3" / "notify ពេល stock ≤ 3" / "stock threshold 3"
→ {"action":"set_stock_alert","threshold":3}

Admin: "min deposit 1" / "minimum $1" / "deposit min 0.5"
→ {"action":"set_min_deposit","amount":1.00}

Admin: "qr expire 10 min" / "QR 10 minutes" / "QR timeout 10"
→ {"action":"set_qr_expire","minutes":10}

Admin: "deduct 2 from uid 123" / "uid 123 -2$" / "cut balance 123 by 2"
→ {"action":"deduct_balance","uid":123,"amount":2.00,"reason":"adjustment"}

Admin: "set balance uid 123 = 10" / "123 balance 10$" / "uid 123 wallet 10"
→ {"action":"set_balance","uid":123,"amount":10.00}

Admin: "add product Canva icon 🎨 price 2$" / "new product Canva 2$"
→ {"action":"add_product","name":"Canva","icon":"🎨","desc":"Canva Pro","plans":[{"label":"1 Month","price":2.00}]}

Admin: "userstats" / "user activity" / "active users" / "DAU"
→ {"action":"userstats"}

Admin: "toggle free off" / "free account button hide" / "disable free"
→ {"action":"toggle_feature","feature":"free_account","enabled":false}

Admin: "help" / "អ្វីខ្លះធ្វើបាន" / "commands" / "??"
→ {"action":"help"}

[Action List ពេញ]
add_product | add_stock | edit_price | delete_product | delete_stock | stock | list_products
add_balance | deduct_balance | set_balance
list_users | user_info | ban_user | unban_user | send_message | userstats
cancel_order | refund_order | force_deliver | clear_deposits
send_free_random | send_free_user | delete_free_stock | reset_free_claimed | free_stock
set_welcome | set_channel | set_min_deposit | set_qr_expire | set_stock_alert
set_contact | set_about | set_low_stock_msg | toggle_feature | set_referral_reward | view_settings
broadcast | stats | help | unknown

[ច្បាប់សំខាន់]
- JSON ONLY — គ្មាន text ខាងក្រៅ
- product_keyword = ពាក្យ​ស្លៀក​ product name — case insensitive — "cap" matches "CapCut"
- uid ជា integer — 0 = ទាំងអស់
- count=0 ក្នុង delete = លុបទាំងអស់
- ប្រសិន​បើ​ command មិន​ clear: {"action":"unknown","reply":"[ពន្យល់​ជា​ខ្មែរ​ថា​ AI​ មិន​យល់​ command​ ហើយ​ ណែនាំ​ format​ ត្រូវ]"}
- HTML ​tags ​OK ​ក្នុង message/welcome/about
- ឧ​: Admin​ វាយ​ "netflix" ​ប៉ុណ្ណោះ → {"action":"list_products"} ​ (​ presumed​ ​ want​ to​ see​ products)
- ​ check​ context​:​ "ប៉ុន្មាន" ​/ ​"how​ much" ​/ ​"left" ​→ ​stock​ query
- "ថ្លៃ" ​/ ​"price" ​/ ​"$" ​+ ​number ​+ ​product ​→ ​edit_price
- "ដាក់" ​/ ​"add" ​+ ​product​ keyword ​+ ​accounts ​→ ​add_stock
"""

def ask_admin_ai(command: str) -> dict:
    """Call Groq → parse Admin command → return action dict"""
    if not AI_ENABLED:
        return {"action": "unknown", "reply": "❌ AI មិន Active — set GROQ_API_KEY!"}

    # Inject current shop context
    prod_list = "\n".join(
        f"- id:{p['id']} | {p['icon']} {p['name']} | plans:{len(p['plans'])} | stock:{len(stock.get(p['id'],[]))}"
        for p in products
    )
    context_note = f"\n\n[ផលិតផលបច្ចុប្បន្ន]\n{prod_list or '(គ្មាន)'}"

    for attempt in range(2):
        try:
            r = http.post(
                GROQ_API_URL,
                headers={
                    "Authorization": f"Bearer {GROQ_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model":       GROQ_MODEL,
                    "max_tokens":  400,
                    "temperature": 0.1,
                    "messages": [
                        {"role": "system", "content": ADMIN_AI_SYSTEM_PROMPT + context_note},
                        {"role": "user",   "content": command},
                    ],
                },
                timeout=25,
            )
            if r.ok:
                raw = r.json()["choices"][0]["message"]["content"].strip()
                # Strip markdown fences if any
                raw = raw.replace("```json", "").replace("```", "").strip()
                try:
                    return json.loads(raw)
                except Exception:
                    return {"action": "unknown", "reply": f"🤖 {raw}"}
            else:
                if r.status_code == 429 and attempt == 0:
                    time.sleep(2); continue
                return {"action": "unknown", "reply": f"⚠️ AI error {r.status_code}"}
        except Exception as e:
            if attempt == 0: time.sleep(1); continue
            return {"action": "unknown", "reply": f"⚠️ AI connection error: {str(e)[:80]}"}
    return {"action": "unknown", "reply": "⚠️ AI មិនឆ្លើយ — try ម្ដងទៀត!"}

def execute_admin_ai_action(uid: int, action: dict):
    """Execute parsed admin action"""
    act = action.get("action", "unknown")

    # ── STATS ──
    if act == "stats":
        show_stats(uid); return

    # ── STOCK ──
    if act == "stock":
        show_stock(uid); return

    # ── LIST PRODUCTS ──
    if act == "list_products":
        if not products:
            bot.send_message(uid, "❌ គ្មាន products ទេ"); return
        lines = []
        for p in products:
            cnt = len(stock.get(p["id"], []))
            plans_str = " | ".join(f"{pl['label']}=${pl['price']:.2f}" for pl in p["plans"])
            lines.append(f"{p['icon']} <b>{p['name']}</b> (id:<code>{p['id']}</code>)\n  Stock: <b>{cnt}</b> | {plans_str}")
        bot.send_message(uid, "📦 <b>Products:</b>\n━━━━━━━━━━━━━━━━━━\n" + "\n\n".join(lines), parse_mode="HTML")
        return

    # ── ADD PRODUCT ──
    if act == "add_product":
        name  = action.get("name", "").strip()
        icon  = action.get("icon", "🛍")
        desc  = action.get("desc", "")
        plans = action.get("plans", [])
        if not name or not plans:
            bot.send_message(uid, "❌ AI parse error — name ឬ plans ខ្វះ!\nឧ: <code>add product Netflix 🎬 1 ខែ $2.50</code>", parse_mode="HTML"); return
        # Validate plans
        valid_plans = []
        for pl in plans:
            try:
                valid_plans.append({"label": str(pl.get("label","Standard")), "price": float(pl["price"])})
            except Exception: pass
        if not valid_plans:
            bot.send_message(uid, "❌ Plans format ខុស!"); return
        pid = "p" + str(int(time.time()))[-6:]
        products.append({"id": pid, "name": name, "icon": icon, "desc": desc, "plans": valid_plans})
        save(PRODUCTS_FILE, products)
        plans_text = "\n".join(f"  💰 {pl['label']} — ${pl['price']:.2f}" for pl in valid_plans)
        bot.send_message(uid,
            f"✅ <b>AI បានបន្ថែម Product!</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"{icon} <b>{name}</b>\n"
            f"📝 {desc or '(គ្មាន desc)'}\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"{plans_text}\n"
            f"🆔 id: <code>{pid}</code>",
            parse_mode="HTML")
        return

    # ── ADD STOCK ──
    if act == "add_stock":
        keyword  = str(action.get("product_keyword", "")).lower()
        accounts = action.get("accounts", [])
        prod = next((p for p in products if keyword in p["name"].lower() or keyword in p["id"].lower()), None)
        if not prod:
            names = ", ".join(p["name"] for p in products)
            bot.send_message(uid, f"❌ រកមិនឃើញ product '<b>{keyword}</b>'\nProducts: {names}", parse_mode="HTML"); return
        if not accounts:
            bot.send_message(uid, f"❌ AI parse error — accounts ទទេ!\nFormat: <code>email|password</code>", parse_mode="HTML"); return
        added = 0; errors = 0
        for line in accounts:
            line = str(line).strip()
            if not line: continue
            try:
                acc = json.loads(line)
                stock.setdefault(prod["id"], []).append(acc); added += 1; continue
            except Exception: pass
            parts_sep = None
            for sep in ["|", ":"]:
                if sep in line:
                    ps = line.split(sep)
                    if len(ps) >= 2:
                        if len(ps) == 3:
                            stock.setdefault(prod["id"], []).append({"uid": ps[0].strip(), "password": ps[1].strip(), "token": ps[2].strip()})
                        else:
                            stock.setdefault(prod["id"], []).append({"email": ps[0].strip(), "password": ps[1].strip()})
                        added += 1; parts_sep = True; break
            if not parts_sep and '|' not in line and ':' not in line:
                errors += 1
        if added > 0:
            save(STOCK_FILE, stock)
            bot.send_message(uid,
                f"✅ <b>AI បានបន្ថែម Stock!</b>\n"
                f"{prod['icon']} <b>{prod['name']}</b>\n"
                f"➕ បន្ថែម: <b>{added}</b> accounts\n"
                f"📦 Stock សរុប: <b>{len(stock.get(prod['id'],[]))}</b>"
                + (f"\n⚠️ Format ខុស: {errors}" if errors else ""),
                parse_mode="HTML")
        else:
            bot.send_message(uid, f"❌ Add stock បរាជ័យ — Format ខុស!\nFormat: <code>email|password</code>", parse_mode="HTML")
        return

    # ── EDIT PRICE ──
    if act == "edit_price":
        keyword   = str(action.get("product_keyword", "")).lower()
        plan_idx  = int(action.get("plan_index", 0))
        new_price = float(action.get("new_price", 0))
        prod = next((p for p in products if keyword in p["name"].lower() or keyword in p["id"].lower()), None)
        if not prod:
            bot.send_message(uid, f"❌ រកមិនឃើញ product '<b>{keyword}</b>'", parse_mode="HTML"); return
        if plan_idx >= len(prod["plans"]):
            bot.send_message(uid, f"❌ Plan index {plan_idx} មិនមាន! Product នេះមាន {len(prod['plans'])} plans"); return
        if new_price <= 0:
            bot.send_message(uid, "❌ Price ត្រូវជាលេខ > 0"); return
        old_price = prod["plans"][plan_idx]["price"]
        prod["plans"][plan_idx]["price"] = new_price
        save(PRODUCTS_FILE, products)
        bot.send_message(uid,
            f"✅ <b>AI បានកែតម្លៃ!</b>\n"
            f"{prod['icon']} <b>{prod['name']}</b>\n"
            f"📋 Plan: {prod['plans'][plan_idx]['label']}\n"
            f"💰 ${old_price:.2f} → <b>${new_price:.2f}</b>",
            parse_mode="HTML")
        return

    # ── ADD BALANCE ──
    if act == "add_balance":
        try:
            target_uid = int(action.get("uid", 0))
            amount     = float(action.get("amount", 0))
            if target_uid <= 0 or amount <= 0: raise ValueError
        except Exception:
            bot.send_message(uid, "❌ AI parse error — uid ឬ amount ខុស!\nឧ: <code>add balance 123456 $5</code>", parse_mode="HTML"); return
        add_bal(target_uid, amount)
        new_b = bal(target_uid)
        info  = users_db.get(str(target_uid), {})
        name  = info.get("name", f"uid:{target_uid}")
        bot.send_message(uid,
            f"✅ <b>AI បានបញ្ចូលលុយ!</b>\n"
            f"👤 {name} (<code>{target_uid}</code>)\n"
            f"💸 +${amount:.2f}\n"
            f"💰 Balance ថ្មី: <b>${new_b:.2f}</b>",
            parse_mode="HTML")
        try:
            bot.send_message(target_uid,
                f"🎉 <b>Admin បានបញ្ចូលលុយ!</b>\n💸 +${amount:.2f}\n💰 Balance: <b>${new_b:.2f}</b>",
                parse_mode="HTML")
        except Exception: pass
        return

    # ── BROADCAST ──
    if act == "broadcast":
        msg = action.get("message", "").strip()
        if not msg:
            bot.send_message(uid, "❌ AI parse error — message ទទេ!"); return
        kb = InlineKeyboardMarkup([[
            InlineKeyboardButton("✅ Send", callback_data="custom_bcast:yes"),
            InlineKeyboardButton("❌ Cancel", callback_data="custom_bcast:no"),
        ]])
        bot.send_message(uid, f"📢 <b>AI Broadcast Preview:</b>\n\n{msg}\n\nConfirm?", parse_mode="HTML", reply_markup=kb)
        waiting[uid] = {"step": "custom_bcast_confirm", "msg": msg}
        return

    # ── DELETE PRODUCT ──
    if act == "delete_product":
        keyword = str(action.get("product_keyword", "")).lower()
        prod = next((p for p in products if keyword in p["name"].lower() or keyword in p["id"].lower()), None)
        if not prod:
            bot.send_message(uid, f"❌ រកមិនឃើញ product '<b>{keyword}</b>'", parse_mode="HTML"); return
        # Confirm first
        kb = InlineKeyboardMarkup([[
            InlineKeyboardButton(f"🗑 លុប {prod['name']}", callback_data=f"adminai_del:{prod['id']}"),
            InlineKeyboardButton("❌ Cancel", callback_data="adminai_del:cancel"),
        ]])
        bot.send_message(uid,
            f"⚠️ <b>Confirm លុប Product?</b>\n{prod['icon']} <b>{prod['name']}</b>\n📦 Stock: {len(stock.get(prod['id'],[]))}",
            parse_mode="HTML", reply_markup=kb)
        return

    # ── DEDUCT BALANCE ──
    if act == "deduct_balance":
        try:
            target_uid = int(action.get("uid", 0))
            amount     = float(action.get("amount", 0))
            reason     = action.get("reason", "Admin adjustment")
            if target_uid <= 0 or amount <= 0: raise ValueError
        except Exception:
            bot.send_message(uid, "❌ AI parse error — uid ឬ amount ខុស!\nឧ: <code>ដក $3 ពី uid 123456789</code>", parse_mode="HTML"); return
        cur = bal(target_uid)
        deduct = min(amount, cur)  # មិន deduct លើស balance
        add_bal(target_uid, -deduct)
        new_b = bal(target_uid)
        info  = users_db.get(str(target_uid), {})
        name  = info.get("name", f"uid:{target_uid}")
        bot.send_message(uid,
            f"✅ <b>AI បានដកលុយ!</b>\n"
            f"👤 {name} (<code>{target_uid}</code>)\n"
            f"💸 -${deduct:.2f}  |  មូលហេតុ: {reason}\n"
            f"💰 Balance ថ្មី: <b>${new_b:.2f}</b>",
            parse_mode="HTML")
        try:
            bot.send_message(target_uid,
                f"⚠️ <b>Admin បានដកលុយ!</b>\n💸 -${deduct:.2f}\n💰 Balance: <b>${new_b:.2f}</b>\nមូលហេតុ: {reason}",
                parse_mode="HTML")
        except Exception: pass
        return

    # ── SET BALANCE ──
    if act == "set_balance":
        try:
            target_uid = int(action.get("uid", 0))
            new_amount = float(action.get("amount", 0))
            if target_uid <= 0 or new_amount < 0: raise ValueError
        except Exception:
            bot.send_message(uid, "❌ AI parse error\nឧ: <code>set balance uid 123456789 $10</code>", parse_mode="HTML"); return
        cur = bal(target_uid)
        diff = new_amount - cur
        add_bal(target_uid, diff)
        info = users_db.get(str(target_uid), {})
        name = info.get("name", f"uid:{target_uid}")
        bot.send_message(uid,
            f"✅ <b>AI បានកំណត់ Balance!</b>\n"
            f"👤 {name} (<code>{target_uid}</code>)\n"
            f"💰 ${cur:.2f} → <b>${new_amount:.2f}</b>",
            parse_mode="HTML")
        try:
            bot.send_message(target_uid,
                f"💰 <b>Balance ត្រូវបានកំណត់ដោយ Admin</b>\n💰 Balance: <b>${new_amount:.2f}</b>",
                parse_mode="HTML")
        except Exception: pass
        return

    # ── LIST USERS ──
    if act == "list_users":
        search = str(action.get("search", "")).lower().strip()
        all_users = list(users_db.items())
        if search:
            all_users = [(uid_s, u) for uid_s, u in all_users
                         if search in u.get("name","").lower()
                         or search in str(u.get("username","")).lower()
                         or search in uid_s]
        if not all_users:
            bot.send_message(uid, f"❌ រករកមិនឃើញ user '{search}'" if search else "❌ គ្មាន users ទេ"); return

        lines = []
        for uid_s, u in sorted(all_users, key=lambda x: x[1].get("joined",0), reverse=True)[:20]:
            b = bal(int(uid_s))
            uname = f"@{u['username']}" if u.get("username") else "—"
            lines.append(
                f"👤 <b>{u.get('name','?')}</b> {uname}\n"
                f"   🆔 <code>{uid_s}</code>  💰 ${b:.2f}"
                + (f"  🚫" if u.get("banned") else "")
            )
        header = f"👥 <b>Users</b>{f' — search: {search}' if search else ''} ({len(all_users)} found)"
        text = header + "\n━━━━━━━━━━━━━━━━━━\n" + "\n".join(lines)
        if len(all_users) > 20:
            text += f"\n\n<i>បង្ហាញ 20 ក្នុង {len(all_users)} — search ដើម្បីរង្វង់ចង</i>"
        bot.send_message(uid, text, parse_mode="HTML")
        return

    # ── USER INFO ──
    if act == "user_info":
        try:
            target_uid = int(action.get("uid", 0))
            if target_uid <= 0: raise ValueError
        except Exception:
            bot.send_message(uid, "❌ uid ខុស\nឧ: <code>info user 123456789</code>", parse_mode="HTML"); return
        info  = users_db.get(str(target_uid), {})
        b     = bal(target_uid)
        uname = f"@{info['username']}" if info.get("username") else "—"
        # Last 5 orders
        u_orders = sorted(
            [(oid, o) for oid, o in orders.items() if str(o.get("uid","")) == str(target_uid)],
            key=lambda x: x[1].get("created_at", 0), reverse=True
        )[:5]
        u_deps = sorted(
            [(did, d) for did, d in deposits.items() if str(d.get("uid","")) == str(target_uid)],
            key=lambda x: x[1].get("created_at", 0), reverse=True
        )[:3]
        ord_lines = ""
        for oid, o in u_orders:
            prod_name = next((p["name"] for p in products if p["id"] == o.get("product_id","")), "?")
            ico = {"delivered":"✅","awaiting_payment":"⏳","expired":"⏰","cancelled":"❌"}.get(o.get("status",""),"📋")
            ord_lines += f"  {ico} {prod_name} ${o.get('amount',0):.2f} <code>{oid}</code>\n"
        dep_lines = ""
        for did, d in u_deps:
            ico = {"confirmed":"✅","pending":"⏳","expired":"⏰"}.get(d.get("status",""),"💳")
            dep_lines += f"  {ico} ${d.get('amount',0):.2f}\n"
        banned_tag = "  🚫 <b>BANNED</b>" if info.get("banned") else ""
        bot.send_message(uid,
            f"👤 <b>User Info</b>{banned_tag}\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"ឈ្មោះ: <b>{info.get('name','?')}</b>  {uname}\n"
            f"🆔 <code>{target_uid}</code>\n"
            f"💰 Balance: <b>${b:.2f}</b>\n"
            f"📅 Joined: {time.strftime('%Y-%m-%d', time.localtime(info.get('joined',0))) if info.get('joined') else '?'}\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📦 Orders ថ្មី:\n{ord_lines or '  (គ្មាន)'}"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"💳 Deposits ថ្មី:\n{dep_lines or '  (គ្មាន)'}",
            parse_mode="HTML")
        return

    # ── BAN USER ──
    if act == "ban_user":
        try:
            target_uid = int(action.get("uid", 0))
            reason     = action.get("reason", "Violated rules")
            if target_uid <= 0: raise ValueError
        except Exception:
            bot.send_message(uid, "❌ uid ខុស\nឧ: <code>ban user 123456789</code>", parse_mode="HTML"); return
        if target_uid == ADMIN_ID:
            bot.send_message(uid, "❌ មិនអាច ban Admin!"); return
        info = users_db.setdefault(str(target_uid), {})
        info["banned"] = True
        info["ban_reason"] = reason
        save(USERS_FILE, users_db)
        name = info.get("name", f"uid:{target_uid}")
        bot.send_message(uid,
            f"🚫 <b>AI បាន Ban User!</b>\n"
            f"👤 {name} (<code>{target_uid}</code>)\n"
            f"📝 មូលហេតុ: {reason}",
            parse_mode="HTML")
        try:
            bot.send_message(target_uid,
                f"🚫 <b>គណនីរបស់អ្នកត្រូវបាន Ban</b>\nមូលហេតុ: {reason}\nទំនាក់ Admin ដើម្បី appeal.",
                parse_mode="HTML")
        except Exception: pass
        return

    # ── UNBAN USER ──
    if act == "unban_user":
        try:
            target_uid = int(action.get("uid", 0))
            if target_uid <= 0: raise ValueError
        except Exception:
            bot.send_message(uid, "❌ uid ខុស\nឧ: <code>unban user 123456789</code>", parse_mode="HTML"); return
        info = users_db.get(str(target_uid), {})
        info.pop("banned", None)
        info.pop("ban_reason", None)
        save(USERS_FILE, users_db)
        name = info.get("name", f"uid:{target_uid}")
        bot.send_message(uid,
            f"✅ <b>AI បាន Unban User!</b>\n👤 {name} (<code>{target_uid}</code>)",
            parse_mode="HTML")
        try:
            bot.send_message(target_uid,
                "✅ <b>គណនីរបស់អ្នកត្រូវបាន Unban!</b>\nអ្នកអាចប្រើ bot បានម្ដងទៀតហើយ។",
                parse_mode="HTML")
        except Exception: pass
        return

    # ── CANCEL ORDER ──
    if act == "cancel_order":
        oid = str(action.get("order_id", "")).strip()
        order = orders.get(oid)
        if not order:
            bot.send_message(uid, f"❌ Order <code>{oid}</code> រកមិនឃើញ", parse_mode="HTML"); return
        old_status = order.get("status","")
        order["status"] = "cancelled"
        save(ORDERS_FILE, orders)
        prod_name = next((p["name"] for p in products if p["id"] == order.get("product_id","")), "?")
        bot.send_message(uid,
            f"✅ <b>AI បាន Cancel Order!</b>\n"
            f"📋 <code>{oid}</code>\n"
            f"🛍 {prod_name}  💵 ${order.get('amount',0):.2f}\n"
            f"🔄 {old_status} → cancelled",
            parse_mode="HTML")
        try:
            bot.send_message(int(order.get("uid",0)),
                f"❌ <b>Order ត្រូវបាន Cancel</b>\n📋 <code>{oid}</code>\nទំនាក់ Admin ប្រសិនបើមានចម្ងល់.",
                parse_mode="HTML")
        except Exception: pass
        return

    # ── REFUND ORDER ──
    if act == "refund_order":
        oid = str(action.get("order_id", "")).strip()
        order = orders.get(oid)
        if not order:
            bot.send_message(uid, f"❌ Order <code>{oid}</code> រកមិនឃើញ", parse_mode="HTML"); return
        amt_ref    = float(order.get("amount", 0))
        target_uid = int(order.get("uid", 0))
        add_bal(target_uid, amt_ref)
        new_b = bal(target_uid)
        order["status"] = "refunded"
        save(ORDERS_FILE, orders)
        prod_name = next((p["name"] for p in products if p["id"] == order.get("product_id","")), "?")
        bot.send_message(uid,
            f"✅ <b>AI បាន Refund Order!</b>\n"
            f"📋 <code>{oid}</code>\n"
            f"🛍 {prod_name}\n"
            f"💸 +${amt_ref:.2f} → uid <code>{target_uid}</code>\n"
            f"💰 Balance ថ្មី: <b>${new_b:.2f}</b>",
            parse_mode="HTML")
        try:
            bot.send_message(target_uid,
                f"✅ <b>Refund បានចូល Wallet!</b>\n"
                f"📋 Order: <code>{oid}</code>\n"
                f"💸 +${amt_ref:.2f}\n"
                f"💰 Balance: <b>${new_b:.2f}</b>",
                parse_mode="HTML")
        except Exception: pass
        return

    # ── FORCE DELIVER ──
    if act == "force_deliver":
        oid = str(action.get("order_id", "")).strip()
        order = orders.get(oid)
        if not order:
            bot.send_message(uid, f"❌ Order <code>{oid}</code> រកមិនឃើញ", parse_mode="HTML"); return
        target_uid = int(order.get("uid", 0))
        bot.send_message(uid, f"⚡ <b>AI កំពុង Force Deliver Order <code>{oid}</code>...</b>", parse_mode="HTML")
        threading.Thread(target=deliver, args=(target_uid, oid), daemon=True).start()
        return

    # ── CLEAR DEPOSITS ──
    if act == "clear_deposits":
        target_uid_cd = int(action.get("uid", 0))
        count = 0
        for dep_id, dep in list(deposits.items()):
            if dep.get("status") == "pending":
                if target_uid_cd == 0 or str(dep.get("uid","")) == str(target_uid_cd):
                    dep["status"] = "expired"
                    count += 1
        save(DEPOSITS_FILE, deposits)
        scope = f"uid <code>{target_uid_cd}</code>" if target_uid_cd else "ទាំងអស់"
        bot.send_message(uid,
            f"✅ <b>AI បាន Clear Deposits!</b>\n"
            f"🔄 Pending → Expired: <b>{count}</b>\n"
            f"👤 Scope: {scope}",
            parse_mode="HTML")
        return

    # ── SEND MESSAGE TO USER ──
    if act == "send_message":
        try:
            target_uid = int(action.get("uid", 0))
            msg_text   = str(action.get("message", "")).strip()
            if target_uid <= 0 or not msg_text: raise ValueError
        except Exception:
            bot.send_message(uid, "❌ uid ឬ message ខុស\nឧ: <code>ផ្ញើ message ទៅ uid 123456 ថា: 'Order ready!'</code>", parse_mode="HTML"); return
        try:
            bot.send_message(target_uid,
                f"📨 <b>សារពី Admin:</b>\n\n{msg_text}",
                parse_mode="HTML")
            info = users_db.get(str(target_uid), {})
            name = info.get("name", f"uid:{target_uid}")
            bot.send_message(uid,
                f"✅ <b>AI បានផ្ញើ Message!</b>\n👤 {name} (<code>{target_uid}</code>)\n💬 {msg_text[:80]}{'...' if len(msg_text)>80 else ''}",
                parse_mode="HTML")
        except Exception as e:
            bot.send_message(uid, f"❌ ផ្ញើ message បរាជ័យ: {e}")
        return

    # ── HELP ──
    if act == "help":
        bot.send_message(uid,
            "🤖 <b>Admin AI — Command Examples</b>\n"
            "━━━━━━━━━━━━━━━━━━\n"
            "➕ <b>Add Product:</b>\n"
            "  <code>add product Netflix 🎬 1 ខែ $2.50</code>\n\n"
            "📦 <b>Add Stock:</b>\n"
            "  <code>add stock netflix\nemail1@gmail.com|pass1</code>\n\n"
            "✏️ <b>Edit Price:</b>\n"
            "  <code>ផ្លាស់ price capcut ទៅ $1.50</code>\n\n"
            "💸 <b>Balance:</b>\n"
            "  <code>add balance uid 123456789 $5</code>\n"
            "  <code>ដក $3 ពី uid 123456789</code>\n"
            "  <code>set balance uid 123456789 $10</code>\n\n"
            "👥 <b>Users:</b>\n"
            "  <code>list users</code>\n"
            "  <code>search user សុខ</code>\n"
            "  <code>info user 123456789</code>\n\n"
            "🚫 <b>Ban/Unban:</b>\n"
            "  <code>ban user 123456789 spam</code>\n"
            "  <code>unban user 123456789</code>\n\n"
            "📋 <b>Orders:</b>\n"
            "  <code>cancel order ORD-xxx</code>\n"
            "  <code>refund order ORD-xxx</code>\n"
            "  <code>force deliver ORD-xxx</code>\n\n"
            "📨 <b>Message User:</b>\n"
            "  <code>ផ្ញើ message ទៅ uid 123456 ថា: 'Order ready!'</code>\n\n"
            "📢 <b>Broadcast:</b>\n"
            "  <code>broadcast មាន stock Netflix ថ្មីហើយ!</code>\n\n"
            "🧹 <b>Clear Deposits:</b>\n"
            "  <code>clear pending deposits</code>\n"
            "  <code>clear deposits uid 123456789</code>\n\n"
            "🎁 <b>Free Account:</b>\n"
            "  <code>ផ្ញើ free account ទៅ 5 users random</code>\n"
            "  <code>ផ្ញើ free account ទៅ uid 123456789</code>\n"
            "  <code>free stock</code>\n\n"
            "  <code>stats</code>  <code>stock</code>  <code>products</code>\n\n"
            "🗑 <b>Delete Product/Stock:</b>\n"
            "  <code>delete product netflix</code>\n"
            "  <code>ដក stock netflix 5 ចំនួន</code>\n"
            "  <code>លុប stock netflix ទាំងអស់</code>\n\n"
            "⚙️ <b>Bot Settings:</b>\n"
            "  <code>ផ្លាស់ welcome ជា: 🏪 Kairozen Shop</code>\n"
            "  <code>set channel @kairozen_shop</code>\n"
            "  <code>set min deposit $1.50</code>\n"
            "  <code>set qr expire 5 minutes</code>\n"
            "  <code>set stock alert 3</code>\n"
            "  <code>set contact @admin_username</code>\n"
            "  <code>set about: 🏪 Kairozen Shop</code>\n"
            "  <code>បើក/បិទ free account</code>\n"
            "  <code>set referral reward $0.50</code>\n"
            "  <code>view settings</code>\n\n"
            "🎁 <b>Free Stock:</b>\n"
            "  <code>ដក free stock 3 ចំនួន</code>\n"
            "  <code>លុប free stock ទាំងអស់</code>\n"
            "  <code>reset free claimed</code>\n"
            "  <code>reset free claimed uid 123456789</code>\n"
            "━━━━━━━━━━━━━━━━━━\n"
            "<i>ចុច /stop_adminai ដើម្បីចេញ</i>",
            parse_mode="HTML")
        return

    # ── SEND FREE ACCOUNT TO RANDOM USERS ──
    if act == "send_free_random":
        count   = max(1, int(action.get("count", 1)))
        msg_txt = action.get("message", "🎁 អ្នកត្រូវបានជ្រើសរើសសម្រាប់ Free Account ពី Kairozen Shop!")

        if not free_stock:
            bot.send_message(uid, "❌ Free Stock អស់ហើយ! Upload free accounts ជាមុនសិន."); return

        # Pool: users ដែលមិន banned, មិន claimed ហើយ, មាន uid valid
        eligible = [
            int(uid_s) for uid_s, u in users_db.items()
            if not u.get("banned")
            and uid_s not in free_claimed
            and uid_s.lstrip("-").isdigit()
            and int(uid_s) != ADMIN_ID
        ]

        if not eligible:
            bot.send_message(uid, "❌ គ្មាន users eligible ទេ (ទាំងអស់ claimed ហើយ ឬ banned)."); return

        import random
        count = min(count, len(free_stock), len(eligible))
        chosen = random.sample(eligible, count)

        bot.send_message(uid,
            f"🤖 <b>AI កំពុងផ្ញើ Free Accounts...</b>\n"
            f"👥 Random: <b>{count}</b> users\n"
            f"📦 Free Stock: <b>{len(free_stock)}</b>",
            parse_mode="HTML")

        sent_ok = 0; failed = 0
        for target in chosen:
            if not free_stock: break
            acc = free_stock.pop(0)
            free_claimed.append(str(target))
            acc_text = "\n".join(f"  <b>{k}:</b> <code>{v}</code>" for k, v in acc.items())
            try:
                bot.send_message(target,
                    f"🎁 <b>{msg_txt}</b>\n"
                    f"━━━━━━━━━━━━━━━━━━\n"
                    f"{acc_text}\n"
                    f"━━━━━━━━━━━━━━━━━━\n"
                    f"⚠️ ម្នាក់ 1 លើក — សូមប្រើប្រាស់ដោយប្រុងប្រយ័ត្ន!\n"
                    f"❤️ សូមអរគុណដែលគាំទ្រ Kairozen Shop!",
                    parse_mode="HTML")
                sent_ok += 1
                logger.info(f"[send_free_random] ✅ sent to uid={target}")
            except Exception as e:
                logger.warning(f"[send_free_random] failed uid={target}: {e}")
                # Put account back if failed to send
                free_stock.insert(0, acc)
                free_claimed.remove(str(target))
                failed += 1
            time.sleep(0.3)  # avoid flood

        save(FREE_STOCK_FILE, free_stock)
        save(FREE_CLAIMED_FILE, free_claimed)

        bot.send_message(uid,
            f"✅ <b>AI បានផ្ញើ Free Accounts!</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"✅ ផ្ញើបានសម្រេច: <b>{sent_ok}</b> នាក់\n"
            f"❌ ផ្ញើមិនបាន: <b>{failed}</b> នាក់\n"
            f"📦 Free Stock នៅសល់: <b>{len(free_stock)}</b>",
            parse_mode="HTML")
        return

    # ── SEND FREE ACCOUNT TO SPECIFIC USER ──
    if act == "send_free_user":
        try:
            target_uid = int(action.get("uid", 0))
            msg_txt    = action.get("message", "🎁 នេះជា Gift ពី Kairozen Shop!")
            if target_uid <= 0: raise ValueError
        except Exception:
            bot.send_message(uid, "❌ uid ខុស\nឧ: <code>ផ្ញើ free account ទៅ uid 123456789</code>", parse_mode="HTML"); return

        if not free_stock:
            bot.send_message(uid, "❌ Free Stock អស់ហើយ!"); return

        uid_str = str(target_uid)
        if uid_str in free_claimed:
            info = users_db.get(uid_str, {})
            name = info.get("name", f"uid:{target_uid}")
            bot.send_message(uid, f"⚠️ {name} (<code>{target_uid}</code>) ទទួលបានហើយ!\nចង់ផ្ញើម្ដងទៀតដែរទេ? វាយ: <code>force free uid {target_uid}</code>", parse_mode="HTML"); return

        acc = free_stock.pop(0)
        free_claimed.append(uid_str)
        save(FREE_STOCK_FILE, free_stock)
        save(FREE_CLAIMED_FILE, free_claimed)

        acc_text = "\n".join(f"  <b>{k}:</b> <code>{v}</code>" for k, v in acc.items())
        try:
            bot.send_message(target_uid,
                f"🎁 <b>{msg_txt}</b>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"{acc_text}\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"⚠️ ម្នាក់ 1 លើក — សូមប្រើប្រាស់ដោយប្រុងប្រយ័ត្ន!\n"
                f"❤️ សូមអរគុណដែលគាំទ្រ Kairozen Shop!",
                parse_mode="HTML")
            info = users_db.get(uid_str, {})
            name = info.get("name", f"uid:{target_uid}")
            bot.send_message(uid,
                f"✅ <b>AI បានផ្ញើ Free Account!</b>\n"
                f"👤 {name} (<code>{target_uid}</code>)\n"
                f"📦 Free Stock នៅសល់: <b>{len(free_stock)}</b>",
                parse_mode="HTML")
        except Exception as e:
            # Rollback
            free_stock.insert(0, acc)
            free_claimed.remove(uid_str)
            save(FREE_STOCK_FILE, free_stock)
            save(FREE_CLAIMED_FILE, free_claimed)
            bot.send_message(uid, f"❌ ផ្ញើមិនបាន: {e}")
        return

    # ── FREE STOCK INFO ──
    if act == "free_stock":
        total   = len(free_stock)
        claimed = len(free_claimed)
        eligible = sum(1 for uid_s, u in users_db.items()
                       if not u.get("banned") and uid_s not in free_claimed
                       and uid_s.lstrip("-").isdigit() and int(uid_s) != ADMIN_ID)
        preview = ""
        if free_stock:
            sample = free_stock[0]
            preview = "\n<b>Preview (ទី 1):</b>\n" + "\n".join(f"  {k}: <code>{v}</code>" for k, v in sample.items())
        bot.send_message(uid,
            f"🎁 <b>Free Account Stock</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📦 Stock នៅសល់: <b>{total}</b>\n"
            f"✅ ទទួលបានហើយ: <b>{claimed}</b> នាក់\n"
            f"👥 Eligible users: <b>{eligible}</b> នាក់\n"
            f"━━━━━━━━━━━━━━━━━━"
            f"{preview}",
            parse_mode="HTML")
        return
    # ── DELETE STOCK ──
    if act == "delete_stock":
        kw    = str(action.get("product_keyword","")).lower()
        count = int(action.get("count", 0))
        prod  = next((p for p in products if kw in p["name"].lower()), None)
        if not prod:
            bot.send_message(uid, f"❌ Product '{kw}' រកមិនឃើញ", parse_mode="HTML"); return
        pid   = prod["id"]
        cur   = stock.get(pid, [])
        before = len(cur)
        if count == 0:
            stock[pid] = []
            removed = before
        else:
            stock[pid] = cur[count:]
            removed = min(count, before)
        save(STOCK_FILE, stock)
        bot.send_message(uid,
            f"🗑 <b>AI បានដក Stock!</b>\n"
            f"📦 {prod['icon']} {prod['name']}\n"
            f"❌ ដកចេញ: <b>{removed}</b>\n"
            f"📦 នៅសល់: <b>{len(stock.get(pid,[]))}</b>",
            parse_mode="HTML"); return

    # ── DELETE FREE STOCK ──
    if act == "delete_free_stock":
        count  = int(action.get("count", 0))
        before = len(free_stock)
        if count == 0:
            free_stock.clear()
            removed = before
        else:
            del free_stock[:count]
            removed = min(count, before)
        save(FREE_STOCK_FILE, free_stock)
        bot.send_message(uid,
            f"🗑 <b>AI បានដក Free Stock!</b>\n"
            f"❌ ដកចេញ: <b>{removed}</b>\n"
            f"📦 នៅសល់: <b>{len(free_stock)}</b>",
            parse_mode="HTML"); return

    # ── RESET FREE CLAIMED ──
    if act == "reset_free_claimed":
        target_uid_rc = int(action.get("uid", 0))
        if target_uid_rc == 0:
            count_reset = len(free_claimed)
            free_claimed.clear()
            save(FREE_CLAIMED_FILE, free_claimed)
            bot.send_message(uid,
                f"✅ <b>AI បាន Reset Free Claimed ទាំងអស់!</b>\n"
                f"🔄 Reset: <b>{count_reset}</b> នាក់\n"
                f"👥 Users ទាំងអស់អាច claim Free Account ម្ដងទៀតបានហើយ!",
                parse_mode="HTML")
        else:
            uid_s = str(target_uid_rc)
            if uid_s in free_claimed:
                free_claimed.remove(uid_s)
                save(FREE_CLAIMED_FILE, free_claimed)
                info = users_db.get(uid_s, {})
                name = info.get("name", f"uid:{target_uid_rc}")
                bot.send_message(uid,
                    f"✅ <b>Reset Free Claimed!</b>\n"
                    f"👤 {name} (<code>{target_uid_rc}</code>) អាច claim ម្ដងទៀតហើយ",
                    parse_mode="HTML")
            else:
                bot.send_message(uid, f"⚠️ uid <code>{target_uid_rc}</code> មិនទាន់ claim free account ទេ", parse_mode="HTML")
        return

    # ── SET WELCOME ──
    if act == "set_welcome":
        lang = str(action.get("lang","kh")).lower()
        text = str(action.get("text","")).strip()
        if not text:
            bot.send_message(uid, "❌ text ទទេ!", parse_mode="HTML"); return
        changed = []
        if lang in ("kh","both"):
            STRINGS["kh"]["welcome"] = text
            changed.append("🇰🇭 KH")
        if lang in ("en","both"):
            STRINGS["en"]["welcome"] = text
            changed.append("🇬🇧 EN")
        # persist to settings
        settings["welcome_kh"] = STRINGS["kh"]["welcome"]
        settings["welcome_en"] = STRINGS["en"]["welcome"]
        save(SETTINGS_FILE, settings)
        bot.send_message(uid,
            f"✅ <b>AI បានផ្លាស់ Welcome Message!</b>\n"
            f"🌐 Lang: {', '.join(changed)}\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"{text}",
            parse_mode="HTML"); return

    # ── SET CHANNEL ──
    if act == "set_channel":
        ch_usr = str(action.get("channel_username","")).strip()
        ch_id  = action.get("channel_id", None)
        if ch_usr: settings["channel_username"] = ch_usr
        if ch_id:  settings["channel_id"]       = int(ch_id)
        save(SETTINGS_FILE, settings)
        bot.send_message(uid,
            f"✅ <b>AI បានកំណត់ Channel!</b>\n"
            f"📢 Username: <code>{ch_usr or '(unchanged)'}</code>\n"
            f"🆔 ID: <code>{ch_id or '(unchanged)'}</code>",
            parse_mode="HTML"); return

    # ── SET MIN DEPOSIT ──
    if act == "set_min_deposit":
        try: amt = float(action.get("amount", 1.0))
        except: amt = 1.0
        settings["min_deposit"] = amt
        save(SETTINGS_FILE, settings)
        bot.send_message(uid,
            f"✅ <b>AI បានកំណត់ Min Deposit!</b>\n"
            f"💵 Minimum: <b>${amt:.2f}</b>",
            parse_mode="HTML"); return

    # ── SET QR EXPIRE ──
    if act == "set_qr_expire":
        try: mins = int(action.get("minutes", 5))
        except: mins = 5
        global QR_EXPIRE_SEC
        QR_EXPIRE_SEC = mins * 60
        settings["qr_expire_minutes"] = mins
        save(SETTINGS_FILE, settings)
        bot.send_message(uid,
            f"✅ <b>AI បានកំណត់ QR Expire!</b>\n"
            f"⏰ QR ផុតកំណត់: <b>{mins} នាទី</b>",
            parse_mode="HTML"); return

    # ── SET STOCK ALERT ──
    if act == "set_stock_alert":
        try: threshold = int(action.get("threshold", 5))
        except: threshold = 5
        global STOCK_ALERT_MIN
        STOCK_ALERT_MIN = threshold
        settings["stock_alert_min"] = threshold
        save(SETTINGS_FILE, settings)
        bot.send_message(uid,
            f"✅ <b>AI បានកំណត់ Stock Alert!</b>\n"
            f"⚠️ Notify Admin ពេល stock ≤ <b>{threshold}</b>",
            parse_mode="HTML"); return

    # ── SET CONTACT ──
    if act == "set_contact":
        tg   = str(action.get("telegram","")).strip()
        note = str(action.get("note","")).strip()
        if tg:   settings["contact_telegram"] = tg
        if note: settings["contact_note"]     = note
        save(SETTINGS_FILE, settings)
        bot.send_message(uid,
            f"✅ <b>AI បានកំណត់ Contact!</b>\n"
            f"📱 Telegram: <code>{tg or '(unchanged)'}</code>\n"
            f"📝 Note: {note or '(unchanged)'}",
            parse_mode="HTML"); return

    # ── SET ABOUT TEXT ──
    if act == "set_about":
        text = str(action.get("text","")).strip()
        if not text:
            bot.send_message(uid, "❌ text ទទេ!"); return
        settings["about_text"] = text
        save(SETTINGS_FILE, settings)
        bot.send_message(uid,
            f"✅ <b>AI បានកំណត់ About!</b>\n━━━━━━━━━━━━━━━━━━\n{text}",
            parse_mode="HTML"); return

    # ── SET LOW STOCK MESSAGE ──
    if act == "set_low_stock_msg":
        text = str(action.get("text","")).strip()
        settings["low_stock_msg"] = text
        save(SETTINGS_FILE, settings)
        bot.send_message(uid,
            f"✅ <b>AI បានកំណត់ Low Stock Message!</b>\n{text}",
            parse_mode="HTML"); return

    # ── TOGGLE FEATURE ──
    if act == "toggle_feature":
        feature = str(action.get("feature","")).strip()
        enabled = bool(action.get("enabled", True))
        key     = f"feature_{feature}"
        settings[key] = enabled
        save(SETTINGS_FILE, settings)
        icon = "✅" if enabled else "❌"
        label = {"free_account":"🎁 Free Account","referral":"🎁 Referral"}.get(feature, feature)
        bot.send_message(uid,
            f"{icon} <b>AI បាន {'បើក' if enabled else 'បិទ'} {label}!</b>\n"
            f"⚠️ Restart bot ដើម្បី apply ពេញ",
            parse_mode="HTML"); return

    # ── SET REFERRAL REWARD ──
    if act == "set_referral_reward":
        try: amt = float(action.get("amount", 0.5))
        except: amt = 0.5
        settings["referral_reward"] = amt
        save(SETTINGS_FILE, settings)
        bot.send_message(uid,
            f"✅ <b>AI បានកំណត់ Referral Reward!</b>\n"
            f"🎁 Reward: <b>${amt:.2f}</b> ក្នុង 1 referral",
            parse_mode="HTML"); return

    # ── VIEW ALL SETTINGS ──
    if act == "view_settings":
        ch_usr  = settings.get("channel_username", get_channel_username())
        ch_id   = settings.get("channel_id", get_channel_id())
        min_dep = settings.get("min_deposit", 1.0)
        qr_exp  = settings.get("qr_expire_minutes", QR_EXPIRE_SEC // 60)
        s_alert = settings.get("stock_alert_min", STOCK_ALERT_MIN)
        contact = settings.get("contact_telegram", "—")
        about   = settings.get("about_text", "—")[:60]
        ref_rew = settings.get("referral_reward", 0.5)
        f_free  = settings.get("feature_free_account", True)
        f_ref   = settings.get("feature_referral", False)
        wkh     = STRINGS["kh"]["welcome"][:50]
        wen     = STRINGS["en"]["welcome"][:50]
        bot.send_message(uid,
            f"⚙️ <b>Bot Settings ទាំងអស់</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📢 Channel: <code>{ch_usr}</code>\n"
            f"🆔 Channel ID: <code>{ch_id}</code>\n"
            f"💵 Min Deposit: <b>${min_dep:.2f}</b>\n"
            f"⏰ QR Expire: <b>{qr_exp} នាទី</b>\n"
            f"⚠️ Stock Alert: ≤ <b>{s_alert}</b>\n"
            f"📱 Contact: <code>{contact}</code>\n"
            f"🎁 Referral Reward: <b>${ref_rew:.2f}</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"🔘 Free Account: {'✅ ON' if f_free else '❌ OFF'}\n"
            f"🔘 Referral: {'✅ ON' if f_ref else '❌ OFF'}\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"🇰🇭 Welcome KH: <i>{wkh}...</i>\n"
            f"🇬🇧 Welcome EN: <i>{wen}...</i>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"ℹ️ About: <i>{about}...</i>",
            parse_mode="HTML"); return

    reply = action.get("reply", "❓ ខ្ញុំមិនយល់ command — វាយ <code>help</code> ដើម្បីមើល commands ទាំងអស់")
    bot.send_message(uid,
        f"🤖 <b>Admin AI:</b>\n{reply}",
        parse_mode="HTML")

def handle_admin_ai_command(uid: int, text: str):
    """Background thread — parse + execute admin AI command"""
    bot.send_chat_action(uid, "typing")
    bot.send_message(uid, "🤖 <b>AI កំពុង parse command...</b>", parse_mode="HTML")
    action = ask_admin_ai(text)
    execute_admin_ai_action(uid, action)

# ═══ AI AUTO-PROMO (v74) ═══
PROMO_INTERVAL_SEC = 3600   # 1 ម៉ោង

def get_promo_system_prompt():
    """System prompt ពិសេសសម្រាប់ generate promotional post"""
    prod_list = "\n".join(
        f"- {p['icon']} {p['name']}: ${p['plans'][0]['price']:.2f}"
        + (f"–${p['plans'][-1]['price']:.2f}" if len(p['plans']) > 1 else "")
        + f" | Stock: {len(stock.get(p['id'], []))}"
        for p in products
    )
    return f"""អ្នកជា AI Marketing Expert របស់ Kairozen Shop — ឈ្មោះ Kairo 🤖🔥

[ភារកិច្ច]
Generate promotional post សម្រាប់ Telegram channel — ១ post ក្នុង ១ ម៉ោង
Post ត្រូវ: ទាក់ទាញ, លាយ humor ខ្លះ, ចិត្ត/emotion ខ្លះ, ធ្វើអោយអ្នកអានចង់ទិញ!

[ផលិតផលនៅ Stock]
{prod_list}

[Style Rules]
- ភាសាខ្មែរ ១០០% (product name English OK)
- ប្រើ emoji ច្រើនៗ — វាស្រស់ ✨🔥💥
- ប្រែប្រួល tone រៀងរាល់ post: funny / emotional / hype / FOMO / storytelling
- ចំណាប់អារម្មណ៍ខ្លាំង line ដំបូង — ត្រូវ hook ភ្លាម!
- ហាម repeat same template ជា 2 post ជាប់ៗ
- ប្រសិនបើ stock ≤ 5 → បន្ទាន់ FOMO "អស់ហើយ urgency"
- Post length: 5–12 lines (medium length — មិនខ្លីពេក មិនវែងពេក)
- ចុងក្រោយ: CTA ឱ្យ user ចុច bot ទិញ

[Tone Examples - ប្រើ random style]
😂 Funny: "ប្រិយមិត្ត! CapCut Pro $1.99 ស្ទើរតែថ្លៃជាង Bubble Tea ហើយ..."
💔 Emotional: "ខ្ញុំដឹងថា...ជីវិតពិបាក ប៉ុន្តែ CapCut Pro ជួយ content creator ឱ្យ shine ✨"
🔥 Hype: "YOOOO!!! Facebook USA Account ចូល LAW ហើយ! Stock LIMITED ❗❗"
😱 FOMO: "នរណាម្នាក់ទើបទិញ FB Account ១០ ។ Stock ចាប់ផ្តើមអស់ហើយ..."
📖 Story: "ល្ងាចមិញ អតិថិជនម្នាក់ SMS មកថា: 'CapCut Pro ផ្លាស់ប្ដូរជីវិត content ខ្ញុំ' 😭"

[ហាម]
- ហាម reveal sensitive info ណាមួយ
- ហាម generate post ប្រសិនបើ stock = 0 សម្រាប់ product ទាំងអស់
"""

def generate_promo_post() -> str:
    """ប្រើ Groq AI generate promotional post"""
    if not AI_ENABLED:
        return ""

    # Count available stock
    available = [(p, len(stock.get(p["id"], []))) for p in products]
    in_stock   = [(p, cnt) for p, cnt in available if cnt > 0]
    if not in_stock:
        logger.info("[AutoPromo] All products out of stock — skip")
        return ""

    # Pick a random product to feature (bias toward low stock for FOMO)
    import random
    # weight: lower stock → higher chance (FOMO)
    weights = [1 / (cnt + 1) for _, cnt in in_stock]
    featured_prod, featured_cnt = random.choices(in_stock, weights=weights, k=1)[0]

    user_prompt = (
        f"Generate 1 promotional post សម្រាប់ Kairozen Shop channel.\n"
        f"Featured product: {featured_prod['icon']} {featured_prod['name']} "
        f"(Stock: {featured_cnt})\n"
        f"ជ្រើស tone random (funny / emotional / hype / FOMO / story) ដោយខ្លួនឯង។\n"
        f"Generate ភ្លាម — post តែ 1 មិនចាំបាច់ explanation។"
    )

    for attempt in range(2):
        try:
            r = http.post(
                GROQ_API_URL,
                headers={
                    "Authorization": f"Bearer {GROQ_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model":       GROQ_MODEL,
                    "max_tokens":  400,
                    "temperature": 0.9,   # ខ្ពស់ → creative + varied
                    "messages": [
                        {"role": "system", "content": get_promo_system_prompt()},
                        {"role": "user",   "content": user_prompt},
                    ],
                },
                timeout=30,
            )
            if r.ok:
                text = r.json()["choices"][0]["message"]["content"].strip()
                return text
            logger.error(f"[AutoPromo/Groq] status={r.status_code} body={r.text[:200]}")
        except Exception as e:
            logger.error(f"[AutoPromo/Groq] error attempt={attempt}: {e}")
            if attempt == 0:
                time.sleep(2)
    return ""

def send_daily_summary():
    """v92: ផ្ញើ daily summary ទៅ admin ពេល 8PM ជារៀងរាល់ថ្ងៃ"""
    now   = time.time()
    today = time.strftime("%Y-%m-%d", time.localtime(now))
    t_day = now - 86400

    delivered = [o for o in orders.values() if o.get("status") in ("delivered","paid_wallet","paid_qr")]
    rev_today = sum(o.get("amount",0) for o in delivered if o.get("created_at",0) >= t_day)
    ord_today = sum(1 for o in delivered if o.get("created_at",0) >= t_day)
    dau       = len(activity_log.get(today, {}).get("active", []))
    new_today = len(activity_log.get(today, {}).get("new", []))
    dep_today = sum(d.get("amount",0) for d in deposits.values()
                    if d.get("status")=="confirmed" and d.get("created_at",0) >= t_day)
    pending_orders = sum(1 for o in orders.values() if o.get("status")=="pending")

    stock_warn = [p for p in products if len(stock.get(p["id"],[])) <= STOCK_ALERT_MIN]
    warn_line  = "\n".join(f"  ⚠️ {p['icon']} {p['name']}: {len(stock.get(p['id'],[]))} left" for p in stock_warn)

    msg = (
        f"🌙 <b>Daily Report — {today}</b>\n"
        f"══════════════════════\n"
        f"👥 Active Users:  <b>{dau}</b>  (+{new_today} new)\n"
        f"📦 Orders Today:  <b>{ord_today}</b>\n"
        f"💰 Revenue Today: <b>${rev_today:.2f}</b>\n"
        f"💳 Deposits:      <b>${dep_today:.2f}</b>\n"
        f"⏳ Pending Ord:   <b>{pending_orders}</b>\n"
    )
    if warn_line:
        msg += f"══════════════════════\n⚠️ <b>Low Stock:</b>\n{warn_line}\n"
    msg += f"══════════════════════\n📊 /stats — full dashboard"

    try:
        bot.send_message(ADMIN_ID, msg, parse_mode="HTML")
        logger.info("[DailySummary] ✅ Sent")
    except Exception as e:
        logger.error(f"[DailySummary] Failed: {e}")

def daily_summary_loop():
    """Background thread — send daily report at 8PM local time"""
    while True:
        try:
            now    = time.time()
            local  = time.localtime(now)
            # Next 20:00 (8PM)
            target = time.mktime(time.struct_time((
                local.tm_year, local.tm_mon, local.tm_mday,
                20, 0, 0, local.tm_wday, local.tm_yday, local.tm_isdst
            )))
            if target <= now:
                target += 86400  # tomorrow
            wait = target - now
            logger.info(f"[DailySummary] Next report in {wait/3600:.1f}h")
            time.sleep(wait)
            send_daily_summary()
        except Exception as e:
            logger.error(f"[DailySummary] loop error: {e}")
            time.sleep(3600)


def send_auto_promo():
    """Generate ហើយ ផ្ញើ promo post ទៅ channel"""
    post_text = generate_promo_post()
    if not post_text:
        return

    ch_id = get_channel_id()
    if not ch_id:
        return

    # v99 fix: skip get_chat_member for private channels (returns 400 member list inaccessible)
    # Just try sending directly — if bot is not admin, send_message returns 403 → log warning
    me = bot.get_me()
    try:
        kb = InlineKeyboardMarkup([[
            InlineKeyboardButton("🛍️ ទិញឥឡូវ!", url=f"https://t.me/{me.username}")
        ]])
        bot.send_message(ch_id, post_text, parse_mode="HTML", reply_markup=kb)
        logger.info(f"[AutoPromo] ✅ Sent promo to channel {ch_id}")
    except Exception as e:
        err = str(e)
        if "bot is not a member" in err or "403" in err or "Forbidden" in err:
            logger.warning(f"[AutoPromo] Bot is not admin of channel {ch_id} — add bot as Admin first!")
        else:
            logger.error(f"[AutoPromo] Failed to send: {e}")

def auto_promo_loop():
    """Background thread — send AI promo រៀង 1 ម៉ោង"""
    # រង់ចាំ 30 វិនាទីបន្ទាប់ពី start (កុំ spam ពេល restart)
    time.sleep(30)
    while True:
        try:
            send_auto_promo()
        except Exception as e:
            logger.error(f"[AutoPromo] loop error: {e}")
        time.sleep(PROMO_INTERVAL_SEC)

def show_stock(uid):
    if not products: bot.send_message(uid, "❌ គ្មាន products ទេ"); return
    lines = []; total = 0
    for p in products:
        cnt = len(stock.get(p["id"],[])); total += cnt
        lines.append(f"{'✅' if cnt else '❌'} {p['icon']} {p['name']}: <b>{cnt}</b>")
    lines.append(f"\n━━━━━━━━━━━━━━━━━━\n📦 សរុប: <b>{total}</b>")
    bot.send_message(uid, "🗃 <b>Stock:</b>\n" + "\n".join(lines), parse_mode="HTML")

def show_wallet(uid):
    my_deps = sorted([d for d in deposits.values() if d.get("uid")==str(uid)], key=lambda x: x.get("created_at",0), reverse=True)[:5]
    total_dep = sum(d.get("amount",0) for d in deposits.values() if d.get("uid")==str(uid) and d.get("status")=="confirmed")
    _lang = get_lang(uid)
    _bal  = bal(uid)

    ico = {"confirmed":"✅","pending":"⏳","expired":"⏰","failed":"❌"}
    dep_lines = ""
    if my_deps:
        lines = []
        for d in my_deps:
            ts_str = time.strftime("%d/%m %H:%M", time.localtime(d.get("created_at",0))) if d.get("created_at") else ""
            lines.append(f"  {ico.get(d['status'],'❓')} <b>${d['amount']:.2f}</b>  <i>{ts_str}</i>")
        dep_lines = "\n".join(lines)

    if _lang == "cn":
        title    = "💳 <b>我的钱包</b>"
        bal_lbl  = "💵 余额"
        dep_lbl  = "📊 累计充值"
        hist_lbl = "🕐 近期记录"
        guide    = "👇 选择操作："
        dep_btn  = "➕ KHQR充值"
        bal_btn  = "💰 查看余额"
        back_btn = "← 返回"
    elif _lang == "en":
        title    = "💳 <b>My Wallet</b>"
        bal_lbl  = "💵 Balance"
        dep_lbl  = "📊 Total Deposited"
        hist_lbl = "🕐 Recent"
        guide    = "👇 Choose an action:"
        dep_btn  = "➕ Deposit KHQR"
        bal_btn  = "💰 Balance"
        back_btn = "← Back"
    else:
        title    = "💳 <b>Wallet របស់ខ្ញុំ</b>"
        bal_lbl  = "💵 Balance"
        dep_lbl  = "📊 ដាក់លុយសរុប"
        hist_lbl = "🕐 ប្រវត្តិ"
        guide    = "👇 ជ្រើស:"
        dep_btn  = "➕ ដាក់លុយ KHQR"
        bal_btn  = "💰 Balance"
        back_btn = "← ត្រឡប់"

    hist_section = f"\n━━━━━━━━━━━━━━━━━━\n{hist_lbl}:\n{dep_lines}" if dep_lines else ""

    _wkb = ReplyKeyboardMarkup(resize_keyboard=True)
    _wkb.row(dep_btn, bal_btn)
    _wkb.row(back_btn)

    bot.send_message(uid,
        f"┌─────────────────────┐\n"
        f"│  {title}\n"
        f"└─────────────────────┘\n"
        f"\n"
        f"{bal_lbl}:   <b>${_bal:.2f}</b>\n"
        f"{dep_lbl}:  <b>${total_dep:.2f}</b>"
        f"{hist_section}\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"{guide}",
        parse_mode="HTML", reply_markup=_wkb)
    waiting[uid] = {"step": "wallet_menu", "dep_btn": dep_btn, "back_btn": back_btn}

def show_profile(uid):
    u = users_db.get(str(uid), {})
    name     = u.get("name", "?")
    uname    = f"@{u['username']}" if u.get("username") else "—"
    balance  = bal(uid)
    ref_data = get_ref(uid)
    total_refs = len(ref_data.get("refs", []))
    joined_ts  = u.get("joined", 0)
    joined_str = time.strftime("%d/%m/%Y", time.localtime(joined_ts)) if joined_ts else "—"
    last_seen  = u.get("last_seen", 0)
    last_str   = time.strftime("%d/%m %H:%M", time.localtime(last_seen)) if last_seen else "—"

    my_orders   = [o for o in orders.values() if o.get("uid") == str(uid)]
    total_orders= sum(1 for o in my_orders if o.get("status") in ("delivered","paid_wallet","paid_qr"))
    total_spent = sum(o.get("amount",0) for o in my_orders if o.get("status") in ("delivered","paid_wallet","paid_qr"))
    pending_ord = sum(1 for o in my_orders if o.get("status") == "pending")

    if total_spent >= 50:  tier, tier_icon = "VIP Gold",   "👑"
    elif total_spent >= 20: tier, tier_icon = "VIP Silver", "💎"
    elif total_spent >= 5:  tier, tier_icon = "Member",     "⭐"
    else:                   tier, tier_icon = "New User",   "🆕"

    if total_spent < 5:
        next_tier = "Member ⭐"; need = 5 - total_spent; bar_val = int((total_spent/5)*10)
    elif total_spent < 20:
        next_tier = "VIP Silver 💎"; need = 20 - total_spent; bar_val = int(((total_spent-5)/15)*10)
    elif total_spent < 50:
        next_tier = "VIP Gold 👑"; need = 50 - total_spent; bar_val = int(((total_spent-20)/30)*10)
    else:
        next_tier = None; need = 0; bar_val = 10

    bar = "█" * bar_val + "░" * (10 - bar_val)
    progress_line = (
        f"\n📈 {bar}  → <b>{next_tier}</b>  (${need:.2f} more)"
    ) if next_tier else f"\n🎊 <b>Max VIP Gold!</b>"

    bot.send_message(uid,
        f"┌─────────────────────┐\n"
        f"│  {tier_icon} <b>PROFILE</b>\n"
        f"└─────────────────────┘\n"
        f"\n"
        f"👤  <b>{name}</b>  {uname}\n"
        f"🆔  <code>{uid}</code>\n"
        f"🏅  <b>{tier}</b>\n"
        f"\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"💵  Balance      <b>${balance:.2f}</b>\n"
        f"💸  Spent        <b>${total_spent:.2f}</b>\n"
        f"📦  Delivered    <b>{total_orders}</b>  ·  ⏳ <b>{pending_ord}</b>\n"
        f"👥  Referrals    <b>{total_refs}</b>\n"
        f"📅  Joined       <b>{joined_str}</b>\n"
        f"🕐  Last seen    <b>{last_str}</b>\n"
        f"━━━━━━━━━━━━━━━━━━"
        f"{progress_line}\n"
        f"\n"
        f"📩  @smos_sne1",
        parse_mode="HTML")

def do_deposit(uid, amt):
    if amt < 0.50:
        bot.send_message(uid, "⚠️ <b>តិចបំផុត $0.50!</b>", parse_mode="HTML"); return
    pending_count = sum(1 for d in deposits.values() if d.get("uid")==str(uid) and d.get("status")=="pending")
    if pending_count >= 3:
        bot.send_message(uid, "⚠️ មាន QR ដែលនៅ pending! រង់ 3 នាទី."); return
    dep_id = f"DEP{int(time.time())}{uid%1000:03d}"
    deposits[dep_id] = {"dep_id": dep_id, "uid": str(uid), "amount": amt, "status": "pending", "created_at": int(time.time())}
    save(DEPOSITS_FILE, deposits)
    bot.send_message(uid, "⏳ កំពុង Generate QR...", reply_markup=admin_kb() if uid == ADMIN_ID else main_kb(uid))
    threading.Thread(target=send_deposit_qr, args=(uid, dep_id, amt), daemon=True).start()

# ═══ GMAIL UPGRADE FLOW (v115: Auto-deliver from stock) ═══
def deliver_gmail_from_stock(uid, oid):
    """
    v115: ប្រសិនបើ product upgrade មាន Gmail stock → deliver ស្វ័យប្រវត្តិ
    Returns True ប្រសិនបើ deliver បានជោគជ័យ, False ប្រសិនបើ stock អស់
    """
    order = orders.get(oid)
    if not order: return False
    pid = order["product_id"]

    g_list = gmail_stock.get(pid, [])
    if not g_list:
        return False  # stock អស់ → fall back to manual

    # Pop Gmail ពី stock
    gmail = g_list.pop(0)
    gmail_stock[pid] = g_list
    save(GMAIL_STOCK_FILE, gmail_stock)

    order["gmail"]        = gmail
    order["status"]       = "delivered"
    order["upgraded_at"]  = int(time.time())
    save(ORDERS_FILE, orders)

    prod     = next((p for p in products if p["id"] == pid), {})
    plan     = prod.get("plans", [{}])[order.get("plan_idx", 0)]
    _lang    = get_lang(uid)

    if _lang == "cn":
        msg = (
            f"🎉 <b>升级成功！</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"{prod.get('icon','📦')} <b>{prod.get('name','')}</b>\n"
            f"📋 {plan.get('label','')}\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📧 <b>Gmail ที่ Upgrade แล้ว:</b>\n"
            f"<code>{gmail}</code>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"✅ 您的 Gmail ได้รับการ Upgrade เป็น Premium แล้ว！\n"
            f"感谢您的支持 🙏"
        )
    elif _lang == "en":
        msg = (
            f"🎉 <b>Upgrade Successful!</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"{prod.get('icon','📦')} <b>{prod.get('name','')}</b>\n"
            f"📋 {plan.get('label','')}\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📧 <b>Your Upgraded Gmail:</b>\n"
            f"<code>{gmail}</code>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"✅ Your Gmail has been upgraded to Premium!\n"
            f"Thank you for your purchase 🙏"
        )
    else:
        msg = (
            f"🎉 <b>Upgrade បានសម្រេច!</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"{prod.get('icon','📦')} <b>{prod.get('name','')}</b>\n"
            f"📋 {plan.get('label','')}\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📧 <b>Gmail ដែល Upgrade ហើយ:</b>\n"
            f"<code>{gmail}</code>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"✅ Gmail របស់អ្នក Upgrade Premium រួចហើយ!\n"
            f"សូមអរគុណសម្រាប់ការគាំទ្រ 🙏"
        )
    try:
        bot.send_message(uid, msg, parse_mode="HTML", reply_markup=main_kb(uid))
    except Exception as e:
        logger.warning(f"[deliver_gmail] notify user failed: {e}")

    # Notify admin
    remaining = len(gmail_stock.get(pid, []))
    user_info = users_db.get(str(uid), {})
    uname = f"@{user_info['username']}" if user_info.get("username") else f"#{uid}"
    try:
        bot.send_message(ADMIN_ID,
            f"📧 <b>Gmail Auto-Delivered!</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"👤 {user_info.get('name','?')} {uname}\n"
            f"{prod.get('icon','📦')} {prod.get('name','')}\n"
            f"📧 Gmail: <code>{gmail}</code>\n"
            f"📦 Gmail Stock នៅសល់: <b>{remaining}</b>\n"
            f"📋 Order: <code>{oid}</code>",
            parse_mode="HTML")
    except Exception: pass

    # Stock alert
    if remaining <= STOCK_ALERT_MIN:
        emoji = "🚨" if remaining == 0 else "⚠️"
        try:
            bot.send_message(ADMIN_ID,
                f"{emoji} <b>Gmail Stock Alert!</b>\n"
                f"{prod.get('icon','📦')} <b>{prod.get('name','')}</b>\n"
                f"📧 Gmail Stock: <b>{remaining}</b> {'(អស់ហើយ!)' if remaining == 0 else f'(≤ {STOCK_ALERT_MIN})'}\n"
                f"⚡ Admin: ចូល ➕ Add Gmail Stock ដើម្បី upload Gmail ថ្មី!",
                parse_mode="HTML")
        except Exception: pass

    # Post to channel
    threading.Thread(
        target=post_sale_to_channel,
        args=(uid, prod, plan, 1, [{"gmail": gmail}]),
        daemon=True
    ).start()

    return True


def ask_gmail_for_upgrade(uid, oid):
    """
    v115: ពិនិត្យ Gmail stock មុន:
      - ប្រសិន stock មាន → deliver Gmail ស្វ័យប្រវត្តិ (user អត់ដឹងផ្សេង)
      - ប្រសិន stock អស់ → សួរ Gmail ពី user (manual upgrade)
    """
    order = orders.get(oid)
    if not order: return
    pid = order["product_id"]

    # ── v115: Check Gmail stock first ──
    if gmail_stock.get(pid):
        deliver_gmail_from_stock(uid, oid)
        return

    # ── Fallback: ask user for their Gmail (manual upgrade) ──
    order["status"] = "pending_gmail"
    save(ORDERS_FILE, orders)
    waiting[uid] = {"step": "wait_gmail", "oid": oid}
    prod = next((p for p in products if p["id"] == pid), {})
    _lang = get_lang(uid)
    if _lang == "cn":
        msg = (
            f"✅ <b>付款成功！</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"{prod.get('icon','📦')} <b>{prod.get('name','')}</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📧 请发送您的 <b>Gmail 地址</b>\n"
            f"我们将为您升级到 Premium！\n\n"
            f"例如：<code>yourname@gmail.com</code>"
        )
    elif _lang == "en":
        msg = (
            f"✅ <b>Payment Successful!</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"{prod.get('icon','📦')} <b>{prod.get('name','')}</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📧 Please send your <b>Gmail address</b>\n"
            f"We will upgrade it to Premium for you!\n\n"
            f"Example: <code>yourname@gmail.com</code>"
        )
    else:
        msg = (
            f"✅ <b>បង់ប្រាក់បានសម្រេច!</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"{prod.get('icon','📦')} <b>{prod.get('name','')}</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📧 សូមផ្ញើ <b>Gmail</b> របស់អ្នកមក\n"
            f"យើងនឹង Upgrade ជូន Premium ភ្លាម!\n\n"
            f"ឧ: <code>yourname@gmail.com</code>"
        )
    bot.send_message(uid, msg, parse_mode="HTML")

def _save_new_product(uid, w, upgrade: bool, sharing: bool):
    """Save new product to products list."""
    pid = "p" + str(int(time.time()))[-6:]
    new_prod = {
        "id":    pid,
        "name":  w["name"],
        "icon":  w.get("icon", "🛍"),
        "desc":  w.get("desc", ""),
        "plans": [{"label": "Standard", "price": w.get("price", 1.00)}],
    }
    if upgrade:
        new_prod["upgrade"] = True
    if sharing:
        new_prod["sharing"] = True   # admin upload creds → auto-deliver
    products.append(new_prod)
    save(PRODUCTS_FILE, products)
    waiting.pop(uid, None)

def _send_product_saved(uid, call, w, type_label: str):
    """Edit or send product saved confirmation."""
    msg = (
        f"✅ <b>បានបន្ថែម Product!</b>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"{w.get('icon','🛍')} <b>{w['name']}</b>\n"
        f"💰 ${w.get('price',0):.2f}  ·  {type_label}"
    )
    try:
        bot.edit_message_text(msg, uid, call.message.message_id,
                              parse_mode="HTML")
    except Exception:
        bot.send_message(uid, msg, parse_mode="HTML", reply_markup=admin_kb())

def notify_admin_upgrade(uid, oid, gmail):
    """Notify admin ជាមួយ button ✅ Done / ❌ Issue"""
    order = orders.get(oid)
    if not order: return
    prod = next((p for p in products if p["id"] == order["product_id"]), {})
    plan = prod.get("plans", [{}])[order.get("plan_idx", 0)]
    user_info = users_db.get(str(uid), {})
    uname = f"@{user_info['username']}" if user_info.get("username") else f"#{uid}"
    kb = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("✅ Upgrade Done", callback_data=f"ugdone:{oid}"),
            InlineKeyboardButton("❌ Issue", callback_data=f"ugissue:{oid}"),
        ]
    ])
    bot.send_message(ADMIN_ID,
        f"🔔 <b>Gmail Upgrade Request!</b>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"👤 User: <b>{user_info.get('name','?')}</b> {uname}\n"
        f"🆔 UID: <code>{uid}</code>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"{prod.get('icon','📦')} <b>{prod.get('name','')}</b>  —  {plan.get('label','')}\n"
        f"💵 Amount: <b>${order.get('amount',0):.2f}</b>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"📧 Gmail: <code>{gmail}</code>\n"
        f"📋 Order: <code>{oid}</code>",
        parse_mode="HTML", reply_markup=kb)


def show_gmail_stock_admin(uid):
    """v115: Admin panel — Gmail stock per upgrade product"""
    upgrade_prods = [p for p in products if p.get("upgrade")]
    if not upgrade_prods:
        bot.send_message(uid,
            "❌ <b>គ្មាន Gmail Upgrade products ទេ!</b>\n"
            "ត្រូវ Add Product ជា 📧 Gmail Upgrade type ជាមុន។",
            parse_mode="HTML", reply_markup=admin_kb())
        return

    lines = []
    for p in upgrade_prods:
        pid  = p["id"]
        cnt  = len(gmail_stock.get(pid, []))
        icon = "✅" if cnt > 0 else "❌"
        lines.append(f"{icon} {p['icon']} <b>{p['name']}</b>: <b>{cnt}</b> Gmail")

    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton(
            f"➕ {p['icon']} {p['name']}",
            callback_data=f"gs_add:{p['id']}"
        )]
        for p in upgrade_prods
    ] + [
        [InlineKeyboardButton(
            f"🗑 Clear {p['icon']} {p['name']}",
            callback_data=f"gs_clear:{p['id']}"
        )]
        for p in upgrade_prods if gmail_stock.get(p["id"])
    ])

    bot.send_message(uid,
        f"📧 <b>Gmail Stock — v115</b>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        + "\n".join(lines) +
        f"\n━━━━━━━━━━━━━━━━━━\n"
        f"ចុច <b>➕ Product</b> ដើម្បីបន្ថែម Gmail stock\n"
        f"Format: <code>gmail@gmail.com</code> (1 ក្នុង 1 បន្ទាត់)\n"
        f"ឬ: <code>gmail1|gmail2|gmail3</code>",
        parse_mode="HTML", reply_markup=kb)

# ═══ COMMANDS ═══
@bot.message_handler(commands=["start"])
def cmd_start(message):
    uid  = message.chat.id
    name = message.from_user.first_name or "អ្នក"
    waiting.pop(uid, None)
    if uid != ADMIN_ID: track_user(message)

    # ── Referral link: /start ref123456789 ──
    args = message.text.split()
    if len(args) > 1 and args[1].startswith("ref"):
        try:
            referrer_uid = int(args[1][3:])
            if referrer_uid != uid:
                register_referral(uid, referrer_uid)
        except Exception: pass

    kb = admin_kb() if uid == ADMIN_ID else main_kb(uid)
    balance      = bal(uid)
    cnt_products = len(products)
    cnt_stock    = sum(len(stock.get(p["id"],[])) for p in products)
    uname_display = f"@{message.from_user.username}" if message.from_user.username else name
    lang = get_lang(uid)

    # ── VIP tier for welcome ──
    total_spent = sum(o.get("amount",0) for o in orders.values()
                      if o.get("uid")==str(uid) and o.get("status") in ("delivered","paid_wallet","paid_qr"))
    if total_spent >= 50:  tier_icon = "👑"
    elif total_spent >= 20: tier_icon = "💎"
    elif total_spent >= 5:  tier_icon = "⭐"
    else:                   tier_icon = "🆕"

    if lang == "cn":
        msg = (
            f"✨ <b>Kairozen Shop</b>\n"
            f"══════════════════════\n"
            f"{tier_icon} 你好，<b>{name}</b>！\n"
            f"🆔 <code>{uid}</code>\n"
            f"══════════════════════\n"
            f"💰 余额        <b>${balance:.2f}</b>\n"
            f"🛍️ 产品        <b>{cnt_products}</b> 件\n"
            f"📦 库存        <b>{cnt_stock}</b> 件\n"
            f"══════════════════════\n"
            f"⚡ 即时 · 🔒 安全 · 24/7\n"
            f"👇 <i>请从下方菜单选择！</i>"
        )
    elif lang == "en":
        msg = (
            f"✨ <b>Kairozen Shop</b>\n"
            f"══════════════════════\n"
            f"{tier_icon} Hey, <b>{name}</b>!\n"
            f"🆔 <code>{uid}</code>\n"
            f"══════════════════════\n"
            f"💰 Balance     <b>${balance:.2f}</b>\n"
            f"🛍️ Products    <b>{cnt_products}</b>\n"
            f"📦 In Stock    <b>{cnt_stock}</b>\n"
            f"══════════════════════\n"
            f"⚡ Instant · 🔒 Secure · 24/7\n"
            f"👇 <i>Tap a button to get started!</i>"
        )
    else:
        msg = (
            f"✨ <b>Kairozen Shop</b>\n"
            f"══════════════════════\n"
            f"{tier_icon} សួស្ដី, <b>{name}</b>!\n"
            f"🆔 <code>{uid}</code>\n"
            f"══════════════════════\n"
            f"💰 Balance     <b>${balance:.2f}</b>\n"
            f"🛍️ ផលិតផល     <b>{cnt_products}</b>\n"
            f"📦 In Stock    <b>{cnt_stock}</b>\n"
            f"══════════════════════\n"
            f"⚡ ទទួលភ្លាម · 🔒 សុវត្ថិភាព · 24/7\n"
            f"👇 <i>ចុច Buttons ខាងក្រោម!</i>"
        )
    bot.send_message(uid, msg, parse_mode="HTML", reply_markup=kb)

@bot.message_handler(commands=["balance"])
def cmd_balance(message):
    uid = message.chat.id
    if uid != ADMIN_ID: track_user(message)
    bot.send_message(uid, f"💰 Balance: <b>${bal(uid):.2f}</b>", parse_mode="HTML")

@bot.message_handler(commands=["ai"])
def cmd_ai(message):
    """🤖 /ai [question] — ចាប់ផ្ដើម AI chat"""
    uid  = message.chat.id
    if uid != ADMIN_ID: track_user(message)
    args = message.text.split(None, 1)
    if len(args) > 1:
        # Direct question: /ai របៀបចូល facebook?
        ai_users.add(uid)
        threading.Thread(target=handle_ai_question, args=(uid, args[1]), daemon=True).start()
    else:
        ai_users.add(uid)
        bot.send_message(uid,
            "🤖 <b>Kairozen AI — ជំនួយការ</b>\n"
            "━━━━━━━━━━━━━━━━━━\n"
            "ខ្ញុំអាចជួយ:\n"
            "• 📘 <b>Facebook</b> — របៀប login, troubleshoot\n"
            "• ✂️ <b>CapCut Pro</b> — របៀបប្រើ, activate\n"
            "• 💰 <b>ដាក់លុយ</b> — Wallet, KHQR\n"
            "• 🛍 <b>Products</b> — ព័ត៌មាន, តម្លៃ\n"
            "━━━━━━━━━━━━━━━━━━\n"
            "💬 <b>វាយសំណួររបស់អ្នកខាងក្រោម!</b>\n"
            "<i>ចុច /stop_ai ដើម្បីចេញ</i>",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("📘 Facebook Login", callback_data="ai_q:fb_login"),
                InlineKeyboardButton("✂️ CapCut Pro",     callback_data="ai_q:capcut"),
            ],[
                InlineKeyboardButton("💰 ដាក់លុយ KHQR",  callback_data="ai_q:topup"),
                InlineKeyboardButton("❌ ចេញ",           callback_data="ai_q:stop"),
            ]]))

@bot.message_handler(commands=["stop_ai"])
def cmd_stop_ai(message):
    uid = message.chat.id
    ai_users.discard(uid)
    bot.send_message(uid, "✅ AI chat បញ្ឈប់ហើយ!", reply_markup=main_kb(uid))

@bot.message_handler(commands=["adminai"])
def cmd_adminai(message):
    """🤖 /adminai — Admin AI Assistant (natural language commands)"""
    uid = message.chat.id
    if uid != ADMIN_ID: return
    args = message.text.split(None, 1)
    if len(args) > 1:
        # Direct command: /adminai add product Netflix $2.50
        admin_ai_users.add(uid)
        threading.Thread(target=handle_admin_ai_command, args=(uid, args[1]), daemon=True).start()
    else:
        admin_ai_users.add(uid)
        bot.send_message(uid,
            "🤖 <b>Admin AI Assistant — v94</b>\n"
            "━━━━━━━━━━━━━━━━━━\n"
            "ខ្ញុំអាចជួយ Admin ប្រតិបត្តិការ:\n"
            "━━━━━━━━━━━━━━━━━━\n"
            "➕ <code>add product Netflix 🎬 1 ខែ $2.50</code>\n"
            "📦 <code>add stock netflix\nemail|pass</code>\n"
            "✏️ <code>ផ្លាស់ price capcut ទៅ $1.50</code>\n"
            "💸 <code>add balance 123456789 $5</code>\n"
            "📢 <code>broadcast Stock Netflix ថ្មីហើយ!</code>\n"
            "📊 <code>stats</code>  🗃 <code>stock</code>\n"
            "🗑 <code>delete product netflix</code>\n"
            "━━━━━━━━━━━━━━━━━━\n"
            "💬 <b>វាយ command ខាងក្រោម!</b>\n"
            "<i>ចុច /stop_adminai ដើម្បីចេញ</i>",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("📊 Stats", callback_data="adminai_quick:stats"),
                InlineKeyboardButton("🗃 Stock", callback_data="adminai_quick:stock"),
            ],[
                InlineKeyboardButton("📦 Products", callback_data="adminai_quick:products"),
                InlineKeyboardButton("❓ Help", callback_data="adminai_quick:help"),
            ],[
                InlineKeyboardButton("❌ ចេញ", callback_data="adminai_quick:stop"),
            ]]))

@bot.message_handler(commands=["stop_adminai"])
def cmd_stop_adminai(message):
    uid = message.chat.id
    if uid != ADMIN_ID: return
    admin_ai_users.discard(uid)
    bot.send_message(uid, "✅ Admin AI បញ្ឈប់ហើយ!", reply_markup=admin_kb())

@bot.message_handler(commands=["checkdeposit"])
def cmd_checkdeposit(message):
    """Admin: /checkdeposit [dep_id|uid] — debug deposit status + force confirm"""
    uid = message.chat.id
    if uid != ADMIN_ID: return
    parts = message.text.split()
    # ── Show recent pending deposits ──
    if len(parts) == 1:
        pending = [(k,v) for k,v in deposits.items() if v.get("status")=="pending"]
        confirmed = [(k,v) for k,v in deposits.items() if v.get("status")=="confirmed"]
        lines = [f"📋 <b>Deposits (last 10)</b>\n"]
        for k,v in sorted(deposits.items(), key=lambda x: x[1].get("created_at",0), reverse=True)[:10]:
            age = int(time.time()) - v.get("created_at",0)
            lines.append(f"{'⏳' if v['status']=='pending' else '✅' if v['status']=='confirmed' else '⏰'} "
                        f"<code>{k}</code> uid={v.get('uid')} ${v.get('amount'):.2f} "
                        f"[{v['status']}] {age//60}m ago\n"
                        f"  txn: <code>{v.get('txn_id','?')}</code>")
        lines.append(f"\n⏳ Pending: {len(pending)} | ✅ Confirmed: {len(confirmed)}")
        lines.append("\n<b>Commands:</b>\n/checkdeposit &lt;dep_id&gt; — check API status\n/addbal &lt;uid&gt; &lt;amount&gt; — manually add balance")
        bot.send_message(uid, "\n".join(lines), parse_mode="HTML")
        return

    dep_id = parts[1]
    dep = deposits.get(dep_id)
    if not dep:
        # Try by uid
        by_uid = [(k,v) for k,v in deposits.items() if v.get("uid")==dep_id]
        if by_uid:
            k,v = sorted(by_uid, key=lambda x: x[1].get("created_at",0), reverse=True)[0]
            dep_id, dep = k, v
        else:
            bot.send_message(uid, f"❌ dep_id <code>{dep_id}</code> មិនមាន", parse_mode="HTML"); return

    txn_id = dep.get("txn_id","?")
    # ប្រើ _khqr_client.check_payment() ដូចគេ — Bakong Relay
    results = []
    try:
        status = _khqr_client.check_payment(str(txn_id)) if _khqr_client else "CLIENT_UNAVAILABLE"
        results.append(f"<b>Bakong check_payment</b>: <code>{status}</code>")
    except Exception as e:
        results.append(f"<b>Bakong check_payment</b> ERROR: {e}")

    paid_now = check_paid(txn_id, dep["amount"])
    status_line = "✅ API says PAID!" if paid_now else "❌ API says NOT paid"

    bot.send_message(uid,
        f"🔍 <b>Deposit Debug</b>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"dep_id: <code>{dep_id}</code>\n"
        f"uid: <code>{dep.get('uid')}</code>\n"
        f"amount: <b>${dep['amount']:.2f}</b>\n"
        f"status: <b>{dep['status']}</b>\n"
        f"txn_id: <code>{txn_id}</code>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"{status_line}\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        + "\n\n".join(results) +
        f"\n━━━━━━━━━━━━━━━━━━\n"
        f"Force confirm: /addbal {dep.get('uid')} {dep['amount']}",
        parse_mode="HTML")

@bot.message_handler(commands=["addbal"])
def cmd_addbal(message):
    """Admin: /addbal <uid> <amount> — manually add balance"""
    uid = message.chat.id
    if uid != ADMIN_ID: return
    parts = message.text.split()
    if len(parts) != 3:
        bot.send_message(uid, "Usage: /addbal &lt;uid&gt; &lt;amount&gt;", parse_mode="HTML"); return
    try:
        target_uid = int(parts[1])
        amount = float(parts[2])
        if amount <= 0: raise ValueError
    except Exception:
        bot.send_message(uid, "❌ Invalid uid or amount"); return
    add_bal(target_uid, amount)
    new_bal = bal(target_uid)
    bot.send_message(uid,
        f"✅ <b>Added ${amount:.2f} to uid {target_uid}</b>\n"
        f"💰 New Balance: <b>${new_bal:.2f}</b>", parse_mode="HTML")
    try:
        bot.send_message(target_uid,
            f"✅ <b>Admin បានបញ្ចូល ${amount:.2f} ចូល Wallet!</b>\n"
            f"💰 Balance: <b>${new_bal:.2f}</b>", parse_mode="HTML")
    except Exception: pass

def show_broadcast_ui(uid):
    """Admin: Broadcast UI from keyboard"""
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("✉️ Text Only",       callback_data="bcast_ui:all")],
        [InlineKeyboardButton("🖼 Photo + Caption", callback_data="bcast_ui:photo")],
        [InlineKeyboardButton("🎬 Video + Caption", callback_data="bcast_ui:video")],
        [InlineKeyboardButton("📄 File + Caption",  callback_data="bcast_ui:document")],
        [InlineKeyboardButton("🛍 Restock Alert",   callback_data="bcast_ui:restock")],
        [InlineKeyboardButton("❌ Cancel",           callback_data="bcast_ui:cancel")],
    ])
    total_users = len(users_db)
    bot.send_message(uid,
        f"📢 <b>Broadcast</b>\n"
        f"══════════════════════\n"
        f"👥 Users: <b>{total_users}</b> នាក់\n"
        f"══════════════════════\n"
        f"ជ្រើស Broadcast type:\n"
        f"<i>Photo/Video = ផ្ញើរូប/វីដេអូ + message</i>",
        parse_mode="HTML", reply_markup=kb)

def show_referral_admin(uid):
    total_refs = sum(len(v.get("refs",[])) for v in referrals.values())
    total_rewarded = sum(len(v.get("rewarded",[])) for v in referrals.values())
    total_earned = round(total_rewarded * REFERRAL_BONUS, 2)
    top = sorted(referrals.items(), key=lambda x: len(x[1].get("refs",[])), reverse=True)[:5]
    lines = []
    for uid_str, data in top:
        info = users_db.get(uid_str, {})
        name = info.get("name", f"uid:{uid_str}")
        lines.append(f"👤 {name} — {len(data.get('refs',[]))} refs, {len(data.get('rewarded',[]))} rewarded")
    bot.send_message(uid,
        f"👥 <b>Referral Stats</b>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"🔗 Total Referrals: <b>{total_refs}</b>\n"
        f"✅ Total Rewarded: <b>{total_rewarded}</b>\n"
        f"💰 Total Paid Out: <b>${total_earned:.2f}</b>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"🏆 <b>Top Referrers:</b>\n" +
        ("\n".join(lines) if lines else "គ្មាន"),
        parse_mode="HTML")



@bot.message_handler(commands=["myorders"])
def cmd_myorders(message):
    uid = message.chat.id
    if uid != ADMIN_ID: track_user(message)
    show_orders(message, uid)

@bot.message_handler(commands=["broadcast"])
def cmd_broadcast(message):
    uid = message.chat.id
    if uid != ADMIN_ID: return
    parts = message.text.split(None, 1)
    if len(parts) < 2:
        bot.send_message(uid, "Usage: /broadcast Your message here"); return
    msg = parts[1]
    kb = InlineKeyboardMarkup([[
        InlineKeyboardButton("✅ Send", callback_data="custom_bcast:yes"),
        InlineKeyboardButton("❌ Cancel", callback_data="custom_bcast:no"),
    ]])
    bot.send_message(uid, f"📢 Broadcasting:\n{msg}\n\nConfirm?", reply_markup=kb)
    waiting[ADMIN_ID] = {"step": "custom_bcast_confirm", "msg": msg}

@bot.message_handler(commands=["addstock"])
def cmd_addstock(message):
    uid = message.chat.id
    if uid != ADMIN_ID: return
    parts = message.text.split()
    pid = parts[1] if len(parts) > 1 else None
    start_addstock(message, pid)

@bot.message_handler(commands=["bakong_debug", "api_test"])
def cmd_bakong_debug(message):
    uid = message.chat.id
    if uid != ADMIN_ID: return
    bot.send_message(uid, "🔍 Testing Bakong API...", parse_mode="HTML")
    lines = []
    auth_headers = {
        "Authorization": f"Bearer {BAKONG_TOKEN}",
        "Content-Type":  "application/json",
    }

    # Test 1: Generate test QR ($0.50)
    try:
        client = _get_bakong_client()
        test_qr = client.create_qr(
            bank_account  = BANK_ACCOUNT,
            merchant_name = MERCHANT_NAME,
            merchant_city = MERCHANT_CITY,
            amount        = 0.50,
            currency      = "USD",
            bill_number   = "api-test",
            static        = False,
        )
        test_md5 = hashlib.md5(test_qr.encode()).hexdigest() if test_qr else "N/A"
        lines.append(
            f"1️⃣ <b>QR Generate</b>\\n"
            f"Status: ✅ OK\\n"
            f"MD5: <code>{test_md5}</code>\\n"
            f"QR (first 60): <code>{(test_qr or '')[:60]}</code>"
        )
    except Exception as e:
        test_md5 = None
        lines.append(f"1️⃣ ❌ QR Generate Error: {e}")

    # Test 2: Check transaction by MD5 (should be unpaid since it's a test)
    if test_md5 and test_md5 != "N/A":
        try:
            r2 = http.post(
                "https://api-bakong.nbc.gov.kh/v1/check_transaction_by_md5",
                json    = {"md5": test_md5},
                headers = auth_headers,
                timeout = 10,
            )
            lines.append(
                f"2️⃣ <b>MD5 Check API</b>\\n"
                f"Status: {r2.status_code}\\n"
                f"<code>{r2.text[:400]}</code>"
            )
        except Exception as e:
            lines.append(f"2️⃣ ❌ MD5 Check Error: {e}")

    bot.send_message(uid,
        f"🔑 <b>Bakong API Test</b>\\n"
        f"Account: <code>{BANK_ACCOUNT}</code>\\n"
        f"Merchant: <b>{MERCHANT_NAME}</b>\\n"
        f"Token: <code>...{BAKONG_TOKEN[-8:] if len(BAKONG_TOKEN) > 8 else '???'}</code>\\n"
        f"━━━━━━━━━━━━━━━━━━\\n" +
        "\\n\\n".join(lines),
        parse_mode="HTML")

# ═══ CALLBACK HANDLER ═══
@bot.callback_query_handler(func=lambda c: True)
def handle_callback(call):
    uid  = call.message.chat.id
    data = call.data
    bot.answer_callback_query(call.id)

    # ── Ban check ──
    if uid != ADMIN_ID and is_banned(uid):
        reason = users_db.get(str(uid), {}).get("ban_reason", "Violated rules")
        bot.answer_callback_query(call.id, f"🚫 គណនីរបស់អ្នកត្រូវបាន Ban: {reason}", show_alert=True)
        return

    # ── SETTINGS CALLBACKS ──
    if data == "set:channel_username":
        waiting[uid] = {"step": "set_channel_username"}
        bot.send_message(uid,
            "📢 វាយ Channel Username ថ្មី:\nឧ: <code>@kairozen_shop</code>",
            parse_mode="HTML", reply_markup=cancel_kb())
        return

    if data == "set:channel_id":
        waiting[uid] = {"step": "set_channel_id"}
        bot.send_message(uid,
            "🆔 វាយ Channel ID ថ្មី:\nឧ: <code>-1001234567890</code>\n\n"
            "💡 Channel ID អាចរកបានដោយ forward message ពី channel ទៅ @userinfobot",
            parse_mode="HTML", reply_markup=cancel_kb())
        return

    # ── CUSTOM EMOJI CALLBACKS (v53) ──
    if data == "cemoji:prod_pick":
        if not products:
            bot.send_message(uid, "❌ គ្មាន products"); return
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton(f"{p['icon']} {p['name']}", callback_data=f"cemoji:prod:{p['id']}")]
            for p in products
        ] + [[InlineKeyboardButton("❌ Cancel", callback_data="cemoji:cancel")]])
        bot.send_message(uid, "🎨 ជ្រើស Product ដើម្បីកំណត់ Custom Emoji:", reply_markup=kb)
        return

    if data.startswith("cemoji:prod:"):
        pid = data[12:]
        prod = next((p for p in products if p["id"] == pid), None)
        if not prod: return
        waiting[uid] = {"step": "cemoji_prod_input", "prod_id": pid}
        bot.send_message(uid,
            f"🎨 <b>កំណត់ Custom Emoji: {prod['icon']} {prod['name']}</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📌 <b>វិធី 3 យ៉ាង:</b>\n"
            f"1️⃣ ផ្ញើ <b>Sticker</b> ផ្ទាល់ → bot reply ID ហើយ set ភ្លាម\n"
            f"2️⃣ វាយ <b>Emoji ID</b> (digits): <code>5123456789012345</code>\n"
            f"3️⃣ វាយ <b>Emoji</b> ធម្មតា: <code>✂️</code>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"⬇️ ផ្ញើ sticker ឬ វាយ ID/emoji:",
            parse_mode="HTML", reply_markup=cancel_kb())
        return

    if data == "cemoji:btn_pick":
        BTN_OPTIONS = [
            ("products", "🛒 Production"),
            ("orders",   "📦 Order History"),
            ("wallet",   "💰 Add Funds"),
            ("profile",  "👤 Profile"),
        ]
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton(f"{label} {'✅' if btn_emoji.get(k) else '○'}", callback_data=f"cemoji:btn:{k}")]
            for k, label in BTN_OPTIONS
        ] + [[InlineKeyboardButton("❌ Cancel", callback_data="cemoji:cancel")]])
        bot.send_message(uid, "🎨 ជ្រើស Button ដើម្បីកំណត់ Custom Emoji:", reply_markup=kb)
        return

    if data.startswith("cemoji:btn:"):
        key = data[11:]
        waiting[uid] = {"step": "cemoji_btn_input", "btn_key": key}
        bot.send_message(uid,
            f"🎨 <b>កំណត់ Emoji Button: <code>{key}</code></b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📌 <b>វិធី 3 យ៉ាង:</b>\n"
            f"1️⃣ ផ្ញើ <b>Sticker</b> → set ភ្លាម\n"
            f"2️⃣ វាយ <b>ID</b>: <code>5123456789012345</code>\n"
            f"3️⃣ វាយ <b>Emoji</b>: <code>✂️</code>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"⬇️ ផ្ញើ sticker ឬ វាយ ID/emoji:",
            parse_mode="HTML", reply_markup=cancel_kb())
        return

    if data == "cemoji:clear_prod":
        for p in products:
            p.pop("custom_emoji_id", None)
        save(PRODUCTS_FILE, products)
        bot.send_message(uid, "✅ លុប Custom Emoji Products ទាំងអស់ហើយ!", reply_markup=admin_kb())
        return

    if data == "cemoji:clear_btn":
        for k in btn_emoji:
            btn_emoji[k] = ""
        save_btn_emoji()
        bot.send_message(uid, "✅ លុប Custom Emoji Buttons ទាំងអស់ហើយ!", reply_markup=admin_kb())
        return

    if data == "cemoji:cancel":
        waiting.pop(uid, None)
        bot.send_message(uid, "❌ បោះបង់", reply_markup=admin_kb())
        return

    # ── AI QUICK REPLIES ──
    AI_QUICK = {
        "fb_login": "បង្រៀនខ្ញុំរបៀប Login Facebook ជាមួយ UID, Password និង Token",
        "capcut":   "បង្រៀនខ្ញុំរបៀបប្រើ CapCut Pro account — activate និង login",
        "topup":    "បង្រៀនខ្ញុំរបៀបដាក់លុយចូល Wallet តាម KHQR",
        "stop":     None,
    }
    if data.startswith("ai_q:"):
        key = data[5:]
        if key == "stop":
            ai_users.discard(uid)
            bot.send_message(uid, "✅ AI chat បញ្ឈប់ហើយ!", reply_markup=main_kb(uid))
            return
        q = AI_QUICK.get(key)
        if q:
            ai_users.add(uid)
            threading.Thread(target=handle_ai_question, args=(uid, q), daemon=True).start()
        return

    # ── ADMIN AI QUICK BUTTONS (v75) ──
    if data.startswith("adminai_quick:") and uid == ADMIN_ID:
        key = data[14:]
        if key == "stop":
            admin_ai_users.discard(uid)
            bot.send_message(uid, "✅ Admin AI បញ្ឈប់ហើយ!", reply_markup=admin_kb())
            return
        cmd_map = {"stats": "stats", "stock": "stock", "products": "list products", "help": "help"}
        cmd = cmd_map.get(key, key)
        admin_ai_users.add(uid)
        threading.Thread(target=handle_admin_ai_command, args=(uid, cmd), daemon=True).start()
        return

    # ── ADMIN AI DELETE PRODUCT CONFIRM (v75) ──
    if data.startswith("adminai_del:") and uid == ADMIN_ID:
        val = data[12:]
        if val == "cancel":
            bot.send_message(uid, "❌ Cancel — Product មិនត្រូវបានលុប", reply_markup=admin_kb()); return
        pid = val
        prod = next((p for p in products if p["id"] == pid), None)
        if not prod:
            bot.send_message(uid, "❌ Product រកមិនឃើញ", reply_markup=admin_kb()); return
        prod_stock = stock.pop(pid, [])
        products.remove(prod)
        save(PRODUCTS_FILE, products)
        save(STOCK_FILE, stock)
        if prod_stock:
            content = json.dumps(prod_stock, ensure_ascii=False, indent=2).encode("utf-8")
            buf = io.BytesIO(content); buf.name = f"deleted_{pid}_stock.json"
            bot.send_document(uid, buf,
                caption=f"✅ <b>AI លុប {prod['name']} ហើយ!</b>\n📦 Stock backup: <b>{len(prod_stock)}</b>",
                parse_mode="HTML", reply_markup=admin_kb())
        else:
            bot.send_message(uid, f"✅ <b>AI លុប {prod['name']} ហើយ!</b>", parse_mode="HTML", reply_markup=admin_kb())
        return

    # ── GUIDE CALLBACKS (v55) ──
    if data == "guide:login":
        send_guide_video(uid, "login", "Login & ដាក់លុយ")
        return

    if data.startswith("guide:prod:"):
        pid = data[11:]
        prod = next((p for p in products if p["id"] == pid), None)
        if prod:
            send_guide_video(uid, pid, f"{prod['icon']} {prod['name']}")
        return

    # ── GUIDE ADMIN CALLBACKS ──
    if data == "gadmin:login":
        waiting[uid] = {"step": "guide_upload", "guide_key": "login", "guide_title": "Login / ដាក់លុយ"}
        bot.send_message(uid,
            "📹 <b>Upload Guide Video: Login / ដាក់លុយ</b>\n"
            "━━━━━━━━━━━━━━━━━━\n"
            "ផ្ញើ <b>Video</b> ភ្លាម!\n"
            "ឬ ផ្ញើ <b>file_id</b> ប្រសិនបើមាន video រួចហើយ\n"
            "━━━━━━━━━━━━━━━━━━\n"
            f"Status: {'✅ មាន video' if guides.get('login') else '❌ គ្មាន video'}",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🗑 លុប Video", callback_data="gadmin:del:login")],
                [InlineKeyboardButton("❌ Cancel", callback_data="gadmin:cancel")],
            ]))
        return

    if data.startswith("gadmin:prod:"):
        pid = data[12:]
        prod = next((p for p in products if p["id"] == pid), None)
        if not prod: return
        waiting[uid] = {"step": "guide_upload", "guide_key": pid, "guide_title": f"{prod['icon']} {prod['name']}"}
        bot.send_message(uid,
            f"📹 <b>Upload Guide: {prod['icon']} {prod['name']}</b>\n"
            "━━━━━━━━━━━━━━━━━━\n"
            "ផ្ញើ <b>Video</b> ភ្លាម!\n"
            "ឬ ផ្ញើ <b>file_id</b> string\n"
            "━━━━━━━━━━━━━━━━━━\n"
            f"Status: {'✅ មាន video' if guides.get(pid) else '❌ គ្មាន video'}",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🗑 លុប Video", callback_data=f"gadmin:del:{pid}")],
                [InlineKeyboardButton("❌ Cancel", callback_data="gadmin:cancel")],
            ]))
        return

    if data.startswith("gadmin:del:"):
        key = data[11:]
        if key in guides:
            del guides[key]
            save(GUIDE_FILE, guides)
        label = "Login/ដាក់លុយ" if key == "login" else next((p["name"] for p in products if p["id"] == key), key)
        bot.send_message(uid, f"🗑 <b>Video លុបហើយ: {label}</b>", parse_mode="HTML", reply_markup=admin_kb())
        waiting.pop(uid, None)
        return

    if data == "gadmin:cancel":
        waiting.pop(uid, None)
        bot.send_message(uid, "❌ បោះបង់", reply_markup=admin_kb())
        return

    # ── FREE ACCOUNT CHECK ──
    if data == "free:check":
        uid_str = str(uid)
        if uid_str in free_claimed:
            bot.answer_callback_query(call.id, "❌ អ្នកបានទទួល Free Account រួចហើយ!", show_alert=True)
            return
        if not free_stock:
            bot.answer_callback_query(call.id, "😔 Free Account អស់ហើយ!", show_alert=True)
            return
        if is_member(uid):
            bot.answer_callback_query(call.id, "✅ បានផ្ទៀងផ្ទាត់!")
            try: bot.delete_message(uid, call.message.message_id)
            except Exception: pass
            deliver_free_account(uid)
        else:
            bot.answer_callback_query(call.id,
                "❌ អ្នកមិនទាន់ចូល Channel ទេ!\nសូមចុច 📢 ចូល Channel ហើយ Check ម្តងទៀត។",
                show_alert=True)
        return

    # ── DOWNLOAD ORDER ACCOUNTS ──
    if data.startswith("dlorder:"):
        oid = data[8:]
        order = orders.get(oid)
        if not order or (order.get("uid") != str(uid) and uid != ADMIN_ID):
            bot.answer_callback_query(call.id, "❌ Order រកមិនឃើញ!", show_alert=True); return
        accs = order.get("accounts", [])
        if not accs:
            bot.answer_callback_query(call.id, "❌ គ្មាន Account ក្នុង Order នេះ!", show_alert=True); return
        prod = next((p for p in products if p["id"] == order.get("product_id","")), {"name": "Product"})
        lines = [
            f"Order ID : {oid}",
            f"Product  : {prod['name']}",
            f"Amount   : ${order.get('amount',0):.2f}",
            "=" * 30,
        ]
        for i, acc in enumerate(accs, 1):
            lines.append(f"Account #{i}")
            for k, v in acc.items():
                lines.append(f"  {k}: {v}")
            lines.append("")
        content_bytes = "\n".join(lines).encode("utf-8")
        buf = io.BytesIO(content_bytes)
        buf.name = f"order_{oid}.txt"
        bot.send_document(uid, buf, caption=f"📥 <b>Account:</b> <code>{oid}</code>", parse_mode="HTML")
        return

    if data == "back:products":
        bot.send_message(uid, "🛍 <b>ជ្រើស Product:</b>", parse_mode="HTML", reply_markup=products_kb()); return

    if data.startswith("prod:"):
        prod = next((p for p in products if p["id"] == data[5:]), None)
        if not prod: bot.send_message(uid, "❌ Not found"); return
        cnt = len(stock.get(prod["id"], []))
        if cnt == 0:
            bot.answer_callback_query(call.id, "❌ SOLD OUT! Stock អស់ហើយ!", show_alert=True)
            return
        icon = product_icon_tag(prod)
        bot.send_message(uid,
            f"{icon} <b>{prod['name']}</b>\n━━━━━━━━━━━━━━━━━━\n"
            f"📝 {prod.get('desc','')}\n📦 Stock: <b>{cnt}</b>\n━━━━━━━━━━━━━━━━━━\nជ្រើស Plan:",
            parse_mode="HTML", reply_markup=plans_kb(prod["id"], prod["plans"])); return

    if data.startswith("plan:"):
        _, pid, idx = data.split(":")
        idx = int(idx)
        prod = next((p for p in products if p["id"] == pid), None)
        if not prod or idx >= len(prod["plans"]): return
        plan = prod["plans"][idx]
        stock_cnt = len(stock.get(pid, []))
        if not stock_cnt: bot.answer_callback_query(call.id, "❌ Stock អស់!", show_alert=True); return
        # ប្រើ qty ពី plan (FB bundles) ឬ default=1
        default_qty = min(plan.get("qty", 1), stock_cnt)
        total = plan["price"] * default_qty
        txt = (
            f"{get_product_icon_html(prod)} <b>{prod['name']}</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📦 Stock: <b>{stock_cnt}</b>\n"
            f"💰 តម្លៃ: <b>${plan['price']:.2f}</b> / 1\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"🔢 ចំនួន: <b>{default_qty}</b>\n"
            f"💵 សរុប: <b>${total:.2f}</b>"
        )
        try: bot.edit_message_text(txt, uid, call.message.message_id, parse_mode="HTML", reply_markup=qty_kb(pid, idx, default_qty))
        except Exception: bot.send_message(uid, txt, parse_mode="HTML", reply_markup=qty_kb(pid, idx, default_qty))
        return

    if data == "noop": return

    if data.startswith("qty:"):
        _, pid, idx, qty = data.split(":")
        idx, qty = int(idx), int(qty)
        prod = next((p for p in products if p["id"] == pid), None)
        if not prod: return
        plan = prod["plans"][idx]
        stock_cnt = len(stock.get(pid, []))
        qty = max(1, min(qty, stock_cnt))
        total = plan["price"] * qty
        txt = (
            f"{prod['icon']} <b>{prod['name']}</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📦 Stock: <b>{stock_cnt}</b>\n"
            f"💰 តម្លៃ: <b>${plan['price']:.2f}</b> / ១\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"🔢 ចំនួន: <b>{qty}</b>\n"
            f"💵 សរុប: <b>${total:.2f}</b>"
        )
        try: bot.edit_message_text(txt, uid, call.message.message_id, parse_mode="HTML", reply_markup=qty_kb(pid, idx, qty))
        except Exception: pass
        return

    if data.startswith("buy:"):
        _, pid, idx, qty = data.split(":")
        idx, qty = int(idx), int(qty)
        prod = next((p for p in products if p["id"] == pid), None)
        if not prod or idx >= len(prod["plans"]): return
        plan = prod["plans"][idx]
        stock_cnt = len(stock.get(pid, []))
        if stock_cnt < qty:
            bot.answer_callback_query(call.id, f"⚠️ Stock មាន {stock_cnt} តែប៉ុណ្ណោះ!", show_alert=True); return
        total_amt = round(plan["price"] * qty, 2)
        oid = f"ORD{int(time.time())}{uid%1000:03d}"
        orders[oid] = {
            "order_id": oid, "uid": str(uid),
            "product_id": pid, "plan_idx": idx,
            "qty": qty, "amount": total_amt,
            "status": "created", "created_at": int(time.time())
        }
        save(ORDERS_FILE, orders)
        balance = bal(uid)
        has_wal = balance >= total_amt
        txt = (
            f"🧾 <b>Order Summary</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"{prod['icon']} <b>{prod['name']}</b>\n"
            f"📋 Plan: {plan['label']}\n"
            f"🔢 ចំនួន: <b>{qty}</b> × ${plan['price']:.2f}\n"
            f"💵 សរុប: <b>${total_amt:.2f}</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"💰 Wallet: <b>${balance:.2f}</b>\n"
            f"📦 Order: <code>{oid}</code>\n\n"
            f"👇 ជ្រើសវិធីបង់:"
        )
        try: bot.edit_message_text(txt, uid, call.message.message_id, parse_mode="HTML", reply_markup=confirm_kb(oid, has_wal, total_amt, balance))
        except Exception: bot.send_message(uid, txt, parse_mode="HTML", reply_markup=confirm_kb(oid, has_wal, total_amt, balance))
        return

    if data.startswith("payw:"):
        oid = data[5:]
        order = orders.get(oid)
        if not order: return
        if not ded_bal(uid, order["amount"]):
            bot.send_message(uid, f"❌ Wallet មិនគ្រប់! Balance: ${bal(uid):.2f}", parse_mode="HTML"); return
        order["status"] = "paid_wallet"
        save(ORDERS_FILE, orders)
        threading.Thread(target=try_reward_referrer, args=(uid,), daemon=True).start()
        # ── Check if upgrade product → ask Gmail instead of auto-deliver ──
        prod_obj = next((p for p in products if p["id"] == order["product_id"]), {})
        if prod_obj.get("upgrade"):
            ask_gmail_for_upgrade(uid, oid)
        else:
            bot.send_message(uid, f"✅ កាត់ ${order['amount']:.2f}!\n⏳ Delivering...", parse_mode="HTML")
            threading.Thread(target=deliver, args=(uid, oid), daemon=True).start()
        return

    if data.startswith("pay:"):
        oid = data[4:]
        order = orders.get(oid)
        if not order:
            bot.send_message(uid, "❌ Order រកមិនឃើញ"); return
        # Allow retry if expired
        if order.get("status") == "expired":
            order["status"] = "awaiting_payment"
            save(ORDERS_FILE, orders)
        bot.send_message(uid, "⏳ Generating KHQR...")
        threading.Thread(target=send_qr, args=(uid, oid), daemon=True).start(); return

    if data.startswith("depamt:"):
        val = data[7:]
        if val == "custom":
            waiting[uid] = {"step": "dep_custom"}
            bot.send_message(uid, "✏️ វាយ amount USD:\nឧ: <code>7.50</code>", parse_mode="HTML", reply_markup=cancel_kb()); return
        do_deposit(uid, float(val)); return

    if data.startswith("cancel:"):
        oid = data[7:]
        if oid in orders: orders[oid]["status"] = "cancelled"; save(ORDERS_FILE, orders)
        bot.send_message(uid, "❌ Order cancelled"); return

    # ── UPGRADE DONE (Admin ចុច) ──
    # ── ADD PRODUCT TYPE SELECTOR ──
    if data.startswith("aptype:"):
        if uid != ADMIN_ID: return
        ptype = data[7:]  # "stock" | "upgrade"
        w = waiting.get(uid, {})
        if w.get("step") != "ap_type": return

        # ── Auto-Deliver stock → save immediately ──
        if ptype == "stock":
            _save_new_product(uid, w, upgrade=False, sharing=False)
            _send_product_saved(uid, call, w, "📦 Auto-Deliver")
            return

        # ── Upgrade → ask sub-type ──
        waiting[uid] = {**w, "step": "ap_upgrade_sub"}
        kb_sub = InlineKeyboardMarkup([
            [InlineKeyboardButton(
                "🔑 Sharing Account  (admin upload login → user ទទួល)",
                callback_data="apugsub:sharing")],
            [InlineKeyboardButton(
                "👤 Gmail ពី User  (user ផ្ញើ Gmail → admin upgrade manual)",
                callback_data="apugsub:usergmail")],
        ])
        try:
            bot.edit_message_text(
                f"✅ ប្រភេទ: <b>Gmail Upgrade</b>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"🔑 <b>Sharing Account</b>\n"
                f"   Admin upload email+password ជាមុន\n"
                f"   User ទទួល login info ភ្លាមបន្ទាប់ពីបង់លុយ\n\n"
                f"👤 <b>Gmail ពី User</b>\n"
                f"   User ផ្ញើ Gmail ខ្លួនឯងមក\n"
                f"   Admin upgrade ជូន Premium manual\n\n"
                f"👇 ជ្រើស:",
                uid, call.message.message_id, parse_mode="HTML", reply_markup=kb_sub)
        except Exception:
            bot.send_message(uid,
                f"🔑 Sharing ឬ 👤 Gmail ពី User?",
                parse_mode="HTML", reply_markup=kb_sub)
        return

    if data.startswith("apugsub:"):
        if uid != ADMIN_ID: return
        sub = data[8:]  # "sharing" | "usergmail"
        w   = waiting.get(uid, {})
        if w.get("step") != "ap_upgrade_sub": return
        is_sharing   = (sub == "sharing")
        type_label   = "🔑 Sharing Account" if is_sharing else "👤 Gmail ពី User"
        _save_new_product(uid, w, upgrade=True, sharing=is_sharing)
        _send_product_saved(uid, call, w, type_label)
        return

    if data.startswith("ugdone:"):
        if uid != ADMIN_ID: return
        oid   = data[7:]
        order = orders.get(oid)
        if not order:
            bot.answer_callback_query(call.id, "❌ Order រកមិនឃើញ", show_alert=True); return
        order["status"]      = "delivered"
        order["upgraded_at"] = int(time.time())
        save(ORDERS_FILE, orders)
        # Edit admin message
        try:
            bot.edit_message_reply_markup(ADMIN_ID, call.message.message_id, reply_markup=None)
            bot.edit_message_text(
                call.message.text + "\n\n✅ <b>UPGRADED DONE!</b>",
                ADMIN_ID, call.message.message_id, parse_mode="HTML")
        except Exception: pass
        bot.answer_callback_query(call.id, "✅ Done! User notified.", show_alert=False)
        # Notify user
        target_uid = int(order["uid"])
        gmail      = order.get("gmail", "")
        prod_obj   = next((p for p in products if p["id"] == order["product_id"]), {})
        plan_obj   = prod_obj.get("plans", [{}])[order.get("plan_idx", 0)]
        _lang      = get_lang(target_uid)
        if _lang == "cn":
            msg = (
                f"🎉 <b>升级成功！</b>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"{prod_obj.get('icon','📦')} <b>{prod_obj.get('name','')}</b>\n"
                f"📋 {plan_obj.get('label','')}\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"📧 Gmail: <code>{gmail}</code>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"✅ 您的账号已成功升级为 Premium！\n"
                f"感谢您的支持 🙏"
            )
        elif _lang == "en":
            msg = (
                f"🎉 <b>Upgrade Successful!</b>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"{prod_obj.get('icon','📦')} <b>{prod_obj.get('name','')}</b>\n"
                f"📋 {plan_obj.get('label','')}\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"📧 Gmail: <code>{gmail}</code>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"✅ Your account has been upgraded to Premium!\n"
                f"Thank you for your purchase 🙏"
            )
        else:
            msg = (
                f"🎉 <b>Upgrade បានសម្រេច!</b>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"{prod_obj.get('icon','📦')} <b>{prod_obj.get('name','')}</b>\n"
                f"📋 {plan_obj.get('label','')}\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"📧 Gmail: <code>{gmail}</code>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"✅ គណនីរបស់អ្នក Upgrade Premium រួចហើយ!\n"
                f"សូមអរគុណសម្រាប់ការគាំទ្រ 🙏"
            )
        try:
            bot.send_message(target_uid, msg, parse_mode="HTML")
        except Exception as e:
            logger.warning(f"[ugdone] notify user failed: {e}")
        return

    # ── UPGRADE ISSUE (Admin ចុច) ──
    if data.startswith("ugissue:"):
        if uid != ADMIN_ID: return
        oid   = data[8:]
        order = orders.get(oid)
        if not order:
            bot.answer_callback_query(call.id, "❌ Order រកមិនឃើញ", show_alert=True); return
        order["status"] = "upgrade_issue"
        save(ORDERS_FILE, orders)
        try:
            bot.edit_message_reply_markup(ADMIN_ID, call.message.message_id, reply_markup=None)
            bot.edit_message_text(
                call.message.text + "\n\n⚠️ <b>ISSUE FLAGGED — Contact user</b>",
                ADMIN_ID, call.message.message_id, parse_mode="HTML")
        except Exception: pass
        bot.answer_callback_query(call.id, "⚠️ Issue flagged", show_alert=False)
        # Notify user
        target_uid = int(order["uid"])
        _lang      = get_lang(target_uid)
        if _lang == "cn":
            msg = "⚠️ <b>升级遇到问题</b>\n请联系管理员处理 📩 @smos_sne1"
        elif _lang == "en":
            msg = "⚠️ <b>Upgrade Issue</b>\nPlease contact admin 📩 @smos_sne1"
        else:
            msg = "⚠️ <b>មានបញ្ហាក្នុង Upgrade</b>\nសូមទំនាក់ Admin 📩 @smos_sne1"
        try:
            bot.send_message(target_uid, msg, parse_mode="HTML")
        except Exception: pass
        return

    # ── v115: GMAIL STOCK ADD (Admin ចុច ➕ Product) ──
    if data.startswith("gs_add:"):
        if uid != ADMIN_ID: return
        pid  = data[7:]
        prod = next((p for p in products if p["id"] == pid), None)
        if not prod:
            bot.answer_callback_query(call.id, "❌ Product រកមិនឃើញ", show_alert=True); return
        cnt = len(gmail_stock.get(pid, []))
        waiting[uid] = {"step": "gmail_stock_input", "prod_id": pid}
        try:
            bot.edit_message_text(
                f"📧 <b>Add Gmail Stock</b>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"{prod['icon']} <b>{prod['name']}</b>\n"
                f"📦 Stock បច្ចុប្បន្ន: <b>{cnt}</b> Gmail\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"ផ្ញើ Gmail list (1 per line):\n"
                f"<code>user1@gmail.com\nuser2@gmail.com\nuser3@gmail.com</code>\n\n"
                f"ឬ separator <code>|</code>:\n"
                f"<code>user1@gmail.com|user2@gmail.com</code>",
                uid, call.message.message_id, parse_mode="HTML")
        except Exception:
            bot.send_message(uid,
                f"📧 <b>Add Gmail Stock — {prod['icon']} {prod['name']}</b>\n"
                f"Stock: <b>{cnt}</b>\n\n"
                f"ផ្ញើ Gmail list (1 per line ឬ | separator):",
                parse_mode="HTML", reply_markup=cancel_kb())
        bot.answer_callback_query(call.id)
        return

    # ── v115: GMAIL STOCK CLEAR (Admin ចុច 🗑 Clear) ──
    if data.startswith("gs_clear:"):
        if uid != ADMIN_ID: return
        pid  = data[9:]
        prod = next((p for p in products if p["id"] == pid), None)
        if not prod:
            bot.answer_callback_query(call.id, "❌ Product រកមិនឃើញ", show_alert=True); return
        cnt = len(gmail_stock.get(pid, []))
        gmail_stock[pid] = []
        save(GMAIL_STOCK_FILE, gmail_stock)
        bot.answer_callback_query(call.id, f"✅ Cleared {cnt} Gmail", show_alert=True)
        # Refresh the admin panel
        show_gmail_stock_admin(uid)
        return

    if data.startswith("ep:"):
        if uid != ADMIN_ID: return
        _, prod_id, plan_idx = data.split(":")
        plan_idx = int(plan_idx)
        prod = next((p for p in products if p["id"] == prod_id), None)
        if not prod: return
        waiting[uid] = {"step": "ep_price", "prod_id": prod_id, "plan_idx": plan_idx}
        try:
            bot.edit_message_text(
                f"{prod['icon']} <b>{prod['name']}</b>\n"
                f"📋 Plan: {prod['plans'][plan_idx]['label']}\n"
                f"💰 តម្លៃបច្ចុប្បន្ន: <b>${prod['plans'][plan_idx]['price']:.2f}</b>\n\n"
                f"វាយតម្លៃថ្មី USD:\nឧ: <code>3.50</code>",
                uid, call.message.message_id, parse_mode="HTML")
        except Exception:
            bot.send_message(uid, f"💰 តម្លៃបច្ចុប្បន្ន: <b>${prod['plans'][plan_idx]['price']:.2f}</b>\nវាយតម្លៃថ្មី:", parse_mode="HTML")
        return

    if data.startswith("icon:"):
        if uid != ADMIN_ID: return
        w = waiting.get(uid, {})
        if w.get("step") != "ap_icon": return
        choice = data[5:]
        if choice == "custom":
            waiting[uid] = {**w, "step": "ap_icon_custom"}
            try: bot.edit_message_text("✏️ <b>វាយ Emoji ផ្ទាល់:</b>\nឧ: <code>🎬</code>", uid, call.message.message_id, parse_mode="HTML")
            except Exception: bot.send_message(uid, "✏️ <b>វាយ Emoji ផ្ទាល់:</b>", parse_mode="HTML")
            return
        waiting[uid] = {**w, "step": "ap_desc", "icon": choice}
        try:
            bot.edit_message_text(
                f"✅ Icon: <b>{choice}</b>\n\n📝 វាយ <b>Description</b>:\nឧ: <code>Netflix HD Shared</code>\n(ឬ <code>-</code> រំលង)",
                uid, call.message.message_id, parse_mode="HTML")
        except Exception:
            bot.send_message(uid, f"✅ Icon: {choice}\n📝 វាយ Description:", parse_mode="HTML")
        return

    if data.startswith("bcast:"):
        parts = data.split(":")
        action = parts[1]
        waiting.pop(uid, None)
        if action == "no":
            bot.send_message(uid, "⏭ Skip broadcast.", reply_markup=admin_kb()); return
        pid  = parts[2] if len(parts) > 2 else ""
        prod = next((p for p in products if p["id"] == pid), None)
        if not prod:
            bot.send_message(uid, "❌ Product not found", reply_markup=admin_kb()); return
        cnt   = len(stock.get(pid, []))
        price = prod.get("plans",[{"price":0}])[0]["price"]
        plans_text = "\n".join(f"  💰 {pl['label']} — ${pl['price']:.2f}" for pl in prod.get("plans",[]))
        broadcast_msg = (
            f"🛒 <b>SHOP JUST RESTOCKED</b>\n"
            f"{prod['icon']} <b>{prod['name']}</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📦 Current stock: <b>{cnt}</b>\n"
            f"💰 Price: <b>${price:.2f}</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"{plans_text}\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"👇 ចុចទិញឥឡូវ!"
        )
        buy_kb = InlineKeyboardMarkup([[InlineKeyboardButton("🛒 Tap to buy now", callback_data=f"prod:{pid}")]])
        bot.send_message(uid, "📢 Broadcasting...", reply_markup=admin_kb())
        threading.Thread(target=notify_channel, args=(prod, cnt, cnt), daemon=True).start()
        threading.Thread(target=do_broadcast, args=(broadcast_msg, buy_kb), daemon=True).start()
        return

    if data.startswith("custom_bcast:"):
        action = data.split(":")[1]
        w = waiting.pop(uid, {})
        if action == "no":
            bot.send_message(uid, "❌ Cancelled"); return
        msg        = w.get("msg","")
        media_type = w.get("media_type")
        file_id    = w.get("file_id")
        if not msg and not file_id: return
        bot.send_message(uid, "📢 Broadcasting...")
        threading.Thread(target=do_broadcast, args=(msg,), kwargs={"media_type": media_type, "file_id": file_id}, daemon=True).start()
        return

    if data.startswith("refresh:"):
        target = data.split(":")[1]
        if target == "products":
            kb = products_kb()
            if kb:
                bot.edit_message_text(
                    t(uid, "products"),
                    chat_id=uid,
                    message_id=call.message.message_id,
                    parse_mode="HTML",
                    reply_markup=kb
                )
            else:
                bot.answer_callback_query(call.id, "❌ SOLD OUT ទាំងអស់!")
        return

    if data.startswith("bcast_ui:"):
        if uid != ADMIN_ID: return
        action = data.split(":")[1]
        if action == "cancel":
            bot.send_message(uid, "❌ Cancelled", reply_markup=admin_kb()); return
        if action == "all":
            waiting[uid] = {"step": "bcast_ui_msg", "media_type": None}
            bot.send_message(uid,
                "✉️ <b>Broadcast — Text</b>\nវាយ message ដែលចង់ផ្ញើ:\n<i>(HTML formatting OK)</i>",
                parse_mode="HTML", reply_markup=cancel_kb())
            return
        if action in ("photo", "video", "document"):
            icons  = {"photo": "🖼", "video": "🎬", "document": "📄"}
            labels = {"photo": "រូបភាព", "video": "វីដេអូ", "document": "File"}
            waiting[uid] = {"step": "bcast_ui_media", "media_type": action}
            bot.send_message(uid,
                f"{icons[action]} <b>Broadcast — {labels[action]}</b>\n"
                f"ផ្ញើ {labels[action]} មក (គ្មាន caption ក៏បាន):",
                parse_mode="HTML", reply_markup=cancel_kb())
            return
        if action == "restock":
            kb2 = ReplyKeyboardMarkup(resize_keyboard=True)
            for p in products: kb2.row(f"{p['icon']} {p['name']}")
            kb2.row("❌ Cancel")
            waiting[uid] = {"step": "bcast_restock_pick"}
            bot.send_message(uid, "ជ្រើស Product សម្រាប់ Restock Broadcast:", reply_markup=kb2)
            return

# ═══ CUSTOM EMOJI ADMIN (v53) ═══
def show_custom_emoji_admin(uid):
    """Admin panel: កំណត់ custom emoji/sticker ID លើ Products និង Buttons"""
    # បង្ហាញ products ដែលមាន/គ្មាន custom emoji
    prod_lines = []
    for p in products:
        ceid = p.get("custom_emoji_id", "")
        status = f"✅ ID:{ceid[:8]}..." if ceid else "❌ គ្មាន"
        prod_lines.append(f"  {p['icon']} <b>{p['name']}</b> — {status}")

    # បង្ហាញ button emoji
    btn_lines = []
    btn_keys = [("products","🛒 Production"),("orders","📦 Order History"),
                ("wallet","💰 Add Funds"),("profile","👤 Profile")]
    for k, label in btn_keys:
        val = btn_emoji.get(k, "")
        status = f"✅ {val[:12]}" if val else "❌ គ្មាន"
        btn_lines.append(f"  {label} — {status}")

    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("🎨 កំណត់ Emoji Product", callback_data="cemoji:prod_pick")],
        [InlineKeyboardButton("🎨 កំណត់ Emoji Button", callback_data="cemoji:btn_pick")],
        [InlineKeyboardButton("🗑 លុប Emoji Product ទាំងអស់", callback_data="cemoji:clear_prod")],
        [InlineKeyboardButton("🗑 លុប Emoji Button ទាំងអស់", callback_data="cemoji:clear_btn")],
    ])
    bot.send_message(uid,
        f"🎨 <b>Custom Emoji / Sticker ID</b>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"📦 <b>Products:</b>\n" + "\n".join(prod_lines) + "\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"🔘 <b>Buttons:</b>\n" + "\n".join(btn_lines) + "\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"💡 <b>របៀបយក ID:</b>\n"
        f"1. Forward sticker ទៅ @idstickerbot\n"
        f"2. ឬ ផ្ញើ sticker ទៅ bot នេះ → bot reply ID\n"
        f"3. Copy ID ហើយ paste ខាងក្រោម",
        parse_mode="HTML", reply_markup=kb)

# ═══ ADMIN FLOWS ═══
def start_addprod(uid):
    waiting[uid] = {"step": "ap_name"}
    bot.send_message(uid,
        "➕ <b>Add Product</b>\n━━━━━━━━━━━━━━━━━━\nវាយឈ្មោះ Product:\nឧ: <code>Netflix Premium</code>",
        parse_mode="HTML", reply_markup=cancel_kb())

def start_addstock(message, pid=None):
    uid = message.chat.id
    if not products: bot.send_message(uid, "❌ គ្មាន products ទេ"); return
    if not pid:
        kb = ReplyKeyboardMarkup(resize_keyboard=True)
        for p in products: kb.row(f"{p['icon']} {p['name']}")
        kb.row("❌ Cancel")
        waiting[uid] = {"step": "as_pick"}
        bot.send_message(uid, "➕ <b>Add Stock</b>\nជ្រើស Product:", parse_mode="HTML", reply_markup=kb)
    else:
        prod = next((p for p in products if p["id"] == pid), None)
        if prod:
            waiting[uid] = {"step": "as_input", "prod_id": pid}
            bot.send_message(uid, f"➕ Stock: {prod['icon']} {prod['name']}\nផ្ញើ Gmail (ច្រើនបន្ទាត់):\n<code>example1@gmail.com\nexample2@gmail.com</code>\nឬ format: <code>email|password</code>\nវាយ <code>done</code> ពេលចប់", parse_mode="HTML", reply_markup=cancel_kb())

def start_delprod(uid):
    kb = ReplyKeyboardMarkup(resize_keyboard=True)
    for p in products: kb.row(f"🗑 {p['icon']} {p['name']}")
    kb.row("❌ Cancel")
    waiting[uid] = {"step": "dp_pick"}
    bot.send_message(uid, "🗑 ជ្រើស Product ដើម្បីលុប:", reply_markup=kb)

def start_editprice(uid):
    kb = ReplyKeyboardMarkup(resize_keyboard=True)
    for p in products: kb.row(f"{p['icon']} {p['name']}")
    kb.row("❌ Cancel")
    waiting[uid] = {"step": "ep_pick"}
    bot.send_message(uid, "✏️ <b>កែតម្លៃ Product</b>\nជ្រើស Product:", parse_mode="HTML", reply_markup=kb)

def start_addbal(uid):
    kb = ReplyKeyboardMarkup(resize_keyboard=True)
    for uid_str, info in list(users_db.items())[-20:]:
        name = info.get("name","?")
        uname = f"@{info['username']}" if info.get("username") else f"#{uid_str}"
        kb.row(f"👤 {name} {uname}")
    kb.row("❌ Cancel")
    waiting[uid] = {"step": "ab_pick_user"}
    bot.send_message(uid, "💸 <b>បញ្ចូលលុយឱ្យ User</b>\nជ្រើស User:", parse_mode="HTML", reply_markup=kb)

def start_bulk(uid):
    kb = ReplyKeyboardMarkup(resize_keyboard=True)
    for p in products: kb.row(f"{p['icon']} {p['name']}")
    kb.row("❌ Cancel")
    waiting[uid] = {"step": "bulk_pick"}
    bot.send_message(uid, "📤 <b>Bulk Upload</b>\nជ្រើស Product:", parse_mode="HTML", reply_markup=kb)

# ═══ VIDEO HANDLER ═══
@bot.message_handler(content_types=["video"])
def handle_video(message):
    uid = message.chat.id
    if uid != ADMIN_ID: return
    w    = waiting.get(uid, {})
    step = w.get("step", "")
    fid  = message.video.file_id

    # ── Guide video upload ──
    if step == "guide_upload":
        key   = w.get("guide_key", "")
        title = w.get("guide_title", key)
        guides[key] = fid
        save(GUIDE_FILE, guides)
        waiting.pop(uid, None)
        bot.send_message(uid,
            f"✅ <b>Guide Video រក្សាទុកហើយ!</b>\n"
            f"📹 {title}\n"
            f"file_id: <code>{fid}</code>",
            parse_mode="HTML", reply_markup=admin_kb())
        return

    # ── Broadcast media upload ──
    if step == "bcast_ui_media" and w.get("media_type") == "video":
        caption = message.caption or ""
        waiting[uid] = {"step": "bcast_ui_msg", "media_type": "video", "file_id": fid}
        kb2 = InlineKeyboardMarkup([[
            InlineKeyboardButton("✅ ផ្ញើភ្លាម (គ្មាន caption)", callback_data="custom_bcast:yes"),
            InlineKeyboardButton("❌ Cancel", callback_data="custom_bcast:no"),
        ]])
        if caption:
            # Already has caption — go straight to confirm
            bot.send_video(uid, fid, caption=f"📢 Preview:\n\n{caption}\n\nConfirm?", parse_mode="HTML", reply_markup=kb2)
            waiting[uid] = {"step": "custom_bcast_confirm", "msg": caption, "media_type": "video", "file_id": fid}
        else:
            bot.send_message(uid,
                "🎬 Video បានទទួល!\nវាយ caption (ឬចុច ផ្ញើភ្លាម ប្រសិនបើ text only):",
                reply_markup=kb2)
        return

    # ── Default: show file_id ──
    bot.send_message(uid, f"📹 Video file_id:\n<code>{fid}</code>", parse_mode="HTML")

# ═══ DOCUMENT / PHOTO HANDLER ═══
@bot.message_handler(content_types=["sticker"])
def handle_sticker(message):
    """Admin ផ្ញើ sticker → bot reply ID ភ្លាម"""
    uid = message.chat.id
    s = message.sticker
    w = waiting.get(uid, {})
    lines = [
        f"🎨 <b>Sticker Info</b>",
        f"━━━━━━━━━━━━━━━━━━",
        f"📌 <b>File ID:</b>\n<code>{s.file_id}</code>",
        f"🔢 <b>Custom Emoji ID:</b>\n<code>{s.custom_emoji_id or '(មិនមាន — sticker ធម្មតា)'}</code>",
        f"📦 <b>Set Name:</b> <code>{s.set_name or '(គ្មាន)'}</code>",
        f"🎞 <b>Animated:</b> {'✅ Yes' if s.is_animated else '❌ No'}",
        f"🎬 <b>Video:</b> {'✅ Yes' if s.is_video else '❌ No'}",
        f"━━━━━━━━━━━━━━━━━━",
    ]
    # If admin is in a "set product custom emoji" step
    if uid == ADMIN_ID:
        step = w.get("step", "")
        emoji_id = s.custom_emoji_id or s.file_id
        if step == "cemoji_prod_input":
            pid = w.get("prod_id")
            prod = next((p for p in products if p["id"] == pid), None)
            if prod:
                prod["custom_emoji_id"] = emoji_id
                save(PRODUCTS_FILE, products)
                waiting.pop(uid, None)
                bot.send_message(uid,
                    f"✅ <b>Custom Emoji កំណត់ហើយ!</b>\n"
                    f"{prod['icon']} <b>{prod['name']}</b>\n"
                    f"ID: <code>{emoji_id}</code>",
                    parse_mode="HTML", reply_markup=admin_kb())
                return
        elif step == "cemoji_btn_input":
            key = w.get("btn_key")
            if key:
                btn_emoji[key] = emoji_id
                save_btn_emoji()
                waiting.pop(uid, None)
                bot.send_message(uid,
                    f"✅ <b>Button Emoji កំណត់ហើយ!</b>\n"
                    f"Key: <b>{key}</b>\n"
                    f"ID: <code>{emoji_id}</code>",
                    parse_mode="HTML", reply_markup=admin_kb())
                return
        lines.append(f"💡 Copy ID ខាងលើ ហើយ paste ក្នុង input!")
    bot.send_message(uid, "\n".join(lines), parse_mode="HTML")


@bot.message_handler(content_types=["document","photo"])
def handle_doc(message):
    uid = message.chat.id
    if uid != ADMIN_ID: return
    w    = waiting.get(uid, {})
    step = w.get("step", "")

    # ── v92: Broadcast media upload (photo / document) ──
    if step == "bcast_ui_media":
        media_type = w.get("media_type")
        caption    = message.caption or ""

        if media_type == "photo" and message.photo:
            fid = message.photo[-1].file_id
        elif media_type == "document" and message.document:
            fid = message.document.file_id
        else:
            bot.send_message(uid, "❌ Media ខុស type!"); return

        kb2 = InlineKeyboardMarkup([[
            InlineKeyboardButton("✅ ផ្ញើភ្លាម", callback_data="custom_bcast:yes"),
            InlineKeyboardButton("❌ Cancel",     callback_data="custom_bcast:no"),
        ]])
        if caption:
            if media_type == "photo":
                bot.send_photo(uid, fid, caption=f"📢 Preview:\n\n{caption}\n\nConfirm?", parse_mode="HTML", reply_markup=kb2)
            else:
                bot.send_document(uid, fid, caption=f"📢 Preview:\n\n{caption}\n\nConfirm?", parse_mode="HTML", reply_markup=kb2)
            waiting[uid] = {"step": "custom_bcast_confirm", "msg": caption, "media_type": media_type, "file_id": fid}
        else:
            waiting[uid] = {"step": "bcast_ui_msg", "media_type": media_type, "file_id": fid}
            bot.send_message(uid,
                f"{'🖼 Photo' if media_type=='photo' else '📄 File'} បានទទួល!\n"
                f"វាយ caption/message (ឬ Enter គ្មាន text):\n"
                f"<i>ឬចុចប៊ូតុងខាងក្រោម ផ្ញើភ្លាម</i>",
                parse_mode="HTML", reply_markup=kb2)
        return

    # ── BG upload ──
    if step == "bg_upload":
        try:
            if message.photo:
                fid = message.photo[-1].file_id
            elif message.document and message.document.mime_type and "image" in message.document.mime_type:
                fid = message.document.file_id
            else:
                bot.send_message(uid, "❌ ផ្ញើ រូបភាព!"); return
            file_info = bot.get_file(fid)
            downloaded = bot.download_file(file_info.file_path)
            with open(BG_FILE, "wb") as f: f.write(downloaded)
            waiting.pop(uid, None)
            bot.send_message(uid, "✅ <b>Background update ហើយ!</b>", parse_mode="HTML", reply_markup=admin_kb())
        except Exception as e:
            bot.send_message(uid, f"❌ Error: {e}")
        return

    # ── Bulk upload ──
    if w.get("step") != "bulk_wait_file": return
    doc = message.document
    if not doc: return
    fname = doc.file_name.lower()
    if not (fname.endswith('.json') or fname.endswith('.txt')):
        bot.send_message(uid, "❌ Upload .json ឬ .txt"); return
    try:
        file_info = bot.get_file(doc.file_id)
        content   = bot.download_file(file_info.file_path).decode('utf-8')
        accounts  = []
        if fname.endswith('.json'):
            try:
                data = json.loads(content)
                accounts = data if isinstance(data, list) else [data]
            except Exception:
                for line in content.strip().split('\n'):
                    line = line.strip()
                    if not line: continue
                    try:
                        accounts.append(json.loads(line))
                    except Exception:
                        parsed = False
                        for sep in ['|', ':']:
                            if sep in line:
                                parts = line.split(sep, 1)
                                if len(parts) == 2 and parts[0].strip() and parts[1].strip():
                                    accounts.append({"email": parts[0].strip(), "password": parts[1].strip()})
                                    parsed = True
                                    break
                        if not parsed and "@" in line and "." in line.split("@")[-1]:
                            accounts.append({"email": line})
        else:
            for line in content.strip().split('\n'):
                line = line.strip()
                if not line: continue
                try:
                    accounts.append(json.loads(line))
                    continue
                except Exception: pass
                # Try email|password
                parsed = False
                for sep in ['|', ':']:
                    if sep in line:
                        parts = line.split(sep, 1)
                        if len(parts) == 2 and parts[0].strip() and parts[1].strip():
                            accounts.append({"email": parts[0].strip(), "password": parts[1].strip()})
                            parsed = True
                            break
                if parsed: continue
                # Plain Gmail only
                if "@" in line and "." in line.split("@")[-1]:
                    accounts.append({"email": line})

        if not accounts: bot.send_message(uid, "❌ រកមិនឃើញ account"); return
        pid = w["prod_id"]
        stock.setdefault(pid, []).extend(accounts)
        save(STOCK_FILE, stock)
        waiting.pop(uid, None)
        prod = next((p for p in products if p["id"] == pid), {"name":"?","icon":"📦"})
        kb = InlineKeyboardMarkup([[
            InlineKeyboardButton("✅ ផ្ញើ Broadcast", callback_data=f"bcast:yes:{pid}"),
            InlineKeyboardButton("❌ Skip", callback_data="bcast:no"),
        ]])
        waiting[uid] = {"step": "broadcast_confirm", "prod_id": pid, "added": len(accounts), "total": len(stock[pid])}
        bot.send_message(uid,
            f"✅ បន្ថែម <b>{len(accounts)}</b> accounts\n📦 Stock សរុប: <b>{len(stock[pid])}</b>\n\n📢 Broadcast restock ទៅ users?",
            parse_mode="HTML", reply_markup=kb)
    except Exception as e:
        bot.send_message(uid, f"❌ Error: {e}")

# ═══ MAIN MENU KEYWORDS — used to detect "escape" from waiting states ═══
MENU_KEYWORDS = [
    BTN_PRODUCTS, BTN_ORDERS, BTN_ALL_ORDERS, BTN_WALLET, BTN_PROFILE, BTN_BACK,
]

def is_menu_btn(text):
    """True ប្រសិនបើ text ជា main menu button (user ចង់ escape ពី step)"""
    return any(k in text for k in MENU_KEYWORDS)

# ═══ TEXT MESSAGE HANDLER ═══
_btn_cooldown: dict = {}         # uid -> (text, timestamp)
_BTN_CD_SEC   = 4.0              # 4s window — covers Telegram retry delays
_btn_cd_lock  = threading.Lock() # thread-safe access

def _check_cooldown(uid, text) -> bool:
    """Returns True if message should be BLOCKED (duplicate within window)."""
    uid_key = str(uid)
    now = time.time()
    with _btn_cd_lock:
        last_text, last_ts = _btn_cooldown.get(uid_key, ("", 0.0))
        if text == last_text and now - last_ts < _BTN_CD_SEC:
            return True   # blocked
        _btn_cooldown[uid_key] = (text, now)
        return False      # allowed

@bot.message_handler(content_types=["text"])
def handle_message(message):
    uid  = message.chat.id
    text = message.text.strip() if message.text else ""
    if not text: return

    # ── Global button dedup (thread-safe, 4s window) ──
    if _check_cooldown(uid, text):
        return   # duplicate tap / Telegram retry — ignore silently

    if uid != ADMIN_ID: track_user(message)

    # ── Ban check ──
    if uid != ADMIN_ID and is_banned(uid):
        reason = users_db.get(str(uid), {}).get("ban_reason", "Violated rules")
        bot.send_message(uid, f"🚫 <b>គណនីរបស់អ្នកត្រូវបាន Ban</b>\nមូលហេតុ: {reason}\nទំនាក់ Admin ដើម្បី appeal.", parse_mode="HTML")
        return
    w    = waiting.get(uid, {})
    step = w.get("step", "")

    # ════════════════════════════════════════════
    # STEP 1 — GLOBAL CANCEL (always works)
    # ════════════════════════════════════════════
    if text in ("❌ Cancel", "❌ បោះបង់"):
        waiting.pop(uid, None)
        bot.send_message(uid, "❌ បោះបង់", reply_markup=admin_kb() if uid == ADMIN_ID else main_kb(uid))
        return

    # ════════════════════════════════════════════
    # STEP 2 — WALLET SUB-MENU
    # ════════════════════════════════════════════
    if step == "wallet_menu":
        w_state = waiting.get(uid, {})
        dep_btn_label  = w_state.get("dep_btn",  "➕ Deposit KHQR")
        back_btn_label = w_state.get("back_btn", "◀️ ត្រឡប់")
        # Accept any language variant of deposit / balance / back buttons
        is_deposit = any(k in text for k in ["Deposit KHQR", "KHQR充值", "ដាក់លុយ KHQR"])
        is_balance = any(k in text for k in ["Balance", "查看余额"])
        is_back    = any(k in text for k in ["ត្រឡប់", "Back", "返回", "◀️", "←"])

        if is_deposit:
            _lang = get_lang(uid)
            if _lang == "cn":
                prompt = "💰 请选择充值金额："
            elif _lang == "en":
                prompt = "💰 Choose deposit amount:"
            else:
                prompt = "💰 ជ្រើស Amount:"
            bot.send_message(uid, prompt, reply_markup=deposit_preset_kb()); return
        if is_balance:
            _lang = get_lang(uid)
            if _lang == "cn":
                bot.send_message(uid, f"💰 余额：<b>${bal(uid):.2f}</b>", parse_mode="HTML")
            elif _lang == "en":
                bot.send_message(uid, f"💰 Balance: <b>${bal(uid):.2f}</b>", parse_mode="HTML")
            else:
                bot.send_message(uid, f"💰 Balance: <b>${bal(uid):.2f}</b>", parse_mode="HTML")
            return
        if is_back:
            waiting.pop(uid, None)
            bot.send_message(uid, "🏠 Menu", reply_markup=admin_kb() if uid == ADMIN_ID else main_kb(uid)); return
        # Any other button → clear step and fall through to normal handlers
        waiting.pop(uid, None); w = {}; step = ""

    # ════════════════════════════════════════════
    # STEP — WAIT GMAIL (upgrade product flow)
    # ════════════════════════════════════════════
    if step == "wait_gmail":
        gmail = text.strip().lower()
        oid   = w.get("oid", "")
        order = orders.get(oid)
        # Validate basic email format
        if "@" not in gmail or "." not in gmail.split("@")[-1]:
            _lang = get_lang(uid)
            if _lang == "cn":
                bot.send_message(uid, "❌ Gmail មិនត្រឹមត្រូវ!\nឧ: <code>yourname@gmail.com</code>", parse_mode="HTML")
            elif _lang == "en":
                bot.send_message(uid, "❌ Invalid Gmail!\nExample: <code>yourname@gmail.com</code>", parse_mode="HTML")
            else:
                bot.send_message(uid, "❌ Gmail មិនត្រឹមត្រូវ!\nឧ: <code>yourname@gmail.com</code>", parse_mode="HTML")
            return
        # Save gmail to order
        if order:
            order["gmail"]  = gmail
            order["status"] = "pending_upgrade"
            save(ORDERS_FILE, orders)
        waiting.pop(uid, None)
        # Confirm to user
        _lang = get_lang(uid)
        if _lang == "cn":
            bot.send_message(uid,
                f"✅ <b>ได้รับ Gmail แล้ว！</b>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"📧 Gmail: <code>{gmail}</code>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"⏳ กำลังดำเนินการ Upgrade...\n"
                f"📩 เราจะแจ้งเตือนคุณทันทีที่เสร็จสิ้น!",
                parse_mode="HTML", reply_markup=main_kb(uid))
        elif _lang == "en":
            bot.send_message(uid,
                f"✅ <b>Gmail Received!</b>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"📧 Gmail: <code>{gmail}</code>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"⏳ Upgrading your account...\n"
                f"📩 We will notify you once done!",
                parse_mode="HTML", reply_markup=main_kb(uid))
        else:
            bot.send_message(uid,
                f"✅ <b>ទទួល Gmail រួចហើយ!</b>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"📧 Gmail: <code>{gmail}</code>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"⏳ កំពុង Upgrade គណនីរបស់អ្នក...\n"
                f"📩 យើងនឹង Notify អ្នកភ្លាមពេល Done!",
                parse_mode="HTML", reply_markup=main_kb(uid))
        # Notify admin
        notify_admin_upgrade(uid, oid, gmail)
        return

    # ════════════════════════════════════════════
    # STEP 3 — DEPOSIT AMOUNT INPUT
    # (escape if user presses a menu button)
    # ════════════════════════════════════════════
    if step in ("dep_amount", "dep_custom"):
        if is_menu_btn(text):
            waiting.pop(uid, None); w = {}; step = ""  # fall through to menu handler below
        else:
            try:
                amt = float(text.replace("$", "").strip())
                _lang = get_lang(uid)
                if amt < 0.50:
                    if _lang == "cn":
                        bot.send_message(uid, "⚠️ <b>最低 $0.50！</b>\n请重新输入金额：", parse_mode="HTML")
                    elif _lang == "en":
                        bot.send_message(uid, "⚠️ <b>Minimum $0.50!</b>\nEnter amount again:", parse_mode="HTML")
                    else:
                        bot.send_message(uid, "⚠️ <b>តិចបំផុត $0.50!</b>\nវាយ amount ម្ដងទៀត:", parse_mode="HTML")
                    return
                do_deposit(uid, amt)
            except Exception:
                _lang = get_lang(uid)
                if _lang == "cn":
                    bot.send_message(uid, "❌ 请输入金额：\n例如：<code>2.00</code>", parse_mode="HTML")
                elif _lang == "en":
                    bot.send_message(uid, "❌ Enter amount:\nExample: <code>2.00</code>", parse_mode="HTML")
                else:
                    bot.send_message(uid, "❌ វាយ amount:\nឧ: <code>2.00</code>", parse_mode="HTML")
            return

    # ════════════════════════════════════════════
    # STEP 4 — BROADCAST UI MSG (Admin only)
    # ════════════════════════════════════════════
    if step == "bcast_ui_msg" and uid == ADMIN_ID:
        msg = text
        media_type = w.get("media_type")
        file_id    = w.get("file_id")
        preview = f"📢 Preview:\n\n{msg}\n\nConfirm?"
        kb2 = InlineKeyboardMarkup([[
            InlineKeyboardButton("✅ Send", callback_data="custom_bcast:yes"),
            InlineKeyboardButton("❌ Cancel", callback_data="custom_bcast:no"),
        ]])
        if media_type == "photo" and file_id:
            bot.send_photo(uid, file_id, caption=f"📢 Preview (photo):\n\n{msg}\n\nConfirm?", parse_mode="HTML", reply_markup=kb2)
        elif media_type == "video" and file_id:
            bot.send_video(uid, file_id, caption=f"📢 Preview (video):\n\n{msg}\n\nConfirm?", parse_mode="HTML", reply_markup=kb2)
        elif media_type == "document" and file_id:
            bot.send_document(uid, file_id, caption=f"📢 Preview (file):\n\n{msg}\n\nConfirm?", parse_mode="HTML", reply_markup=kb2)
        else:
            bot.send_message(uid, preview, reply_markup=kb2)
        waiting[uid] = {"step": "custom_bcast_confirm", "msg": msg, "media_type": media_type, "file_id": file_id}
        return

    # ════════════════════════════════════════════
    # STEP 5 — BROADCAST RESTOCK PICK (Admin)
    # ════════════════════════════════════════════
    if step == "bcast_restock_pick" and uid == ADMIN_ID:
        prod = find_prod(text)
        if not prod: bot.send_message(uid, "❌ រកមិនឃើញ"); return
        pid = prod["id"]
        cnt = len(stock.get(pid, []))
        price = prod["plans"][0]["price"] if prod.get("plans") else 0
        broadcast_msg = (
            f"🛒 <b>RESTOCK!</b>\n"
            f"{prod['icon']} <b>{prod['name']}</b>\n"
            f"📦 Stock: <b>{cnt}</b>\n💰 ${price:.2f}\n"
            f"👇 ចុចទិញឥឡូវ!"
        )
        buy_kb = InlineKeyboardMarkup([[InlineKeyboardButton("🛒 Buy Now", callback_data=f"prod:{pid}")]])
        bot.send_message(uid, "📢 Broadcasting...", reply_markup=admin_kb())
        waiting.pop(uid, None)
        threading.Thread(target=do_broadcast, args=(broadcast_msg, buy_kb), daemon=True).start()
        return
    # ════════════════════════════════════════════
    # STEP 6 — ADMIN FLOWS
    # ════════════════════════════════════════════
    if uid == ADMIN_ID:
        # Add Product
        if step == "ap_name":
            waiting[uid] = {"step": "ap_icon", "name": text}
            bot.send_message(uid, f"✅ ឈ្មោះ: <b>{text}</b>", parse_mode="HTML")
            bot.send_message(uid, "📌 ជ្រើស <b>Emoji Icon</b>:", parse_mode="HTML", reply_markup=emoji_kb())
            return
        if step == "ap_icon_custom":
            icon = None
            for ch in text.strip():
                cp = ord(ch)
                if (0x1F000 <= cp <= 0x1FAFF) or (0x2600 <= cp <= 0x27BF):
                    icon = ch; break
            if not icon: bot.send_message(uid, "❌ Emoji ខុស!"); return
            waiting[uid] = {**w, "step": "ap_desc", "icon": icon}
            bot.send_message(uid, f"✅ Icon: {icon}\n📝 វាយ Description:\nឧ: <code>Netflix HD</code>\n(ឬ <code>-</code> រំលង)", parse_mode="HTML")
            return
        if step == "ap_desc":
            desc = "" if text == "-" else text
            waiting[uid] = {**w, "step": "ap_price", "desc": desc}
            bot.send_message(uid, f"✅ Description: <b>{desc or '(គ្មាន)'}</b>\n💰 វាយតម្លៃ USD:\nឧ: <code>3.50</code>", parse_mode="HTML")
            return
        if step == "ap_price":
            try:
                price = float(text.replace("$","").strip())
                waiting[uid] = {**w, "step": "ap_type", "price": price}
                kb_type = InlineKeyboardMarkup([
                    [InlineKeyboardButton("📦 Auto-Deliver (Stock)", callback_data="aptype:stock")],
                    [InlineKeyboardButton("📧 Gmail Upgrade (Manual)", callback_data="aptype:upgrade")],
                ])
                bot.send_message(uid,
                    f"✅ តម្លៃ: <b>${price:.2f}</b>\n"
                    f"━━━━━━━━━━━━━━━━━━\n"
                    f"📦 ជ្រើស ប្រភេទ Product:\n\n"
                    f"📦 <b>Auto-Deliver</b> — bot ផ្ញើ account ស្វ័យប្រវត្តិ\n"
                    f"📧 <b>Gmail Upgrade</b> — user ផ្ញើ Gmail → admin upgrade manual",
                    parse_mode="HTML", reply_markup=kb_type)
            except Exception:
                bot.send_message(uid, "❌ តម្លៃខុស!\nឧ: <code>3.50</code>", parse_mode="HTML")
            return

        # Guide upload via text file_id
        if step == "guide_upload":
            key   = w.get("guide_key", "")
            title = w.get("guide_title", key)
            fid   = text.strip()
            guides[key] = fid
            save(GUIDE_FILE, guides)
            waiting.pop(uid, None)
            bot.send_message(uid,
                f"✅ <b>Guide Video file_id រក្សាទុកហើយ!</b>\n"
                f"📹 {title}\n<code>{fid}</code>",
                parse_mode="HTML", reply_markup=admin_kb())
            return

        # Custom Emoji text input (v53)
        if step == "cemoji_prod_input":
            pid = w.get("prod_id")
            prod = next((p for p in products if p["id"] == pid), None)
            if not prod: bot.send_message(uid, "❌ Product រកមិនឃើញ"); return
            val = text.strip()
            prod["custom_emoji_id"] = val
            save(PRODUCTS_FILE, products)
            waiting.pop(uid, None)
            bot.send_message(uid,
                f"✅ <b>Custom Emoji កំណត់ហើយ!</b>\n"
                f"{prod['icon']} <b>{prod['name']}</b>\n"
                f"Value: <code>{val}</code>",
                parse_mode="HTML", reply_markup=admin_kb())
            return

        if step == "cemoji_btn_input":
            key = w.get("btn_key")
            if not key: return
            val = text.strip()
            btn_emoji[key] = val
            save_btn_emoji()
            waiting.pop(uid, None)
            bot.send_message(uid,
                f"✅ <b>Button Emoji កំណត់ហើយ!</b>\n"
                f"Key: <b>{key}</b>\nValue: <code>{val}</code>",
                parse_mode="HTML", reply_markup=admin_kb())
            return

        # Settings steps
        if step == "set_channel_username":
            val = text.strip()
            if not val.startswith("@"): val = "@" + val
            settings["channel_username"] = val
            save(SETTINGS_FILE, settings)
            waiting.pop(uid, None)
            bot.send_message(uid,
                f"✅ Channel Username កំណត់ជា <b>{val}</b>",
                parse_mode="HTML", reply_markup=admin_kb())
            return

        if step == "set_channel_id":
            try:
                val = int(text.strip())
                settings["channel_id"] = val
                save(SETTINGS_FILE, settings)
                waiting.pop(uid, None)
                bot.send_message(uid,
                    f"✅ Channel ID កំណត់ជា <code>{val}</code>",
                    parse_mode="HTML", reply_markup=admin_kb())
            except Exception:
                bot.send_message(uid,
                    "❌ ID ខុស! ត្រូវជាលេខ ឧ: <code>-1001234567890</code>",
                    parse_mode="HTML")
            return

        # Free Stock Input (Admin)
        if step == "free_stock_input":
            if text == "❌ Cancel":
                waiting.pop(uid, None)
                bot.send_message(uid, "❌ បោះបង់", reply_markup=admin_kb()); return
            added = 0
            for line in text.strip().split("\n"):
                line = line.strip()
                if not line: continue
                try:
                    acc = json.loads(line)
                    free_stock.append(acc); added += 1; continue
                except Exception: pass
                for sep in ["|", ":"]:
                    if sep in line:
                        parts = line.split(sep, 1)
                        if len(parts) == 2 and parts[0].strip():
                            free_stock.append({"email": parts[0].strip(), "password": parts[1].strip()})
                            added += 1; break
            if added > 0:
                save(FREE_STOCK_FILE, free_stock)
                bot.send_message(uid,
                    f"✅ បន្ថែម <b>{added}</b> Free Accounts!\n📦 នៅសល់: <b>{len(free_stock)}</b>",
                    parse_mode="HTML")
            else:
                bot.send_message(uid, "❌ Format ខុស!\nឧ: <code>email@gmail.com|password</code>", parse_mode="HTML")
            return

        # ── v115: Gmail Stock Input (Admin) ──
        if step == "gmail_stock_input":
            pid  = w.get("prod_id", "")
            prod = next((p for p in products if p["id"] == pid), None)
            if not prod:
                bot.send_message(uid, "❌ Product រកមិនឃើញ", reply_markup=admin_kb()); waiting.pop(uid, None); return
            added  = 0
            errors = 0
            raw_text = text.strip()
            # Support: newline-separated OR pipe-separated
            lines = []
            if "\n" in raw_text:
                lines = raw_text.split("\n")
            elif "|" in raw_text:
                lines = raw_text.split("|")
            else:
                lines = [raw_text]
            g_list = gmail_stock.setdefault(pid, [])
            for line in lines:
                line = line.strip()
                if not line: continue
                # Accept any email (not just gmail.com — admin may use other providers)
                if "@" in line and "." in line.split("@")[-1]:
                    g_list.append(line.lower())
                    added += 1
                else:
                    errors += 1
            if added > 0:
                save(GMAIL_STOCK_FILE, gmail_stock)
                msg = (
                    f"✅ <b>Gmail Stock បន្ថែមបានសម្រេច!</b>\n"
                    f"━━━━━━━━━━━━━━━━━━\n"
                    f"{prod['icon']} <b>{prod['name']}</b>\n"
                    f"➕ បន្ថែម: <b>{added}</b> Gmail\n"
                    f"📦 Stock សរុប: <b>{len(g_list)}</b>"
                )
                if errors:
                    msg += f"\n⚠️ Format ខុស: <b>{errors}</b> rows (skip)"
                bot.send_message(uid, msg, parse_mode="HTML", reply_markup=admin_kb())
            else:
                bot.send_message(uid,
                    f"❌ Format ខុស!\nឧ:\n<code>user1@gmail.com\nuser2@gmail.com</code>",
                    parse_mode="HTML")
            waiting.pop(uid, None)
            return

        # Add Stock
        if step == "as_pick":
            prod = find_prod(text)
            if not prod: bot.send_message(uid, "❌ Not found"); return
            waiting[uid] = {"step": "as_input", "prod_id": prod["id"]}
            bot.send_message(uid,
                f"➕ Stock: {prod['icon']} {prod['name']}\n"
                f"ផ្ញើ format:\n"
                f"<code>email|password</code>\n\n"
                f"អាចដាក់ច្រើនបន្ទាត់ក្នុងពេលតែមួយ:\n"
                f"<code>abc@gmail.com|pass1\ndef@gmail.com|pass2\nghi@gmail.com|pass3</code>\n\n"
                f"វាយ <code>done</code> ពេលចប់",
                parse_mode="HTML", reply_markup=cancel_kb())
            return
        if step == "as_input":
            if text.lower() == "done":
                pid   = w["prod_id"]
                total = len(stock.get(pid, []))
                waiting[uid] = {"step": "broadcast_confirm", "prod_id": pid}
                kb = InlineKeyboardMarkup([[
                    InlineKeyboardButton("✅ ផ្ញើ Broadcast", callback_data=f"bcast:yes:{pid}"),
                    InlineKeyboardButton("❌ Skip", callback_data="bcast:no"),
                ]])
                bot.send_message(uid, f"✅ Done! Stock: <b>{total}</b>\n\n📢 Broadcast restock ទៅ users?", parse_mode="HTML", reply_markup=kb)
                return
            # Support: plain Gmail / email|password / JSON
            added = 0
            errors = 0
            for line in text.strip().split("\n"):
                line = line.strip()
                if not line: continue
                # Try JSON first
                try:
                    acc = json.loads(line)
                    stock.setdefault(w["prod_id"], []).append(acc)
                    added += 1
                    continue
                except Exception: pass
                # Try email|password or email:password
                parsed = False
                for sep in ["|", ":"]:
                    if sep in line:
                        parts = line.split(sep, 1)
                        if len(parts) == 2 and parts[0].strip() and parts[1].strip():
                            stock.setdefault(w["prod_id"], []).append({
                                "email": parts[0].strip(),
                                "password": parts[1].strip()
                            })
                            added += 1
                            parsed = True
                            break
                if parsed: continue
                # Plain Gmail — store as {"email": "..."} only
                if "@" in line and "." in line.split("@")[-1]:
                    stock.setdefault(w["prod_id"], []).append({"email": line})
                    added += 1
                else:
                    errors += 1
            if added > 0:
                save(STOCK_FILE, stock)
                msg = f"✅ បន្ថែម <b>{added}</b> Gmail! Stock: <b>{len(stock[w['prod_id']])}</b>"
                if errors > 0:
                    msg += f"\n⚠️ ខុស format: <b>{errors}</b> បន្ទាត់"
                bot.send_message(uid, msg, parse_mode="HTML")
            else:
                bot.send_message(uid, "❌ Format ខុស!\nឧ: <code>example@gmail.com</code>", parse_mode="HTML")
            return

        # Bulk pick
        if step == "bulk_pick":
            prod = find_prod(text)
            if not prod: bot.send_message(uid, "❌ Not found"); return
            waiting[uid] = {"step": "bulk_wait_file", "prod_id": prod["id"]}
            bot.send_message(uid, f"📤 Upload File: {prod['icon']} {prod['name']}\nFormat: .json ឬ .txt", parse_mode="HTML", reply_markup=cancel_kb())
            return

        # Del Product
        if step == "dp_pick":
            clean = text[2:].strip() if text.startswith("🗑") else text
            prod = find_prod(clean)
            if prod:
                pid = prod["id"]
                prod_stock = stock.pop(pid, [])
                products.remove(prod)
                save(PRODUCTS_FILE, products)
                save(STOCK_FILE, stock)
                waiting.pop(uid, None)
                if prod_stock:
                    content = json.dumps(prod_stock, ensure_ascii=False, indent=2).encode("utf-8")
                    buf = io.BytesIO(content); buf.name = f"deleted_{pid}_stock.json"
                    bot.send_document(uid, buf, caption=f"✅ លុប <b>{prod['name']}</b>!\n📦 Stock នៅសល់: <b>{len(prod_stock)}</b>", parse_mode="HTML", reply_markup=admin_kb())
                else:
                    bot.send_message(uid, f"✅ លុប <b>{prod['name']}</b>! (Stock ទទេ)", parse_mode="HTML", reply_markup=admin_kb())
            return

        # Add Balance
        if step == "ab_pick_user":
            target_uid = None
            for uid_str, info in users_db.items():
                name = info.get("name","?")
                uname = f"@{info['username']}" if info.get("username") else f"#{uid_str}"
                if text == f"👤 {name} {uname}":
                    target_uid = uid_str; break
            if not target_uid: bot.send_message(uid, "❌ រកមិនឃើញ User"); return
            waiting[uid] = {"step": "ab_amount", "target_uid": target_uid}
            info = users_db[target_uid]
            bot.send_message(uid,
                f"👤 <b>{info.get('name','?')}</b>\n💰 Balance: <b>${bal(int(target_uid)):.2f}</b>\n\nវាយចំនួន USD:\nឧ: <code>5.00</code>",
                parse_mode="HTML", reply_markup=cancel_kb())
            return
        if step == "ab_amount":
            try:
                amt = float(text.replace("$","").strip())
                if amt <= 0: raise ValueError
                target_uid = w["target_uid"]
                add_bal(int(target_uid), amt)
                new_balance = bal(int(target_uid))
                info = users_db.get(target_uid, {})
                waiting.pop(uid, None)
                bot.send_message(uid,
                    f"✅ <b>បញ្ចូលលុយបានសម្រេច!</b>\n👤 {info.get('name','?')}\n💸 +${amt:.2f}\n💰 Balance ថ្មី: <b>${new_balance:.2f}</b>",
                    parse_mode="HTML", reply_markup=admin_kb())
                try:
                    bot.send_message(int(target_uid),
                        f"🎉 <b>Admin បានបញ្ចូលលុយ!</b>\n💸 +${amt:.2f}\n💰 Balance: <b>${new_balance:.2f}</b>",
                        parse_mode="HTML")
                except Exception: pass
            except Exception:
                bot.send_message(uid, "❌ ចំនួនខុស!\nឧ: <code>5.00</code>", parse_mode="HTML")
            return

        # Edit Price
        if step == "ep_pick":
            prod = find_prod(text)
            if not prod: bot.send_message(uid, "❌ រកមិនឃើញ"); return
            if len(prod["plans"]) == 1:
                waiting[uid] = {"step": "ep_price", "prod_id": prod["id"], "plan_idx": 0}
                bot.send_message(uid,
                    f"{prod['icon']} <b>{prod['name']}</b>\n💰 តម្លៃ: <b>${prod['plans'][0]['price']:.2f}</b>\n\nវាយតម្លៃថ្មី:\nឧ: <code>3.50</code>",
                    parse_mode="HTML", reply_markup=cancel_kb())
            else:
                waiting[uid] = {"step": "ep_plan", "prod_id": prod["id"]}
                kb = InlineKeyboardMarkup([
                    [InlineKeyboardButton(f"{p['label']} — ${p['price']:.2f}", callback_data=f"ep:{prod['id']}:{i}")]
                    for i, p in enumerate(prod["plans"])
                ])
                bot.send_message(uid, f"{prod['icon']} <b>{prod['name']}</b>\nជ្រើស Plan:", parse_mode="HTML", reply_markup=kb)
            return
        if step == "ep_price":
            try:
                new_price = float(text.replace("$","").strip())
                if new_price <= 0: raise ValueError
                prod = next((p for p in products if p["id"] == w["prod_id"]), None)
                old_price = prod["plans"][w["plan_idx"]]["price"]
                prod["plans"][w["plan_idx"]]["price"] = new_price
                save(PRODUCTS_FILE, products)
                waiting.pop(uid, None)
                bot.send_message(uid,
                    f"✅ <b>កែតម្លៃបានសម្រេច!</b>\n{prod['icon']} <b>{prod['name']}</b>\n💰 ${old_price:.2f} → <b>${new_price:.2f}</b>",
                    parse_mode="HTML", reply_markup=admin_kb())
            except Exception:
                bot.send_message(uid, "❌ តម្លៃខុស!\nឧ: <code>3.50</code>", parse_mode="HTML")
            return

        # ════════════════════════════════════════════
        # ADMIN AI MODE INTERCEPT (v75)
        # — intercept free-text ប្រសិនបើ admin ស្ថិតក្នុង Admin AI mode
        # — admin menu buttons (Broadcast, Stats...) នឹង pass through ទៅ handlers ខាងក្រោម
        # v93 fix: exempt ALL waiting steps from AI intercept
        # ════════════════════════════════════════════
        ADMIN_KB_BTNS = [
            "Broadcast","Referrals","Add Product","Del Product","Edit Price","Add Balance",
            "Custom Emoji","Guide Videos","Add Stock","Bulk Upload","Settings","Free Stock",
            "Gmail Stock","QR Background","Stats","Stock","Deposits","Refresh","All Orders",
            "My Orders","Wallet","Products","Admin AI","Users",
        ]
        # ── v93 fix: if admin is in any waiting step → skip AI intercept ──
        BROADCAST_STEPS = {
            "bcast_ui_msg", "bcast_ui_media", "bcast_restock_pick",
            "custom_bcast_confirm", "ap_name", "ap_icon", "ap_icon_custom",
            "ap_desc", "ap_price", "ap_type", "wait_gmail", "guide_upload", "cemoji_prod_input",
            "cemoji_btn_input", "set_channel_username", "set_channel_id",
            "add_bal_uid", "add_bal_amt", "ep_prod", "ep_price",
            "bg_upload", "bulk_wait_file", "gmail_stock_input",
        }
        is_admin_kb_btn  = any(k in text for k in ADMIN_KB_BTNS)
        is_waiting_step  = step in BROADCAST_STEPS
        if uid in admin_ai_users and not is_admin_kb_btn and not is_waiting_step and text not in ("❌ Cancel","❌ បោះបង់"):
            threading.Thread(target=handle_admin_ai_command, args=(uid, text), daemon=True).start()
            return

        # ════════════════════════════════════════════
        # ADMIN MENU BUTTONS
        # ════════════════════════════════════════════
        atxt = text.strip().replace("  ", " ")  # normalize double-space from admin_kb
        if "Admin AI"     in atxt:
            admin_ai_users.add(uid)
            bot.send_message(uid,
                "🤖 <b>Admin AI Assistant — Active</b>\n"
                "━━━━━━━━━━━━━━━━━━\n"
                "ជំនួយការ AI សម្រាប់ Admin 🤖\n"
                "━━━━━━━━━━━━━━━━━━\n"
                "➕ <code>add product Netflix 🎬 1 ខែ $2.50</code>\n"
                "📦 <code>add stock netflix\nemail|pass</code>\n"
                "✏️ <code>ផ្លាស់ price capcut ទៅ $1.50</code>\n"
                "💸 <code>add balance 123456789 $5</code>\n"
                "📢 <code>broadcast Stock Netflix ថ្មីហើយ!</code>\n"
                "📊 <code>stats</code>  🗃 <code>stock</code>\n"
                "━━━━━━━━━━━━━━━━━━\n"
                "💬 <b>វាយ command ខាងក្រោម!</b>\n"
                "<i>ចុច /stop_adminai ដើម្បីចេញ</i>",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("📊 Stats", callback_data="adminai_quick:stats"),
                    InlineKeyboardButton("🗃 Stock", callback_data="adminai_quick:stock"),
                ],[
                    InlineKeyboardButton("📦 Products", callback_data="adminai_quick:products"),
                    InlineKeyboardButton("❓ Help", callback_data="adminai_quick:help"),
                ],[
                    InlineKeyboardButton("❌ ចេញ", callback_data="adminai_quick:stop"),
                ]]))
            return
        if "Broadcast"     in atxt: show_broadcast_ui(uid); return
        if "Referrals"     in atxt: show_referral_admin(uid); return
        if "Add Product"   in atxt: start_addprod(uid); return
        if "Del Product"   in atxt: start_delprod(uid); return
        if "Edit Price"    in atxt: start_editprice(uid); return
        if "Add Balance"   in atxt: start_addbal(uid); return
        if "Custom Emoji"  in atxt: show_custom_emoji_admin(uid); return
        if "Guide Videos"  in atxt: show_guide_admin(uid); return
        if "Add Stock"     in atxt:
            class FakeMsg:
                chat = type("C", (), {"id": uid})()
            start_addstock(FakeMsg()); return
        if "Bulk Upload"   in atxt: start_bulk(uid); return
        if "Settings"      in atxt: show_settings(uid); return
        if "Free Stock"    in atxt: show_free_stock_admin(uid); return
        if "Gmail Stock"   in atxt: show_gmail_stock_admin(uid); return
        if "QR Background" in atxt:
            waiting[uid] = {"step": "bg_upload"}
            has_bg = "✅ មាន background" if os.path.exists(BG_FILE) else "❌ គ្មាន"
            bot.send_message(uid, f"🖼 <b>KHQR Background</b>\n{has_bg}\nផ្ញើ រូបភាព:", parse_mode="HTML", reply_markup=cancel_kb())
            return
        if "Stats"         in atxt: show_stats(uid); return
        if "Users"         in atxt: show_users_dashboard(uid); return
        if "Stock"         in atxt and "Add" not in atxt and "Free" not in atxt and "Gmail" not in atxt and "QR" not in atxt: show_stock(uid); return
        if "Deposits"      in atxt:
            deps = sorted(deposits.values(), key=lambda x: x.get("created_at",0), reverse=True)[:10]
            if not deps: bot.send_message(uid, "💳 គ្មាន deposits"); return
            ico = {"confirmed":"✅","pending":"⏳","expired":"⏰"}
            lines = [f"{ico.get(d['status'],'❓')} ${d['amount']:.2f} | uid:{d['uid']}" for d in deps]
            bot.send_message(uid, "💳 <b>Deposits:</b>\n" + "\n".join(lines), parse_mode="HTML")
            return
        if "Refresh"       in atxt:
            do_refresh()
            bot.send_message(uid, "✅ Refreshed!", reply_markup=admin_kb()); return
        if "All Orders"    in atxt or "My Orders" in atxt: show_orders(message, uid); return
        if "Wallet"        in atxt: show_wallet(uid); return
        if "Products"      in atxt:
            kb = products_kb()
            if kb: bot.send_message(uid, "🛍 <b>ជ្រើស Product:</b>", parse_mode="HTML", reply_markup=kb)
            else: bot.send_message(uid, "❌ គ្មាន Products ទេ")
            return

    # ════════════════════════════════════════════
    # STEP 7 — USER MENU BUTTONS
    # ════════════════════════════════════════════
    def txt_has(keyword):
        return keyword in text

    # ── Shop / Products — 3 ភាសា ──
    if any(k in text for k in ["🛍️ ទិញឥឡូវ", "🛍️ Shop Now", "🛍️ 立即购买", BTN_PRODUCTS]):
        kb = products_kb()
        if kb:
            bot.send_message(uid, t(uid, "products"), parse_mode="HTML", reply_markup=kb)
        else:
            bot.send_message(uid, t(uid, "sold_out"))
        return

    # ── Orders — 3 ភាសា ──
    if any(k in text for k in ["📦 ការបញ្ជាទិញ", "📦 My Orders", "📦 我的订单", BTN_ORDERS, BTN_ALL_ORDERS]):
        show_orders(message, uid); return

    # ── Wallet / Top Up — 3 ភាសា ──
    if any(k in text for k in ["💳 ដាក់លុយ", "💳 Top Up", "💳 充值钱包", BTN_WALLET]):
        show_wallet(uid); return

    # ── Profile — 3 ភាសា ──
    if any(k in text for k in ["👤 គណនី", "👤 Profile", "👤 我的资料", BTN_PROFILE]):
        show_profile(uid); return

    # ── Language toggle — 3 ភាសា ──
    if any(k in text for k in ["🌐 EN | 中文", "🌐 中文 | ខ្មែរ", "🌐 ខ្មែរ | EN"]):
        if not toggle_lang(uid):
            return   # cooldown active — ignore duplicate tap
        new_lang = get_lang(uid)
        balance   = bal(uid)
        cnt_stock = sum(len(stock.get(p["id"], [])) for p in products)
        name = users_db.get(str(uid), {}).get("name", "User")
        total_spent = sum(o.get("amount",0) for o in orders.values()
                          if o.get("uid")==str(uid) and o.get("status") in ("delivered","paid_wallet","paid_qr"))
        if total_spent >= 50:  tier_icon = "👑"
        elif total_spent >= 20: tier_icon = "💎"
        elif total_spent >= 5:  tier_icon = "⭐"
        else:                   tier_icon = "🆕"
        if new_lang == "cn":
            msg = (
                f"✅ <b>语言已切换为 🇨🇳 中文！</b>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"{tier_icon} 欢迎，<b>{name}</b>！\n"
                f"💰 余额：<b>${balance:.2f}</b>  ·  📦 库存：<b>{cnt_stock}</b>\n"
                f"👇 请从下方菜单选择："
            )
        elif new_lang == "en":
            msg = (
                f"✅ <b>Language switched to 🇬🇧 English!</b>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"{tier_icon} Welcome, <b>{name}</b>!\n"
                f"💵 Balance: <b>${balance:.2f}</b>  ·  📦 In Stock: <b>{cnt_stock}</b>\n"
                f"👇 Tap a button below to get started:"
            )
        else:
            msg = (
                f"✅ <b>ភាសាបានប្ដូរទៅ 🇰🇭 ខ្មែរ!</b>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"{tier_icon} សូមស្វាគម័ន!, <b>{name}</b>!\n"
                f"💵 Balance: <b>${balance:.2f}</b>  ·  📦 In Stock: <b>{cnt_stock}</b>\n"
                f"👇 ចុច Buttons ខាងក្រោម:"
            )
        bot.send_message(uid, msg, parse_mode="HTML", reply_markup=main_kb(uid))
        return
    if "Support" in text or "ជំនួយ" in text or "客服" in text:
        _lang = get_lang(uid)
        if _lang == "cn":
            bot.send_message(uid,
                f"🆘 <b>客服支持 — Kairozen Shop</b>\n"
                f"══════════════════════\n"
                f"📩 Telegram: @smos_sne1\n"
                f"⏰ 全天候服务 24/7\n"
                f"══════════════════════\n"
                f"💡 <i>请截图并描述您的问题！</i>",
                parse_mode="HTML")
        elif _lang == "en":
            bot.send_message(uid,
                f"🆘 <b>Support — Kairozen Shop</b>\n"
                f"══════════════════════\n"
                f"📩 Telegram: @smos_sne1\n"
                f"⏰ Response: 24/7\n"
                f"══════════════════════\n"
                f"💡 <i>Please screenshot + describe your issue!</i>",
                parse_mode="HTML")
        else:
            bot.send_message(uid,
                f"🆘 <b>ជំនួយ — Kairozen Shop</b>\n"
                f"══════════════════════\n"
                f"📩 Telegram: @smos_sne1\n"
                f"⏰ Response: 24/7\n"
                f"══════════════════════\n"
                f"💡 <i>សូម screenshot + រៀបរាប់ problem ជូនផង!</i>",
                parse_mode="HTML")
        return

    # ── AI MODE: intercept free-text if user is in AI chat ──
    if uid in ai_users and not text.startswith("/"):
        threading.Thread(target=handle_ai_question, args=(uid, text), daemon=True).start()
        return

    if txt_has(BTN_BACK):
        waiting.pop(uid, None)
        bot.send_message(uid, "🏠 Main Menu", reply_markup=main_kb(uid)); return

# ═══ MAIN ═══
if __name__ == "__main__":
    import sys, fcntl

    LOCK_FILE = os.path.join(os.path.expanduser("~"), "kairozen_shopbot.lock")

    # ── Stale lock cleanup: ប្រសិនបើ PID ចាស់ dead → លុប lock ──
    if os.path.exists(LOCK_FILE):
        try:
            old_pid = int(open(LOCK_FILE).read().strip())
            os.kill(old_pid, 0)   # raises OSError if dead
            print(f"❌ Bot កំពុង run រួចហើយ! PID={old_pid}\nបើចង់ restart: kill {old_pid}")
            sys.exit(1)
        except (ValueError, OSError):
            print("⚠️ Stale lock detected (PID dead) — removing and starting fresh.")
            try: os.remove(LOCK_FILE)
            except Exception: pass

    lock_fp = open(LOCK_FILE, "w")
    try:
        fcntl.flock(lock_fp, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("❌ Bot កំពុង run រួចហើយ! (instance ដទៃ active)\nបើចង់ restart: kill process មុន ហើយ run ម្ដងទៀត។")
        sys.exit(1)

    lock_fp.write(str(os.getpid()))
    lock_fp.flush()

    # ══ FLASK WEBHOOK SERVER ⚡ ══
    # ទទួល KHPay callback ភ្លាម → confirm deposit/order ភ្លាម
    # ដាក់ URL នៅ KHPay Dashboard: http://YOUR_IP:8080/webhook/khpay
    try:
        from flask import Flask as _Flask, request as _req, jsonify as _json
        _wapp = _Flask(__name__)
        import logging as _wlog
        _wlog.getLogger('werkzeug').setLevel(_wlog.ERROR)

        @_wapp.route("/webhook/khpay", methods=["POST","GET"])
        def _khpay_wh():
            try:
                data = _req.json or _req.form.to_dict() or {}
                logger.info(f"[WEBHOOK] recv: {str(data)[:200]}")
                PAID = {"paid","success","completed","confirmed","1","approved","settled","successful","done"}
                txn_id = str(data.get("txn_id") or data.get("transaction_id") or data.get("id") or data.get("ref") or "").strip()
                status = str(data.get("status") or data.get("payment_status") or "").lower()
                amount = 0.0
                try: amount = float(data.get("amount") or data.get("total") or 0)
                except Exception: pass

                if not txn_id or status not in PAID:
                    logger.info(f"[WEBHOOK] skip txn_id={txn_id} status={status}")
                    return _json({"ok":False,"msg":"not paid"}), 200

                logger.info(f"[WEBHOOK] ✅ PAID txn_id={txn_id} amt={amount}")

                # Match deposit
                for dep_id, dep in list(deposits.items()):
                    if dep.get("status") != "pending": continue
                    if str(dep.get("txn_id","")) == txn_id or (amount and abs(float(dep.get("amount",0))-amount)<0.01 and dep.get("txn_id","") not in seen_txn):
                        uid_wh = int(dep.get("uid",0))
                        amt_wh = float(dep.get("amount",0))
                        threading.Thread(target=_confirm_deposit, args=(uid_wh, dep_id, amt_wh, txn_id), daemon=True).start()
                        return _json({"ok":True,"msg":"deposit confirmed"}), 200

                # Match order
                for oid, order in list(orders.items()):
                    if order.get("status") != "awaiting_payment": continue
                    if str(order.get("txn_id","")) == txn_id:
                        uid_wh = int(order.get("uid",0))
                        if txn_id not in seen_txn:
                            seen_txn.add(txn_id); save_seen_txn()
                            prod_obj_wh = next((p for p in products if p["id"] == orders.get(oid, {}).get("product_id")), {})
                            if prod_obj_wh.get("upgrade"):
                                ask_gmail_for_upgrade(uid_wh, oid)
                            else:
                                threading.Thread(target=deliver, args=(uid_wh, oid), daemon=True).start()
                        return _json({"ok":True,"msg":"order delivered"}), 200

                return _json({"ok":False,"msg":"no match"}), 200
            except Exception as e:
                logger.error(f"[WEBHOOK] error: {e}")
                return _json({"ok":False,"error":str(e)}), 200

        @_wapp.route("/webhook/health")
        def _health():
            return _json({"ok":True,"pending_deps":sum(1 for d in deposits.values() if d.get("status")=="pending")}), 200

        def _run_webhook():
            _wapp.run(host="0.0.0.0", port=8080, debug=False, use_reloader=False)

        threading.Thread(target=_run_webhook, daemon=True).start()
        logger.info("⚡ Webhook server: http://0.0.0.0:8080/webhook/khpay")
        logger.info("💡 ដាក់ URL នេះក្នុង KHPay Dashboard ដើម្បីទទួល confirm ភ្លាម!")
    except ImportError:
        logger.warning("⚠️ Flask not installed — webhook disabled\n   pip install flask flask-cors --break-system-packages")
    except Exception as e:
        logger.warning(f"⚠️ Webhook error: {e}")

    logger.info("🚀 Kairozen Shop v120 started! PID=%s", os.getpid())

    _init_khqr()   # v120: init KHQR client ត្រឹមត្រូវ — បន្ទាប់ function define

    # ── Background threads ──
    threading.Thread(target=stock_alert_loop, daemon=True).start()
    logger.info("🔔 Stock alert loop started (threshold ≤ %d)", STOCK_ALERT_MIN)

    threading.Thread(target=auto_promo_loop, daemon=True).start()
    logger.info("📢 AI Auto-Promo loop started (interval=%ds = %d min)", PROMO_INTERVAL_SEC, PROMO_INTERVAL_SEC // 60)

    threading.Thread(target=daily_summary_loop, daemon=True).start()
    logger.info("🌙 Daily summary loop started (sends at 8PM)")

    try:
        bot.infinity_polling(skip_pending=True, timeout=30, long_polling_timeout=20)
    finally:
        fcntl.flock(lock_fp, fcntl.LOCK_UN)
        lock_fp.close()
        try: os.remove(LOCK_FILE)
        except Exception: pass
