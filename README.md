# 🛍️ Kairozen Store Bot

Telegram Shop Bot សម្រាប់លក់ digital goods ដោយស្វ័យប្រវត្តិ  
**Wallet · KHQR Auto-Pay · Auto-Deliver · AI Support · Multi-Language**

---

## ✨ Features

- 💳 **Wallet System** — user deposit ហើយ top-up balance
- 🏦 **KHQR / Bakong** — generate QR ហើយ confirm payment ស្វ័យប្រវត្តិ
- 📦 **Auto-Deliver** — ផ្ញើ stock ភ្លាមមាន payment
- 🤖 **AI Chat** — Groq (LLaMA 3.3) ជំនួយ 24/7
- 🎁 **Free Drop** — ចែករំលែក free accounts
- 🔗 **Referral System** — bonus $0.25 ពេល refer friend
- 🌐 **3 Languages** — 🇰🇭 ខ្មែរ / 🇬🇧 English / 🇨🇳 中文
- 📊 **Admin Panel** — manage products, stock, orders, stats
- ⚡ **Webhook** — KHPay callback រហ័ស
- 🔔 **Stock Alert** — notify admin ពេល stock ទាប

---

## 🚀 Setup

### 1. Clone & Install

```bash
git clone https://github.com/your-username/kairozen-store.git
cd kairozen-store
pip install -r requirements.txt --break-system-packages
```

### 2. Config Environment

```bash
cp .env.example .env
# Edit .env ហើយ fill credentials ខ្លួនឯង
```

### 3. Run

```bash
python bot.py
```

---

## ⚙️ Environment Variables

| Variable | Description |
|----------|-------------|
| `TELEGRAM_TOKEN` | Bot token ពី @BotFather |
| `ADMIN_ID` | Telegram User ID របស់ admin |
| `BAKONG_TOKEN` | RBK Token ពី bakongrelay.com |
| `BANK_ACCOUNT` | Bakong account (e.g. `yourname@bkrt`) |
| `MERCHANT_NAME` | ឈ្មោះ shop |
| `MERCHANT_CITY` | ទីក្រុង (e.g. `Phnom Penh`) |
| `CHANNEL_ID` | Telegram Channel ID |
| `CHANNEL_USERNAME` | Channel username (e.g. `@your_channel`) |
| `GROQ_API_KEY` | Groq API key ពី console.groq.com |

---

## 📁 Data Files (auto-created)

| File | Description |
|------|-------------|
| `shop_products.json` | Products & plans |
| `shop_stock.json` | Digital goods stock |
| `shop_orders.json` | Order history |
| `shop_wallets.json` | User balances |
| `shop_users.json` | User profiles |
| `shop_deposits.json` | Pending deposits |

> ⚠️ Files ទាំងនេះ auto-generate ពេល run ដំបូង — **ដាក់ .gitignore** ដើម្បីការពារ data

---

## 🛡️ Security

- **មិន** hardcode credentials ក្នុង code
- **មិន** commit `.env` file ទៅ Git
- Tokens ទាំងអស់ load ពី environment variables
- Data files (`.json`) excluded ពី Git

---

## 📱 Compatible

- ✅ Pydroid 3 (Android)
- ✅ Termux (Android)
- ✅ Linux / VPS
- Python 3.10+

---

## 💬 Support

Telegram: [@smos_sne1](https://t.me/smos_sne1)
