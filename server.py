"""
Furry Friend - Pet Care AI Chatbot Server (Python 3.15 Standard Library)
Provides SQLite persistence, Vet-Reviewed Knowledge Base RAG, Red-Flag Detection,
Structured Symptom Triage, Photo-Based Checks, Multi-Provider LLM Integration
(Gemini, OpenAI, Anthropic, Ollama, + Built-in Clinical Engine), and PWA hosting.
"""

from __future__ import annotations

import base64
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
import difflib
import gzip
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import hashlib
import hmac
import io
import json
import math
import mimetypes
import os
import re
import secrets
import socket
import sqlite3
import struct
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from urllib.parse import parse_qs, urlparse
import xml.etree.ElementTree as ET

try:
    from PIL import Image, ImageFilter, ImageStat
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

from knowledge_base import (
    EMERGENCY_DIRECTORY,
    POST_VISIT_PROTOCOLS,
    SPECIES_CATALOG,
    TOXIC_SUBSTANCES,
    TRAINING_PLANS,
    VACCINE_PARASITE_TEMPLATES,
    VET_KNOWLEDGE_ARTICLES,
    compute_nutrition_guidance,
    detect_red_flags,
    retrieve_relevant_articles,
)

CONSENT_VERSION = "2026-v1"
SERVER_BOOT_ID = secrets.token_hex(6)
_STATIC_CACHE: dict[str, tuple[int, int, bytes, bytes]] = {}
_STATIC_CACHE_LOCK = threading.Lock()
_LAN_URLS_CACHE: dict[int, list[str]] = {}
_DB_DIR_CREATED = False
_TOXIN_INDEX: list[tuple[dict, set[str], str]] = [
    (
        item,
        set(item["species"]),
        " ".join([item["name"], " ".join(item["aliases"]), item["mechanism"], item["symptoms"]]).lower(),
    )
    for item in TOXIC_SUBSTANCES
]

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
DB_PATH = os.environ.get("FURRY_FRIEND_DB") or os.path.join(BASE_DIR, "furry_friend.db")
DB_LOCK = threading.Lock()
_POLLINATIONS_LOCK = threading.Lock()
_POLLINATIONS_NEXT_OK = 0.0
_LLM7_NEXT_OK = 0.0


def now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def get_lan_urls(port: int) -> list[str]:
    """Return accessible localhost and LAN IPv4 URLs (cached per port)."""
    cached = _LAN_URLS_CACHE.get(port)
    if cached is not None:
        return cached
    urls = [f"http://127.0.0.1:{port}"]
    seen = {"127.0.0.1"}
    try:
        # Discover primary outbound interface IP without sending network packets
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        if ip and ip not in seen and not ip.startswith("127."):
            seen.add(ip)
            urls.append(f"http://{ip}:{port}")
    except Exception:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip and ip not in seen and not ip.startswith("127."):
                seen.add(ip)
                urls.append(f"http://{ip}:{port}")
    except Exception:
        pass
    _LAN_URLS_CACHE[port] = urls
    return urls


def analyze_uploaded_image(image_data_url: str, body_area: str = "") -> dict | None:
    """
    Analyze uploaded pet photo bytes for resolution, exposure, sharpness,
    and center-ROI color cues (erythema/redness, warm yellow discharge, dark debris).
    Uses Pillow when installed, with pure-Python header fallback for portability.
    """
    if not image_data_url or not image_data_url.startswith("data:") or ";base64," not in image_data_url:
        return None
    try:
        _, b64_part = image_data_url.split(";base64,", 1)
        raw = base64.b64decode(b64_part)
    except Exception:
        return None

    size_kb = round(len(raw) / 1024.0, 1)
    width, height = 0, 0
    brightness = None
    sharpness = None
    visual_notes = []
    quality_tips = []

    if HAS_PIL:
        try:
            img = Image.open(io.BytesIO(raw)).convert("RGB")
            width, height = img.size
            gray = img.convert("L")
            stat_l = ImageStat.Stat(gray)
            brightness = round(stat_l.mean[0], 1)

            edges = gray.filter(ImageFilter.FIND_EDGES)
            sharpness = round(ImageStat.Stat(edges).stddev[0], 1)

            # Inspect central region of interest (middle 50%) for visual color telemetry
            cw, ch = max(1, width // 4), max(1, height // 4)
            roi = img.crop((cw, ch, max(cw + 1, width - cw), max(ch + 1, height - ch)))
            r_m, g_m, b_m = ImageStat.Stat(roi).mean
            if r_m > g_m * 1.28 and r_m > b_m * 1.28 and r_m > 95:
                visual_notes.append("Noticeable pink/red color prominence detected in the focal area (may reflect irritation, inflammation, or vascular warmth—confirm in person).")
            elif r_m > 125 and g_m > 110 and b_m < g_m * 0.78 and r_m <= g_m * 1.28:
                visual_notes.append("Warm yellow/amber tones detected in center ROI (worth checking for crusting, wax, or exudate).")
            elif (r_m + g_m + b_m) / 3.0 < 60:
                visual_notes.append("Dark pigments/shadows dominate the center focal region (could be dark coat, debris, or low lighting).")
        except Exception:
            pass
    else:
        # Pure-Python PNG dimension fallback for zero-dependency portability
        if raw[:8] == b"\x89PNG\r\n\x1a\n" and len(raw) >= 24:
            width, height = struct.unpack(">II", raw[16:24])

    if width and height and (width < 280 or height < 280):
        quality_tips.append("Resolution is low; move slightly closer and capture at higher detail if safe.")
    if brightness is not None:
        if brightness < 52:
            quality_tips.append("Photo appears quite dark—retake in bright natural daylight without harsh flash.")
        elif brightness > 228:
            quality_tips.append("Photo is slightly overexposed—avoid direct flash glare to preserve skin/eye detail.")
    if sharpness is not None and sharpness < 7.5:
        quality_tips.append("Image looks slightly soft/blurry—tap to focus on the affected area before snapping.")

    quality_label = "Clear & Well-Lit"
    if quality_tips:
        quality_label = "Usable (Lighting/Focus Tip Available)"

    return {
        "body_area": (body_area or "general").lower(),
        "width": width,
        "height": height,
        "size_kb": size_kb,
        "brightness": brightness,
        "sharpness": sharpness,
        "quality_label": quality_label,
        "quality_tips": quality_tips,
        "visual_notes": visual_notes,
    }


def get_conn() -> sqlite3.Connection:
    global _DB_DIR_CREATED
    if not _DB_DIR_CREATED:
        os.makedirs(os.path.dirname(os.path.abspath(DB_PATH)), exist_ok=True)
        _DB_DIR_CREATED = True
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA temp_store=MEMORY;")
    conn.execute("PRAGMA busy_timeout=5000;")
    return conn


def init_db() -> None:
    with DB_LOCK:
        conn = get_conn()
        cur = conn.cursor()
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS pets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                species TEXT NOT NULL,
                breed TEXT NOT NULL,
                age_years REAL DEFAULT 2.0,
                age_stage TEXT DEFAULT 'adult',
                weight_kg REAL DEFAULT 10.0,
                allergies TEXT DEFAULT '',
                conditions TEXT DEFAULT '',
                medications TEXT DEFAULT '',
                food TEXT DEFAULT '',
                activity_level TEXT DEFAULT 'Moderate',
                lifestyle TEXT DEFAULT 'Indoor / Neighborhood walks',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS chat_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pet_id INTEGER NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                urgency TEXT DEFAULT '',
                sources_json TEXT DEFAULT '[]',
                red_flags_json TEXT DEFAULT '[]',
                body_area TEXT DEFAULT '',
                has_image INTEGER DEFAULT 0,
                image_preview TEXT DEFAULT '',
                feedback TEXT DEFAULT '',
                urgency_reason TEXT DEFAULT '',
                follow_ups_json TEXT DEFAULT '[]',
                engine_used TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS health_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pet_id INTEGER NOT NULL,
                record_type TEXT NOT NULL,
                title TEXT NOT NULL,
                record_date TEXT NOT NULL,
                weight_kg REAL,
                notes TEXT DEFAULT '',
                attachment_name TEXT DEFAULT '',
                attachment_data TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS reminders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pet_id INTEGER NOT NULL,
                reminder_type TEXT NOT NULL,
                title TEXT NOT NULL,
                dosage TEXT DEFAULT '',
                frequency TEXT NOT NULL,
                next_due TEXT NOT NULL,
                refills_left INTEGER DEFAULT 2,
                status TEXT DEFAULT 'active',
                last_taken TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS habit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pet_id INTEGER NOT NULL,
                category TEXT NOT NULL,
                summary TEXT NOT NULL,
                mood TEXT DEFAULT 'Calm',
                stool_quality TEXT DEFAULT 'Normal',
                appetite_score TEXT DEFAULT 'Normal',
                reaction_notes TEXT DEFAULT '',
                logged_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS behavior_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pet_id INTEGER NOT NULL,
                entry_type TEXT NOT NULL,
                title TEXT NOT NULL,
                trigger_text TEXT DEFAULT '',
                outcome TEXT DEFAULT '',
                triage_result TEXT DEFAULT '',
                logged_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS vet_handoffs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pet_id INTEGER NOT NULL,
                urgency TEXT NOT NULL,
                reason TEXT NOT NULL,
                summary_text TEXT NOT NULL,
                status TEXT DEFAULT 'Queued for Veterinarian',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS consent_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                version TEXT NOT NULL,
                accepted_at TEXT NOT NULL,
                user_agent TEXT DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS households (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                invite_code TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL UNIQUE,
                display_name TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                household_id INTEGER NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                expires_at TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS insurance_policies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pet_id INTEGER NOT NULL UNIQUE,
                provider TEXT NOT NULL,
                policy_number TEXT DEFAULT '',
                monthly_premium REAL DEFAULT 0,
                annual_deductible REAL DEFAULT 0,
                coverage_pct INTEGER DEFAULT 80,
                renewal_date TEXT DEFAULT '',
                emergency_phone TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pet_id INTEGER NOT NULL,
                category TEXT NOT NULL,
                title TEXT NOT NULL,
                amount REAL NOT NULL,
                expense_date TEXT NOT NULL,
                reimbursed REAL DEFAULT 0,
                claim_status TEXT DEFAULT 'Not Claimed',
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );
            """
        )

        # Safely migrate older databases lacking feedback, urgency_reason, follow_ups_json, engine_used, or household_id columns
        chat_cols = {row[1] for row in cur.execute("PRAGMA table_info(chat_messages)").fetchall()}
        if "feedback" not in chat_cols:
            cur.execute("ALTER TABLE chat_messages ADD COLUMN feedback TEXT DEFAULT ''")
        if "urgency_reason" not in chat_cols:
            cur.execute("ALTER TABLE chat_messages ADD COLUMN urgency_reason TEXT DEFAULT ''")
        if "follow_ups_json" not in chat_cols:
            cur.execute("ALTER TABLE chat_messages ADD COLUMN follow_ups_json TEXT DEFAULT '[]'")
        if "engine_used" not in chat_cols:
            cur.execute("ALTER TABLE chat_messages ADD COLUMN engine_used TEXT DEFAULT ''")
        pet_cols = {row[1] for row in cur.execute("PRAGMA table_info(pets)").fetchall()}
        if "household_id" not in pet_cols:
            cur.execute("ALTER TABLE pets ADD COLUMN household_id INTEGER")

        # Enable WAL + indexes for fast pet-scoped reads and prune expired sessions
        cur.executescript(
            """
            PRAGMA journal_mode=WAL;
            PRAGMA synchronous=NORMAL;
            CREATE INDEX IF NOT EXISTS idx_pets_household ON pets(household_id);
            CREATE INDEX IF NOT EXISTS idx_chat_pet ON chat_messages(pet_id, id);
            CREATE INDEX IF NOT EXISTS idx_records_pet ON health_records(pet_id, record_date DESC, id DESC);
            CREATE INDEX IF NOT EXISTS idx_reminders_pet ON reminders(pet_id, id DESC);
            CREATE INDEX IF NOT EXISTS idx_habits_pet ON habit_logs(pet_id, id DESC);
            CREATE INDEX IF NOT EXISTS idx_behaviors_pet ON behavior_logs(pet_id, id DESC);
            CREATE INDEX IF NOT EXISTS idx_handoffs_pet ON vet_handoffs(pet_id, id DESC);
            CREATE INDEX IF NOT EXISTS idx_expenses_pet ON expenses(pet_id, expense_date DESC, id DESC);
            CREATE INDEX IF NOT EXISTS idx_sessions_exp ON sessions(expires_at);
            """
        )
        cur.execute("DELETE FROM sessions WHERE expires_at <= ?", (datetime.utcnow().isoformat(),))

        # Seed default settings if empty
        defaults = {
            "llm_provider": "internet_ai",
            "llm_model": "gemini-2.5-flash",
            "llm_api_key": "",
            "ollama_url": "http://localhost:11434/api/chat",
            "internet_search_enabled": "true",
            "privacy_personalization": "true",
            "privacy_photo_retention": "true",
            "privacy_vet_sharing": "true",
            "privacy_clinic_name": "Furry Friend Partner Veterinary Network",
        }
        for k, v in defaults.items():
            cur.execute("INSERT OR IGNORE INTO app_settings (key, value) VALUES (?, ?)", (k, v))

        # One-time upgrade of older default 'builtin' installs (with no custom key) to active Internet AI + Research
        migrated = cur.execute("SELECT value FROM app_settings WHERE key = 'internet_ai_migrated'").fetchone()
        if not migrated:
            prov_row = cur.execute("SELECT value FROM app_settings WHERE key = 'llm_provider'").fetchone()
            key_row = cur.execute("SELECT value FROM app_settings WHERE key = 'llm_api_key'").fetchone()
            if prov_row and prov_row[0] == "builtin" and (not key_row or not key_row[0]):
                cur.execute("UPDATE app_settings SET value = 'internet_ai' WHERE key = 'llm_provider'")
            cur.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('internet_ai_migrated', 'true')")

        # Seed two starter pets if database is fresh
        count = cur.execute("SELECT COUNT(*) FROM pets").fetchone()[0]
        if count == 0:
            today = datetime.now()
            cur.execute(
                """
                INSERT INTO pets (name, species, breed, age_years, age_stage, weight_kg, allergies, conditions, medications, food, activity_level, lifestyle, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "Sunny",
                    "dog",
                    "golden_retriever",
                    3.5,
                    "adult",
                    29.4,
                    "Chicken protein (mild ear itch)",
                    "Seasonal pollen sensitivity",
                    "Apoquel 16mg (as needed), Simparica Trio monthly",
                    "Salmon & Sweet Potato Kibble (3.5 cups/day)",
                    "High",
                    "Daily park runs & weekend lake swims",
                    now_iso(),
                ),
            )
            sunny_id = cur.lastrowid

            cur.execute(
                """
                INSERT INTO pets (name, species, breed, age_years, age_stage, weight_kg, allergies, conditions, medications, food, activity_level, lifestyle, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "Mochi",
                    "cat",
                    "ragdoll",
                    2.0,
                    "adult",
                    5.2,
                    "None known",
                    "Mild hairballs",
                    "Monthly Revolution Plus",
                    "Indoor Hairball Control Wet + Dry Mix",
                    "Low-Moderate",
                    "Strictly indoor apartment cat",
                    now_iso(),
                ),
            )
            mochi_id = cur.lastrowid

            # Sample health records & weight history for Sunny
            for idx, (days_ago, wt) in enumerate([(90, 28.6), (60, 29.0), (30, 29.2), (2, 29.4)]):
                dt = (today - timedelta(days=days_ago)).strftime("%Y-%m-%d")
                cur.execute(
                    """
                    INSERT INTO health_records (pet_id, record_type, title, record_date, weight_kg, notes, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        sunny_id,
                        "Weight Check" if idx < 3 else "Vaccination Certificate",
                        "Routine Weight Log" if idx < 3 else "Annual DHPP + Rabies Booster Certificate",
                        dt,
                        wt,
                        "Healthy body condition score 5/9." if idx < 3 else "No post-vaccine swelling observed; cleared for swimming.",
                        now_iso(),
                    ),
                )

            cur.execute(
                """
                INSERT INTO health_records (pet_id, record_type, title, record_date, weight_kg, notes, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    mochi_id,
                    "Lab Report",
                    "Annual Feline Wellness Blood Panel",
                    (today - timedelta(days=14)).strftime("%Y-%m-%d"),
                    5.2,
                    "Kidney values (BUN/Creatinine/SDMA) all within normal reference intervals.",
                    now_iso(),
                ),
            )

            # Sample medication & vaccine reminders
            cur.execute(
                """
                INSERT INTO reminders (pet_id, reminder_type, title, dosage, frequency, next_due, refills_left, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'active', ?)
                """,
                (
                    sunny_id,
                    "Medication",
                    "Simparica Trio (Heartworm/Flea/Tick)",
                    "1 chewable (22–44 kg)",
                    "Monthly",
                    (today + timedelta(days=3)).strftime("%Y-%m-%d"),
                    2,
                    now_iso(),
                ),
            )
            cur.execute(
                """
                INSERT INTO reminders (pet_id, reminder_type, title, dosage, frequency, next_due, refills_left, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'active', ?)
                """,
                (
                    sunny_id,
                    "Medication",
                    "Apoquel Allergy Tablet",
                    "16 mg once daily during high pollen",
                    "Daily",
                    today.strftime("%Y-%m-%d"),
                    1,
                    now_iso(),
                ),
            )
            cur.execute(
                """
                INSERT INTO reminders (pet_id, reminder_type, title, dosage, frequency, next_due, refills_left, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'active', ?)
                """,
                (
                    mochi_id,
                    "Parasite Prevention",
                    "Revolution Plus Topical",
                    "1 tube (2.6–5 kg)",
                    "Monthly",
                    (today + timedelta(days=5)).strftime("%Y-%m-%d"),
                    3,
                    now_iso(),
                ),
            )

            # Sample habit & behavior logs
            cur.execute(
                """
                INSERT INTO habit_logs (pet_id, category, summary, mood, stool_quality, appetite_score, reaction_notes, logged_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sunny_id,
                    "Meals & Digestion",
                    "Ate full salmon breakfast eagerly; 45-min fetch session.",
                    "Playful & Bright",
                    "Firm / Normal",
                    "Eager (100%)",
                    "Slight paw licking after tall grass walk; wiped paws.",
                    (today - timedelta(days=1)).strftime("%Y-%m-%d 09:15"),
                ),
            )
            cur.execute(
                """
                INSERT INTO behavior_logs (pet_id, entry_type, title, trigger_text, outcome, triage_result, logged_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sunny_id,
                    "Training Progress",
                    "Recall practice on 10m long line",
                    "Squirrels near park edge",
                    "Returned on first whistle 4/5 times with freeze-dried salmon reward.",
                    "Normal training progression",
                    (today - timedelta(days=2)).strftime("%Y-%m-%d 17:30"),
                ),
            )

            # Sample welcome personalized chat message
            cur.execute(
                """
                INSERT INTO chat_messages (pet_id, role, content, urgency, sources_json, red_flags_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sunny_id,
                    "assistant",
                    "Hi! I'm **Furry Friend**, your personalized AI pet care assistant. I already have **Sunny's** Golden Retriever profile loaded (3.5 yrs, 29.4 kg, chicken sensitivity, seasonal pollen allergy, and Apoquel/Simparica Trio schedule).\n\nYou can ask me about symptoms, upload a photo of skin/ears/eyes/paws/teeth/stool, start a **Structured Symptom Triage**, or request a **Human Vet Handoff** anytime.\n\n*Disclaimer: I provide general educational veterinary guidance and cannot diagnose or prescribe.*",
                    "Monitor",
                    json.dumps([
                        {"source_type": "Clinic Policy", "source_title": "Furry Friend Medical Disclaimer & Safety Standard"},
                        {"source_type": "Vet-Reviewed Article", "source_title": "AAHA / WSAVA Acute Symptom Triage Consensus"}
                    ]),
                    "[]",
                    now_iso(),
                ),
            )

        conn.commit()
        conn.close()


def get_settings_dict(conn: sqlite3.Connection) -> dict:
    rows = conn.execute("SELECT key, value FROM app_settings").fetchall()
    return {r["key"]: r["value"] for r in rows}


def _hash_password(password: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200_000)
    return f"pbkdf2$200000${salt.hex()}${dk.hex()}"


def _verify_password(password: str, stored: str) -> bool:
    try:
        scheme, iters_s, salt_hex, dk_hex = stored.split("$", 3)
        if scheme != "pbkdf2":
            return False
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(iters_s))
        return hmac.compare_digest(dk.hex(), dk_hex)
    except Exception:
        return False


def _generate_invite_code(conn: sqlite3.Connection) -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    for _ in range(12):
        code = "FF-" + "".join(secrets.choice(alphabet) for _ in range(6))
        if not conn.execute("SELECT 1 FROM households WHERE invite_code = ?", (code,)).fetchone():
            return code
    return "FF-" + secrets.token_hex(3).upper()


def pet_in_scope(conn: sqlite3.Connection, pet_id: int, household_id: int | None) -> bool:
    if household_id is None:
        row = conn.execute("SELECT 1 FROM pets WHERE id = ? AND household_id IS NULL", (pet_id,)).fetchone()
    else:
        row = conn.execute("SELECT 1 FROM pets WHERE id = ? AND household_id = ?", (pet_id, household_id)).fetchone()
    return row is not None


