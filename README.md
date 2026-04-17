# 🏪 Padmani Stores — Inventory Management System

A private, multi-shop stock management system built for **Padmani Stores** using Django. Supports two shops — **Rang Sagar** (Paints & Distemper) and **Unnati** (Hardware & Fittings) — with real-time Google Sheets sync, Google OAuth login, and role-based access control.

---

## ✨ Features

- 🔐 **Google Sign-In only** — no username/password, no self-registration
- 🏪 **Multi-shop** — Rang Sagar & Unnati, each isolated from the other
- 👥 **Role-based access** — Admin sees both shops; shop users see only their own
- 📦 **Inventory management** — Add, edit, buy stock, sell stock, delete products
- 📊 **Google Sheets sync** — Every stock change auto-updates the linked Google Sheet
- 🤖 **AI quick entry** — Type `add 10 bucket distemper` → press Enter → done
- 💰 **Total stock value** — Dashboard shows real-time value of current inventory
- 🌙 **Dark mode UI** — Premium glassmorphism design throughout

---

## 🏬 Shops

| Shop | Category | User |
|------|----------|------|
| 🎨 Rang Sagar | Wall Paints, Distemper, Primer | `vrajp1600@gmail.com` |
| 🔧 Unnati | Hardware, Fittings, Plumbing & Tools | `vrajp2500@gmail.com` |

**Admin** (`vrajp2800@gmail.com`) has full access to both shops.

---

## 🛠️ Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Django 6.0, Python 3.14 |
| Database | PostgreSQL |
| Auth | Google OAuth 2.0 via `django-allauth` |
| Sheets Sync | Google Sheets API + Service Account |
| Frontend | Vanilla HTML/CSS/JS, dark mode |
| Environment | `python-decouple` (.env) |

---

## 🚀 Getting Started

### Prerequisites
- Python 3.10+
- PostgreSQL installed and running
- Google Cloud Project with OAuth credentials

### 1. Clone & Install

```bash
git clone https://github.com/VrajPatel2618/IMS.git
cd IMS
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
```

### 2. Configure `.env`

Create a `.env` file in the project root:

```env
# Django
SECRET_KEY=your-secret-key-here
DEBUG=True

# PostgreSQL
DB_NAME=padmani_db
DB_USER=postgres
DB_PASSWORD=your-postgres-password
DB_HOST=localhost
DB_PORT=5432

# Google OAuth
GOOGLE_CLIENT_ID=your-client-id.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=GOCSPX-your-secret

# Authorized Emails
ADMIN_EMAIL=your-admin@gmail.com
RANG_SAGAR_EMAIL=rangsagar-user@gmail.com
UNNATI_EMAIL=unnati-user@gmail.com

# Google Sheets
GOOGLE_SERVICE_ACCOUNT_FILE=service_account.json
GOOGLE_SHEET_ID_RANG_SAGAR=your-rang-sagar-sheet-id
GOOGLE_SHEET_ID_UNNATI=your-unnati-sheet-id
```

### 3. Set Up PostgreSQL

```sql
CREATE DATABASE padmani_db;
```

### 4. Run Migrations & Seed Data

```bash
python manage.py migrate
python manage.py seed_data          # Creates shops & categories
python manage.py setup_google_auth  # Configures Google OAuth in DB
```

### 5. Start the Server

```bash
python manage.py runserver
# or double-click START_SERVER.bat
```

Open **http://127.0.0.1:8000/**

---

## 🔐 Google Cloud Setup

### OAuth (for Login)
1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create project → Enable **Google Sheets API** + **Google Drive API**
3. OAuth Consent Screen → External → add 3 email test users
4. Credentials → OAuth Client ID → Web App
5. Redirect URI: `http://127.0.0.1:8000/accounts/google/login/callback/`
6. Copy **Client ID** + **Secret** → paste in `.env`

### Service Account (for Sheets Sync)
1. Credentials → Service Account → create `padmani-sheets`
2. Keys tab → Add Key → JSON → download → rename to `service_account.json`
3. Move to project root
4. Share both Google Sheets with the service account email as **Editor**

---

## 📁 Project Structure

```
Padmani Stores/
├── core/
│   ├── models.py              # Shop, Product, UserProfile, Category
│   ├── views.py               # All views (dashboard, inventory, AI commands)
│   ├── adapter.py             # Google OAuth whitelist adapter
│   ├── sheets_handler.py      # Google Sheets sync logic
│   ├── templatetags/
│   │   └── custom_filters.py  # split, mul, currency filters
│   └── management/commands/
│       ├── seed_data.py       # Seeds shops & categories
│       └── setup_google_auth.py
├── templates/
│   ├── base.html              # Dark mode base layout
│   ├── core/                  # Dashboard, inventory, product forms
│   ├── account/               # Custom allauth login/logout pages
│   └── socialaccount/         # Custom Google OAuth pages
├── static/css/main.css        # Global dark theme stylesheet
├── padmani_stores/settings.py
├── service_account.json       # Google service account (not committed)
├── .env                       # Environment variables (not committed)
└── requirements.txt
```

---

## 🔄 Daily Workflow

```
1. Open http://127.0.0.1:8000/
2. Select shop → Sign in with Google
3. View dashboard (stock value, recent items)
4. Got delivery?  → Buy Stock → enter qty received
5. Made a sale?   → Sell Stock → enter qty sold
6. Google Sheet updates automatically ✅
7. Click "Open Spreadsheet ↗" to view full report
```

---

## 🔒 Security

- Login restricted to 3 whitelisted Gmail accounts only
- `django-axes` brute-force protection on login
- Role-based access — shop users cannot access other shop's data
- Service account credentials stored outside version control
- `.env` and `service_account.json` excluded via `.gitignore`

---

## 📝 License

Private project — Padmani Stores internal use only.
