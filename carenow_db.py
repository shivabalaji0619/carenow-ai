"""
CareNow AI — MongoDB Backend Layer
Handles: Users/Auth, Patient Profiles, Emergency History, Hospital Logs
"""

import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone

from pymongo import MongoClient, DESCENDING, ASCENDING
from pymongo.errors import DuplicateKeyError, ConnectionFailure

# ── Connection ────────────────────────────────────────────────────
MONGO_URI = os.environ.get("MONGO_URI", "mongodb://localhost:27017/")
DB_NAME   = os.environ.get("MONGO_DB", "carenow_ai")

_client: MongoClient | None = None

def get_db():
    """Return the MongoDB database, creating the client once."""
    global _client
    if _client is None:
        _client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
    return _client[DB_NAME]


def ping_db() -> bool:
    """Return True if MongoDB is reachable."""
    try:
        get_db().command("ping")
        return True
    except ConnectionFailure:
        return False


# ── Index bootstrap (call once at startup) ────────────────────────
def ensure_indexes():
    db = get_db()
    # users
    db.users.create_index("username", unique=True)
    db.users.create_index("email", unique=True)
    # sessions
    db.sessions.create_index("token", unique=True)
    db.sessions.create_index("expires_at", expireAfterSeconds=0)   # TTL index
    # emergency history
    db.emergency_history.create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
    db.emergency_history.create_index("severity")
    # hospital logs
    db.hospital_logs.create_index([("user_id", ASCENDING), ("searched_at", DESCENDING)])
    # patient profiles — one per user
    db.patient_profiles.create_index("user_id", unique=True)


# ════════════════════════════════════════════════════════════════════
#  AUTH — Users & Sessions
# ════════════════════════════════════════════════════════════════════

_SECRET = os.environ.get("CARENOW_SECRET", "carenow-dev-secret-change-in-prod")


def _hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    h    = hmac.new(_SECRET.encode(), (salt + password).encode(), hashlib.sha256).hexdigest()
    return f"{salt}:{h}"


def _verify_password(password: str, stored: str) -> bool:
    try:
        salt, h = stored.split(":", 1)
        expected = hmac.new(_SECRET.encode(), (salt + password).encode(), hashlib.sha256).hexdigest()
        return hmac.compare_digest(h, expected)
    except Exception:
        return False


def register_user(username: str, password: str, email: str = "") -> dict:
    """
    Create a new user.
    Returns: {"ok": True, "user_id": str} | {"ok": False, "error": str}
    """
    db = get_db()
    try:
        result = db.users.insert_one({
            "username":      username.strip().lower(),
            "email":         email.strip().lower(),
            "password_hash": _hash_password(password),
            "created_at":    datetime.now(timezone.utc),
            "last_login":    None,
            "is_active":     True,
        })
        return {"ok": True, "user_id": str(result.inserted_id)}
    except DuplicateKeyError:
        return {"ok": False, "error": "Username or email already exists."}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def login_user(username: str, password: str) -> dict:
    """
    Authenticate user, create session token.
    Returns: {"ok": True, "token": str, "user_id": str, "username": str}
           | {"ok": False, "error": str}
    """
    db   = get_db()
    user = db.users.find_one({"username": username.strip().lower()})
    if not user or not _verify_password(password, user["password_hash"]):
        return {"ok": False, "error": "Invalid username or password."}
    if not user.get("is_active", True):
        return {"ok": False, "error": "Account is deactivated."}

    token      = secrets.token_urlsafe(48)
    expires_at = datetime.now(timezone.utc) + timedelta(days=7)
    db.sessions.insert_one({
        "token":      token,
        "user_id":    str(user["_id"]),
        "username":   user["username"],
        "created_at": datetime.now(timezone.utc),
        "expires_at": expires_at,
    })
    db.users.update_one({"_id": user["_id"]}, {"$set": {"last_login": datetime.now(timezone.utc)}})
    return {"ok": True, "token": token, "user_id": str(user["_id"]), "username": user["username"]}


def validate_session(token: str) -> dict | None:
    """Return session doc if valid, else None."""
    if not token:
        return None
    db  = get_db()
    doc = db.sessions.find_one({"token": token})
    if not doc:
        return None
    if doc["expires_at"].replace(tzinfo=timezone.utc) < datetime.now(timezone.utc):
        db.sessions.delete_one({"token": token})
        return None
    return doc


def logout_user(token: str):
    """Invalidate a session token."""
    get_db().sessions.delete_one({"token": token})


def change_password(user_id: str, old_password: str, new_password: str) -> dict:
    from bson import ObjectId
    db   = get_db()
    user = db.users.find_one({"_id": ObjectId(user_id)})
    if not user or not _verify_password(old_password, user["password_hash"]):
        return {"ok": False, "error": "Current password is incorrect."}
    db.users.update_one(
        {"_id": ObjectId(user_id)},
        {"$set": {"password_hash": _hash_password(new_password)}}
    )
    return {"ok": True}


# ════════════════════════════════════════════════════════════════════
#  PATIENT PROFILES
# ════════════════════════════════════════════════════════════════════