def _copy_guest_pets_to_household(conn: sqlite3.Connection, target_hid: int) -> int:
    guest_pets = [dict(r) for r in conn.execute("SELECT * FROM pets WHERE household_id IS NULL ORDER BY id ASC").fetchall()]
    cur = conn.cursor()
    copied = 0
    for gp in guest_pets:
        old_pid = gp["id"]
        cur.execute(
            """
            INSERT INTO pets (name, species, breed, age_years, age_stage, weight_kg, allergies, conditions, medications, food, activity_level, lifestyle, household_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                gp["name"], gp["species"], gp["breed"], gp["age_years"], gp["age_stage"], gp["weight_kg"],
                gp["allergies"], gp["conditions"], gp["medications"], gp["food"], gp["activity_level"], gp["lifestyle"],
                target_hid, gp["created_at"],
            ),
        )
        new_pid = cur.lastrowid
        copied += 1
        for m in conn.execute("SELECT * FROM chat_messages WHERE pet_id = ?", (old_pid,)).fetchall():
            cur.execute(
                """
                INSERT INTO chat_messages (pet_id, role, content, urgency, urgency_reason, sources_json, red_flags_json, body_area, has_image, image_preview, feedback, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (new_pid, m["role"], m["content"], m["urgency"], m["urgency_reason"], m["sources_json"], m["red_flags_json"], m["body_area"], m["has_image"], m["image_preview"], m["feedback"], m["created_at"]),
            )
        for rec in conn.execute("SELECT * FROM health_records WHERE pet_id = ?", (old_pid,)).fetchall():
            cur.execute(
                """
                INSERT INTO health_records (pet_id, record_type, title, record_date, weight_kg, notes, attachment_name, attachment_data, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (new_pid, rec["record_type"], rec["title"], rec["record_date"], rec["weight_kg"], rec["notes"], rec["attachment_name"], rec["attachment_data"], rec["created_at"]),
            )
        for rem in conn.execute("SELECT * FROM reminders WHERE pet_id = ?", (old_pid,)).fetchall():
            cur.execute(
                """
                INSERT INTO reminders (pet_id, reminder_type, title, dosage, frequency, next_due, refills_left, status, last_taken, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (new_pid, rem["reminder_type"], rem["title"], rem["dosage"], rem["frequency"], rem["next_due"], rem["refills_left"], rem["status"], rem["last_taken"], rem["created_at"]),
            )
        for hab in conn.execute("SELECT * FROM habit_logs WHERE pet_id = ?", (old_pid,)).fetchall():
            cur.execute(
                """
                INSERT INTO habit_logs (pet_id, category, summary, mood, stool_quality, appetite_score, reaction_notes, logged_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (new_pid, hab["category"], hab["summary"], hab["mood"], hab["stool_quality"], hab["appetite_score"], hab["reaction_notes"], hab["logged_at"]),
            )
        for beh in conn.execute("SELECT * FROM behavior_logs WHERE pet_id = ?", (old_pid,)).fetchall():
            cur.execute(
                """
                INSERT INTO behavior_logs (pet_id, entry_type, title, trigger_text, outcome, triage_result, logged_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (new_pid, beh["entry_type"], beh["title"], beh["trigger_text"], beh["outcome"], beh["triage_result"], beh["logged_at"]),
            )
    return copied


def get_pet_context(conn: sqlite3.Connection, pet_id: int) -> dict | None:
    pet_row = conn.execute("SELECT * FROM pets WHERE id = ?", (pet_id,)).fetchone()
    if not pet_row:
        return None
    pet = dict(pet_row)
    habits = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM habit_logs WHERE pet_id = ? ORDER BY id DESC LIMIT 6", (pet_id,)
        ).fetchall()
    ]
    behaviors = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM behavior_logs WHERE pet_id = ? ORDER BY id DESC LIMIT 5", (pet_id,)
        ).fetchall()
    ]
    records = [
        dict(r)
        for r in conn.execute(
            "SELECT id, record_type, title, record_date, weight_kg, notes FROM health_records WHERE pet_id = ? ORDER BY id DESC LIMIT 6",
            (pet_id,),
        ).fetchall()
    ]
    reminders = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM reminders WHERE pet_id = ? AND status = 'active' ORDER BY id DESC LIMIT 6",
            (pet_id,),
        ).fetchall()
    ]
    history = [
        dict(r)
        for r in conn.execute(
            "SELECT role, content, urgency, created_at FROM chat_messages WHERE pet_id = ? ORDER BY id DESC LIMIT 8",
            (pet_id,),
        ).fetchall()
    ]
    history.reverse()

    species_info = SPECIES_CATALOG.get(pet["species"], {})
    breed_info = next(
        (b for b in species_info.get("breeds", []) if b["id"] == pet["breed"]),
        {"name": pet["breed"], "energy": "Moderate", "grooming": "Standard", "size": "Standard", "watchouts": ""},
    )
    return {
        "pet": pet,
        "species_info": species_info,
        "breed_info": breed_info,
        "habits": habits,
        "behaviors": behaviors,
        "records": records,
        "reminders": reminders,
        "history": history,
    }


_QUERY_STOPWORDS = {
    "a", "about", "after", "all", "almost", "also", "am", "an", "and", "any", "are", "around",
    "as", "at", "be", "because", "been", "before", "being", "but", "by", "can", "could",
    "did", "do", "does", "doing", "done", "each", "for", "from", "get", "getting", "give",
    "giving", "go", "going", "got", "had", "has", "have", "having", "he", "her", "here", "hers",
    "him", "his", "how", "i", "if", "in", "into", "is", "it", "its", "just", "keep", "like",
    "make", "many", "may", "me", "might", "more", "most", "much", "must", "my", "need", "no",
    "not", "now", "of", "often", "on", "once", "one", "only", "or", "other", "our", "out",
    "over", "own", "pet", "pets", "please", "really", "right", "safe", "said", "same", "see",
    "she", "should", "so", "some", "sometimes", "still", "such", "take", "tell", "than", "that",
    "the", "their", "them", "then", "there", "these", "they", "thing", "think", "this", "those",
    "to", "too", "try", "use", "using", "very", "want", "was", "way", "we", "were", "what",
    "when", "where", "which", "while", "who", "why", "will", "with", "would", "you", "your",
}


def _extract_topic_words(query: str, pet_name: str = "") -> list[str]:
    """Return meaningful topic words from user question, stripping pet name and conversational filler."""
    q_clean = re.sub(r"[^a-zA-Z0-9\s\-]", " ", (query or "")).lower()
    pet_parts = set(re.findall(r"[a-z0-9]+", (pet_name or "").lower()))
    tokens = []
    seen = set()
    for w in q_clean.split():
        w_stripped = w.strip("-")
        if not w_stripped or len(w_stripped) < 2:
            continue
        if w_stripped in _QUERY_STOPWORDS or w_stripped in pet_parts:
            continue
        if w_stripped not in seen:
            seen.add(w_stripped)
            tokens.append(w_stripped)
    return tokens


def _fetch_wikipedia_research(topic_terms: str, species_label: str, headers: dict) -> list[dict]:
    """Search Wikipedia for animal/veterinary pages and fetch full plain-text sections on top hit."""
    results = []
    if not topic_terms:
        return results
    species_word = (species_label or "").split("(")[0].strip()
    search_q = f"{topic_terms} {species_word}" if species_word.lower() not in topic_terms.lower() else topic_terms
    try:
        s_url = (
            f"https://en.wikipedia.org/w/api.php?action=query&list=search"
            f"&srsearch={urllib.parse.quote(search_q[:140])}&srlimit=5&format=json"
        )
        with urllib.request.urlopen(urllib.request.Request(s_url, headers=headers), timeout=3.5) as r:
            hits = json.loads(r.read().decode("utf-8")).get("query", {}).get("search", [])
        if not hits and species_word.lower() in search_q.lower():
            # Retry without species qualifier if too narrow
            s_url2 = (
                f"https://en.wikipedia.org/w/api.php?action=query&list=search"
                f"&srsearch={urllib.parse.quote(topic_terms[:140])}&srlimit=4&format=json"
            )
            with urllib.request.urlopen(urllib.request.Request(s_url2, headers=headers), timeout=3.0) as r:
                hits = json.loads(r.read().decode("utf-8")).get("query", {}).get("search", [])
        if not hits:
            return results

        vet_hints = ("dog", "cat", "canine", "feline", "rabbit", "bird", "avian", "fish", "reptile", "veterinary", "animal", "pet", "toxic", "poison", "disease", "syndrome", "virus", "infection", "health")
        bad_hints = ("(film)", "(song)", "(album)", "(band)", "(novel)", "disambiguation", "(tv series)", "fictional", "character", "alice", "disney", "cartoon", "anime", "video game", "comic")

        def score_hit(idx_hit):
            idx, h = idx_hit
            title_l = (h.get("title") or "").lower()
            snip_l = re.sub(r"<[^>]+>", " ", h.get("snippet") or "").lower()
            sc = 10 - idx * 2
            if any(b in title_l for b in bad_hints):
                sc -= 15
            sc += sum(2 for k in vet_hints if k in title_l or k in snip_l)
            if species_word.lower() in title_l or species_word.lower() in snip_l:
                sc += 3
            return sc

        ranked = [h for _, h in sorted(enumerate(hits), key=score_hit, reverse=True)]
        top_title = ranked[0]["title"]

        # Fetch full multi-section plain text (up to 3800 chars) on best page
        f_url = (
            f"https://en.wikipedia.org/w/api.php?action=query&titles={urllib.parse.quote(top_title)}"
            f"&prop=extracts|info&explaintext=1&exchars=3800&inprop=url&format=json"
        )
        with urllib.request.urlopen(urllib.request.Request(f_url, headers=headers), timeout=3.5) as r1:
            pages = list((json.loads(r1.read().decode("utf-8")).get("query") or {}).get("pages", {}).values())
        for p in pages:
            extract = (p.get("extract") or "").strip()
            if extract and len(extract) > 50:
                clean_full = re.sub(r"\s+", " ", extract)
                results.append({
                    "source_type": "Live Web Source",
                    "source_title": p.get("title", top_title),
                    "url": p.get("fullurl", ""),
                    "summary": clean_full[:460],
                    "full_text": clean_full,
                })

        # Fetch intro on secondary match if available
        if len(ranked) > 1:
            second_title = ranked[1]["title"]
            f_url2 = (
                f"https://en.wikipedia.org/w/api.php?action=query&titles={urllib.parse.quote(second_title)}"
                f"&prop=extracts|info&exintro=1&explaintext=1&exchars=750&inprop=url&format=json"
            )
            with urllib.request.urlopen(urllib.request.Request(f_url2, headers=headers), timeout=3.0) as r2:
                pages2 = list((json.loads(r2.read().decode("utf-8")).get("query") or {}).get("pages", {}).values())
            for p in pages2:
                extract = (p.get("extract") or "").strip()
                if extract and len(extract) > 50:
                    clean_ext = re.sub(r"\s+", " ", extract)
                    results.append({
                        "source_type": "Live Web Source",
                        "source_title": p.get("title", second_title),
                        "url": p.get("fullurl", ""),
                        "summary": clean_ext[:420],
                        "full_text": clean_ext,
                    })
    except Exception:
        pass
    return results


def _fetch_pubmed_research(topic_terms: str, species_label: str, headers: dict) -> list[dict]:
    """Fetch peer-reviewed veterinary abstracts via NCBI PubMed esearch + efetch XML."""
    results = []
    if not topic_terms:
        return results
    species_word = (species_label or "").split("(")[0].strip()
    try:
        pm_q = urllib.parse.quote(f"{topic_terms[:95]} {species_word} veterinary")
        esearch = f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=pubmed&retmode=json&retmax=2&sort=relevance&term={pm_q}"
        with urllib.request.urlopen(urllib.request.Request(esearch, headers=headers), timeout=3.5) as r1:
            id_list = json.loads(r1.read().decode("utf-8")).get("esearchresult", {}).get("idlist", [])
        if not id_list:
            # Broader search without 'veterinary'
            pm_q2 = urllib.parse.quote(f"{topic_terms[:95]} {species_word}")
            esearch2 = f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=pubmed&retmode=json&retmax=2&sort=relevance&term={pm_q2}"
            with urllib.request.urlopen(urllib.request.Request(esearch2, headers=headers), timeout=3.0) as r1b:
                id_list = json.loads(r1b.read().decode("utf-8")).get("esearchresult", {}).get("idlist", [])
        if not id_list:
            return results

        ids_csv = ",".join(id_list[:2])
        efetch = f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&id={ids_csv}&retmode=xml"
        with urllib.request.urlopen(urllib.request.Request(efetch, headers=headers), timeout=4.0) as r2:
            xml_bytes = r2.read()

        root = ET.fromstring(xml_bytes)
        for art in root.findall(".//PubmedArticle"):
            pmid = (art.findtext(".//MedlineCitation/PMID") or "").strip()
            title = "".join(art.find(".//ArticleTitle").itertext()).strip().rstrip(".") if art.find(".//ArticleTitle") is not None else ""
            journal = (art.findtext(".//Journal/ISOAbbreviation") or art.findtext(".//Journal/Title") or "PubMed").strip()
            year = (art.findtext(".//JournalIssue/PubDate/Year") or "").strip()
            abs_parts = []
            for abs_el in art.findall(".//Abstract/AbstractText"):
                txt = "".join(abs_el.itertext()).strip()
                if txt:
                    lbl = abs_el.attrib.get("Label", "")
                    abs_parts.append(f"{lbl}: {txt}" if lbl else txt)
            abstract_full = re.sub(r"\s+", " ", " ".join(abs_parts)).strip()
            if title:
                summary_txt = abstract_full[:460] if abstract_full else f"Peer-reviewed paper in {journal} ({year}): {title}."
                results.append({
                    "source_type": "Peer-Reviewed Literature",
                    "source_title": f"{title[:88]} ({journal} {year})".strip(),
                    "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/" if pmid else "https://pubmed.ncbi.nlm.nih.gov/",
                    "summary": summary_txt,
                    "full_text": f"{title}. {abstract_full}".strip(),
                })
    except Exception:
        pass
    return results


def _fetch_openfda_vet(topic_tokens: list[str], species_label: str, headers: dict) -> list[dict]:
    """Query OpenFDA Animal & Veterinary adverse event database for medication/treatment queries."""
    med_kws = {
        "apoquel", "oclacitinib", "simparica", "bravecto", "nexgard", "heartgard", "interceptor",
        "benadryl", "diphenhydramine", "rimadyl", "carprofen", "metacam", "meloxicam", "gabapentin",
        "prednisone", "prednisolone", "amoxicillin", "clavamox", "metronidazole", "trazodone",
        "cerenia", "maropitant", "cytopoint", "insulin", "flea", "tick", "heartworm", "vaccine",
        "antibiotic", "medication", "medicine", "drug", "nsaid", "ibuprofen", "acetaminophen", "xylitol",
    }
    matched_terms = [t for t in topic_tokens if t in med_kws]
    if not matched_terms:
        return []
    term = matched_terms[0]
    species_word = (species_label or "").split("(")[0].strip()
    try:
        q_param = urllib.parse.quote(f'"{term}"')
        url = f"https://api.fda.gov/animalandveterinary/event.json?search={q_param}&limit=3"
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=3.5) as r:
            data = json.loads(r.read().decode("utf-8"))
        recs = data.get("results", [])
        if not recs:
            return []
        reactions = []
        drugs = []
        target_sp = []
        for rec in recs:
            sp_val = (rec.get("animal") or {}).get("species")
            if sp_val and sp_val not in target_sp:
                target_sp.append(sp_val)
            for rx in (rec.get("reaction") or [])[:3]:
                pt = rx.get("veddra_term_name")
                if pt and pt not in reactions:
                    reactions.append(pt)
            for dr in (rec.get("drug") or [])[:2]:
                for ai in (dr.get("active_ingredients") or []):
                    nm = ai.get("name")
                    if nm and nm not in drugs:
                        drugs.append(nm)
        if reactions or drugs:
            sp_txt = ", ".join(target_sp[:3]) or species_word
            dr_txt = ", ".join(drugs[:3]) or term.title()
            rx_txt = ", ".join(reactions[:5]) or "variable reactions reported"
            summary = (
                f"OpenFDA Animal & Veterinary reports involving {dr_txt} (species noted: {sp_txt}) "
                f"commonly document monitoring for: {rx_txt}."
            )
            return [{
                "source_type": "FDA Veterinary Safety Data",
                "source_title": f"OpenFDA Animal & Veterinary Report ({term.title()})",
                "url": "https://open.fda.gov/apis/animalandveterinary/event/",
                "summary": summary,
                "full_text": summary,
            }]
    except Exception:
        pass
    return []


def search_web_context(query: str, species_label: str, breed_name: str = "", pet_name: str = "") -> list[dict]:
    """
    Parallel multi-source live internet research (Wikipedia full article extracts,
    NCBI PubMed peer-reviewed XML abstracts, and OpenFDA Animal & Veterinary data).
    Timeout-guarded so offline/sandboxed environments degrade gracefully.
    """
    tokens = _extract_topic_words(query, pet_name)
    if not tokens:
        q_fallback = re.sub(r"[^a-zA-Z0-9\s\-]", " ", (query or "")).strip()
        if not q_fallback:
            return []
        topic_terms = q_fallback
    else:
        topic_terms = " ".join(tokens[:10])

    headers = {"User-Agent": "FurryFriendPetCare/2.0 (https://github.com/mithanbj/furry-friend)"}
    clinical_kws = (
        "parvo", "virus", "disease", "infection", "cancer", "diabet", "kidney", "renal", "arthritis",
        "seizure", "stasis", "vaccine", "symptom", "treatment", "tumor", "bladder", "swim", "vomit",
        "diarrhea", "toxic", "poison", "xylitol", "grape", "chocolate", "itch", "ear", "skin",
        "eye", "cough", "allerg", "parasite", "worm", "flea", "tick", "feather", "scale", "shell",
        "limp", "pain", "bite", "nutrition", "diet", "hay", "pellet", "health", "fever", "uti",
    )
    run_pubmed = any(k in topic_terms for k in clinical_kws)

    wiki_res, pubmed_res, fda_res = [], [], []
    with ThreadPoolExecutor(max_workers=3) as pool:
        f_wiki = pool.submit(_fetch_wikipedia_research, topic_terms, species_label, headers)
        f_pub = pool.submit(_fetch_pubmed_research, topic_terms, species_label, headers) if run_pubmed else None
        f_fda = pool.submit(_fetch_openfda_vet, tokens, species_label, headers)
        try:
            wiki_res = f_wiki.result(timeout=5.5)
        except Exception:
            wiki_res = []
        if f_pub:
            try:
                pubmed_res = f_pub.result(timeout=5.5)
            except Exception:
                pubmed_res = []
        try:
            fda_res = f_fda.result(timeout=4.5)
        except Exception:
            fda_res = []

    combined = [*wiki_res[:2], *pubmed_res[:2], *fda_res[:1]]
    return combined[:4]


def extract_relevant_findings(query: str, species_label: str, pet_name: str, web_results: list[dict], limit: int = 3) -> list[dict]:
    """
    Score and extract the most relevant factual sentences from live researched texts
    so answers directly address the user's exact question in plain English.
    """
    if not web_results:
        return []
    q_tokens = set(_extract_topic_words(query, pet_name))
    sp_word = (species_label or "").split("(")[0].strip().lower()
    if sp_word:
        q_tokens.add(sp_word)

    vet_bonus = {"dog", "dogs", "cat", "cats", "pet", "pets", "animal", "animals", "veterinary", "toxic", "toxicity", "poison", "symptom", "symptoms", "treatment", "prevent", "cause", "causes", "fatal", "safe", "dangerous", "emergency", "dose"}
    candidates = []
    seen_norm = set()

    for idx, wr in enumerate(web_results):
        text = wr.get("full_text") or wr.get("summary") or ""
        # Strip wiki section markers like == Toxicity in dogs == into sentence boundary
        text = re.sub(r"\s*={2,}\s*([^=]+?)\s*={2,}\s*", r". \1: ", text)
        raw_sents = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", text)
        for s_idx, sent in enumerate(raw_sents):
            s = sent.strip()
            if len(s) < 42 or len(s) > 420:
                continue
            s_low = s.lower()
            if any(bad in s_low for bad in ("isbn ", "doi:", "pmid:", "retrieved ", "archived from", "external links", "further reading", "see also")):
                continue
            norm = re.sub(r"[^a-z0-9]+", "", s_low)[:60]
            if norm in seen_norm:
                continue
            seen_norm.add(norm)
            s_words = set(re.findall(r"[a-z0-9]+", s_low))
            overlap = len(q_tokens & s_words)
            v_hits = len(vet_bonus & s_words)
            score = overlap * 3.0 + v_hits * 1.2 - idx * 0.4 - (0.3 if s_idx > 14 else 0.0)
            if sp_word and sp_word in s_words:
                score += 2.5
            if score >= 2.0 or (s_idx <= 1 and len(q_tokens & s_words) >= 1):
                candidates.append((score, idx, s_idx, {
                    "sentence": s,
                    "source_title": wr.get("source_title", "Live Web Reference"),
                    "source_type": wr.get("source_type", "Live Web Source"),
                    "url": wr.get("url", ""),
                }))

    candidates.sort(key=lambda x: (-x[0], x[1], x[2]))
    return [c[3] for c in candidates[:limit]]


def evaluate_profile_advisories(ctx: dict, personalize: bool = True) -> dict:
    """
    Analyze the active pet's full profile (species, breed, age_stage, weight, diet,
    allergies, conditions, medications, recent habits, reminders) to surface critical
    clinical or husbandry alerts for both external LLMs and the built-in engine.
    """
    pet = ctx["pet"]
    species = pet["species"]
    species_label = ctx["species_info"].get("label", species)
    food_l = (pet.get("food") or "").lower()
    allergies = (pet.get("allergies") or "").strip()
    conditions = (pet.get("conditions") or "").strip()
    medications = (pet.get("medications") or "").strip()

    diet_alert = ""
    weight_val = float(pet.get("weight_kg") or 0)
    weight_bounds = {
        "rabbit": (0.7, 7.5),
        "cat": (1.8, 10.5),
        "bird": (0.012, 2.2),
        "small_mammal": (0.02, 2.8),
        "fish": (0.001, 2.5),
        "dog": (0.8, 95.0),
        "reptile": (0.01, 35.0),
    }
    weight_alert = ""
    if personalize and weight_val > 0 and species in weight_bounds:
        lo, hi = weight_bounds[species]
        if weight_val > hi * 1.15 or (weight_val < lo * 0.5 and pet.get("age_stage") == "adult"):
            weight_alert = (
                f"**Weight Check:** {pet['name']} is logged at **{weight_val} kg** (typical {species_label} range is {lo}–{hi} kg)—double-check kg vs lbs in Pet Profile."
            )

    if personalize and food_l:
        is_herbivore = species == "rabbit" or pet.get("breed") in ("guinea_pig", "chinchilla")
        if is_herbivore and any(bad in food_l for bad in ("dog", "cat", "meat", "chicken", "beef", "kibble", "fish")):
            diet_alert = (
                f"**Important Diet Fix:** {pet['name']} is a strict herbivore ({species_label}), "
                f"but diet lists *{pet['food']}*. Replace with 80%+ grass hay (Timothy/Orchard), plain hay pellets, and safe leafy greens."
            )
        elif species == "cat" and any(bad in food_l for bad in ("dog food", "dog kibble")):
            diet_alert = (
                f"**Important Diet Fix:** {pet['name']} is a Cat (obligate carnivore), "
                f"but diet lists *{pet['food']}*. Switch to complete cat food with taurine and feline vitamins."
            )
        elif species == "dog" and any(bad in food_l for bad in ("cat food", "cat kibble")):
            diet_alert = (
                f"**Diet Note:** Logged diet mentions *{pet['food']}*—cat food is too rich in fat/protein for dogs and can upset digestion."
            )
        elif species == "fish" and any(bad in food_l for bad in ("dog", "cat", "bread", "milk")):
            diet_alert = (
                f"**Tank Diet Note:** *{pet['food']}* pollutes aquarium water; use species-specific fish flakes/pellets."
            )

    due_reminder = ""
    if personalize and ctx.get("reminders"):
        r0 = ctx["reminders"][0]
        due_reminder = f"{r0['title']} ({r0.get('dosage') or r0['frequency']}, due {r0['next_due']})"

    latest_habit = ""
    if personalize and ctx.get("habits"):
        h0 = ctx["habits"][0]
        rx = f"; reaction: {h0['reaction_notes']}" if h0.get("reaction_notes") else ""
        latest_habit = f"[{h0['logged_at']}] {h0['summary']} (Appetite: {h0['appetite_score']}, Stool: {h0['stool_quality']}{rx})"

    return {
        "diet_alert": diet_alert,
        "weight_alert": weight_alert,
        "allergies": allergies if personalize else "",
        "conditions": conditions if personalize else "",
        "medications": medications if personalize else "",
        "due_reminder": due_reminder,
        "latest_habit": latest_habit,
    }


