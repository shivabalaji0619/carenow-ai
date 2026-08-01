# CareNow AI v3.0 — MongoDB Backend Setup Guide

## 📁 File Structure
```
your-project/
├── svm.py                 ← Main app entrypoint
├── carenow_db.py          ← MongoDB database layer
├── carenow_authui.py      ← Auth & dashboard UI components
├── requirements.txt       ← Python dependencies
├── vasiso.env             ← Your API keys (create this)
└── README.md
```

---

## 1️⃣  Install Dependencies

```bash
pip install -r requirements.txt
```

---

## 2️⃣  MongoDB Setup

### Option A — Local MongoDB (Development)
```bash
# Install MongoDB Community Edition
# https://www.mongodb.com/docs/manual/installation/

# Start MongoDB
mongod --dbpath /data/db

# Default URI (already set in carenow_db.py):
MONGO_URI = "mongodb://localhost:27017/"
```

### Option B — MongoDB Atlas (Free Cloud, Recommended for Production)
```
1. Go to https://cloud.mongodb.com
2. Create a free M0 cluster
3. Get your connection string:
   mongodb+srv://<user>:<password>@cluster0.xxxxx.mongodb.net/

4. Add to vasiso.env:
   MONGO_URI=mongodb+srv://youruser:yourpass@cluster0.xxxxx.mongodb.net/
```

---

## 3️⃣  Create vasiso.env

Create `vasiso.env` in the same folder as `svm.py`:

```env
GROQ_API_KEY=gsk_your_groq_key_here
MONGO_URI=mongodb://localhost:27017/
MONGO_DB=carenow_ai
CARENOW_SECRET=your-random-secret-string-here
```

**Or use environment variables:**
```bash
export GROQ_API_KEY=gsk_...
export MONGO_URI=mongodb://localhost:27017/
export MONGO_DB=carenow_ai
export CARENOW_SECRET=change-me-in-production
```

**Windows PowerShell:**
```powershell
$env:GROQ_API_KEY = "gsk_your_key_here"
$env:MONGO_URI = "mongodb://localhost:27017/"
$env:MONGO_DB = "carenow_ai"
$env:CARENOW_SECRET = "change-me-in-production"
streamlit run svm.py
```

---

## 4️⃣  Run the App

```bash
streamlit run svm.py
```

---

## 🗄️ MongoDB Collections

| Collection           | Purpose                          | Key Fields |
|----------------------|----------------------------------|------------|
| `users`              | Accounts & auth                  | username, email, password_hash |
| `sessions`           | Login tokens (auto-expire 7 days)| token, user_id, expires_at |
| `patient_profiles`   | Medical profile per user         | age, blood_group, allergies, conditions |
| `emergency_history`  | All AI analyses                  | severity, ai_result, language, location |
| `hospital_logs`      | Hospital search history          | search_type, query, results_count |

---

## 🔐 Features Added

### Authentication
- Register / Login with hashed passwords (HMAC-SHA256 + salt)
- Session tokens with 7-day TTL (auto-deleted by MongoDB TTL index)
- Change password from profile page

### Patient Profiles
- Persistent profile (age, blood group, allergies, conditions, emergency contact)
- Auto-loads into sidebar when logged in

### Emergency History
- Every analysis saved to MongoDB when logged in
- Filter by severity, download, delete records
- Full patient snapshot & GPS location stored

### Hospital Search Logs
- GPS and city searches logged with result count & location
- View full search history with Maps links

### Analytics Dashboard
- Personal severity breakdown with bar chart
- Platform-wide stats (total users, analyses, searches)
- Recent activity feed

---

## 🔄 How It Works (No Extra Server)

Everything runs inside Streamlit. The `carenow_db.py` module connects
directly to MongoDB using `pymongo`. No FastAPI, no Flask needed.

```
Browser → Streamlit → carenow_db.py → MongoDB
```

---

## 🛡️ Security Notes

1. Change `CARENOW_SECRET` to a long random string in production
2. Use MongoDB Atlas with TLS for production
3. Enable MongoDB authentication (username/password) for local installs
4. Never commit `vasiso.env` to git — add it to `.gitignore`

```gitignore
vasiso.env
.streamlit/secrets.toml
```

---

## 🐛 Troubleshooting

**MongoDB connection fails:**
- Local: Is `mongod` running? `ps aux | grep mongod`
- Atlas: Check IP whitelist in Atlas → Network Access → Add `0.0.0.0/0`

**pymongo not found:**
```bash
pip install pymongo dnspython
```

**Sessions not expiring:**
MongoDB TTL indexes run every 60 seconds — small delay is normal.

**Profile not loading in sidebar:**
Make sure you are signed in AND MongoDB is connected (green dot in sidebar).