def save_patient_profile(user_id: str, profile: dict) -> dict:
    """
    Upsert patient profile for a user.
    profile keys: age, blood_group, allergies, conditions, emergency_contact
    """
    db = get_db()
    profile["updated_at"] = datetime.now(timezone.utc)
    result = db.patient_profiles.update_one(
        {"user_id": user_id},
        {"$set": {**profile, "user_id": user_id},
         "$setOnInsert": {"created_at": datetime.now(timezone.utc)}},
        upsert=True
    )
    return {"ok": True, "upserted": result.upserted_id is not None}


def get_patient_profile(user_id: str) -> dict | None:
    doc = get_db().patient_profiles.find_one({"user_id": user_id}, {"_id": 0})
    return doc


# ════════════════════════════════════════════════════════════════════
#  EMERGENCY ANALYSIS HISTORY
# ════════════════════════════════════════════════════════════════════

def save_emergency_record(
    user_id:    str,
    input_text: str,
    ai_result:  str,
    severity:   str,
    language:   str,
    age:        int,
    blood_group: str,
    allergies:  str,
    conditions: str,
    lat:        float | None = None,
    lon:        float | None = None,
    city:       str = "",
) -> str:
    """
    Save one emergency analysis. Returns inserted document id as string.
    """
    db     = get_db()
    result = db.emergency_history.insert_one({
        "user_id":    user_id,
        "created_at": datetime.now(timezone.utc),
        "input_text": input_text,
        "ai_result":  ai_result,
        "severity":   severity,
        "language":   language,
        "patient_snapshot": {
            "age":        age,
            "blood_group": blood_group,
            "allergies":  allergies,
            "conditions": conditions,
        },
        "location": {
            "lat":  lat,
            "lon":  lon,
            "city": city,
        },
    })
    return str(result.inserted_id)


def get_emergency_history(user_id: str, limit: int = 50, severity_filter: str | None = None) -> list[dict]:
    """Fetch recent emergency records for a user."""
    db    = get_db()
    query = {"user_id": user_id}
    if severity_filter and severity_filter != "ALL":
        query["severity"] = severity_filter

    cursor = (
        db.emergency_history
        .find(query, {"_id": 1, "created_at": 1, "severity": 1,
                      "input_text": 1, "ai_result": 1, "language": 1,
                      "patient_snapshot": 1, "location": 1})
        .sort("created_at", DESCENDING)
        .limit(limit)
    )
    records = []
    for doc in cursor:
        doc["_id"] = str(doc["_id"])
        records.append(doc)
    return records


def delete_emergency_record(record_id: str, user_id: str) -> bool:
    """Delete a record (only if it belongs to this user)."""
    from bson import ObjectId
    result = get_db().emergency_history.delete_one(
        {"_id": ObjectId(record_id), "user_id": user_id}
    )
    return result.deleted_count > 0


def get_severity_stats(user_id: str) -> dict:
    """Return counts per severity level for a user."""
    db = get_db()
    pipeline = [
        {"$match": {"user_id": user_id}},
        {"$group": {"_id": "$severity", "count": {"$sum": 1}}},
    ]
    stats = {"LOW": 0, "MEDIUM": 0, "HIGH": 0, "CRITICAL": 0, "total": 0}
    for row in db.emergency_history.aggregate(pipeline):
        key = row["_id"]
        if key in stats:
            stats[key]     = row["count"]
            stats["total"] += row["count"]
    return stats


# ════════════════════════════════════════════════════════════════════
#  HOSPITAL SEARCH LOGS
# ════════════════════════════════════════════════════════════════════

def log_hospital_search(
    user_id:      str,
    search_type:  str,          # "gps" | "city"
    query:        str,
    lat:          float | None,
    lon:          float | None,
    results_count: int,
    severity_context: str = "",
) -> str:
    db     = get_db()
    result = db.hospital_logs.insert_one({
        "user_id":          user_id,
        "searched_at":      datetime.now(timezone.utc),
        "search_type":      search_type,
        "query":            query,
        "lat":              lat,
        "lon":              lon,
        "results_count":    results_count,
        "severity_context": severity_context,
    })
    return str(result.inserted_id)


def get_hospital_search_logs(user_id: str, limit: int = 20) -> list[dict]:
    cursor = (
        get_db().hospital_logs
        .find({"user_id": user_id}, {"_id": 0})
        .sort("searched_at", DESCENDING)
        .limit(limit)
    )
    return list(cursor)


# ════════════════════════════════════════════════════════════════════
#  ANALYTICS (admin-style aggregates)
# ════════════════════════════════════════════════════════════════════

def get_global_stats() -> dict:
    """Platform-wide summary."""
    db = get_db()
    pipeline = [
        {"$group": {"_id": "$severity", "count": {"$sum": 1}}},
    ]
    counts = {"LOW": 0, "MEDIUM": 0, "HIGH": 0, "CRITICAL": 0}
    for row in db.emergency_history.aggregate(pipeline):
        if row["_id"] in counts:
            counts[row["_id"]] = row["count"]

    return {
        "total_users":      db.users.count_documents({}),
        "total_analyses":   db.emergency_history.count_documents({}),
        "total_searches":   db.hospital_logs.count_documents({}),
        "severity_counts":  counts,
    }