def _needs_silent_web_lookup(message: str) -> bool:
    """Only perform silent Wikipedia/PubMed lookup for specific external disease/drug topics."""
    q = (message or "").lower()
    if len(q.split()) <= 2 and any(g in q for g in ("hi", "hello", "hey", "help", "thanks", "ok")):
        return False
    built_in_handled = (
        "portion", "how much food", "calorie", "kcal", "what can i feed", "what should i feed",
        "what to feed", "what to give", "what i can", "can i give", "can my", "diet",
        "ibuprofen", "advil", "tylenol", "acetaminophen", "benadryl", "temperature", "fever",
        "how much water", "hydration", "vaccine", "spay", "neuter", "surgery", "stitches",
    )
    if any(b in q for b in built_in_handled):
        return False
    specific_ext = (
        "parvo", "distemper", "rabies", "ringworm", "mange", "giardia", "coccidia", "heartworm",
        "swim bladder", "ich", "fin rot", "dropsy", "cuniculi", "ecuniculi", "stasis",
        "kennel cough", "panleukopenia", "fip", "felv", "fiv", "diabetes", "cushing", "addison",
        "pancreatitis", "kidney", "renal", "arthritis", "hip dysplasia", "luxating patella",
        "bloat", "gdv", "pyometra", "seizure", "epilepsy", "cataract", "cherry eye",
        "apoquel", "simparica", "bravecto", "nexgard", "metronidazole", "gabapentin", "rimadyl",
        "carprofen", "meloxicam", "metacam", "prednisone", "amoxicillin", "clavamox", "trazodone",
    )
    return any(s in q for s in specific_ext)


def build_system_prompt(
    ctx: dict,
    articles: list[dict],
    red_flags: list[dict],
    personalize: bool,
    body_area: str = "",
    image_analysis: dict | None = None,
    web_results: list[dict] | None = None,
    web_findings: list[dict] | None = None,
) -> str:
    pet = ctx["pet"]
    breed_info = ctx["breed_info"]
    species_info = ctx["species_info"]
    species_label = species_info.get("label", pet["species"])
    stage_note = species_info.get("life_stages", {}).get(pet.get("age_stage", "adult"), "")
    advisories = evaluate_profile_advisories(ctx, personalize)

    lines = [
        "You are Furry Friend, a warm, clinically accurate AI pet care chatbot.",
        "CONCISE SUMMARY FORMAT (STRICT — Keep entire reply under ~100 words so it scans in 5 seconds):",
        "1. First line: **Likely Causes:** 1 crisp sentence tailored directly to the user's pet by name, species, age, and weight.",
        "2. **What To Do At Home:** 2 short bullets (≤18 words each) factoring in allergies, conditions, and medications.",
        "3. **When To Call a Vet:** exact red-flag warning signs to escalate.",
        "4. One footer line: `Urgency: Monitor` (or `Soon` / `Now`).",
        "SAFETY & SCOPE RULES: Factor species biology FIRST (e.g. Rabbits = strict herbivores; Cats = obligate carnivores), NEVER give specific medication doses (mg, mL, tablets) without veterinary context—redirect to a vet or poison hotline, NEVER prescribe or diagnose, and politely redirect off-topic non-pet questions back to pet care.",
    ]

    if personalize:
        lines.append("\nACTIVE PET DOSSIER (Apply carefully to every answer):")
        lines.append(
            f"- Name: {pet['name']} | Species: {species_label} | Breed: {breed_info.get('name', pet['breed'])} | "
            f"Age: {pet['age_years']} yrs ({pet['age_stage']}) | Weight: {pet['weight_kg']} kg"
        )
        lines.append(f"- Allergies: {pet['allergies'] or 'None reported'}")
        lines.append(f"- Existing Conditions: {pet['conditions'] or 'None reported'}")
        lines.append(f"- Current Medications: {pet['medications'] or 'None reported'}")
        lines.append(f"- Diet / Food: {pet['food'] or 'Not specified'} | Activity: {pet['activity_level']} | Lifestyle: {pet['lifestyle']}")
        if advisories["diet_alert"]:
            lines.append(f"- CRITICAL DIET MISMATCH ALERT: {advisories['diet_alert']}")
        if advisories["weight_alert"]:
            lines.append(f"- WEIGHT SANITY NOTICE: {advisories['weight_alert']}")
        nut_info = compute_nutrition_guidance(
            pet["species"], pet["weight_kg"], pet["age_stage"], pet["activity_level"],
            pet.get("conditions", ""), pet.get("allergies", ""),
        )
        lines.append(f"- Computed Daily Feeding / Calorie Reference: {nut_info['summary']} (Include exact kcal target if diet/portion is asked)")
        if breed_info.get("watchouts"):
            lines.append(f"- Breed Predispositions: {breed_info['watchouts']}")
        if stage_note:
            lines.append(f"- Life-Stage Context: {stage_note}")
        if ctx["habits"]:
            lines.append("- Recent Habit & Symptom Logs:")
            for h in ctx["habits"][:4]:
                lines.append(f"  * [{h['logged_at']}] {h['category']}: {h['summary']} (Stool: {h['stool_quality']}, Mood: {h['mood']}, Reaction: {h['reaction_notes']})")
        if ctx["behaviors"]:
            lines.append("- Recent Behavior History:")
            for b in ctx["behaviors"][:3]:
                lines.append(f"  * [{b['logged_at']}] {b['title']} -> Trigger: {b['trigger_text']} | Outcome: {b['outcome']}")
        if ctx["reminders"]:
            lines.append("- Active Medication/Vaccine Reminders:")
            for r in ctx["reminders"][:4]:
                lines.append(f"  * {r['title']} ({r['dosage']}, {r['frequency']}, due {r['next_due']})")

    if body_area or image_analysis:
        area_str = (body_area or "general").upper()
        lines.append(f"\nPHOTO CHECK FOCUS AREA: {area_str}. Inspect visible signs (redness/erythema, swelling, discharge, symmetry, hair loss, crusting, tartar, stool consistency) and clarify photos cannot replace physical examination or cytology.")
        if image_analysis:
            lines.append(
                f"- Image Telemetry: {image_analysis['width']}x{image_analysis['height']}px ({image_analysis['size_kb']} KB), "
                f"Quality: {image_analysis['quality_label']}"
            )
            for vn in image_analysis.get("visual_notes", []):
                lines.append(f"- Visual ROI Cue: {vn}")

    if red_flags:
        lines.append("\nDETECTED RED FLAGS (CRITICAL): " + ", ".join(rf["category"] for rf in red_flags))

    lines.append("\nVET-REVIEWED KNOWLEDGE BASE CONTEXT (Use naturally in your advice):")
    for art in articles:
        lines.append(f"- {art['source_title']}: {art['summary']}")

    return "\n".join(lines)


def _call_pollinations_ai(system_prompt: str, history: list[dict], user_message: str) -> str | None:
    """
    Call Pollinations public LLM endpoint cleanly. Waits briefly if a very short cooldown (<10s)
    remains, otherwise respects the exact cooldown header/message without blocking the UI.
    """
    global _POLLINATIONS_NEXT_OK
    with _POLLINATIONS_LOCK:
        if time.time() < _POLLINATIONS_NEXT_OK:
            return None

    messages = [{"role": "system", "content": system_prompt[:2800]}]
    for h in history[-4:]:
        messages.append({"role": "user" if h["role"] == "user" else "assistant", "content": (h["content"] or "")[:600]})
    messages.append({"role": "user", "content": user_message})

    payload = {"messages": messages, "seed": int(time.time()) % 100000}
    req = urllib.request.Request(
        "https://text.pollinations.ai/",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "User-Agent": "FurryFriendPetCare/2.0 (https://github.com/mithanbj/furry-friend)",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=2.5) as resp:
            txt = resp.read().decode("utf-8", errors="replace").strip()
    except urllib.error.HTTPError as he:
        err_body = ""
        try:
            err_body = he.read().decode("utf-8", errors="replace").lower()
        except Exception:
            pass
        if he.code in (402, 429, 503):
            m = re.search(r"wait\s+(\d+)\s+second", err_body)
            wait_sec = float(m.group(1)) + 1.0 if m else 46.0
            with _POLLINATIONS_LOCK:
                _POLLINATIONS_NEXT_OK = time.time() + wait_sec
        return None
    except Exception:
        with _POLLINATIONS_LOCK:
            _POLLINATIONS_NEXT_OK = time.time() + 30.0
        return None

    if not txt or "free limit reached" in txt.lower():
        m = re.search(r"wait\s+(\d+)\s+second", txt.lower())
        wait_sec = float(m.group(1)) + 1.0 if m else 46.0
        with _POLLINATIONS_LOCK:
            _POLLINATIONS_NEXT_OK = time.time() + wait_sec
        return None

    # Strip promotional Pollinations footer if appended
    txt = re.split(r"\n+---\s*\n+\*\*Support Pollinations", txt, maxsplit=1)[0].strip()
    txt = re.split(r"\n+Powered by Pollinations", txt, maxsplit=1)[0].strip()
    return txt if len(txt) >= 50 else None


def allow_ui_llm_keys() -> bool:
    """Server-side API keys are enforced by default; UI key entry is opt-in via ALLOW_UI_LLM_KEYS=true."""
    return os.environ.get("ALLOW_UI_LLM_KEYS", "false").strip().lower() == "true"


def get_configured_env_providers() -> list[str]:
    providers = []
    if os.environ.get("GEMINI_API_KEY", "").strip():
        providers.append("gemini")
    if os.environ.get("GROQ_API_KEY", "").strip():
        providers.append("groq")
    if os.environ.get("OPENAI_API_KEY", "").strip():
        providers.append("openai")
    if os.environ.get("ANTHROPIC_API_KEY", "").strip():
        providers.append("anthropic")
    if os.environ.get("OPENROUTER_API_KEY", "").strip():
        providers.append("openrouter")
    if os.environ.get("LLM_API_KEY", "").strip():
        providers.append("openai_compatible")
    return providers


def call_external_llm(settings: dict, system_prompt: str, history: list[dict], user_message: str, image_data_url: str = "") -> tuple[str | None, str | None]:
    """Call configured LLM provider (Internet AI, Gemini, OpenAI, Anthropic, Ollama, or OpenAI-compatible). Returns (text, error)."""
    provider = settings.get("llm_provider", "internet_ai")
    model = settings.get("llm_model", "").strip()
    # Only accept a DB-stored UI key when explicitly permitted; otherwise read server environment variables only.
    api_key = settings.get("llm_api_key", "").strip() if allow_ui_llm_keys() else ""

    if not api_key:
        if provider == "gemini":
            api_key = os.environ.get("GEMINI_API_KEY", "")
        elif provider == "openai":
            api_key = os.environ.get("OPENAI_API_KEY", "")
        elif provider == "anthropic":
            api_key = os.environ.get("ANTHROPIC_API_KEY", "")
        elif provider == "openai_compatible":
            api_key = os.environ.get("LLM_API_KEY", "") or os.environ.get("GROQ_API_KEY", "")

    if provider == "builtin":
        return None, None

    if provider == "internet_ai":
        candidates = []
        # 1. If user saved an API key in LLM Settings while staying on Auto Free AI, auto-route by prefix
        if api_key:
            if api_key.startswith("AIza"):
                candidates.append({**settings, "llm_provider": "gemini", "llm_api_key": api_key})
            elif api_key.startswith("gsk_"):
                candidates.append({**settings, "llm_provider": "openai_compatible", "llm_api_key": api_key, "llm_model": "llama-3.3-70b-versatile", "ollama_url": "https://api.groq.com/openai/v1/chat/completions"})
            elif api_key.startswith("sk-ant-"):
                candidates.append({**settings, "llm_provider": "anthropic", "llm_api_key": api_key})
            elif api_key.startswith("sk-or-"):
                candidates.append({**settings, "llm_provider": "openai_compatible", "llm_api_key": api_key, "llm_model": "meta-llama/llama-3.3-70b-instruct:free", "ollama_url": "https://openrouter.ai/api/v1/chat/completions"})
            elif api_key.startswith("sk-"):
                candidates.append({**settings, "llm_provider": "openai", "llm_api_key": api_key})

        env_gem = os.environ.get("GEMINI_API_KEY", "")
        env_oai = os.environ.get("OPENAI_API_KEY", "")
        env_ant = os.environ.get("ANTHROPIC_API_KEY", "")
        env_groq = os.environ.get("GROQ_API_KEY", "")
        env_or = os.environ.get("OPENROUTER_API_KEY", "")
        if image_data_url:
            if env_gem:
                candidates.append({**settings, "llm_provider": "gemini", "llm_api_key": env_gem})
            if env_oai:
                candidates.append({**settings, "llm_provider": "openai", "llm_api_key": env_oai})
            if env_ant:
                candidates.append({**settings, "llm_provider": "anthropic", "llm_api_key": env_ant})
            for cand in candidates:
                txt, _ = call_external_llm(cand, system_prompt, history, user_message, image_data_url)
                if txt:
                    return txt, None
            return None, None
        else:
            if env_gem:
                candidates.append({**settings, "llm_provider": "gemini", "llm_api_key": env_gem})
            if env_groq:
                candidates.append({**settings, "llm_provider": "openai_compatible", "llm_api_key": env_groq, "llm_model": "llama-3.3-70b-versatile", "ollama_url": "https://api.groq.com/openai/v1/chat/completions"})
            if env_oai:
                candidates.append({**settings, "llm_provider": "openai", "llm_api_key": env_oai})
            if env_or:
                candidates.append({**settings, "llm_provider": "openai_compatible", "llm_api_key": env_or, "llm_model": "meta-llama/llama-3.3-70b-instruct:free", "ollama_url": "https://openrouter.ai/api/v1/chat/completions"})
            if env_ant:
                candidates.append({**settings, "llm_provider": "anthropic", "llm_api_key": env_ant})
            for cand in candidates:
                txt, _ = call_external_llm(cand, system_prompt, history, user_message, "")
                if txt:
                    return txt, None

            t_pub_start = time.time()
            ai_text = _call_pollinations_ai(system_prompt, history, user_message)
            if ai_text:
                return ai_text, None

            # Secondary public endpoint rotation only if Pollinations returned rapidly (<2.2s)
            global _LLM7_NEXT_OK
            with _POLLINATIONS_LOCK:
                l7_ok = time.time() >= _LLM7_NEXT_OK
            if l7_ok and (time.time() - t_pub_start) < 2.2:
                try:
                    msgs = [{"role": "system", "content": system_prompt[:2500]}, {"role": "user", "content": user_message}]
                    req7 = urllib.request.Request(
                        "https://api.llm7.io/v1/chat/completions",
                        data=json.dumps({"model": "default", "messages": msgs}).encode("utf-8"),
                        headers={"Content-Type": "application/json", "User-Agent": "FurryFriendPetCare/2.0"},
                        method="POST",
                    )
                    with urllib.request.urlopen(req7, timeout=2.5) as r7:
                        d7 = json.loads(r7.read().decode("utf-8"))
                    txt7 = (d7.get("choices") or [{}])[0].get("message", {}).get("content", "").strip()
                    if len(txt7) >= 40:
                        return txt7, None
                except urllib.error.HTTPError as he7:
                    if he7.code in (401, 402, 429, 503):
                        with _POLLINATIONS_LOCK:
                            _LLM7_NEXT_OK = time.time() + 120.0
                except Exception:
                    with _POLLINATIONS_LOCK:
                        _LLM7_NEXT_OK = time.time() + 60.0
            return None, None

    img_mime = ""
    img_b64 = ""
    if image_data_url and image_data_url.startswith("data:") and ";base64," in image_data_url:
        header, b64_part = image_data_url.split(";base64,", 1)
        img_mime = header.replace("data:", "")
        img_b64 = b64_part

    try:
        if provider == "gemini":
            if not api_key:
                return None, "Gemini API key not configured; using built-in vet-reviewed clinical engine."
            m = model or "gemini-2.5-flash"
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={api_key}"
            contents = []
            for h in history[-6:]:
                role = "user" if h["role"] == "user" else "model"
                contents.append({"role": role, "parts": [{"text": h["content"]}]})
            user_parts = [{"text": user_message}]
            if img_b64:
                user_parts.append({"inline_data": {"mime_type": img_mime or "image/jpeg", "data": img_b64}})
            contents.append({"role": "user", "parts": user_parts})
            payload = {
                "system_instruction": {"parts": [{"text": system_prompt}]},
                "contents": contents,
                "generationConfig": {"temperature": 0.3, "maxOutputTokens": 1400},
            }
            if settings.get("internet_search_enabled", "true") == "true" and not img_b64:
                payload["tools"] = [{"google_search": {}}]
            try:
                req = urllib.request.Request(
                    url,
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=35) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError:
                if "tools" in payload:
                    payload.pop("tools", None)
                    req = urllib.request.Request(
                        url,
                        data=json.dumps(payload).encode("utf-8"),
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    with urllib.request.urlopen(req, timeout=35) as resp:
                        data = json.loads(resp.read().decode("utf-8"))
                else:
                    raise
            candidates = data.get("candidates") or []
            if not candidates or not candidates[0].get("content", {}).get("parts"):
                return None, "Gemini returned an empty/filtered response; using built-in vet-reviewed clinical engine."
            return candidates[0]["content"]["parts"][0].get("text", ""), None

        elif provider in ("openai", "openai_compatible"):
            is_compat = provider == "openai_compatible"
            endpoint = settings.get("ollama_url", "").strip() if is_compat else "https://api.openai.com/v1/chat/completions"
            if is_compat and not endpoint:
                return None, "Custom OpenAI-compatible endpoint URL not configured; using built-in engine."
            if not is_compat and not api_key:
                return None, "OpenAI API key not configured; using built-in vet-reviewed clinical engine."
            m = model or ("llama-3.3-70b-versatile" if is_compat else "gpt-4o-mini")
            messages = [{"role": "system", "content": system_prompt}]
            for h in history[-6:]:
                messages.append({"role": "user" if h["role"] == "user" else "assistant", "content": h["content"]})
            if img_b64:
                messages.append({
                    "role": "user",
                    "content": [
                        {"type": "text", "text": user_message},
                        {"type": "image_url", "image_url": {"url": image_data_url}},
                    ],
                })
            else:
                messages.append({"role": "user", "content": user_message})
            payload = {"model": m, "messages": messages, "temperature": 0.3, "max_tokens": 1400}
            headers = {"Content-Type": "application/json"}
            if api_key:
                headers["Authorization"] = f"Bearer {api_key}"
            req = urllib.request.Request(
                endpoint,
                data=json.dumps(payload).encode("utf-8"),
                headers=headers,
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=35) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            return data["choices"][0]["message"]["content"], None

        elif provider == "anthropic":
            if not api_key:
                return None, "Anthropic API key not configured; using built-in vet-reviewed clinical engine."
            m = model or "claude-3-5-sonnet-latest"
            messages = []
            for h in history[-6:]:
                messages.append({"role": "user" if h["role"] == "user" else "assistant", "content": h["content"]})
            if img_b64:
                messages.append({
                    "role": "user",
                    "content": [
                        {"type": "image", "source": {"type": "base64", "media_type": img_mime or "image/jpeg", "data": img_b64}},
                        {"type": "text", "text": user_message},
                    ],
                })
            else:
                messages.append({"role": "user", "content": user_message})
            payload = {"model": m, "system": system_prompt, "messages": messages, "max_tokens": 1400}
            req = urllib.request.Request(
                "https://api.anthropic.com/v1/messages",
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "x-api-key": api_key,
                    "anthropic-version": "2023-06-01",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=35) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            return data["content"][0]["text"], None

        elif provider == "ollama":
            url = settings.get("ollama_url", "http://localhost:11434/api/chat")
            m = model or "llama3.2"
            messages = [{"role": "system", "content": system_prompt}]
            for h in history[-6:]:
                messages.append({"role": "user" if h["role"] == "user" else "assistant", "content": h["content"]})
            msg_obj = {"role": "user", "content": user_message}
            if img_b64:
                msg_obj["images"] = [img_b64]
            messages.append(msg_obj)
            payload = {"model": m, "messages": messages, "stream": False}
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=35) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            return data.get("message", {}).get("content", ""), None

    except Exception as exc:
        return None, f"LLM provider ({provider}) fallback activated: {exc}"

    return None, None


def normalize_pet_query(text: str) -> str:
    """Normalize contractions and fuzzy-correct common pet symptom/toxin misspellings."""
    raw = (text or "").lower().strip()
    if not raw:
        return ""
    for bad, good in (
        ("isn't", "is not"), ("isnt", "is not"), ("won't", "will not"), ("wont", "will not"),
        ("can't", "cannot"), ("cant", "cannot"), ("hasn't", "has not"), ("hasnt", "has not"),
        ("haven't", "have not"), ("havent", "have not"), ("doesn't", "does not"), ("doesnt", "does not"),
        ("didn't", "did not"), ("didnt", "did not"),
    ):
        raw = raw.replace(bad, good)

    vocab = (
        "vomiting", "vomit", "diarrhea", "appetite", "eating", "lethargic", "lethargy",
        "breathing", "choking", "seizure", "bleeding", "chocolate", "xylitol", "grapes",
        "raisins", "lilies", "ibuprofen", "acetaminophen", "tylenol", "urinate", "fracture",
        "scratching", "swelling", "fever", "coughing", "stasis", "poop", "drinking",
        "weird", "poison", "limping", "allergy", "vaccine", "medicine", "medication",
    )
    direct_fixes = {
        "vommit": "vomit", "vommiting": "vomiting", "vomitting": "vomiting", "vomitng": "vomiting",
        "diareha": "diarrhea", "diarhea": "diarrhea", "diarrhoea": "diarrhea", "dirhea": "diarrhea",
        "appitite": "appetite", "apetite": "appetite", "lethargik": "lethargic", "brething": "breathing",
        "chocolte": "chocolate", "chocolat": "chocolate", "xilitol": "xylitol", "seizre": "seizure",
        "wierd": "weird", "poisin": "poison", "meds": "medication",
    }
    words = re.findall(r"[a-z]+", raw)
    extras = []
    for w in words:
        if w in direct_fixes:
            extras.append(direct_fixes[w])
        elif len(w) >= 5 and w not in vocab:
            hit = difflib.get_close_matches(w, vocab, n=1, cutoff=0.78)
            if hit:
                extras.append(hit[0])
    # Map common appetite-loss phrasing to canonical trigger token
    if re.search(r"\b(is not|not|will not|stopped|barely|refusing|off)\s+(eating|eat|food)\b", raw):
        extras.append("not eating")
    return f"{raw} {' '.join(extras)}".strip() if extras else raw


def is_non_pet_query(norm_q: str, ctx: dict, has_image: bool = False) -> bool:
    """Detect clearly off-topic general trivia/math/coding queries unrelated to pets or care."""
    if has_image or not norm_q:
        return False
    pet = ctx["pet"]
    pet_terms = {
        "pet", "pets", "dog", "dogs", "puppy", "cat", "cats", "kitten", "rabbit", "bunny",
        "bird", "parrot", "fish", "betta", "goldfish", "reptile", "gecko", "dragon",
        "hamster", "guinea", "ferret", "vet", "veterinary", "animal", "paw", "paws",
        "fur", "coat", "ear", "ears", "eye", "eyes", "stool", "poop", "pee", "urine",
        "vomit", "vomiting", "diarrhea", "appetite", "eating", "eat", "food", "feed",
        "diet", "kibble", "treat", "water", "drink", "drinking", "vaccine", "shot",
        "flea", "tick", "worm", "medication", "med", "medicine", "dose", "dosage",
        "allerg", "itch", "scratch", "limp", "pain", "sick", "fever", "cough", "breath",
        "sleepy", "letharg", "weird", "symptom", "triage", "toxic", "poison", "chocolate",
        "xylitol", "grape", "raisin", "lily", "lilies", "onion", "garlic", "avocado",
        "ibuprofen", "tylenol", "behavior", "bark", "meow", "bite", "litter", "crate",
        "tank", "cage", "hay", "weight", "care", "health", "check", "summary", "hi", "hello", "hey",
    }
    pet_name_l = (pet.get("name") or "").lower().strip()
    if pet_name_l and pet_name_l in norm_q:
        return False
    if any(t in norm_q for t in pet_terms):
        return False
    words = re.findall(r"[a-z]+", norm_q)
    return len(words) >= 3


def build_follow_up_questions(norm_q: str, pet: dict, urgency: str, is_non_pet: bool = False, has_red_flags: bool = False) -> list[str]:
    """Return 3 concise tappable follow-up questions for vague or symptom queries."""
    name = pet.get("name") or "your pet"
    if is_non_pet:
        return [
            f"Give me a care summary for {name}",
            f"Which human foods are toxic to {name}?",
            f"How much water should {name} drink daily?",
        ]
    if has_red_flags or urgency == "Now":
        return [
            f"What should I tell the 24h ER about {name}?",
            f"Send {name}'s case summary to a human vet",
        ]
    if any(k in norm_q for k in ("not eating", "appetite", "refus", "weird", "off", "sleepy", "letharg")):
        return [
            f"How long has {name} been like this?",
            f"Any vomiting or diarrhea for {name}?",
            f"Is {name} still drinking water normally?",
        ]
    if any(k in norm_q for k in ("vomit", "diarrhea", "poop", "stool")):
        return [
            f"How many times has {name} vomited or had diarrhea?",
            f"Is there any blood or severe lethargy in {name}?",
            f"Could {name} have eaten trash or a toxin?",
        ]
    return [
        f"Any appetite or water changes for {name}?",
        f"How should I monitor {name} over the next 24 hours?",
    ]


def _article_reference_url(article: dict) -> str:
    title_l = (article.get("source_title") or "").lower()
    if "aspca" in title_l or "toxin" in title_l or "poison" in title_l:
        return "https://www.aspca.org/pet-care/animal-poison-control"
    if "wsava" in title_l:
        return "https://wsava.org/global-guidelines/"
    if "aaha" in title_l:
        return "https://www.aaha.org/resources/"
    if "aafp" in title_l or "feline" in title_l:
        return "https://catfriendly.com/"
    return "https://www.merckvetmanual.com/"


def generate_builtin_clinical_response(
    ctx: dict,
    user_message: str,
    articles: list[dict],
    red_flags: list[dict],
    personalize: bool,
    body_area: str = "",
    has_image: bool = False,
    image_analysis: dict | None = None,
    web_results: list[dict] | None = None,
    web_findings: list[dict] | None = None,
) -> tuple[str, str]:
    """
    Question-First Research & Clinical Response Engine (zero external key required).
    First inspects the user's exact question and extracts plain-English answers from live
    web/veterinary research (Wikipedia, PubMed, OpenFDA) alongside critical pet safety checks.
    """
    pet = ctx["pet"]
    breed_info = ctx["breed_info"]
    species_info = ctx["species_info"]
    species = pet["species"]
    species_label = species_info.get("label", species)
    breed_name = breed_info.get("name", pet["breed"])
    q = normalize_pet_query(user_message)
    findings = web_findings if web_findings is not None else extract_relevant_findings(
        user_message, species_label, pet["name"], web_results or [], limit=3
    )

    # Carry forward context only on short fragment follow-ups (e.g. "since yesterday", "yes twice")
    if len(q.split()) <= 4 and not any(k in q for k in ("weird", "vomit", "diarrhea", "eat", "chocolate", "capital", "who", "what")) and ctx.get("history"):
        prev_user_msgs = [h["content"].lower() for h in ctx["history"] if h["role"] == "user"]
        if prev_user_msgs:
            q = f"{q} {normalize_pet_query(prev_user_msgs[-1])}"

    # 0. Non-Pet Query Scope Guard
    if is_non_pet_query(q, ctx, has_image=has_image):
        reply = (
            f"I'm **Furry Friend**, a dedicated pet care and veterinary triage assistant for **{pet['name']}** ({breed_name} {species_label}). "
            f"I don't answer general trivia or off-topic questions, so please ask me about **{pet['name']}'s** symptoms, safe foods, toxins, medications, behavior, or care!"
        )
        return reply, ""

    # 1. Emergency Red Flag Escalation
    if red_flags:
        flag_names = ", ".join(f["category"] for f in red_flags)
        fl_low = flag_names.lower()
        if any(k in fl_low for k in ("fracture", "trauma", "mobility")):
            first_aid = f"Keep {pet['name']} still, support gently on a towel or flat board, and do **not** try to splint at home or give human painkillers."
        elif "hemorrhage" in fl_low or "bleed" in fl_low:
            first_aid = "Press gently and steadily on the bleeding area with clean gauze or cloth on the way to the ER."
        elif any(k in fl_low for k in ("respiratory", "choking", "hypoxia")):
            first_aid = f"Keep {pet['name']}'s neck loose, chest upright, and airways cool while heading immediately to oxygen care."
        else:
            first_aid = f"Keep {pet['name']} calm and warm; do **not** induce vomiting or give human medications unless a vet instructs you."
        text = (
            f"### Urgency: **NOW** (Immediate Emergency Care)\n\n"
            f"**Likely Cause / Trigger:** Critical warning signs detected (**{flag_names}**).\n\n"
            f"**What To Do Right Now:**\n"
            f"- **Go to the nearest 24-hour emergency veterinary hospital immediately** using the ER card above.\n"
            f"- Call ahead while en route so the triage team can prepare oxygen, stabilization, or decontamination.\n"
            f"- {first_aid}\n"
        )
        if pet.get("medications") and personalize:
            text += f"- Bring {pet['name']}'s active medication list: **{pet['medications']}**.\n"
        if pet.get("allergies") and personalize:
            text += f"- Inform the ER team of documented allergies: **{pet['allergies']}**.\n"
        text += "\n**When To Call a Vet:** Call the 24h ER or Poison Control **immediately** before leaving."
        return text, "Now"

    # 2. Enhanced Photo-Based Check + Real Image Telemetry
    if has_image or body_area:
        area = (body_area or "skin").lower()
        area_guides = {
            "skin": "Check for circular hairless patches, moist hot spots, hives/welts, crusting, ticks/fleas, or spreading redness. Keep the area clean and dry; use an e-collar if licking.",
            "coat": "Part the fur down to the skin to check for flea dirt (black specks turning red on damp paper), flaky dander, matting, or symmetrical thinning.",
            "eyes": "Assess squinting, pawing, corneal cloudiness, yellow/green discharge, or uneven pupil size. Corneal scratches progress quickly—any squinting warrants a **Soon/Now** vet exam.",
            "ears": "Look for dark coffee-ground debris, redness in the pinna, yeasty odor, swelling (aural hematoma), or head tilting. Never pour alcohol or hydrogen peroxide into ear canals.",
            "paws": "Inspect between toes and paw pads for foxtails/splinters, cracked pads, swollen nail beds, or moisture between digits.",
            "teeth": "Check gumline redness (gingivitis), dark tartar buildup, fractured teeth, facial swelling beneath the eye, or excessive drooling.",
            "stool": "Evaluate consistency (watery vs. soft), bright red streaks vs. dark tarry appearance, mucus, or visible parasites. Refrigerate a fresh sample for your vet visit.",
        }
        guide = area_guides.get(area, area_guides["skin"])
        urgency = "Soon" if area in ("eyes", "ears", "teeth") or any(w in q for w in ("blood", "swollen", "pus", "limp", "pain", "squint")) else "Monitor"

        telemetry_lines = []
        if image_analysis:
            dim = f"{image_analysis['width']}×{image_analysis['height']}px" if image_analysis.get("width") else f"{image_analysis.get('size_kb', 0)} KB"
            telemetry_lines.append(f"**Image Quality Check:** {dim} • {image_analysis['quality_label']}")
            for vn in image_analysis.get("visual_notes", []):
                telemetry_lines.append(f"**Visual ROI Observation:** {vn}")
            for tip in image_analysis.get("quality_tips", []):
                telemetry_lines.append(f"**Photo Tip:** {tip}")

        profile_notes = []
        if personalize:
            if pet.get("allergies"):
                profile_notes.append(f"**Allergy Cross-Check:** {pet['name']} has a documented sensitivity to **{pet['allergies']}**, which frequently triggers {area} flare-ups.")
            if breed_info.get("watchouts"):
                profile_notes.append(f"**Breed Context ({breed_name}):** Watchouts include *{breed_info['watchouts']}*.")
            if pet.get("medications"):
                profile_notes.append(f"**Active Meds:** Currently taking *{pet['medications']}*—avoid applying new OTC ointments without vet clearance.")

        extra_block = "\n".join(f"- {x}" for x in [*telemetry_lines, *profile_notes])
        if extra_block:
            extra_block = "\n" + extra_block

        text = (
            f"### Photo Pre-Screen — **{area.title()}** ({pet['name']}) | Urgency: **{urgency}**\n\n"
            f"**What To Check & Do At Home:**\n"
            f"- {guide}"
            f"{extra_block}\n"
            f"- **When To Call a Vet:** Rapidly spreading redness, bleeding, foul discharge, squinting, fever/lethargy, or appetite loss.\n\n"
            f"*Tip: Upload follow-up photos over time to compare healing with the Before/After slider in Health & Wellness.*"
        )
        return text, urgency

    # 3. Rich Multi-Topic Personalized Clinical Guidance
    urgency = "Monitor"
    soon_triggers = [
        "vomit", "diarrhea", "limp", "not eating", "won't eat", "letharg", "cough",
        "sneez", "eye", "ear", "itch", "scratch", "lump", "swelling", "pain",
        "stasis", "fin rot", "cloudy", "shake", "blood", "uti", "pee", "urine",
    ]
    if any(t in q for t in soon_triggers) or (species == "rabbit" and any(r in q for r in ("poop", "not eat", "hasn't eat", "haven't eat", "has not eat"))):
        urgency = "Soon"

    # --- Step A: Inspect exact user question & evaluate against active pet's full profile ---
    advisories = evaluate_profile_advisories(ctx, personalize)
    direct_answer = ""
    allergies_l = advisories["allergies"].lower()
    conditions_l = advisories["conditions"].lower()
    meds_l = advisories["medications"].lower()
    age_stage = (pet.get("age_stage") or "adult").lower()
    is_herbivore = species == "rabbit" or pet.get("breed") in ("guinea_pig", "chinchilla")

    food_rules = {
        "banana": ("Yes, as a rare tiny bite", "Bananas are safe in moderation for dogs, rabbits (tiny sliver), and birds; high in sugar—skip for diabetic pets or fish.", "sweet_fruit"),
        "apple": ("Yes (seedless/no core)", "Apple flesh is crunchy and safe; remove all seeds/core (amygdalin). Keep tiny for rabbits/diabetic pets.", "sweet_fruit"),
        "blueberr": ("Yes, antioxidant-rich treat", "Safe washed and plain in small amounts for dogs, birds, and tiny rabbits/small pets.", "fruit"),
        "strawberr": ("Yes, safe in moderation", "Wash and remove tops; offer small pieces only.", "sweet_fruit"),
        "watermelon": ("Yes (seedless, no rind)", "Hydrating plain fruit without seeds or rind; offer tiny portions for rabbits and avoid excess sugar.", "sweet_fruit"),
        "carrot": ("Yes, vitamin-A veggie treat", "Great crunchy treat for dogs and herbivores (1–2 small coin slices for rabbits/guinea pigs due to sugar).", "sweet_fruit"),
        "pumpkin": ("Yes—plain 100% pure pumpkin", "Plain cooked/canned pumpkin (never spiced pie filling) gently supports digestion in dogs and cats.", "veg"),
        "rice": ("Yes, plain cooked white rice for dogs short-term", "Bland boiled white rice can soothe mild dog tummy upset; skip for strict herbivore rabbits/guinea pigs.", "grain"),
        "chicken": ("Plain cooked boneless chicken (carnivores/omnivores only)", "Serve plain/boneless (no cooked bones). Strictly avoid for herbivores and pets with chicken allergy.", "meat"),
        "salmon": ("Yes, fully cooked plain salmon for dogs/cats", "Omega-3 rich when cooked plain without garlic/onion/salt; high fat may upset pancreatitis-prone pets.", "fatty_meat"),
        "egg": ("Yes, fully cooked plain egg", "Scrambled or boiled plain egg offers digestible protein for dogs, cats, and omnivorous birds/small pets.", "meat"),
        "peanut butter": ("Yes for dogs only (100% Xylitol-free)", "Always check labels—**xylitol (birch sugar) is fatally toxic**. Skip for cats, herbivores, or pancreatitis-prone pets.", "rich"),
        "milk": ("NO — not recommended for adult pets", "Most weaned pets are lactose-intolerant, so milk commonly causes gas and diarrhea. Offer fresh water instead.", "dairy"),
        "cheese": ("Tiny plain bites for non-sensitive dogs only", "High in fat and lactose—avoid for cats, rabbits, birds, fish, and sensitive-stomach/pancreatitis pets.", "dairy"),
        "bread": ("Avoid or keep to a rare plain crumb (dogs only)", "Never feed **raw yeast dough** (expands & produces alcohol) or garlic/raisin bread.", "grain"),
        "dog food": ("Only balanced for dogs", "Complete dog kibble is formulated for canines—harmful long-term for strict herbivore rabbits and lacks taurine for cats.", "petfood_dog"),
        "cat food": ("Only balanced for cats", "Complete cat food is high-fat/protein with taurine for felines—too rich for dogs and unsafe for herbivores.", "petfood_cat"),
        "avocado": ("NO — Toxic (Fatal for birds & rabbits)", "Persin in avocado can cause fatal heart/breathing failure in birds & rabbits and GI distress/pit risk in dogs & cats.", "toxin"),
        "chocolate": ("NO — Fatally toxic to pets", "Contains theobromine & caffeine causing tremors, arrhythmias, and seizures; seek **Now** ER care if eaten.", "toxin_now"),
        "grape": ("NO — Severely kidney-toxic", "Even a single grape or raisin can cause acute kidney failure in dogs (and possibly cats); seek urgent vet care.", "toxin_now"),
        "raisin": ("NO — Severely kidney-toxic", "Even tiny amounts can trigger acute kidney failure; seek urgent veterinary care immediately.", "toxin_now"),
        "onion": ("NO — Toxic to red blood cells", "Onions, chives, and leeks damage red blood cells (anemia) in dogs, cats, rabbits, and birds.", "toxin"),
        "garlic": ("NO — Toxic to red blood cells", "Garlic causes oxidative blood cell damage in dogs, cats, rabbits, and birds even in powder form.", "toxin"),
        "xylitol": ("NO — Rapidly fatal (hypoglycemia & liver failure)", "Birch sugar/xylitol causes fatal blood sugar drops & liver injury in dogs; go to an ER vet **Now** if eaten.", "toxin_now"),
        "birch sugar": ("NO — Rapidly fatal (xylitol)", "Causes severe hypoglycemia and acute liver failure; seek emergency care immediately.", "toxin_now"),
        "macadamia": ("NO — Toxic to dogs", "Causes hind-leg weakness, vomiting, fever, and tremors within 12 hours.", "toxin"),
        "lily": ("NO — Fatally kidney-toxic to cats", "Even small pollen or vase-water licks cause acute kidney failure in cats; seek **Now** ER care.", "toxin_now"),
        "caffeine": ("NO — Dangerous stimulant toxin", "Coffee/tea/energy drinks can trigger severe tachycardia, tremors, and seizures.", "toxin_now"),
        "alcohol": ("NO — Dangerously toxic to all pets", "Causes hypoglycemia, hypothermia, and respiratory failure; seek urgent care immediately.", "toxin_now"),
    }

    is_portion_query = any(p in q for p in (
        "portion", "how much food", "calorie", "kcal", "cups", "grams", "daily food",
        "what can i feed", "what should i feed", "what to feed", "what can i give", "what i can", "safe food", "good diet",
    ))
    food_verdict_tag = ""
    if not is_portion_query:
        for food_kw, (headline, detail, fcat) in food_rules.items():
            if food_kw in q:
                food_verdict_tag = fcat
                if fcat == "toxin_now":
                    urgency = "Soon"
                if personalize and allergies_l and food_kw in allergies_l:
                    direct_answer = (
                        f"**No — avoid {food_kw} for {pet['name']}.** {pet['name']}'s profile lists an allergy/sensitivity to **{advisories['allergies']}**, which could trigger skin, ear, or GI flare-ups."
                    )
                elif fcat in ("toxin", "toxin_now"):
                    direct_answer = f"**{headline}.** {detail}"
                elif is_herbivore and fcat in ("meat", "fatty_meat", "dairy", "grain", "rich", "petfood_dog", "petfood_cat"):
                    direct_answer = (
                        f"**No — avoid {food_kw} for {pet['name']}.** As a herbivorous **{breed_name}**, {pet['name']} must stick to grass hay, plain hay pellets, and leafy greens; {food_kw} can disrupt gut motility."
                    )
                elif species == "fish" and fcat != "fruit":
                    direct_answer = (
                        f"**No — avoid {food_kw} for {pet['name']}.** Human/land pet foods foul water ammonia rapidly; feed species-appropriate aquatic diet only."
                    )
                elif species == "cat" and food_kw in ("peanut butter", "bread", "dog food", "milk", "cheese"):
                    direct_answer = (
                        f"**Avoid {food_kw} for {pet['name']}.** Cats are obligate carnivores (and usually lactose-intolerant); stick to complete feline protein diets."
                    )
                elif personalize and "diabet" in conditions_l and fcat == "sweet_fruit":
                    direct_answer = (
                        f"**Avoid {food_kw} for {pet['name']}.** Even mild fruit/carrot sugars can spike blood glucose with **{advisories['conditions']}**."
                    )
                elif personalize and any(c in conditions_l for c in ("pancreatit", "sensitive stomach", "ibd")) and fcat in ("fatty_meat", "rich", "dairy"):
                    direct_answer = (
                        f"**Best to skip {food_kw} for {pet['name']}.** Rich or fatty foods can flare **{advisories['conditions']}**."
                    )
                else:
                    direct_answer = f"**{headline} for {pet['name']}.** {detail}"
                break

    if not direct_answer and any(m in q for m in ("ibuprofen", "advil", "tylenol", "acetaminophen", "paracetamol", "naproxen", "aleve", "aspirin")):
        urgency = "Soon"
        direct_answer = (
            f"**No — never give human pain relievers (ibuprofen, acetaminophen/Tylenol, naproxen, or aspirin) to {pet['name']}.** "
            f"Human NSAIDs cause severe stomach ulcers and kidney failure in pets, and acetaminophen is rapidly fatal in cats. Ask your vet for pet-safe pain medication."
        )
    elif not direct_answer and any(m in q for m in ("benadryl", "diphenhydramine")):
        direct_answer = (
            f"**Possibly under veterinary guidance only—verify exact ingredients and weight dosing first.** "
            f"Plain diphenhydramine (with **zero** decongestants like pseudoephedrine and **zero** xylitol) is sometimes used by vets for mild allergies, "
            f"but safe dosing depends on {pet['name']}'s weight ({pet['weight_kg']} kg) and active meds ({pet.get('medications') or 'none'})."
        )
    elif not direct_answer and any(w in q for w in ("temperature", "normal temp", "body temp", "fever")):
        avg_t = species_info.get("avg_temp", "100.5–102.5°F")
        direct_answer = (
            f"**Normal {species_label} body temperature is {avg_t}.** "
            f"A rectal digital thermometer is most accurate in dogs/cats/rabbits; readings above 103.5°F (39.7°C) or below 99°F (37.2°C) warrant a **Soon/Now** vet check."
        )
    elif not direct_answer and any(w in q for w in ("how much water", "water intake", "drink enough", "hydration")):
        ml_est = round(float(pet.get("weight_kg") or 5.0) * 55)
        direct_answer = (
            f"**A typical healthy {species_label} weighing {pet['weight_kg']} kg needs roughly ~{ml_est} mL of water per day** "
            f"(about 50–60 mL/kg/day from both drinking water and wet food; varies with activity and temperature)."
        )
    elif not direct_answer and any(w in q for w in ("grass", "zoomies", "knead", "purr", "binky", "head tilt")):
        if "grass" in q:
            direct_answer = "**Occasional grass nibbling is normal** in many dogs (boredom, fiber, or taste), unless paired with repeated vomiting, lethargy, or chemical-treated lawns."
        elif "zoomies" in q:
            direct_answer = "**'Zoomies' (FRAPs) are normal bursts of stored energy** common in healthy puppies, dogs, cats, and rabbits—especially after baths or before bedtime."
        elif "knead" in q or "purr" in q:
            direct_answer = "**Purring and kneading are usually comfort/bonding behaviors** in cats, though cats also occasionally purr when stressed or in pain—check body posture and appetite."
        elif "binky" in q:
            direct_answer = "**A 'binky' (leaping and twisting mid-air) is a classic sign of a happy, relaxed rabbit.**"
        elif "head tilt" in q:
            urgency = "Soon"
            direct_answer = "**A persistent head tilt is NOT normal** and often indicates an inner/middle ear infection, vestibular issue, or (in rabbits) *E. cuniculi*—schedule a **Soon** vet exam."

    intro_context = (
        f"**Tailored Context for {pet['name']}** ({breed_name} {species_label}, "
        f"{pet['age_years']} yrs / {pet['age_stage']}, {pet['weight_kg']} kg"
        + (f", conditions: *{pet['conditions']}*" if personalize and pet.get("conditions") else "")
        + (f", allergies: *{pet['allergies']}*" if personalize and pet.get("allergies") else "")
        + "):"
        if personalize
        else f"**General {species_label} Guidance** *(personal history paused by privacy settings)*:"
    )

    care_steps = []
    watch_signs = []
    is_greeting_or_overview = any(g in q for g in ("hi", "hello", "hey", "help", "summary", "check up", "checkup", "how is", "care plan", "tips for")) and len(q.split()) <= 7

    is_clinical_symptom = any(s in q for s in (
        "vomit", "diarrhea", "stool", "poop", "appetite", "sick", "cough", "limp", "letharg",
        "eye", "urine", "pee", "tank", "water", "uvb", "stasis", "not eat", "hasn't eat",
        "haven't eat", "has not eat", "won't eat", "refus", "isn't eat", "sleepy", "weird",
        "off today", "acting strange", "not himself", "not herself",
    ))

    if is_portion_query:
        nut = compute_nutrition_guidance(
            species, pet["weight_kg"], pet["age_stage"], pet["activity_level"],
            pet.get("conditions", ""), pet.get("allergies", ""),
        )
        direct_answer = f"**Optimal Daily Diet for {pet['name']} ({breed_name}, {pet['weight_kg']} kg):** {nut['summary']}"
        if advisories["diet_alert"]:
            care_steps.append(advisories["diet_alert"])
        elif advisories["weight_alert"]:
            care_steps.append(advisories["weight_alert"])
        elif personalize and pet.get("food"):
            care_steps.append(f"**Current Food:** Keep measuring *{pet['food']}* accurately to maintain a lean 4–5/9 body score.")
        care_steps.append(f"**Avoid:** {nut['avoid_toxins']}")
        if nut["condition_notes"] and personalize:
            care_steps.append(f"**Health Adjustment:** {nut['condition_notes'][0]}")
        watch_signs.append("Refusing food >24h (>12h for rabbits/small mammals), sudden weight loss, or vomiting.")

    elif findings:
        if not direct_answer:
            direct_answer = findings[0]["sentence"]
        for f_item in findings[1:3]:
            if f_item["sentence"] not in direct_answer:
                care_steps.append(f_item["sentence"])
        if advisories["diet_alert"]:
            care_steps.append(advisories["diet_alert"])
        if advisories["allergies"]:
            care_steps.append(f"**Allergy Check:** Avoid products/treats containing **{advisories['allergies']}**.")
        if advisories["conditions"]:
            care_steps.append(f"**Condition Care:** Keep *{advisories['conditions']}* management steady while monitoring.")
        watch_signs.append("Vomiting/diarrhea >24h, refusing food/water, trouble breathing, or severe lethargy.")

    elif any(w in q for w in ["food", "eat", "diet", "feed", "portion", "weight", "nutrition", "hungry", "treat"]) and not direct_answer and not is_clinical_symptom:
        nut = compute_nutrition_guidance(
            species, pet["weight_kg"], pet["age_stage"], pet["activity_level"],
            pet.get("conditions", ""), pet.get("allergies", ""),
        )
        direct_answer = f"**Daily Diet Summary for {pet['name']}:** {nut['summary']}"
        if advisories["diet_alert"]:
            care_steps.append(advisories["diet_alert"])
        elif advisories["weight_alert"]:
            care_steps.append(advisories["weight_alert"])
        elif personalize and pet.get("food"):
            care_steps.append(f"**Current Diet:** Continue measured portions of *{pet['food']}* matched to {pet['activity_level']} activity.")
        care_steps.append(f"**Strictly Avoid:** {nut['avoid_toxins']}")
        watch_signs.append("Food refusal >24h (>12h for rabbits/small mammals) or repeated post-meal vomiting.")

    elif any(w in q for w in ["vaccine", "shot", "booster", "spay", "neuter", "surgery", "stitches", "cone", "recover", "incision"]) and not direct_answer:
        direct_answer = f"**Mild tiredness or soreness for 24–48h after {pet['name']}'s vaccines is normal; surgical recovery requires a cone 24/7 and rest for 10–14 days.**"
        care_steps.append("**First 48 Hours:** Offer quiet rest, easy water access, and normal meals; check any incision twice daily.")
        if advisories["due_reminder"]:
            care_steps.append(f"**Next Reminder:** {advisories['due_reminder']}.")
        if age_stage == "juvenile":
            care_steps.append(f"**Young Pet Caution:** Limit public parks/floors until puppy/kitten vaccine boosters finish.")
        watch_signs.append("Facial swelling, hives, repeated vomiting, pale gums, or incision oozing/gaping.")

    elif any(w in q for w in ["bark", "bite", "scratch", "chew", "train", "leash", "litter", "crate", "anxious", "scared", "aggress", "scream", "behavior", "hide", "thump"]) and not direct_answer:
        direct_answer = f"**If this started suddenly, rule out pain first; otherwise guide {pet['name']} with calm positive reinforcement.**"
        care_steps.append("**Pain Check:** Sudden behavior shifts (flinching, thumping/hiding, litter avoidance) often signal discomfort.")
        care_steps.append(f"**Breed Match ({breed_name}):** Energy is **{breed_info.get('energy', 'Moderate')}**—use short 5-minute reward training and enrichment toys.")
        if advisories["conditions"]:
            care_steps.append(f"**Condition Context:** Watch for flare-ups from *{advisories['conditions']}* during handling.")
        watch_signs.append("Sudden touch aggression, persistent hiding, painful vocalizing, or appetite/bathroom changes.")

    elif any(t in q for t in ("leg", "limb", "wing", "tail", "sprain", "broken", "fractur", "wound", "cut", "bleed", "swollen", "hurt", "injur", "pain", "limp", "hit")) and not direct_answer:
        urgency = "Now" if any(c in q for c in ("broken", "fractur", "bleed", "hit", "bone", "cannot walk", "can't walk")) else "Soon"
        direct_answer = (
            f"**Treat a suspected leg/limb injury or fracture in {pet['name']} ({breed_name}, {pet['weight_kg']} kg) as urgent—restrict movement immediately and get hands-on vet imaging (X-ray) & pain relief.**"
        )
        care_steps.append("**Immobilize Gently:** Keep calm, carry using a towel/firm board support if unable to walk, and do **NOT** try to splint or reset a limb at home.")
        care_steps.append("**Strict Pain Warning:** Never give human painkillers (ibuprofen, Tylenol/acetaminophen, naproxen)—they are toxic to pets; only a vet should prescribe pain relief.")
        if advisories["conditions"]:
            care_steps.append(f"**Medical History Check:** Inform the vet about *{advisories['conditions']}* before sedation or pain meds.")
        watch_signs.append("Bone visible/angled deformity, pale/white gums, non-weight-bearing pain, bleeding, or heavy panting.")

    elif any(w in q for w in ["ear", "itch", "scratch", "skin", "rash", "allerg", "paw", "lick"]) and not direct_answer:
        direct_answer = f"**{pet['name']}'s itching or ear discomfort usually stems from allergies, yeast/bacterial buildup, or parasites.**"
        care_steps.append("**Gentle Care:** Wipe paws/folds with a plain damp cloth, keep ears dry, and avoid scented shampoos.")
        if advisories["allergies"]:
            care_steps.append(f"**Allergy Trigger:** Double-check treats/toppers are 100% free of **{advisories['allergies']}**.")
        if advisories["latest_habit"]:
            care_steps.append(f"**Recent Habit Log:** {advisories['latest_habit']}.")
        watch_signs.append("Head tilt, foul ear odor, bleeding hot spots, facial swelling, or constant scratching.")

    elif is_clinical_symptom and not direct_answer:
        if any(s in q for s in ("hasn't eat", "has not eat", "not eat", "won't eat", "refus")):
            urgency = "Soon"
        if age_stage == "juvenile" and any(w in q for w in ("vomit", "diarrhea", "appetite", "letharg")):
            urgency = "Soon"
        if species == "fish":
            direct_answer = f"**Check {pet['name']}'s tank water quality first, then watch swimming posture, gills, and appetite closely.**"
            care_steps.append("**Water Parameters First:** Test Ammonia (0 ppm), Nitrite (0 ppm), Nitrate (<20 ppm), pH, and temperature right away.")
            watch_signs.append("Gasping at the surface, resting on bottom >12h, bulging eyes, swollen scales, or frayed fins.")
        elif species == "bird":
            direct_answer = f"**Keep {pet['name']} ({breed_name}) warm and quiet while watching breathing, feathers, and droppings—birds hide illness until late.**"
            care_steps.append("**Avian Safety:** Keep away from drafts and non-stick cookware fumes; tail-bobbing or floor-sitting needs prompt avian care.")
            watch_signs.append("Sitting fluffed on cage bottom, rhythmic tail-bobbing, nostril/eye discharge, or >12h food refusal.")
        elif species == "reptile":
            direct_answer = f"**Audit {pet['name']}'s heat gradient, humidity, and UVB setup alongside appetite and droppings.**"
            care_steps.append("**Husbandry Check:** Confirm warm/cool thermal gradient and UVB bulb age (<6–12 months).")
            watch_signs.append("Open-mouth breathing, sunken eyes, swollen jaw/joints, or prolonged lethargy.")
        elif species == "rabbit":
            direct_answer = f"**Monitor {pet['name']}'s hay intake and fecal pellets closely—rabbits need gut motility moving continuously.**"
            care_steps.append("**Rabbit GI Alert:** Offer fresh grass hay immediately and track fecal pellets; >8–12h without eating or pooping needs exotic vet care.")
            watch_signs.append("No poop pellets or hay refusal >8–12 hours, loud teeth grinding, head tilt, or hunched stillness.")
        else:
            if any(k in q for k in ("not eating", "appetite", "refus")):
                urgency = "Soon"
                direct_answer = (
                    f"**Likely Causes for {pet['name']} Not Eating:** Mild stomach upset, stress/routine change, dental discomfort, fever, or early illness. "
                    f"Because {pet['name']} ({breed_name}, {pet['age_stage']}) is skipping meals, plan a vet check if this lasts >24 hours."
                )
                care_steps.append("**What To Do At Home:** Keep fresh water accessible, offer a small plain meal (no rich treats), and track any vomiting, diarrhea, or hiding.")
                care_steps.append("**Quick Clarifiers:** Note how long meals have been skipped and whether water intake is still normal (tap a follow-up chip below).")
            elif any(k in q for k in ("vomit", "diarrhea")):
                urgency = "Soon"
                direct_answer = (
                    f"**Likely Causes for {pet['name']}'s Stomach Upset:** Dietary indiscretion, sudden food change, GI irritation, parasites, or toxin/foreign-body ingestion."
                )
                care_steps.append("**What To Do At Home:** Keep fresh water available in small frequent sips, pause rich treats, and watch stool/vomit frequency closely.")
                care_steps.append("**Medication Safety:** Never give human anti-diarrheal or nausea drugs without a veterinarian's explicit guidance.")
            elif any(k in q for k in ("weird", "strange", "off today", "not himself", "not herself")):
                direct_answer = (
                    f"**When {pet['name']} Seems 'Off' or Acts Differently:** Common triggers include mild pain, nausea, ear/tooth discomfort, stress, or early infection."
                )
                care_steps.append("**What To Do At Home:** Check appetite, water intake, stool/urine output, gum color (pink vs. pale), and response to gentle touch.")
                care_steps.append("**Tell Me More:** Tap a quick follow-up below (or use **Triage**) so we can narrow down the urgency.")
            else:
                direct_answer = f"**Likely Causes & Home Plan for {pet['name']} ({breed_name}, {pet['age_stage']}):** Monitor appetite, water intake, stool/urine, and energy closely—schedule a **Soon** vet visit if signs persist >24h."
                care_steps.append(f"**What To Do At Home:** Keep hydrated with fresh water, rest quietly, and run the 6-step **Triage** tool if symptoms continue.")
            watch_signs.append("Blood in vomit/stool, straining without urine, repeated retching, pale gums, or worsening lethargy.")
        if advisories["conditions"]:
            care_steps.append(f"**Profile Watch:** Factor in **{advisories['conditions']}** when judging severity.")
        if advisories["latest_habit"]:
            care_steps.append(f"**Recent Habit Log:** {advisories['latest_habit']}.")

    elif direct_answer:
        if food_verdict_tag:
            if advisories["diet_alert"]:
                care_steps.append(advisories["diet_alert"])
            if food_verdict_tag in ("toxin", "toxin_now") or any(tok in direct_answer.lower() for tok in ("no —", "avoid ", "skip ", "not recommended")):
                care_steps.append(f"**Safe Alternative for {pet['name']}:** Stick to {species_label}-safe diet staples only and watch closely if eaten.")
                watch_signs.append("Vomiting, drooling, trembling, diarrhea, hiding, or sudden lethargy after ingestion.")
            else:
                care_steps.append(f"**Portion Rule:** Keep treats under ~10% of {pet['name']}'s daily calories, served plain & washed.")
                if advisories["allergies"]:
                    care_steps.append(f"**Allergy Check:** Ensure zero contact with **{advisories['allergies']}**.")
                watch_signs.append("Soft stool, vomiting, itching/hives, or loss of regular appetite.")
        elif any(m in q for m in ("ibuprofen", "advil", "tylenol", "acetaminophen", "paracetamol", "naproxen", "aleve", "aspirin", "benadryl", "diphenhydramine")):
            care_steps.append(f"**Safe Action for {pet['name']} ({pet['weight_kg']} kg):** Ask your vet for weight-dosed pet medication.")
            watch_signs.append("Pale gums, dark/tarry stool, repeated vomiting, tremors, or sudden weakness.")
        elif any(w in q for w in ("temperature", "normal temp", "body temp", "fever", "how much water", "water intake", "drink enough", "hydration")):
            care_steps.append(f"**Comfort Check ({species_label}):** Keep clean water accessible and monitor appetite and breathing.")
            watch_signs.append("Extreme lethargy, resting panting, dry gums, or refusing water >24h.")
        else:
            care_steps.append(f"**Practical Watch for {pet['name']}:** Track frequency alongside normal meals, stool, and mood.")
            watch_signs.append("Sudden pain signs, hiding, vomiting/diarrhea, or appetite loss >24h.")

    elif is_greeting_or_overview:
        stage_tip = species_info.get("life_stages", {}).get(age_stage, "")
        direct_answer = f"**Care Snapshot for {pet['name']}** ({breed_name} {species_label}, {pet['age_years']} yrs / {pet['age_stage']}, {pet['weight_kg']} kg):"
        if advisories["diet_alert"]:
            care_steps.append(advisories["diet_alert"])
        if advisories["due_reminder"]:
            care_steps.append(f"**Upcoming Care:** {advisories['due_reminder']}.")
        if advisories["conditions"] or advisories["allergies"]:
            care_steps.append(f"**Watchouts:** Allergies: *{advisories['allergies'] or 'None'}* • Conditions: *{advisories['conditions'] or 'None'}*.")
        elif stage_tip:
            care_steps.append(f"**Life-Stage Focus:** {stage_tip}")
        if not care_steps:
            care_steps.append(f"**Breed Watch ({breed_name}):** Keep routine eye on *{breed_info.get('watchouts') or 'weight, teeth, and daily habits'}*.")
        watch_signs.append("Appetite drop, stool/urine changes, breathing effort, or unusual lethargy >24h.")

    else:
        matched_art = next((a for a in articles if any(t in q for t in a.get("topics", []))), None)
        if matched_art:
            direct_answer = f"**Care Guide for {pet['name']} ({breed_name} {species_label}):** {matched_art['summary']}"
        else:
            direct_answer = f"**For {pet['name']} ({breed_name} {species_label}, {pet['weight_kg']} kg):** keep routine habits steady and monitor closely for any sudden changes—feel free to share exact symptoms or add a free Gemini/Groq API key in **LLM Settings** for open-ended online AI Q&A."
        if advisories["diet_alert"]:
            care_steps.append(advisories["diet_alert"])
        care_steps.append(f"**Breed Watch ({breed_name}):** Monitor *{breed_info.get('watchouts') or 'dental, weight & wellness'}*; grooming: *{breed_info.get('grooming', 'standard')}*.")
        stage_tip = species_info.get("life_stages", {}).get(age_stage, "")
        if stage_tip:
            care_steps.append(f"**Life Stage ({age_stage.title()}):** {stage_tip}")
        watch_signs.append("Any sudden appetite, thirst, bathroom, breathing, or energy change lasting >24h.")

    if not watch_signs:
        watch_signs.append("Vomiting/diarrhea >24h, refusing food/water, breathing trouble, or sudden lethargy.")

    if advisories["medications"] and not any("med" in s.lower() for s in care_steps) and len(care_steps) < 3:
        care_steps.append(f"**Meds Safety:** Confirm no conflict with *{advisories['medications']}*.")

    # Structured scannable reply (Urgency -> Likely Causes -> Home Care -> When to Call a Vet)
    compact_steps = care_steps[:3]
    steps_md = "\n".join(f"- {p}" for p in compact_steps)
    watch_line = watch_signs[0]
    text = (
        f"{direct_answer}\n\n"
        f"{steps_md}\n"
        f"- **When To Call a Vet:** {watch_line}"
    )
    return text, urgency


def evaluate_structured_triage(pet: dict, payload: dict) -> dict:
    """Evaluate the 6 structured triage inputs into Now / Soon / Monitor + clinical next steps."""
    chief = (payload.get("chief_complaint") or "").strip()
    appetite = payload.get("appetite", "Normal")
    drinking = payload.get("drinking", "Normal")
    bathroom = payload.get("bathroom", "Normal")
    energy = payload.get("energy", "Normal")
    injuries = payload.get("injuries", "None")
    meds_exposure = (payload.get("medications_exposure") or "").strip()

    combined_text = " ".join([chief, appetite, drinking, bathroom, energy, injuries, meds_exposure])
    red_flags = detect_red_flags(combined_text)

    urgency = "Monitor"
    reasons = []

    if red_flags:
        urgency = "Now"
        reasons.extend(rf["category"] for rf in red_flags)
    if injuries in ("Active bleeding / deep wound", "Difficulty breathing / pale gums", "Suspected fracture / unable to stand"):
        urgency = "Now"
        reasons.append(injuries)
    if bathroom in ("Straining with no urine", "Blood in stool/vomit", "No poop > 12h (rabbit/small mammal)"):
        urgency = "Now"
        reasons.append(bathroom)
    if energy == "Unresponsive / collapsed":
        urgency = "Now"
        reasons.append("Severe collapse/unresponsiveness")

    if urgency != "Now":
        if appetite in ("Refusing all food > 24h", "Refusing treats & meals"):
            urgency = "Soon"
            reasons.append("Marked appetite loss")
        if drinking in ("Not drinking / dehydrated", "Excessive sudden thirst"):
            urgency = "Soon"
            reasons.append("Abnormal hydration")
        if bathroom in ("Repeated vomiting / watery diarrhea", "Soft stool / mild diarrhea"):
            urgency = "Soon"
            reasons.append("GI upset")
        if energy in ("Very lethargic / hiding", "Mildly quiet / tired"):
            urgency = "Soon" if energy == "Very lethargic / hiding" else urgency
            if energy == "Very lethargic / hiding":
                reasons.append("Significant lethargy")
        if injuries in ("Limping / mild swelling", "Red skin / ear scratching / eye squint"):
            urgency = "Soon"
            reasons.append(injuries)

    if not reasons:
        reasons.append("Mild or baseline observations without acute red flags")

    if urgency == "Now":
        action = (
            f"Seek **immediate 24-hour emergency veterinary care** for {pet['name']}. "
            "Do not wait to see if symptoms pass; call the ER clinic while en route."
        )
    elif urgency == "Soon":
        action = (
            f"Schedule a veterinary appointment **within 24–48 hours** for {pet['name']} (or sooner if vomiting, pain, or lethargy worsens). "
            "Keep fresh water accessible and monitor closely."
        )
    else:
        action = (
            f"**Monitor at home** over the next 12–24 hours. Log appetite, water, stool, and energy in the Habit Tracker. "
            "Escalate to a vet immediately if any new warning signs appear."
        )

    return {
        "urgency": urgency,
        "reasons": reasons,
        "red_flags": red_flags,
        "recommended_action": action,
        "emergency_directory": EMERGENCY_DIRECTORY if urgency == "Now" else None,
        "disclaimer": "Triage guidance is educational and does not replace a veterinary physical examination.",
    }


def build_urgency_reasoning(urgency: str, red_flags: list[dict], message: str, articles: list[dict], species: str = "") -> str:
    """Build a transparent, owner-readable explanation for why a triage urgency tier was chosen."""
    parts = []
    if red_flags:
        cats = ", ".join(rf.get("category", "Red Flag") for rf in red_flags)
        parts.append(f"Matched urgent emergency signal(s): {cats}.")
    elif urgency == "Now":
        parts.append("Clinical text indicates an acute or potentially life-threatening symptom requiring immediate 24-hour veterinary assessment.")
    elif urgency == "Soon":
        msg_l = (message or "").lower()
        cues = []
        for word, label in (
            ("vomit", "vomiting"), ("diarrhea", "diarrhea"), ("eat", "reduced appetite"),
            ("appetite", "appetite change"), ("poop", "stool/bowel change"), ("limp", "limping/pain"),
            ("ear", "ear irritation"), ("eye", "eye irritation"), ("scratch", "skin/itch"),
            ("letharg", "lethargy"), ("urine", "urinary symptoms"),
        ):
            if word in msg_l and label not in cues:
                cues.append(label)
        cue_txt = ", ".join(cues[:4]) if cues else "persistent or multi-system symptom cues"
        parts.append(f"Classified as Soon (24–48h vet review) due to {cue_txt} without immediate red-flag collapse.")
    else:
        parts.append("Classified as Monitor because no acute red-flag or urgent clinical cues were detected in this message.")

    if species in ("rabbit", "bird", "reptile", "fish", "small_mammal"):
        parts.append(f"Species context ({species}) is factored in because small/exotic pets mask illness until advanced.")
    if articles:
        titles = "; ".join(a.get("source_title", "") for a in articles[:2] if a.get("source_title"))
        if titles:
            parts.append(f"Grounded against: {titles}.")
    return " ".join(parts)


def get_latest_consent(conn: sqlite3.Connection) -> dict:
    row = conn.execute(
        "SELECT version, accepted_at FROM consent_logs WHERE version = ? ORDER BY id DESC LIMIT 1",
        (CONSENT_VERSION,),
    ).fetchone()
    if row:
        return {"accepted": True, "version": row["version"], "accepted_at": row["accepted_at"]}
    return {"accepted": False, "version": CONSENT_VERSION, "accepted_at": ""}


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)


def lookup_nearby_er_clinics(lat: float | None, lon: float | None, query_text: str = "") -> dict:
    """Query OpenStreetMap Nominatim + Overpass for real veterinary clinics with phone numbers."""
    resolved_label = ""
    if (lat is None or lon is None) and query_text.strip():
        try:
            q_url = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode({
                "format": "json",
                "limit": 1,
                "q": query_text.strip(),
            })
            req = urllib.request.Request(q_url, headers={"User-Agent": "FurryFriendPetCare/1.0"})
            with urllib.request.urlopen(req, timeout=6) as resp:
                geo = json.loads(resp.read().decode("utf-8"))
            if geo:
                lat = float(geo[0]["lat"])
                lon = float(geo[0]["lon"])
                resolved_label = geo[0].get("display_name", query_text.strip())
            else:
                return {
                    "clinics": [],
                    "fallback_directory": EMERGENCY_DIRECTORY,
                    "note": f"Could not find location '{query_text.strip()}'. Try a city + state or postal code.",
                }
        except Exception:
            return {
                "clinics": [],
                "fallback_directory": EMERGENCY_DIRECTORY,
                "note": "Location geocoding is temporarily unreachable. Use the Maps link or hotlines below.",
            }

    if lat is None or lon is None:
        return {"clinics": [], "fallback_directory": EMERGENCY_DIRECTORY, "note": "Latitude/longitude or location query required."}

    overpass_q = (
        f'[out:json][timeout:8];('
        f'node["amenity"="veterinary"](around:25000,{lat},{lon});'
        f'way["amenity"="veterinary"](around:25000,{lat},{lon});'
        f');out center tags;'
    )
    endpoints = (
        "https://overpass-api.de/api/interpreter",
        "https://overpass.kumi.systems/api/interpreter",
    )
    elements = None
    for ep in endpoints:
        try:
            req = urllib.request.Request(
                ep,
                data=overpass_q.encode("utf-8"),
                headers={"User-Agent": "FurryFriendPetCare/1.0", "Content-Type": "text/plain; charset=utf-8"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=9) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
                elements = payload.get("elements", [])
                break
        except Exception:
            continue

    if elements is None:
        return {
            "clinics": [],
            "lat": lat,
            "lon": lon,
            "resolved_label": resolved_label,
            "fallback_directory": EMERGENCY_DIRECTORY,
            "note": "Live clinic directory lookup is unavailable offline or rate-limited. Use the Google Maps link and 24/7 hotlines below.",
        }

    clinics = []
    seen = set()
    for el in elements:
        tags = el.get("tags") or {}
        name = (tags.get("name") or "Veterinary Clinic").strip()
        elat = el.get("lat") if el.get("lat") is not None else (el.get("center") or {}).get("lat")
        elon = el.get("lon") if el.get("lon") is not None else (el.get("center") or {}).get("lon")
        if elat is None or elon is None:
            continue
        key = (name.lower(), round(float(elat), 3), round(float(elon), 3))
        if key in seen:
            continue
        seen.add(key)

        phone = (tags.get("phone") or tags.get("contact:phone") or tags.get("contact:mobile") or "").strip()
        hours = (tags.get("opening_hours") or "").strip()
        is_er = (
            tags.get("emergency") == "yes"
            or "24/7" in hours
            or any(k in name.lower() for k in ("emergency", "24", "critical", "urgent", "er ", "specialty"))
        )
        addr_parts = [
            " ".join(p for p in (tags.get("addr:housenumber", ""), tags.get("addr:street", "")) if p).strip(),
            tags.get("addr:city", ""),
            tags.get("addr:postcode", ""),
        ]
        address = ", ".join(p for p in addr_parts if p)
        dist_km = _haversine_km(lat, lon, float(elat), float(elon))
        clinics.append({
            "name": name,
            "phone": phone,
            "hours": hours or ("24/7 suspected" if is_er else "Call to confirm hours"),
            "is_emergency": is_er,
            "address": address or "Address on map pin",
            "distance_km": dist_km,
            "distance_mi": round(dist_km * 0.621371, 1),
            "lat": float(elat),
            "lon": float(elon),
            "maps_url": f"https://www.google.com/maps/search/?api=1&query={elat},{elon}",
            "website": (tags.get("website") or tags.get("contact:website") or "").strip(),
        })

    clinics.sort(key=lambda c: (not c["is_emergency"], not bool(c["phone"]), c["distance_km"]))
    return {
        "clinics": clinics[:15],
        "lat": lat,
        "lon": lon,
        "resolved_label": resolved_label,
        "source": "OpenStreetMap Live Veterinary Directory",
        "fallback_directory": EMERGENCY_DIRECTORY,
    }


def evaluate_behavior_triage(pet: dict, payload: dict) -> dict:
    """Separate normal-but-frustrating behaviors from pain, fear, or medical flags."""
    behavior = (payload.get("behavior_desc") or "").lower()
    onset = payload.get("onset", "Gradual / always done this")
    touch_sensitive = bool(payload.get("touch_sensitive", False))
    appetite_change = bool(payload.get("appetite_change", False))

    medical_flags = []
    if onset == "Sudden overnight change":
        medical_flags.append("Sudden behavior shifts often reflect underlying pain, nausea, dental ache, or neurological/endocrine changes.")
    if touch_sensitive:
        medical_flags.append("Flinching, growling, or biting when a specific body part is touched is a strong pain indicator.")
    if appetite_change:
        medical_flags.append("Concurrent appetite, litter, or sleep changes point toward medical illness rather than pure training issues.")
    if any(k in behavior for k in ("pee", "litter", "accident", "pluck", "head press", "circling", "limp", "pant", "hide")):
        medical_flags.append("House-soiling, feather plucking, hiding, or repetitive head/pacing signs frequently have medical or chronic stress triggers.")

    if medical_flags:
        classification = "Possible Pain, Fear, or Medical Trigger — Vet Check Recommended"
        urgency = "Soon"
        next_steps = [
            "Book a wellness/pain screen with your veterinarian before starting behavioral correction.",
            "Give your pet quiet space and avoid scolding or forcing handling around sensitive zones.",
            "Log exact triggers, time of day, and body posture in Behavior History to share with your vet.",
        ]
    else:
        classification = "Normal Species Behavior (Frustrating, Not Emergency) — Positive Training Plan"
        urgency = "Monitor"
        next_steps = [
            "Meet species enrichment & exercise needs first (sniff walks, foraging puzzles, scratching posts, chew toys).",
            "Redirect unwanted actions onto an appropriate target and reward calm behavior immediately.",
            "Follow a step-by-step positive reinforcement plan in the Behavior & Training tab.",
        ]

    return {
        "classification": classification,
        "urgency": urgency,
        "medical_flags": medical_flags,
        "next_steps": next_steps,
    }


class FurryFriendHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=STATIC_DIR, **kwargs)

    def log_message(self, format: str, *args) -> None:
        # Keep console output clean
        pass

    def _accepts_gzip(self) -> bool:
        return "gzip" in (self.headers.get("Accept-Encoding") or "").lower()

    def _send_json(self, data: dict | list, status: int = 200, extra_headers: list[tuple[str, str]] | None = None) -> None:
        body = json.dumps(data, separators=(",", ":")).encode("utf-8")
        use_gzip = len(body) >= 512 and self._accepts_gzip()
        if use_gzip:
            body = gzip.compress(body, compresslevel=6)
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        if use_gzip:
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Vary", "Accept-Encoding")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for hk, hv in (extra_headers or []):
            self.send_header(hk, hv)
        self.end_headers()
        self.wfile.write(body)

    def _serve_static_optimized(self, rel_path: str) -> bool:
        clean = rel_path.lstrip("/") or "index.html"
        target = os.path.abspath(os.path.join(STATIC_DIR, clean))
        static_root = os.path.abspath(STATIC_DIR)
        if not target.startswith(static_root) or not os.path.isfile(target):
            return False

        st = os.stat(target)
        mtime_ns = getattr(st, "st_mtime_ns", int(st.st_mtime * 1_000_000_000))
        size = st.st_size
        etag = f'W/"{mtime_ns}-{size}"'
        cache_hdr = "no-cache" if clean in ("index.html", "sw.js", "manifest.json") else "public, max-age=3600"

        inm = (self.headers.get("If-None-Match") or "").strip()
        if inm == etag:
            self.send_response(304)
            self.send_header("ETag", etag)
            self.send_header("Cache-Control", cache_hdr)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            return True

        ctype, _ = mimetypes.guess_type(target)
        ctype = ctype or "application/octet-stream"
        compressible = ctype.startswith("text/") or ctype in (
            "application/javascript",
            "text/javascript",
            "application/json",
            "image/svg+xml",
        )

        with _STATIC_CACHE_LOCK:
            cached = _STATIC_CACHE.get(target)
            if cached and cached[0] == mtime_ns and cached[1] == size:
                raw_bytes, gz_bytes = cached[2], cached[3]
            else:
                with open(target, "rb") as f:
                    raw_bytes = f.read()
                gz_bytes = gzip.compress(raw_bytes, compresslevel=6) if (compressible and len(raw_bytes) >= 512) else b""
                _STATIC_CACHE[target] = (mtime_ns, size, raw_bytes, gz_bytes)

        use_gzip = bool(gz_bytes) and self._accepts_gzip()
        out = gz_bytes if use_gzip else raw_bytes

        self.send_response(200)
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
            self.send_header("Content-Type", f"{ctype}; charset=utf-8")
        else:
            self.send_header("Content-Type", ctype)
        if use_gzip:
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Vary", "Accept-Encoding")
        self.send_header("Content-Length", str(len(out)))
        self.send_header("ETag", etag)
        self.send_header("Cache-Control", cache_hdr)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(out)
        return True

    def _get_session_token(self) -> str:
        raw_cookie = self.headers.get("Cookie", "")
        if not raw_cookie:
            return ""
        c = SimpleCookie()
        try:
            c.load(raw_cookie)
        except Exception:
            return ""
        morsel = c.get("ff_session")
        return morsel.value if morsel else ""

    def _get_session_user(self, conn: sqlite3.Connection) -> dict | None:
        token = self._get_session_token()
        if not token:
            return None
        thash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        row = conn.execute(
            """
            SELECT u.id, u.email, u.display_name, u.household_id, h.name AS household_name, h.invite_code
            FROM sessions s
            JOIN users u ON u.id = s.user_id
            JOIN households h ON h.id = u.household_id
            WHERE s.token_hash = ? AND s.expires_at > ?
            """,
            (thash, datetime.utcnow().isoformat()),
        ).fetchone()
        if not row:
            return None
        user = dict(row)
        members = [
            dict(r)
            for r in conn.execute(
                "SELECT display_name, email FROM users WHERE household_id = ? ORDER BY id ASC",
                (user["household_id"],),
            ).fetchall()
        ]
        user["members"] = members
        return user

    def _scope_household_id(self, conn: sqlite3.Connection) -> int | None:
        u = self._get_session_user(conn)
        return u["household_id"] if u else None

    def _session_cookie_header(self, token: str, max_age: int = 2592000) -> tuple[str, str]:
        secure = "; Secure" if self.headers.get("X-Forwarded-Proto", "").lower() == "https" else ""
        return ("Set-Cookie", f"ff_session={token}; HttpOnly; Path=/; SameSite=Lax; Max-Age={max_age}{secure}")

    def _clear_cookie_header(self) -> tuple[str, str]:
        return ("Set-Cookie", "ff_session=; HttpOnly; Path=/; SameSite=Lax; Max-Age=0")

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/healthz":
            self._send_json({"ok": True, "service": "furry-friend", "boot_id": SERVER_BOOT_ID})
            return

        if path == "/api/bootstrap":
            with DB_LOCK:
                conn = get_conn()
                session_user = self._get_session_user(conn)
                hid = session_user["household_id"] if session_user else None
                if hid is None:
                    pets = [dict(r) for r in conn.execute("SELECT * FROM pets WHERE household_id IS NULL ORDER BY id ASC").fetchall()]
                else:
                    pets = [dict(r) for r in conn.execute("SELECT * FROM pets WHERE household_id = ? ORDER BY id ASC", (hid,)).fetchall()]
                settings = get_settings_dict(conn)
                safe_settings = dict(settings)
                has_db_key = bool(safe_settings.get("llm_api_key"))
                env_providers = get_configured_env_providers()
                ui_keys_enabled = allow_ui_llm_keys()
                safe_settings["client_key_input_enabled"] = ui_keys_enabled
                safe_settings["configured_env_providers"] = env_providers
                safe_settings["has_legacy_db_key"] = has_db_key
                if ui_keys_enabled and has_db_key:
                    safe_settings["llm_api_key_masked"] = "••••••••" + safe_settings["llm_api_key"][-4:] if len(safe_settings["llm_api_key"]) > 4 else "Configured"
                elif env_providers:
                    safe_settings["llm_api_key_masked"] = f"Server Env ({', '.join(env_providers)})"
                else:
                    safe_settings["llm_api_key_masked"] = ""
                safe_settings.pop("llm_api_key", None)

                pet_data = {
                    str(p["id"]): {
                        "messages": [],
                        "records": [],
                        "reminders": [],
                        "habits": [],
                        "behaviors": [],
                        "handoffs": [],
                        "insurance": None,
                        "expenses": [],
                    }
                    for p in pets
                }
                if pets:
                    pet_ids = [p["id"] for p in pets]
                    ph = ",".join("?" for _ in pet_ids)
                    for r in conn.execute(f"SELECT * FROM chat_messages WHERE pet_id IN ({ph}) ORDER BY id ASC", pet_ids):
                        m = dict(r)
                        m["sources"] = json.loads(m.pop("sources_json", "[]") or "[]")
                        m["red_flags"] = json.loads(m.pop("red_flags_json", "[]") or "[]")
                        m["follow_ups"] = json.loads(m.pop("follow_ups_json", "[]") or "[]")
                        pet_data[str(m["pet_id"])]["messages"].append(m)
                    for r in conn.execute(f"SELECT * FROM health_records WHERE pet_id IN ({ph}) ORDER BY record_date DESC, id DESC", pet_ids):
                        d = dict(r)
                        pet_data[str(d["pet_id"])]["records"].append(d)
                    for r in conn.execute(f"SELECT * FROM reminders WHERE pet_id IN ({ph}) ORDER BY id DESC", pet_ids):
                        d = dict(r)
                        pet_data[str(d["pet_id"])]["reminders"].append(d)
                    for r in conn.execute(f"SELECT * FROM habit_logs WHERE pet_id IN ({ph}) ORDER BY id DESC", pet_ids):
                        d = dict(r)
                        pet_data[str(d["pet_id"])]["habits"].append(d)
                    for r in conn.execute(f"SELECT * FROM behavior_logs WHERE pet_id IN ({ph}) ORDER BY id DESC", pet_ids):
                        d = dict(r)
                        pet_data[str(d["pet_id"])]["behaviors"].append(d)
                    for r in conn.execute(f"SELECT * FROM vet_handoffs WHERE pet_id IN ({ph}) ORDER BY id DESC", pet_ids):
                        d = dict(r)
                        pet_data[str(d["pet_id"])]["handoffs"].append(d)
                    for r in conn.execute(f"SELECT * FROM insurance_policies WHERE pet_id IN ({ph})", pet_ids):
                        d = dict(r)
                        pet_data[str(d["pet_id"])]["insurance"] = d
                    for r in conn.execute(f"SELECT * FROM expenses WHERE pet_id IN ({ph}) ORDER BY expense_date DESC, id DESC", pet_ids):
                        d = dict(r)
                        pet_data[str(d["pet_id"])]["expenses"].append(d)
                consent_info = get_latest_consent(conn)
                conn.close()

            port_num = self.server.server_port if hasattr(self.server, "server_port") else 8080
            self._send_json({
                "species_catalog": SPECIES_CATALOG,
                "vaccine_templates": VACCINE_PARASITE_TEMPLATES,
                "training_plans": TRAINING_PLANS,
                "post_visit_protocols": POST_VISIT_PROTOCOLS,
                "knowledge_base": VET_KNOWLEDGE_ARTICLES,
                "toxic_substances": TOXIC_SUBSTANCES,
                "emergency_directory": EMERGENCY_DIRECTORY,
                "consent": consent_info,
                "user": session_user,
                "boot_id": SERVER_BOOT_ID,
                "db_ephemeral_hint": bool(os.environ.get("RENDER") and not os.environ.get("FURRY_FRIEND_DB")),
                "pets": pets,
                "pet_data": pet_data,
                "settings": safe_settings,
                "network_urls": get_lan_urls(port_num),
                "image_engine": "Pillow ROI + Exposure/Sharpness" if HAS_PIL else "Standard Metadata",
            })
            return

        if path == "/api/toxins":
            qs = parse_qs(parsed.query)
            q = (qs.get("q", [""])[0] or "").strip().lower()
            sp = (qs.get("species", [""])[0] or "").strip().lower()
            check_sp = bool(sp and sp != "all")
            matches = [
                item
                for item, sp_set, hay in _TOXIN_INDEX
                if (not check_sp or sp in sp_set) and (not q or q in hay)
            ]
            self._send_json({"toxins": matches})
            return

        if path == "/api/er-clinics":
            qs = parse_qs(parsed.query)
            q_loc = (qs.get("q", [""])[0] or "").strip()
            lat_s = (qs.get("lat", [""])[0] or "").strip()
            lon_s = (qs.get("lon", [""])[0] or "").strip()
            lat_v = lon_v = None
            if lat_s or lon_s:
                try:
                    lat_v = float(lat_s)
                    lon_v = float(lon_s)
                    if not (-90.0 <= lat_v <= 90.0 and -180.0 <= lon_v <= 180.0):
                        raise ValueError("out of range")
                except ValueError:
                    self._send_json({"error": "Invalid lat/lon coordinates"}, 400)
                    return
            elif not q_loc:
                self._send_json({"error": "Provide lat & lon or a location query 'q'"}, 400)
                return
            self._send_json(lookup_nearby_er_clinics(lat_v, lon_v, q_loc))
            return

        if path == "/api/privacy/export-all":
            with DB_LOCK:
                conn = get_conn()
                hid = self._scope_household_id(conn)
                if hid is None:
                    pets = [dict(r) for r in conn.execute("SELECT * FROM pets WHERE household_id IS NULL ORDER BY id ASC").fetchall()]
                else:
                    pets = [dict(r) for r in conn.execute("SELECT * FROM pets WHERE household_id = ? ORDER BY id ASC", (hid,)).fetchall()]
                bundle = []
                for p in pets:
                    pid = p["id"]
                    bundle.append({
                        "pet": p,
                        "chat_history": [dict(r) for r in conn.execute("SELECT * FROM chat_messages WHERE pet_id = ? ORDER BY id ASC", (pid,)).fetchall()],
                        "health_records": [dict(r) for r in conn.execute("SELECT * FROM health_records WHERE pet_id = ? ORDER BY id ASC", (pid,)).fetchall()],
                        "reminders": [dict(r) for r in conn.execute("SELECT * FROM reminders WHERE pet_id = ? ORDER BY id ASC", (pid,)).fetchall()],
                        "habit_logs": [dict(r) for r in conn.execute("SELECT * FROM habit_logs WHERE pet_id = ? ORDER BY id ASC", (pid,)).fetchall()],
                        "behavior_logs": [dict(r) for r in conn.execute("SELECT * FROM behavior_logs WHERE pet_id = ? ORDER BY id ASC", (pid,)).fetchall()],
                        "handoffs": [dict(r) for r in conn.execute("SELECT * FROM vet_handoffs WHERE pet_id = ? ORDER BY id ASC", (pid,)).fetchall()],
                        "insurance": dict(r) if (r := conn.execute("SELECT * FROM insurance_policies WHERE pet_id = ?", (pid,)).fetchone()) else None,
                        "expenses": [dict(r) for r in conn.execute("SELECT * FROM expenses WHERE pet_id = ? ORDER BY id ASC", (pid,)).fetchall()],
                    })
                conn.close()
            self._send_json({
                "schema_version": 2,
                "app": "furry-friend",
                "exported_at": now_iso(),
                "pets": bundle,
            })
            return

        if path.startswith("/api/privacy/export/"):
            try:
                pid = int(path.rsplit("/", 1)[-1])
            except ValueError:
                self._send_json({"error": "Invalid pet id"}, 400)
                return
            with DB_LOCK:
                conn = get_conn()
                hid = self._scope_household_id(conn)
                if not pet_in_scope(conn, pid, hid):
                    conn.close()
                    self._send_json({"error": "Pet not found"}, 404)
                    return
                ctx = get_pet_context(conn, pid)
                if not ctx:
                    conn.close()
                    self._send_json({"error": "Pet not found"}, 404)
                    return
                msgs = [dict(r) for r in conn.execute("SELECT id, role, content, urgency, feedback, created_at FROM chat_messages WHERE pet_id = ?", (pid,)).fetchall()]
                recs = [dict(r) for r in conn.execute("SELECT id, record_type, title, record_date, weight_kg, notes FROM health_records WHERE pet_id = ?", (pid,)).fetchall()]
                rems = [dict(r) for r in conn.execute("SELECT * FROM reminders WHERE pet_id = ?", (pid,)).fetchall()]
                habs = [dict(r) for r in conn.execute("SELECT * FROM habit_logs WHERE pet_id = ?", (pid,)).fetchall()]
                behs = [dict(r) for r in conn.execute("SELECT * FROM behavior_logs WHERE pet_id = ?", (pid,)).fetchall()]
                conn.close()
            self._send_json({
                "exported_at": now_iso(),
                "pet": ctx["pet"],
                "chat_history": msgs,
                "health_records": recs,
                "reminders": rems,
                "habit_logs": habs,
                "behavior_logs": behs,
            })
            return

        # Serve static files with gzip + ETag caching; fallback to index.html for SPA routing
        if path == "/":
            path = "/index.html"
        if self._serve_static_optimized(path):
            return
        if self._serve_static_optimized("/index.html"):
            return
        return super().do_GET()

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        data = self._read_json()

        if path == "/api/auth/register":
            email = str(data.get("email") or "").strip().lower()
            display_name = str(data.get("display_name") or "").strip() or (email.split("@")[0] if "@" in email else "Pet Owner")
            password = str(data.get("password") or "")
            invite_code = str(data.get("invite_code") or "").strip().upper()
            household_name = str(data.get("household_name") or "").strip() or f"{display_name}'s Household"
            claim_guest = bool(data.get("claim_guest_pets", True))

            if not email or "@" not in email or len(password) < 6:
                self._send_json({"error": "Valid email and password (min 6 characters) are required."}, 400)
                return

            token = secrets.token_urlsafe(32)
            thash = hashlib.sha256(token.encode("utf-8")).hexdigest()
            expires = (datetime.utcnow() + timedelta(days=30)).isoformat()

            with DB_LOCK:
                conn = get_conn()
                if conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
                    conn.close()
                    self._send_json({"error": "An account with this email already exists. Try signing in."}, 409)
                    return
                cur = conn.cursor()
                if invite_code:
                    hh = conn.execute("SELECT id FROM households WHERE invite_code = ?", (invite_code,)).fetchone()
                    if not hh:
                        conn.close()
                        self._send_json({"error": "Invalid household invite code."}, 404)
                        return
                    hid = hh["id"]
                else:
                    code = _generate_invite_code(conn)
                    cur.execute(
                        "INSERT INTO households (name, invite_code, created_at) VALUES (?, ?, ?)",
                        (household_name, code, now_iso()),
                    )
                    hid = cur.lastrowid
                    if claim_guest:
                        _copy_guest_pets_to_household(conn, hid)

                cur.execute(
                    "INSERT INTO users (email, display_name, password_hash, household_id, created_at) VALUES (?, ?, ?, ?, ?)",
                    (email, display_name, _hash_password(password), hid, now_iso()),
                )
                uid = cur.lastrowid
                cur.execute(
                    "INSERT INTO sessions (token_hash, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)",
                    (thash, uid, expires, now_iso()),
                )
                conn.commit()
                user_row = dict(conn.execute(
                    """
                    SELECT u.id, u.email, u.display_name, u.household_id, h.name AS household_name, h.invite_code
                    FROM users u JOIN households h ON h.id = u.household_id WHERE u.id = ?
                    """,
                    (uid,),
                ).fetchone())
                user_row["members"] = [dict(r) for r in conn.execute("SELECT display_name, email FROM users WHERE household_id = ?", (hid,)).fetchall()]
                conn.close()

            self._send_json({"ok": True, "user": user_row}, 201, extra_headers=[self._session_cookie_header(token)])
            return

        if path == "/api/auth/login":
            email = str(data.get("email") or "").strip().lower()
            password = str(data.get("password") or "")
            if not email or not password:
                self._send_json({"error": "Email and password required."}, 400)
                return
            token = secrets.token_urlsafe(32)
            thash = hashlib.sha256(token.encode("utf-8")).hexdigest()
            expires = (datetime.utcnow() + timedelta(days=30)).isoformat()
            with DB_LOCK:
                conn = get_conn()
                row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
                if not row or not _verify_password(password, row["password_hash"]):
                    conn.close()
                    self._send_json({"error": "Invalid email or password."}, 401)
                    return
                conn.execute(
                    "INSERT INTO sessions (token_hash, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)",
                    (thash, row["id"], expires, now_iso()),
                )
                conn.commit()
                user_row = dict(conn.execute(
                    """
                    SELECT u.id, u.email, u.display_name, u.household_id, h.name AS household_name, h.invite_code
                    FROM users u JOIN households h ON h.id = u.household_id WHERE u.id = ?
                    """,
                    (row["id"],),
                ).fetchone())
                user_row["members"] = [dict(r) for r in conn.execute("SELECT display_name, email FROM users WHERE household_id = ?", (user_row["household_id"],)).fetchall()]
                conn.close()
            self._send_json({"ok": True, "user": user_row}, 200, extra_headers=[self._session_cookie_header(token)])
            return

        if path == "/api/auth/logout":
            token = self._get_session_token()
            if token:
                thash = hashlib.sha256(token.encode("utf-8")).hexdigest()
                with DB_LOCK:
                    conn = get_conn()
                    conn.execute("DELETE FROM sessions WHERE token_hash = ?", (thash,))
                    conn.commit()
                    conn.close()
            self._send_json({"ok": True}, 200, extra_headers=[self._clear_cookie_header()])
            return

        if path == "/api/auth/household/join":
            invite_code = str(data.get("invite_code") or "").strip().upper()
            if not invite_code:
                self._send_json({"error": "Invite code is required."}, 400)
                return
            with DB_LOCK:
                conn = get_conn()
                user = self._get_session_user(conn)
                if not user:
                    conn.close()
                    self._send_json({"error": "Sign in required to join a household."}, 401)
                    return
                hh = conn.execute("SELECT * FROM households WHERE invite_code = ?", (invite_code,)).fetchone()
                if not hh:
                    conn.close()
                    self._send_json({"error": "Household invite code not found."}, 404)
                    return
                conn.execute("UPDATE users SET household_id = ? WHERE id = ?", (hh["id"], user["id"]))
                conn.commit()
                updated = self._get_session_user(conn)
                conn.close()
            self._send_json({"ok": True, "user": updated})
            return

        if path == "/api/auth/household/rotate-code":
            with DB_LOCK:
                conn = get_conn()
                user = self._get_session_user(conn)
                if not user:
                    conn.close()
                    self._send_json({"error": "Sign in required."}, 401)
                    return
                new_code = _generate_invite_code(conn)
                conn.execute("UPDATE households SET invite_code = ? WHERE id = ?", (new_code, user["household_id"]))
                conn.commit()
                updated = self._get_session_user(conn)
                conn.close()
            self._send_json({"ok": True, "invite_code": new_code, "user": updated})
            return

        if path == "/api/pets":
            name = (data.get("name") or "").strip()
            species = data.get("species", "dog")
            if not name or species not in SPECIES_CATALOG:
                self._send_json({"error": "Valid pet name and species are required."}, 400)
                return
            breed = data.get("breed") or SPECIES_CATALOG[species]["breeds"][0]["id"]
            age_years = float(data.get("age_years") or 1.0)
            age_stage = data.get("age_stage") or "adult"
            weight_kg = float(data.get("weight_kg") or 5.0)
            with DB_LOCK:
                conn = get_conn()
                hid = self._scope_household_id(conn)
                cur = conn.cursor()
                cur.execute(
                    """
                    INSERT INTO pets (name, species, breed, age_years, age_stage, weight_kg, allergies, conditions, medications, food, activity_level, lifestyle, household_id, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        name,
                        species,
                        breed,
                        age_years,
                        age_stage,
                        weight_kg,
                        data.get("allergies", ""),
                        data.get("conditions", ""),
                        data.get("medications", ""),
                        data.get("food", ""),
                        data.get("activity_level", "Moderate"),
                        data.get("lifestyle", "Indoor"),
                        hid,
                        now_iso(),
                    ),
                )
                pid = cur.lastrowid
                # Add initial welcome message for this pet
                species_label = SPECIES_CATALOG[species]["label"]
                cur.execute(
                    """
                    INSERT INTO chat_messages (pet_id, role, content, urgency, sources_json, red_flags_json, created_at)
                    VALUES (?, 'assistant', ?, 'Monitor', ?, '[]', ?)
                    """,
                    (
                        pid,
                        f"Welcome **{name}**! I've configured your personalized **{species_label}** profile ({weight_kg} kg). Ask me anything about symptoms, nutrition, behavior, vaccines, or upload a photo for a preliminary check.",
                        json.dumps([{"source_type": "Clinic Policy", "source_title": "Furry Friend Medical Disclaimer & Safety Standard"}]),
                        now_iso(),
                    ),
                )
                conn.commit()
                pet = dict(conn.execute("SELECT * FROM pets WHERE id = ?", (pid,)).fetchone())
                conn.close()
            self._send_json({"pet": pet}, 201)
            return

        if path == "/api/chat":
            pet_id = int(data.get("pet_id") or 0)
            message = (data.get("message") or "").strip()
            body_area = (data.get("body_area") or "").strip()
            image_data_url = data.get("image_data_url") or ""
            if not pet_id or (not message and not image_data_url):
                self._send_json({"error": "pet_id and message or image required."}, 400)
                return

            with DB_LOCK:
                conn = get_conn()
                hid = self._scope_household_id(conn)
                if not pet_in_scope(conn, pet_id, hid):
                    conn.close()
                    self._send_json({"error": "Pet not found."}, 404)
                    return
                ctx = get_pet_context(conn, pet_id)
                settings = get_settings_dict(conn)

            personalize = settings.get("privacy_personalization", "true") == "true"
            retain_photo = settings.get("privacy_photo_retention", "true") == "true"

            norm_q = normalize_pet_query(message)
            red_flags = detect_red_flags(norm_q)
            articles = retrieve_relevant_articles(ctx["pet"]["species"], f"{norm_q} {body_area}", limit=3)
            sources = [
                {
                    "source_type": a["source_type"],
                    "source_title": a["source_title"],
                    "summary": a["summary"],
                    "url": _article_reference_url(a),
                }
                for a in articles
            ]
            image_analysis = analyze_uploaded_image(image_data_url, body_area) if image_data_url else None

            web_enabled = settings.get("internet_search_enabled", "true") == "true"
            web_results = []
            web_findings = []
            non_pet = is_non_pet_query(norm_q, ctx, has_image=bool(image_data_url))

            system_prompt = build_system_prompt(
                ctx, articles, red_flags, personalize, body_area,
                image_analysis=image_analysis,
            )
            # For urgent red-flag emergencies under auto internet_ai (or off-topic queries), use deterministic handling immediately
            if (red_flags and settings.get("llm_provider", "internet_ai") == "internet_ai") or non_pet:
                llm_reply, llm_err = None, None
            else:
                llm_reply, llm_err = call_external_llm(
                    settings,
                    system_prompt,
                    ctx["history"] if personalize else [],
                    message or f"Please perform a preliminary visual check of this {body_area or 'pet'} photo.",
                    image_data_url,
                )

            urgency = "Monitor"
            if llm_reply:
                reply_text = llm_reply
                if red_flags or "**now**" in llm_reply.lower() or "urgency: now" in llm_reply.lower():
                    urgency = "Now"
                elif "**soon**" in llm_reply.lower() or "urgency: soon" in llm_reply.lower():
                    urgency = "Soon"
            else:
                # Only do a silent lookup for specific external clinical/medication queries when no active LLM replied
                if web_enabled and message and not image_data_url and not red_flags and not non_pet and _needs_silent_web_lookup(norm_q):
                    sp_lbl = ctx["species_info"].get("label", ctx["pet"]["species"])
                    br_nm = ctx["breed_info"].get("name", ctx["pet"]["breed"])
                    web_results = search_web_context(message, sp_lbl, br_nm, pet_name=ctx["pet"]["name"])
                    web_findings = extract_relevant_findings(message, sp_lbl, ctx["pet"]["name"], web_results, limit=3)
                    for wr in web_results[:3]:
                        if wr.get("url"):
                            sources.append({
                                "source_type": wr.get("source_type", "Live Web Source"),
                                "source_title": wr.get("source_title", "Web Reference"),
                                "summary": wr.get("summary", ""),
                                "url": wr.get("url", ""),
                            })
                reply_text, urgency = generate_builtin_clinical_response(
                    ctx,
                    message,
                    articles,
                    red_flags,
                    personalize,
                    body_area=body_area,
                    has_image=bool(image_data_url),
                    image_analysis=image_analysis,
                    web_results=web_results,
                    web_findings=web_findings,
                )
                if llm_err:
                    reply_text += f"\n\n*Fallback note: {llm_err}*"

            if non_pet:
                sources = []
                urgency_reason = ""
            else:
                urgency_reason = build_urgency_reasoning(urgency, red_flags, norm_q, articles, ctx["pet"].get("species", ""))

            follow_ups = build_follow_up_questions(norm_q, ctx["pet"], urgency, is_non_pet=non_pet, has_red_flags=bool(red_flags))
            engine_used = "Online LLM" if llm_reply else "Offline Clinical Engine"
            stored_img = image_data_url if (image_data_url and retain_photo and len(image_data_url) < 950000) else ""

            with DB_LOCK:
                conn = get_conn()
                cur = conn.cursor()
                cur.execute(
                    """
                    INSERT INTO chat_messages (pet_id, role, content, urgency, urgency_reason, sources_json, red_flags_json, follow_ups_json, engine_used, body_area, has_image, image_preview, created_at)
                    VALUES (?, 'user', ?, '', '', '[]', '[]', '[]', '', ?, ?, ?, ?)
                    """,
                    (pet_id, message or f"[Uploaded {body_area or 'care'} photo for visual check]", body_area, 1 if image_data_url else 0, stored_img, now_iso()),
                )
                user_msg_id = cur.lastrowid
                cur.execute(
                    """
                    INSERT INTO chat_messages (pet_id, role, content, urgency, urgency_reason, sources_json, red_flags_json, follow_ups_json, engine_used, body_area, has_image, image_preview, created_at)
                    VALUES (?, 'assistant', ?, ?, ?, ?, ?, ?, ?, ?, 0, '', ?)
                    """,
                    (pet_id, reply_text, urgency, urgency_reason, json.dumps(sources), json.dumps(red_flags), json.dumps(follow_ups), engine_used, body_area, now_iso()),
                )
                assistant_msg_id = cur.lastrowid
                conn.commit()
                conn.close()

            self._send_json({
                "user_message_id": user_msg_id,
                "assistant_message_id": assistant_msg_id,
                "reply": reply_text,
                "urgency": urgency,
                "urgency_reason": urgency_reason,
                "engine_used": engine_used,
                "sources": sources,
                "red_flags": red_flags,
                "follow_ups": follow_ups,
                "image_analysis": image_analysis,
                "emergency": bool(red_flags) or urgency == "Now",
                "emergency_directory": EMERGENCY_DIRECTORY if (red_flags or urgency == "Now") else None,
            })
            return

        if path == "/api/triage":
            pet_id = int(data.get("pet_id") or 0)
            with DB_LOCK:
                conn = get_conn()
                hid = self._scope_household_id(conn)
                if not pet_in_scope(conn, pet_id, hid):
                    conn.close()
                    self._send_json({"error": "Pet not found"}, 404)
                    return
                ctx = get_pet_context(conn, pet_id)
                result = evaluate_structured_triage(ctx["pet"], data)
                combined_q = " ".join(str(data.get(k) or "") for k in ("chief_complaint", "appetite", "bathroom", "injuries", "medications_exposure"))
                triage_articles = retrieve_relevant_articles(ctx["pet"]["species"], combined_q, limit=2)
                sources = [
                    {"source_type": "Vet-Reviewed Article", "source_title": "AAHA / WSAVA Acute Symptom Triage Consensus", "summary": "Structured evaluation of appetite, hydration, elimination, energy, trauma, and toxin exposures to determine immediate ER vs 24–48h vs home monitoring urgency."},
                    *[{"source_type": a["source_type"], "source_title": a["source_title"], "summary": a["summary"]} for a in triage_articles],
                ]
                urgency_reason = (
                    f"Urgency '{result['urgency']}' assigned based on: {'; '.join(result['reasons'])}. "
                    f"Grounded against: {'; '.join(s['source_title'] for s in sources)}."
                )
                result["urgency_reason"] = urgency_reason
                result["sources"] = sources
                summary_md = (
                    f"### Structured Symptom Triage — Urgency: **{result['urgency']}**\n"
                    f"**Chief Concern:** {data.get('chief_complaint') or 'General check'}\n"
                    f"- **Appetite:** {data.get('appetite')} | **Drinking:** {data.get('drinking')} | **Bathroom:** {data.get('bathroom')}\n"
                    f"- **Energy:** {data.get('energy')} | **Visible Signs:** {data.get('injuries')}\n"
                    f"- **Meds/Exposures:** {data.get('medications_exposure') or 'None reported'}\n\n"
                    f"**Next Step:** {result['recommended_action']}\n\n"
                    f"**Why this urgency?** {urgency_reason}"
                )
                cur = conn.cursor()
                cur.execute(
                    """
                    INSERT INTO chat_messages (pet_id, role, content, urgency, urgency_reason, sources_json, red_flags_json, created_at)
                    VALUES (?, 'assistant', ?, ?, ?, ?, ?, ?)
                    """,
                    (pet_id, summary_md, result["urgency"], urgency_reason, json.dumps(sources), json.dumps(result["red_flags"]), now_iso()),
                )
                conn.commit()
                conn.close()
            self._send_json(result)
            return

        if path == "/api/records":
            pet_id = int(data.get("pet_id") or 0)
            if not pet_id or not data.get("title"):
                self._send_json({"error": "pet_id and title required"}, 400)
                return
            wt = data.get("weight_kg")
            wt_val = float(wt) if wt not in (None, "", 0, "0") else None
            with DB_LOCK:
                conn = get_conn()
                hid = self._scope_household_id(conn)
                if not pet_in_scope(conn, pet_id, hid):
                    conn.close()
                    self._send_json({"error": "Pet not found"}, 404)
                    return
                cur = conn.cursor()
                cur.execute(
                    """
                    INSERT INTO health_records (pet_id, record_type, title, record_date, weight_kg, notes, attachment_name, attachment_data, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        pet_id,
                        data.get("record_type", "Vaccination Certificate"),
                        data["title"],
                        data.get("record_date") or datetime.now().strftime("%Y-%m-%d"),
                        wt_val,
                        data.get("notes", ""),
                        data.get("attachment_name", ""),
                        data.get("attachment_data", "")[:450000],
                        now_iso(),
                    ),
                )
                if wt_val:
                    cur.execute("UPDATE pets SET weight_kg = ? WHERE id = ?", (wt_val, pet_id))
                conn.commit()
                rec = dict(conn.execute("SELECT * FROM health_records WHERE id = ?", (cur.lastrowid,)).fetchone())
                conn.close()
            self._send_json({"record": rec}, 201)
            return

        if path == "/api/reminders":
            pet_id = int(data.get("pet_id") or 0)
            if not pet_id or not data.get("title"):
                self._send_json({"error": "pet_id and title required"}, 400)
                return
            with DB_LOCK:
                conn = get_conn()
                hid = self._scope_household_id(conn)
                if not pet_in_scope(conn, pet_id, hid):
                    conn.close()
                    self._send_json({"error": "Pet not found"}, 404)
                    return
                cur = conn.cursor()
                cur.execute(
                    """
                    INSERT INTO reminders (pet_id, reminder_type, title, dosage, frequency, next_due, refills_left, status, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, 'active', ?)
                    """,
                    (
                        pet_id,
                        data.get("reminder_type", "Medication"),
                        data["title"],
                        data.get("dosage", ""),
                        data.get("frequency", "Daily"),
                        data.get("next_due") or datetime.now().strftime("%Y-%m-%d"),
                        int(data.get("refills_left") or 1),
                        now_iso(),
                    ),
                )
                conn.commit()
                rem = dict(conn.execute("SELECT * FROM reminders WHERE id = ?", (cur.lastrowid,)).fetchone())
                conn.close()
            self._send_json({"reminder": rem}, 201)
            return

        if path == "/api/habits":
            pet_id = int(data.get("pet_id") or 0)
            if not pet_id or not data.get("summary"):
                self._send_json({"error": "pet_id and summary required"}, 400)
                return
            with DB_LOCK:
                conn = get_conn()
                hid = self._scope_household_id(conn)
                if not pet_in_scope(conn, pet_id, hid):
                    conn.close()
                    self._send_json({"error": "Pet not found"}, 404)
                    return
                cur = conn.cursor()
                cur.execute(
                    """
                    INSERT INTO habit_logs (pet_id, category, summary, mood, stool_quality, appetite_score, reaction_notes, logged_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        pet_id,
                        data.get("category", "Daily Check"),
                        data["summary"],
                        data.get("mood", "Calm & Bright"),
                        data.get("stool_quality", "Normal"),
                        data.get("appetite_score", "Normal"),
                        data.get("reaction_notes", ""),
                        now_iso(),
                    ),
                )
                conn.commit()
                log = dict(conn.execute("SELECT * FROM habit_logs WHERE id = ?", (cur.lastrowid,)).fetchone())
                conn.close()
            self._send_json({"habit": log}, 201)
            return

        if path == "/api/behaviors":
            pet_id = int(data.get("pet_id") or 0)
            if not pet_id or not data.get("title"):
                self._send_json({"error": "pet_id and title required"}, 400)
                return
            with DB_LOCK:
                conn = get_conn()
                hid = self._scope_household_id(conn)
                if not pet_in_scope(conn, pet_id, hid):
                    conn.close()
                    self._send_json({"error": "Pet not found"}, 404)
                    return
                cur = conn.cursor()
                cur.execute(
                    """
                    INSERT INTO behavior_logs (pet_id, entry_type, title, trigger_text, outcome, triage_result, logged_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        pet_id,
                        data.get("entry_type", "Behavior Observation"),
                        data["title"],
                        data.get("trigger_text", ""),
                        data.get("outcome", ""),
                        data.get("triage_result", ""),
                        now_iso(),
                    ),
                )
                conn.commit()
                item = dict(conn.execute("SELECT * FROM behavior_logs WHERE id = ?", (cur.lastrowid,)).fetchone())
                conn.close()
            self._send_json({"behavior": item}, 201)
            return

        if path == "/api/behavior-triage":
            pet_id = int(data.get("pet_id") or 0)
            with DB_LOCK:
                conn = get_conn()
                hid = self._scope_household_id(conn)
                ctx = get_pet_context(conn, pet_id) if pet_in_scope(conn, pet_id, hid) else None
                conn.close()
            if not ctx:
                self._send_json({"error": "Pet not found"}, 404)
                return
            self._send_json(evaluate_behavior_triage(ctx["pet"], data))
            return

        if path == "/api/nutrition":
            pet_id = int(data.get("pet_id") or 0)
            with DB_LOCK:
                conn = get_conn()
                hid = self._scope_household_id(conn)
                ctx = get_pet_context(conn, pet_id) if pet_in_scope(conn, pet_id, hid) else None
                conn.close()
            if not ctx:
                self._send_json({"error": "Pet not found"}, 404)
                return
            pet = ctx["pet"]
            res = compute_nutrition_guidance(
                pet["species"],
                float(data.get("weight_kg") or pet["weight_kg"]),
                data.get("age_stage") or pet["age_stage"],
                data.get("activity_level") or pet["activity_level"],
                pet.get("conditions", ""),
                pet.get("allergies", ""),
            )
            self._send_json(res)
            return

        if path == "/api/handoffs":
            pet_id = int(data.get("pet_id") or 0)
            reason = (data.get("reason") or "Owner requested veterinarian review").strip()
            with DB_LOCK:
                conn = get_conn()
                hid = self._scope_household_id(conn)
                if not pet_in_scope(conn, pet_id, hid):
                    conn.close()
                    self._send_json({"error": "Pet not found"}, 404)
                    return
                ctx = get_pet_context(conn, pet_id)
                pet = ctx["pet"]
                settings = get_settings_dict(conn)
                if settings.get("privacy_vet_sharing", "true") != "true":
                    conn.close()
                    self._send_json({"error": "Vet data sharing is currently disabled in Privacy Controls."}, 403)
                    return

                recent_msgs = "\n".join(
                    f"[{m['created_at']}] {m['role'].upper()}: {m['content'][:220]}"
                    for m in ctx["history"][-5:]
                )
                recent_habits = "\n".join(
                    f"- {h['logged_at']} ({h['category']}): {h['summary']} | Stool: {h['stool_quality']}"
                    for h in ctx["habits"][:3]
                )
                summary_text = (
                    f"FURRY FRIEND VETERINARY HANDOFF SUMMARY\n"
                    f"Generated: {now_iso()}\n"
                    f"Patient: {pet['name']} ({SPECIES_CATALOG.get(pet['species'], {}).get('label', pet['species'])} - {ctx['breed_info'].get('name', pet['breed'])})\n"
                    f"Age/Weight: {pet['age_years']} yrs ({pet['age_stage']}) | {pet['weight_kg']} kg\n"
                    f"Allergies: {pet['allergies'] or 'None'} | Conditions: {pet['conditions'] or 'None'}\n"
                    f"Active Meds: {pet['medications'] or 'None'}\n"
                    f"Handoff Reason: {reason}\n\n"
                    f"RECENT HABIT TIMELINE:\n{recent_habits or 'None logged'}\n\n"
                    f"RECENT CONVERSATION EXCERPTS:\n{recent_msgs or 'No messages yet'}"
                )
                urgency = data.get("urgency") or "Soon"
                cur = conn.cursor()
                cur.execute(
                    """
                    INSERT INTO vet_handoffs (pet_id, urgency, reason, summary_text, status, created_at)
                    VALUES (?, ?, ?, ?, 'Queued for Veterinarian', ?)
                    """,
                    (pet_id, urgency, reason, summary_text, now_iso()),
                )
                conn.commit()
                handoff = dict(conn.execute("SELECT * FROM vet_handoffs WHERE id = ?", (cur.lastrowid,)).fetchone())
                conn.close()
            self._send_json({"handoff": handoff}, 201)
            return

        if path.startswith("/api/chat/") and path.endswith("/feedback"):
            parts = path.split("/")
            try:
                msg_id = int(parts[3])
            except (IndexError, ValueError):
                self._send_json({"error": "Invalid message id"}, 400)
                return
            fb = str(data.get("feedback") or "").strip().lower()
            if fb not in ("up", "down", ""):
                self._send_json({"error": "feedback must be 'up', 'down', or ''"}, 400)
                return
            with DB_LOCK:
                conn = get_conn()
                hid = self._scope_household_id(conn)
                row = conn.execute("SELECT id, pet_id FROM chat_messages WHERE id = ?", (msg_id,)).fetchone()
                if not row or not pet_in_scope(conn, row["pet_id"], hid):
                    conn.close()
                    self._send_json({"error": "Message not found"}, 404)
                    return
                conn.execute("UPDATE chat_messages SET feedback = ? WHERE id = ?", (fb, msg_id))
                conn.commit()
                conn.close()
            self._send_json({"ok": True, "id": msg_id, "feedback": fb})
            return

        if path == "/api/consent/accept":
            version = str(data.get("version") or CONSENT_VERSION).strip() or CONSENT_VERSION
            ua = (self.headers.get("User-Agent") or "")[:200]
            accepted_at = now_iso()
            with DB_LOCK:
                conn = get_conn()
                conn.execute(
                    "INSERT INTO consent_logs (version, accepted_at, user_agent) VALUES (?, ?, ?)",
                    (version, accepted_at, ua),
                )
                conn.commit()
                conn.close()
            self._send_json({"ok": True, "consent": {"accepted": True, "version": version, "accepted_at": accepted_at}})
            return

        if path == "/api/privacy/import":
            entries = []
            if isinstance(data.get("pets"), list):
                entries = [e for e in data["pets"] if isinstance(e, dict) and isinstance(e.get("pet"), dict)]
            elif isinstance(data.get("pet"), dict):
                entries = [data]

            if not entries:
                self._send_json({"error": "Invalid backup format: expected 'pet' or 'pets' array."}, 400)
                return

            restored_pets = []
            counts = {"pets": 0, "messages": 0, "records": 0, "reminders": 0, "habits": 0, "behaviors": 0, "handoffs": 0}
            with DB_LOCK:
                conn = get_conn()
                hid = self._scope_household_id(conn)
                cur = conn.cursor()
                for entry in entries:
                    p = entry.get("pet") or {}
                    name = str(p.get("name") or "").strip()
                    species = str(p.get("species") or "dog").strip().lower()
                    if not name:
                        continue
                    if species not in SPECIES_CATALOG:
                        species = "dog"
                    cur.execute(
                        """
                        INSERT INTO pets (name, species, breed, age_years, age_stage, weight_kg, allergies, conditions, medications, food, activity_level, lifestyle, household_id, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            name,
                            species,
                            str(p.get("breed") or SPECIES_CATALOG[species]["breeds"][0]["id"]),
                            float(p.get("age_years") or 2.0),
                            str(p.get("age_stage") or "adult"),
                            float(p.get("weight_kg") or 5.0),
                            str(p.get("allergies") or ""),
                            str(p.get("conditions") or ""),
                            str(p.get("medications") or ""),
                            str(p.get("food") or ""),
                            str(p.get("activity_level") or "Moderate"),
                            str(p.get("lifestyle") or "Indoor"),
                            hid,
                            str(p.get("created_at") or now_iso()),
                        ),
                    )
                    new_pid = cur.lastrowid
                    restored_pets.append({"id": new_pid, "name": name})
                    counts["pets"] += 1

                    for m in (entry.get("chat_history") or []):
                        if not isinstance(m, dict) or not m.get("content"):
                            continue
                        src_json = m.get("sources_json") if isinstance(m.get("sources_json"), str) else json.dumps(m.get("sources") or [])
                        rf_json = m.get("red_flags_json") if isinstance(m.get("red_flags_json"), str) else json.dumps(m.get("red_flags") or [])
                        cur.execute(
                            """
                            INSERT INTO chat_messages (pet_id, role, content, urgency, urgency_reason, sources_json, red_flags_json, body_area, has_image, image_preview, feedback, created_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                new_pid,
                                str(m.get("role") or "assistant"),
                                str(m.get("content") or ""),
                                str(m.get("urgency") or ""),
                                str(m.get("urgency_reason") or ""),
                                src_json,
                                rf_json,
                                str(m.get("body_area") or ""),
                                int(m.get("has_image") or 0),
                                str(m.get("image_preview") or ""),
                                str(m.get("feedback") or ""),
                                str(m.get("created_at") or now_iso()),
                            ),
                        )
                        counts["messages"] += 1

                    for rec in (entry.get("health_records") or []):
                        if not isinstance(rec, dict) or not rec.get("title"):
                            continue
                        wt = rec.get("weight_kg")
                        wt_val = float(wt) if wt not in (None, "", 0, "0") else None
                        cur.execute(
                            """
                            INSERT INTO health_records (pet_id, record_type, title, record_date, weight_kg, notes, attachment_name, attachment_data, created_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                new_pid,
                                str(rec.get("record_type") or "Health Record"),
                                str(rec.get("title")),
                                str(rec.get("record_date") or datetime.now().strftime("%Y-%m-%d")),
                                wt_val,
                                str(rec.get("notes") or ""),
                                str(rec.get("attachment_name") or ""),
                                str(rec.get("attachment_data") or ""),
                                str(rec.get("created_at") or now_iso()),
                            ),
                        )
                        counts["records"] += 1

                    for rem in (entry.get("reminders") or []):
                        if not isinstance(rem, dict) or not rem.get("title"):
                            continue
                        cur.execute(
                            """
                            INSERT INTO reminders (pet_id, reminder_type, title, dosage, frequency, next_due, refills_left, status, last_taken, created_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                new_pid,
                                str(rem.get("reminder_type") or "Medication"),
                                str(rem.get("title")),
                                str(rem.get("dosage") or ""),
                                str(rem.get("frequency") or "Monthly"),
                                str(rem.get("next_due") or datetime.now().strftime("%Y-%m-%d")),
                                int(rem.get("refills_left") if rem.get("refills_left") is not None else 2),
                                str(rem.get("status") or "active"),
                                str(rem.get("last_taken") or ""),
                                str(rem.get("created_at") or now_iso()),
                            ),
                        )
                        counts["reminders"] += 1

                    for hab in (entry.get("habit_logs") or []):
                        if not isinstance(hab, dict) or not hab.get("summary"):
                            continue
                        cur.execute(
                            """
                            INSERT INTO habit_logs (pet_id, category, summary, mood, stool_quality, appetite_score, reaction_notes, logged_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                new_pid,
                                str(hab.get("category") or "Meals & Digestion"),
                                str(hab.get("summary")),
                                str(hab.get("mood") or "Calm"),
                                str(hab.get("stool_quality") or "Normal"),
                                str(hab.get("appetite_score") or "Normal"),
                                str(hab.get("reaction_notes") or ""),
                                str(hab.get("logged_at") or now_iso()),
                            ),
                        )
                        counts["habits"] += 1

                    for beh in (entry.get("behavior_logs") or []):
                        if not isinstance(beh, dict) or not beh.get("title"):
                            continue
                        cur.execute(
                            """
                            INSERT INTO behavior_logs (pet_id, entry_type, title, trigger_text, outcome, triage_result, logged_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                new_pid,
                                str(beh.get("entry_type") or "Behavior Observation"),
                                str(beh.get("title")),
                                str(beh.get("trigger_text") or ""),
                                str(beh.get("outcome") or ""),
                                str(beh.get("triage_result") or ""),
                                str(beh.get("logged_at") or now_iso()),
                            ),
                        )
                        counts["behaviors"] += 1

                    for ho in (entry.get("handoffs") or []):
                        if not isinstance(ho, dict) or not ho.get("summary_text"):
                            continue
                        cur.execute(
                            """
                            INSERT INTO vet_handoffs (pet_id, urgency, reason, summary_text, status, created_at)
                            VALUES (?, ?, ?, ?, ?, ?)
                            """,
                            (
                                new_pid,
                                str(ho.get("urgency") or "Soon"),
                                str(ho.get("reason") or "Imported vet handoff"),
                                str(ho.get("summary_text") or ""),
                                str(ho.get("status") or "Queued for Veterinarian"),
                                str(ho.get("created_at") or now_iso()),
                            ),
                        )
                        counts["handoffs"] += 1

                    ins = entry.get("insurance")
                    if isinstance(ins, dict) and ins.get("provider"):
                        cur.execute(
                            """
                            INSERT OR REPLACE INTO insurance_policies (pet_id, provider, policy_number, monthly_premium, annual_deductible, coverage_pct, renewal_date, emergency_phone, notes, updated_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                new_pid,
                                str(ins.get("provider")),
                                str(ins.get("policy_number") or ""),
                                float(ins.get("monthly_premium") or 0),
                                float(ins.get("annual_deductible") or 0),
                                int(ins.get("coverage_pct") or 80),
                                str(ins.get("renewal_date") or ""),
                                str(ins.get("emergency_phone") or ""),
                                str(ins.get("notes") or ""),
                                str(ins.get("updated_at") or now_iso()),
                            ),
                        )

                    for ex in (entry.get("expenses") or []):
                        if not isinstance(ex, dict) or not ex.get("title"):
                            continue
                        cur.execute(
                            """
                            INSERT INTO expenses (pet_id, category, title, amount, expense_date, reimbursed, claim_status, notes, created_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                new_pid,
                                str(ex.get("category") or "Vet Visit"),
                                str(ex.get("title")),
                                float(ex.get("amount") or 0),
                                str(ex.get("expense_date") or datetime.now().strftime("%Y-%m-%d")),
                                float(ex.get("reimbursed") or 0),
                                str(ex.get("claim_status") or "Not Claimed"),
                                str(ex.get("notes") or ""),
                                str(ex.get("created_at") or now_iso()),
                            ),
                        )

                conn.commit()
                conn.close()

            if not restored_pets:
                self._send_json({"error": "No valid pet profiles found in backup."}, 400)
                return
            self._send_json({"ok": True, "restored_pets": restored_pets, "counts": counts}, 201)
            return

        if path == "/api/insurance":
            pet_id = int(data.get("pet_id") or 0)
            provider = str(data.get("provider") or "").strip()
            if not pet_id or not provider:
                self._send_json({"error": "pet_id and provider required"}, 400)
                return
            with DB_LOCK:
                conn = get_conn()
                hid = self._scope_household_id(conn)
                if not pet_in_scope(conn, pet_id, hid):
                    conn.close()
                    self._send_json({"error": "Pet not found"}, 404)
                    return
                conn.execute(
                    """
                    INSERT INTO insurance_policies (pet_id, provider, policy_number, monthly_premium, annual_deductible, coverage_pct, renewal_date, emergency_phone, notes, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(pet_id) DO UPDATE SET
                        provider=excluded.provider,
                        policy_number=excluded.policy_number,
                        monthly_premium=excluded.monthly_premium,
                        annual_deductible=excluded.annual_deductible,
                        coverage_pct=excluded.coverage_pct,
                        renewal_date=excluded.renewal_date,
                        emergency_phone=excluded.emergency_phone,
                        notes=excluded.notes,
                        updated_at=excluded.updated_at
                    """,
                    (
                        pet_id,
                        provider,
                        str(data.get("policy_number") or ""),
                        float(data.get("monthly_premium") or 0),
                        float(data.get("annual_deductible") or 0),
                        int(data.get("coverage_pct") or 80),
                        str(data.get("renewal_date") or ""),
                        str(data.get("emergency_phone") or ""),
                        str(data.get("notes") or ""),
                        now_iso(),
                    ),
                )
                conn.commit()
                policy = dict(conn.execute("SELECT * FROM insurance_policies WHERE pet_id = ?", (pet_id,)).fetchone())
                conn.close()
            self._send_json({"insurance": policy}, 201)
            return

        if path == "/api/expenses":
            pet_id = int(data.get("pet_id") or 0)
            title = str(data.get("title") or "").strip()
            amount = float(data.get("amount") or 0)
            if not pet_id or not title or amount <= 0:
                self._send_json({"error": "pet_id, title, and positive amount required"}, 400)
                return
            with DB_LOCK:
                conn = get_conn()
                hid = self._scope_household_id(conn)
                if not pet_in_scope(conn, pet_id, hid):
                    conn.close()
                    self._send_json({"error": "Pet not found"}, 404)
                    return
                cur = conn.cursor()
                cur.execute(
                    """
                    INSERT INTO expenses (pet_id, category, title, amount, expense_date, reimbursed, claim_status, notes, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        pet_id,
                        str(data.get("category") or "Vet Visit"),
                        title,
                        round(amount, 2),
                        str(data.get("expense_date") or datetime.now().strftime("%Y-%m-%d")),
                        round(float(data.get("reimbursed") or 0), 2),
                        str(data.get("claim_status") or "Not Claimed"),
                        str(data.get("notes") or ""),
                        now_iso(),
                    ),
                )
                conn.commit()
                item = dict(conn.execute("SELECT * FROM expenses WHERE id = ?", (cur.lastrowid,)).fetchone())
                conn.close()
            self._send_json({"expense": item}, 201)
            return

        self._send_json({"error": "Endpoint not found"}, 404)

    def do_PUT(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        data = self._read_json()

        if path.startswith("/api/pets/"):
            pid = int(path.rsplit("/", 1)[-1])
            with DB_LOCK:
                conn = get_conn()
                hid = self._scope_household_id(conn)
                if not pet_in_scope(conn, pid, hid):
                    conn.close()
                    self._send_json({"error": "Pet not found"}, 404)
                    return
                cur = conn.cursor()
                cur.execute(
                    """
                    UPDATE pets SET
                        name = COALESCE(?, name),
                        species = COALESCE(?, species),
                        breed = COALESCE(?, breed),
                        age_years = COALESCE(?, age_years),
                        age_stage = COALESCE(?, age_stage),
                        weight_kg = COALESCE(?, weight_kg),
                        allergies = COALESCE(?, allergies),
                        conditions = COALESCE(?, conditions),
                        medications = COALESCE(?, medications),
                        food = COALESCE(?, food),
                        activity_level = COALESCE(?, activity_level),
                        lifestyle = COALESCE(?, lifestyle)
                    WHERE id = ?
                    """,
                    (
                        data.get("name"),
                        data.get("species"),
                        data.get("breed"),
                        data.get("age_years"),
                        data.get("age_stage"),
                        data.get("weight_kg"),
                        data.get("allergies"),
                        data.get("conditions"),
                        data.get("medications"),
                        data.get("food"),
                        data.get("activity_level"),
                        data.get("lifestyle"),
                        pid,
                    ),
                )
                conn.commit()
                pet = dict(conn.execute("SELECT * FROM pets WHERE id = ?", (pid,)).fetchone())
                conn.close()
            self._send_json({"pet": pet})
            return

        if path.startswith("/api/reminders/"):
            rid = int(path.rsplit("/", 1)[-1])
            action = data.get("action", "taken")
            with DB_LOCK:
                conn = get_conn()
                hid = self._scope_household_id(conn)
                rem = conn.execute("SELECT * FROM reminders WHERE id = ?", (rid,)).fetchone()
                if not rem or not pet_in_scope(conn, rem["pet_id"], hid):
                    conn.close()
                    self._send_json({"error": "Reminder not found"}, 404)
                    return
                if action == "taken":
                    freq = (rem["frequency"] or "").lower()
                    delta = 1 if "daily" in freq else (7 if "week" in freq else 30)
                    next_dt = (datetime.now() + timedelta(days=delta)).strftime("%Y-%m-%d")
                    conn.execute(
                        "UPDATE reminders SET last_taken = ?, next_due = ? WHERE id = ?",
                        (now_iso(), next_dt, rid),
                    )
                elif action == "refill":
                    conn.execute("UPDATE reminders SET refills_left = refills_left + 1 WHERE id = ?", (rid,))
                elif action == "use_refill":
                    conn.execute("UPDATE reminders SET refills_left = MAX(0, refills_left - 1) WHERE id = ?", (rid,))
                conn.commit()
                updated = dict(conn.execute("SELECT * FROM reminders WHERE id = ?", (rid,)).fetchone())
                conn.close()
            self._send_json({"reminder": updated})
            return

        if path.startswith("/api/expenses/"):
            eid = int(path.rsplit("/", 1)[-1])
            with DB_LOCK:
                conn = get_conn()
                hid = self._scope_household_id(conn)
                ex = conn.execute("SELECT * FROM expenses WHERE id = ?", (eid,)).fetchone()
                if not ex or not pet_in_scope(conn, ex["pet_id"], hid):
                    conn.close()
                    self._send_json({"error": "Expense not found"}, 404)
                    return
                reimbursed = data.get("reimbursed")
                claim_status = data.get("claim_status")
                conn.execute(
                    "UPDATE expenses SET reimbursed = COALESCE(?, reimbursed), claim_status = COALESCE(?, claim_status) WHERE id = ?",
                    (float(reimbursed) if reimbursed is not None else None, str(claim_status) if claim_status is not None else None, eid),
                )
                conn.commit()
                updated = dict(conn.execute("SELECT * FROM expenses WHERE id = ?", (eid,)).fetchone())
                conn.close()
            self._send_json({"expense": updated})
            return

        if path == "/api/settings/llm":
            incoming_key = data.get("llm_api_key")
            if incoming_key is not None and incoming_key != "__KEEP__" and not allow_ui_llm_keys():
                self._send_json({
                    "error": "API keys are managed server-side via environment variables (GEMINI_API_KEY, GROQ_API_KEY, OPENAI_API_KEY, ANTHROPIC_API_KEY)."
                }, 403)
                return
            with DB_LOCK:
                conn = get_conn()
                for key in ("llm_provider", "llm_model", "ollama_url"):
                    if key in data and data[key] is not None:
                        conn.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES (?, ?)", (key, str(data[key])))
                if "internet_search_enabled" in data:
                    val = "true" if data["internet_search_enabled"] in (True, "true", "1") else "false"
                    conn.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('internet_search_enabled', ?)", (val,))
                if allow_ui_llm_keys() and "llm_api_key" in data and data["llm_api_key"] != "__KEEP__":
                    conn.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('llm_api_key', ?)", (str(data["llm_api_key"]),))
                conn.commit()
                conn.close()
            self._send_json({"ok": True})
            return

        if path == "/api/settings/privacy":
            with DB_LOCK:
                conn = get_conn()
                for key in ("privacy_personalization", "privacy_photo_retention", "privacy_vet_sharing", "privacy_clinic_name"):
                    if key in data:
                        val = "true" if data[key] is True else ("false" if data[key] is False else str(data[key]))
                        conn.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES (?, ?)", (key, val))
                conn.commit()
                conn.close()
            self._send_json({"ok": True})
            return

        self._send_json({"error": "Endpoint not found"}, 404)

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/settings/llm-key":
            with DB_LOCK:
                conn = get_conn()
                conn.execute("UPDATE app_settings SET value = '' WHERE key = 'llm_api_key'")
                conn.commit()
                conn.close()
            self._send_json({"ok": True, "cleared": True})
            return

        if path.startswith("/api/pets/") and path.endswith("/chat"):
            pid = int(path.split("/")[3])
            with DB_LOCK:
                conn = get_conn()
                hid = self._scope_household_id(conn)
                if not pet_in_scope(conn, pid, hid):
                    conn.close()
                    self._send_json({"error": "Pet not found"}, 404)
                    return
                conn.execute("DELETE FROM chat_messages WHERE pet_id = ?", (pid,))
                conn.commit()
                conn.close()
            self._send_json({"cleared_chat_for": pid})
            return

        if path.startswith("/api/pets/"):
            pid = int(path.rsplit("/", 1)[-1])
            if not self._wipe_pet_records(pid, delete_pet=True):
                self._send_json({"error": "Pet not found"}, 404)
                return
            self._send_json({"deleted": pid})
            return

        if path.startswith("/api/privacy/wipe/"):
            pid = int(path.rsplit("/", 1)[-1])
            if not self._wipe_pet_records(pid, delete_pet=False):
                self._send_json({"error": "Pet not found"}, 404)
                return
            self._send_json({"wiped_history_for": pid})
            return

        table_map = {
            "/api/records/": "health_records",
            "/api/reminders/": "reminders",
            "/api/habits/": "habit_logs",
            "/api/behaviors/": "behavior_logs",
            "/api/chat/": "chat_messages",
            "/api/expenses/": "expenses",
        }
        for prefix, table in table_map.items():
            if path.startswith(prefix):
                item_id = int(path.rsplit("/", 1)[-1])
                with DB_LOCK:
                    conn = get_conn()
                    hid = self._scope_household_id(conn)
                    row = conn.execute(f"SELECT pet_id FROM {table} WHERE id = ?", (item_id,)).fetchone()
                    if not row or not pet_in_scope(conn, row["pet_id"], hid):
                        conn.close()
                        self._send_json({"error": "Item not found"}, 404)
                        return
                    conn.execute(f"DELETE FROM {table} WHERE id = ?", (item_id,))
                    conn.commit()
                    conn.close()
                self._send_json({"deleted": item_id})
                return

        self._send_json({"error": "Endpoint not found"}, 404)

    def _wipe_pet_records(self, pid: int, delete_pet: bool) -> bool:
        with DB_LOCK:
            conn = get_conn()
            hid = self._scope_household_id(conn)
            if not pet_in_scope(conn, pid, hid):
                conn.close()
                return False
            for tbl in ("chat_messages", "health_records", "reminders", "habit_logs", "behavior_logs", "vet_handoffs", "insurance_policies", "expenses"):
                conn.execute(f"DELETE FROM {tbl} WHERE pet_id = ?", (pid,))
            if delete_pet:
                conn.execute("DELETE FROM pets WHERE id = ?", (pid,))
            conn.commit()
            conn.close()
        return True


def run_server(host: str = "0.0.0.0", port: int = 8080) -> None:
    init_db()
    try:
        server = ThreadingHTTPServer((host, port), FurryFriendHandler)
    except OSError:
        # Fallback cleanly to localhost if 0.0.0.0 binding is restricted
        host = "127.0.0.1"
        server = ThreadingHTTPServer((host, port), FurryFriendHandler)
    urls = get_lan_urls(port) if host == "0.0.0.0" else [f"http://{host}:{port}"]
    print("Furry Friend running at:")
    for u in urls:
        print(f"  -> {u}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down Furry Friend...")
        server.server_close()


if __name__ == "__main__":
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8080"))
    run_server(host=host, port=port)
