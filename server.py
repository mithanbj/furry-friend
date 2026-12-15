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
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import mimetypes
import os
import re
import socket
import sqlite3
import struct
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from urllib.parse import urlparse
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
    TRAINING_PLANS,
    VACCINE_PARASITE_TEMPLATES,
    VET_KNOWLEDGE_ARTICLES,
    compute_nutrition_guidance,
    detect_red_flags,
    retrieve_relevant_articles,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
DB_PATH = os.path.join(BASE_DIR, "furry_friend.db")
DB_LOCK = threading.Lock()
_POLLINATIONS_LOCK = threading.Lock()
_POLLINATIONS_NEXT_OK = 0.0


def now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def get_lan_urls(port: int) -> list[str]:
    """Return accessible localhost and LAN IPv4 URLs for sharing across devices."""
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
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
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
            """
        )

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
        bad_hints = ("(film)", "(song)", "(album)", "(band)", "(novel)", "disambiguation", "(tv series)")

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

    lines = [
        "You are Furry Friend, a warm, caring, veterinary-informed AI pet care chatbot.",
        "OPTIMIZED CHATBOT ANSWER STYLE (Follow strictly):",
        "1. DIRECT ANSWER FIRST: Open with 1–2 warm, clear sentences directly answering the owner's exact question for their pet by name in simple everyday English. Do NOT talk like an encyclopedia or list academic citations.",
        "2. SCANNABLE LAYOUT: Keep paragraphs short (1–2 lines) and structure practical guidance under clean headers:",
        "   ### 💡 Quick Care Guide",
        "   - **Action / Tip:** Short, specific, easy-to-follow bullet points (3–4 max).",
        "   ### 👀 When to Call the Vet",
        "   - 1–2 clear warning signs in plain words.",
        "3. PERSONALIZE SAFELY: Cross-check the pet's species, breed watchouts, weight, documented allergies, and medications below. Never recommend a documented allergen or human painkillers (ibuprofen, acetaminophen/Tylenol, naproxen).",
        "4. URGENCY FOOTER: End with a single crisp blockquote:",
        "   > **Urgency: Monitor** (or **Soon** / **Now**) — *General educational guidance only; consult a veterinarian for diagnosis or dosing.*",
    ]

    if personalize:
        lines.append("\nACTIVE PET DOSSIER (Personalize directly to this animal):")
        lines.append(
            f"- Name: {pet['name']} | Species: {species_label} | Breed: {breed_info.get('name', pet['breed'])} | "
            f"Age: {pet['age_years']} yrs ({pet['age_stage']}) | Weight: {pet['weight_kg']} kg"
        )
        lines.append(f"- Allergies: {pet['allergies'] or 'None reported'}")
        lines.append(f"- Existing Conditions: {pet['conditions'] or 'None reported'}")
        lines.append(f"- Current Medications: {pet['medications'] or 'None reported'}")
        lines.append(f"- Diet / Food: {pet['food'] or 'Not specified'} | Activity: {pet['activity_level']} | Lifestyle: {pet['lifestyle']}")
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
        rem = _POLLINATIONS_NEXT_OK - time.time()
    if rem > 10.0:
        return None
    if rem > 0:
        time.sleep(rem + 0.4)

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
        with urllib.request.urlopen(req, timeout=20.0) as resp:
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


def call_external_llm(settings: dict, system_prompt: str, history: list[dict], user_message: str, image_data_url: str = "") -> tuple[str | None, str | None]:
    """Call configured LLM provider (Internet AI, Gemini, OpenAI, Anthropic, Ollama, or OpenAI-compatible). Returns (text, error)."""
    provider = settings.get("llm_provider", "internet_ai")
    model = settings.get("llm_model", "").strip()
    api_key = settings.get("llm_api_key", "").strip()

    if not api_key:
        if provider == "gemini":
            api_key = os.environ.get("GEMINI_API_KEY", "")
        elif provider == "openai":
            api_key = os.environ.get("OPENAI_API_KEY", "")
        elif provider == "anthropic":
            api_key = os.environ.get("ANTHROPIC_API_KEY", "")
        elif provider == "openai_compatible":
            api_key = os.environ.get("LLM_API_KEY", "")

    if provider == "builtin":
        return None, None

    if provider == "internet_ai":
        env_gem = os.environ.get("GEMINI_API_KEY", "")
        env_oai = os.environ.get("OPENAI_API_KEY", "")
        env_ant = os.environ.get("ANTHROPIC_API_KEY", "")
        env_groq = os.environ.get("GROQ_API_KEY", "")
        if image_data_url:
            if env_gem:
                provider, api_key = "gemini", env_gem
            elif env_oai:
                provider, api_key = "openai", env_oai
            elif env_ant:
                provider, api_key = "anthropic", env_ant
            else:
                return None, None
        else:
            if env_gem:
                txt, err = call_external_llm({**settings, "llm_provider": "gemini", "llm_api_key": env_gem}, system_prompt, history, user_message, "")
                if txt:
                    return txt, None
            elif env_oai:
                txt, err = call_external_llm({**settings, "llm_provider": "openai", "llm_api_key": env_oai}, system_prompt, history, user_message, "")
                if txt:
                    return txt, None
            elif env_groq:
                txt, err = call_external_llm({**settings, "llm_provider": "openai_compatible", "llm_api_key": env_groq, "llm_model": "llama-3.3-70b-versatile", "ollama_url": "https://api.groq.com/openai/v1/chat/completions"}, system_prompt, history, user_message, "")
                if txt:
                    return txt, None

            ai_text = _call_pollinations_ai(system_prompt, history, user_message)
            if ai_text:
                return ai_text, None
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
    q = (user_message or "").lower()
    findings = web_findings if web_findings is not None else extract_relevant_findings(
        user_message, species_label, pet["name"], web_results or [], limit=3
    )

    # Carry forward context on short follow-up questions
    if len(q.split()) <= 6 and ctx.get("history"):
        prev_user_msgs = [h["content"].lower() for h in ctx["history"] if h["role"] == "user"]
        if prev_user_msgs:
            q = f"{q} {prev_user_msgs[-1]}"

    # 1. Emergency Red Flag Escalation
    if red_flags:
        flag_names = ", ".join(f["category"] for f in red_flags)
        text = (
            f"### 🚨 Urgency Classification: **NOW** (Immediate Emergency Care)\n\n"
            f"**Personalized Assessment for {pet['name']}** ({breed_name} {species_label}, {pet['weight_kg']} kg):\n"
            f"- Critical warning signs detected: **{flag_names}**.\n\n"
            f"**Immediate Emergency Actions:**\n"
            f"- **Go to the nearest 24-hour emergency veterinary hospital right now** using the Emergency Routing panel above.\n"
            f"- Call ahead while en route so the triage team can prepare oxygen, IV access, or toxicology decontamination.\n"
            f"- Keep {pet['name']} calm and warm; do **not** induce vomiting or give human medications unless a vet instructs you.\n"
        )
        if pet.get("medications") and personalize:
            text += f"- Bring {pet['name']}'s active medication list: **{pet['medications']}**.\n"
        if pet.get("allergies") and personalize:
            text += f"- Inform the ER team of documented allergies/sensitivities: **{pet['allergies']}**.\n"
        text += "\n*Medical Disclaimer: Furry Friend provides general triage guidance only and cannot diagnose or prescribe. Click **Talk to Human Vet** to send this summary directly.*"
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
            f"### 📸 Photo Pre-Screen — **{area.title()}** ({pet['name']}) | Urgency: **{urgency}**\n\n"
            f"**Preliminary Visual & Clinical Guidance:**\n"
            f"- **What to check closely:** {guide}"
            f"{extra_block}\n"
            f"- **When to escalate Now/Soon:** Rapidly spreading redness, bleeding, foul discharge, squinting, fever/lethargy, or appetite loss.\n\n"
            f"> *Tip: For full AI vision commentary on fine skin/eye textures, add a multimodal API key (**Gemini**, **GPT-4o**, or **Claude**) in **LLM Settings**, or click **Talk to Human Vet** to share this photo.*\n\n"
            f"*Disclaimer: Photo checks provide preliminary educational guidance only and cannot diagnose.*"
        )
        return text, urgency

    # 3. Rich Multi-Topic Personalized Clinical Guidance
    urgency = "Monitor"
    soon_triggers = [
        "vomit", "diarrhea", "limp", "not eating", "won't eat", "letharg", "cough",
        "sneez", "eye", "ear", "itch", "scratch", "lump", "swelling", "pain",
        "stasis", "fin rot", "cloudy", "shake", "blood", "uti", "pee", "urine",
    ]
    if any(t in q for t in soon_triggers):
        urgency = "Soon"

    # --- Step A: Inspect exact user question & produce accurate Direct Answer FIRST ---
    direct_answer = ""
    allergies_l = (pet.get("allergies") or "").lower()

    food_rules = {
        "banana": ("Yes, in small moderation for dogs, rabbits (tiny treat), and birds", "Bananas are safe and rich in potassium/fiber, but high in natural sugar—offer only 1–2 small slices occasionally. Avoid for diabetic pets or fish."),
        "apple": ("Yes (without seeds/core) for dogs, rabbits, birds, and guinea pigs", "Apple flesh is a safe crunchy treat; always remove the core and seeds (which contain trace amygdalin/cyanide)."),
        "blueberr": ("Yes, blueberries are safe and antioxidant-rich", "Safe in small amounts for dogs, birds, and omnivorous small mammals/reptiles; wash thoroughly and serve plain."),
        "strawberr": ("Yes, strawberries are safe in moderation", "Wash and remove stems; rich in vitamin C and fiber, great in small pieces for dogs, rabbits, and guinea pigs."),
        "watermelon": ("Yes (seedless, rind removed)", "Hydrating and safe for dogs, birds, and many small mammals in small portions; remove all seeds and rind."),
        "carrot": ("Yes, carrots are safe for dogs, rabbits, and guinea pigs", "High in vitamin A and fiber. For rabbits/guinea pigs, feed only 1–2 small coin slices as a treat because carrots are higher in sugar than leafy greens."),
        "pumpkin": ("Yes—plain cooked or canned 100% pure pumpkin is safe", "Plain pumpkin (never spiced pie filling) is gentle soluble fiber that helps mild stool firmness in dogs and cats."),
        "rice": ("Yes, plain cooked white rice is safe short-term for dogs", "Bland boiled white rice with plain lean protein can help settle mild dog stomach upset; not appropriate for obligate-herbivore rabbits or guinea pigs."),
        "chicken": ("Plain cooked boneless chicken is generally safe for dogs/cats/ferrets", "Serve unseasoned and boneless only. Never feed cooked chicken bones (they splinter), and avoid as a staple for herbivores or aquarium fish."),
        "salmon": ("Yes, fully cooked plain salmon is safe and omega-3 rich", "Serve fully cooked without salt, garlic, or onion; avoid raw salmon due to parasite/fluke risk."),
        "egg": ("Yes, fully cooked plain egg is safe", "Scrambled or boiled plain eggs provide digestible protein for dogs, cats, and omnivorous birds/small mammals; avoid raw egg whites."),
        "peanut butter": ("Yes for dogs if 100% Xylitol-free", "Always check the ingredient label—**xylitol (birch sugar) is fatally toxic** to dogs. Offer only 1/2–1 tsp unsalted plain peanut butter."),
        "milk": ("Not recommended for adult dogs, cats, or rabbits", "Most adult pets are lactose-intolerant and milk can trigger diarrhea and gas. Offer fresh water instead."),
        "cheese": ("Only in tiny plain amounts for dogs if not dairy-sensitive", "High in fat and lactose; avoid for cats, rabbits, birds, reptiles, and pets with pancreatitis or dairy sensitivity."),
        "bread": ("Plain baked bread is non-toxic in tiny bites, though nutritionally unnecessary", "Never feed **raw yeast dough** (it expands in the stomach and produces toxic alcohol) or raisin/garlic bread."),
        "avocado": ("NO — Avocado is toxic/fatal for birds, rabbits, and many small pets", "Persin in avocado causes severe myocardial/respiratory failure in birds and rabbits; also risky for dogs/cats due to pit obstruction and GI upset."),
        "chocolate": ("NO — Chocolate is toxic and potentially fatal", "Contains theobromine and caffeine. Seek emergency care immediately if ingested."),
        "grape": ("NO — Grapes and raisins are toxic to dogs (and potentially cats)", "Even small amounts can trigger acute kidney failure; seek immediate veterinary care."),
        "raisin": ("NO — Raisins are highly toxic to dogs", "Even a few raisins can cause acute kidney failure; seek immediate veterinary care."),
        "onion": ("NO — Onions, garlic, and chives are toxic to dogs, cats, rabbits, and birds", "They damage red blood cells (hemolytic anemia) even when cooked or powdered."),
        "garlic": ("NO — Garlic is toxic to dogs, cats, rabbits, and birds", "Causes oxidative red blood cell damage; avoid all garlic-seasoned foods."),
        "xylitol": ("NO — Xylitol (birch sugar) is severely and rapidly fatal to dogs", "Even tiny amounts trigger massive insulin release (life-threatening hypoglycemia) and acute liver failure; seek immediate **Now** emergency vet care."),
        "birch sugar": ("NO — Birch sugar (xylitol) is rapidly fatal to dogs", "Triggers severe hypoglycemia and liver failure; seek emergency vet care immediately."),
        "macadamia": ("NO — Macadamia nuts are toxic to dogs", "Can cause hind-limb weakness, tremors, vomiting, and fever within 12 hours."),
        "lily": ("NO — True lilies (Lilium/Hemerocallis) are fatally toxic to cats", "Even small exposures (pollen, leaves, vase water) cause acute kidney failure in cats; seek immediate **Now** ER care."),
        "caffeine": ("NO — Caffeine (coffee, tea, energy drinks) is toxic to pets", "Stimulants cause rapid heart rate, tremors, and seizures; seek immediate veterinary care."),
        "alcohol": ("NO — Alcohol is dangerously toxic to all pets", "Causes hypoglycemia, dangerously low body temperature, and respiratory depression."),
    }

    is_portion_query = any(p in q for p in ("portion", "how much food", "calorie", "kcal", "cups", "grams", "daily food"))
    if not is_portion_query:
        for food_kw, (headline, detail) in food_rules.items():
            if food_kw in q:
                if personalize and allergies_l and food_kw in allergies_l:
                    direct_answer = (
                        f"**No — avoid {food_kw} for {pet['name']}.** Although {food_kw} can be safe for some pets, "
                        f"{pet['name']}'s profile lists a documented allergy/sensitivity to **{pet['allergies']}**, so feeding it could trigger a flare-up."
                    )
                else:
                    direct_answer = f"**{headline}.** {detail}"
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

    if is_portion_query:
        nut = compute_nutrition_guidance(
            species, pet["weight_kg"], pet["age_stage"], pet["activity_level"],
            pet.get("conditions", ""), pet.get("allergies", ""),
        )
        direct_answer = f"**{nut['summary']}**"
        care_steps.append(f"**Daily Portion & Energy Target:** {nut['summary']}")
        if personalize and pet.get("food"):
            care_steps.append(f"**Current Diet Review:** {pet['name']} is currently on *{pet['food']}*—measure portions with a standard measuring cup or gram scale to keep body condition score at 4–5/9.")
        care_steps.append(f"**Strictly Avoid / Toxins:** {nut['avoid_toxins']}")
        if nut["condition_notes"] and personalize:
            care_steps.extend(f"**Profile Adjustment:** {c}" for c in nut["condition_notes"])
        watch_signs.append("Sudden food refusal >24 hours (>12 hours for rabbits/small mammals), unexplained weight loss, or repeated post-meal vomiting.")

    elif findings:
        # Seamless conversational answer using extracted facts (no raw research/citation labels)
        if not direct_answer:
            direct_answer = findings[0]["sentence"]
        for f_item in findings[1:3]:
            if f_item["sentence"] not in direct_answer:
                care_steps.append(f_item["sentence"])
        if not care_steps and web_results:
            w0 = web_results[0]
            if w0.get("summary") and w0["summary"][:80] not in direct_answer:
                care_steps.append(f"{w0['summary'][:240]}{'...' if len(w0['summary']) > 240 else ''}")
        if personalize and pet.get("allergies"):
            care_steps.append(f"**Allergy Check for {pet['name']}:** Avoid foods, treats, or products containing **{pet['allergies']}**.")
        if species == "rabbit" and any(w in q for w in ("eat", "poop", "pellet", "stasis", "appetite", "hay")):
            care_steps.append("**Rabbit Critical Rule:** Keep unlimited fresh grass hay available; >8–12 hours without eating or fecal pellets needs prompt exotic vet care.")
        elif species == "fish":
            care_steps.append("**Water Quality Check:** Test Ammonia (0 ppm), Nitrite (0 ppm), Nitrate (<20 ppm), pH, and temperature.")
        elif species == "bird":
            care_steps.append("**Avian Safety:** Keep away from cold drafts and non-stick cookware (PTFE/Teflon) fumes; check closely for fluffed feathers or tail-bobbing.")
        elif species == "reptile":
            care_steps.append("**Habitat Check:** Verify warm/cool temperatures and linear UVB bulb age (<6–12 months).")
        watch_signs.append("Vomiting/diarrhea >24h, refusing food or water, trouble breathing, severe lethargy, or worsening pain.")

    elif any(w in q for w in ["food", "eat", "diet", "feed", "portion", "weight", "nutrition", "hungry", "treat"]) and not direct_answer:
        nut = compute_nutrition_guidance(
            species, pet["weight_kg"], pet["age_stage"], pet["activity_level"],
            pet.get("conditions", ""), pet.get("allergies", ""),
        )
        direct_answer = f"**{nut['summary']}**"
        care_steps.append(f"**Daily Portion & Energy Target:** {nut['summary']}")
        if personalize and pet.get("food"):
            care_steps.append(f"**Current Diet Review:** {pet['name']} is currently on *{pet['food']}*—measure portions with a standard measuring cup or gram scale to keep body condition score at 4–5/9.")
        care_steps.append(f"**Strictly Avoid / Toxins:** {nut['avoid_toxins']}")
        if nut["condition_notes"] and personalize:
            care_steps.extend(f"**Profile Adjustment:** {c}" for c in nut["condition_notes"])
        watch_signs.append("Sudden food refusal >24 hours (>12 hours for rabbits/small mammals), unexplained weight loss, or repeated post-meal vomiting.")

    elif any(w in q for w in ["vaccine", "shot", "booster", "spay", "neuter", "surgery", "stitches", "cone", "recover", "incision"]) and not direct_answer:
        direct_answer = "**Mild sleepiness or injection-site tenderness for 24–48 hours after vaccines is normal; after surgery, keep the recovery cone on 24/7 and restrict jumping for 10–14 days.**"
        care_steps.append("**First 24–48 Hours Post-Visit:** Mild sleepiness, slightly lower appetite, or localized tenderness at the injection site is common and usually resolves within 48 hours.")
        care_steps.append("**Incision & Cone Care (if surgical):** Keep the e-collar/recovery suit on continuously for 10–14 days, restrict jumping/running, and inspect the incision twice daily for clean, closed edges.")
        watch_signs.append("Facial swelling, hives, repeated vomiting, pale gums, incision gaping, pus/foul odor, or refusal to drink.")

    elif any(w in q for w in ["bark", "bite", "scratch", "chew", "train", "leash", "litter", "crate", "anxious", "scared", "aggress", "scream", "behavior"]) and not direct_answer:
        direct_answer = "**First rule out pain or medical illness if the behavior started suddenly; if gradual, use short force-free positive-reinforcement redirection paired with breed-appropriate enrichment.**"
        care_steps.append("**Pain vs. Behavior Screen:** Always rule out pain or medical illness first if the behavior started abruptly (e.g., sudden growling when touched, cat litter avoidance, or avian feather plucking).")
        care_steps.append(f"**Breed-Tailored Enrichment ({breed_name}):** Energy level is **{breed_info.get('energy', 'Moderate')}**. Meet natural drives with sniff walks, puzzle feeders, or 5-minute force-free reward sessions.")
        watch_signs.append("Sudden aggression when handled, hiding, vocalizing in pain, or concurrent appetite/bathroom changes.")

    elif any(w in q for w in ["ear", "itch", "scratch", "skin", "rash", "allerg", "paw", "lick"]) and not direct_answer:
        direct_answer = "**Ear scratching, paw licking, or skin redness commonly stems from allergies, ear yeast/bacteria, or parasites—check for odor, debris, or hot spots and book a Soon vet visit if persistent.**"
        care_steps.append(f"**Targeted Skin/Ear Care:** Keep skin folds and ears dry after swimming or baths. Wipe paws with a plain damp cloth after grass walks to remove pollen.")
        if personalize and pet.get("allergies"):
            care_steps.append(f"**Allergy Trigger Check:** Verify all treats, chews, and toppers are 100% free of **{pet['allergies']}**.")
        if personalize and ctx["habits"]:
            last_h = ctx["habits"][0]
            care_steps.append(f"**Habit Timeline Link:** Recent log (*{last_h['logged_at']}*) noted: *{last_h['summary']}* (Reaction: *{last_h['reaction_notes'] or 'None'}*).")
        watch_signs.append("Head tilt, foul ear odor, open bleeding hot spots, facial swelling, or intense non-stop scratching.")

    elif any(w in q for w in ["vomit", "diarrhea", "stool", "poop", "appetite", "sick", "cough", "limp", "letharg", "eye", "urine", "pee", "tank", "water", "uvb"]) and not direct_answer:
        direct_answer = f"**Monitor {pet['name']} closely across appetite, hydration, stool/urine output, and energy—if symptoms persist >24 hours or worsen, book a Soon vet visit.**"
        care_steps.append("**6-Point Home Assessment:** Check *(1) Appetite, (2) Water intake, (3) Stool/urine output, (4) Energy, (5) Visible redness/swelling, (6) Recent foods or medications*. You can also click **🩺 Triage** for an instant urgency score.")
        if species == "rabbit":
            care_steps.append("**Rabbit GI Stasis Rule:** Offer fresh grass hay immediately and confirm fecal pellets are normal size/frequency; >8–12 hours without eating or pooping requires **Soon/Now** exotic vet care.")
        elif species == "fish":
            care_steps.append("**Aquarium Water Check First:** Test Ammonia (target 0 ppm), Nitrite (0 ppm), Nitrate (<20 ppm), pH, and temperature before adding any tank medications.")
        elif species == "bird":
            care_steps.append("**Avian Airway & Warmth:** Keep away from drafts, Teflon/non-stick cookware fumes, and scented candles; monitor closely for tail-bobbing or sitting fluffed on the cage floor.")
        elif species == "reptile":
            care_steps.append("**Reptile Husbandry Audit:** Verify warm/cool thermal gradient with a digital thermometer, confirm linear UVB bulb age (<6–12 months), and check hydration.")
        if personalize and ctx["habits"]:
            last_h = ctx["habits"][0]
            care_steps.append(f"**Recent Habit Context:** Last logged (*{last_h['logged_at']}*): *{last_h['summary']}* (Stool: {last_h['stool_quality']}, Appetite: {last_h['appetite_score']}).")
        watch_signs.append("Blood in vomit/stool, straining without producing urine, repeated retching, pale gums, or worsening lethargy.")

    elif direct_answer:
        # Food safety, OTC meds, vitals, hydration, or benign behavior verdict already answered directly above
        if any(fk in q for fk in food_rules):
            if personalize and pet.get("food"):
                care_steps.append(f"**Keep Meals Balanced:** Keep treats under ~10% of {pet['name']}'s daily calories alongside *{pet['food']}*.")
            if personalize and pet.get("allergies"):
                care_steps.append(f"**Allergy Check for {pet['name']}:** Avoid any ingredients cross-contaminated with **{pet['allergies']}**.")
            if any(bad in direct_answer.upper() for bad in ("NO —", "NOT RECOMMENDED", "AVOID")):
                watch_signs.append("Vomiting, repeated drooling, trembling, restlessness, diarrhea, or sudden lethargy after accidental ingestion.")
            else:
                care_steps.append("**Safe Serving Tip:** Wash thoroughly, serve plain without salt/sugar/seasonings, and start with a tiny test bite to check tummy tolerance.")
                watch_signs.append("Soft stool, vomiting, hives/itching, or refusal of regular meals.")
        elif any(m in q for m in ("ibuprofen", "advil", "tylenol", "acetaminophen", "paracetamol", "naproxen", "aleve", "aspirin", "benadryl", "diphenhydramine")):
            care_steps.append(f"**Safe Next Step for {pet['name']}:** Contact your veterinarian or ER clinic for a weight-accurate ({pet['weight_kg']} kg), pet-safe prescription.")
            watch_signs.append("Pale gums, dark/tarry stool, repeated vomiting, tremors, or sudden weakness.")
        elif any(w in q for w in ("temperature", "normal temp", "body temp", "fever", "how much water", "water intake", "drink enough", "hydration")):
            care_steps.append(f"**Hydration & Comfort ({species_label}):** Keep fresh, clean water easily accessible and monitor energy and appetite closely.")
            watch_signs.append("Extreme lethargy, panting at rest, sunken eyes, dry gums, or refusal to drink >24 hours.")
        else:
            care_steps.append(f"**Practical Watch for {pet['name']}:** Note how often it happens and whether appetite, stool, and mood stay normal.")
            watch_signs.append("Sudden pain signs, hiding, vomiting, diarrhea, or appetite loss lasting >24 hours.")

    else:
        if not direct_answer:
            if articles:
                direct_answer = f"Here's focused care guidance for **{pet['name']}** ({breed_name} {species_label}): {articles[0]['summary']}"
            else:
                direct_answer = f"For **{pet['name']}** ({breed_name} {species_label}), daily preventive care, steady hydration, and weight-matched nutrition keep health risks low."
        stage_tip = species_info.get("life_stages", {}).get(pet.get("age_stage", "adult"), "")
        care_steps.append(f"**Breed Focus ({breed_name}):** Keep an eye out for *{breed_info.get('watchouts') or 'routine dental, weight, and wellness checks'}*; grooming: *{breed_info.get('grooming', 'standard')}*.")
        if stage_tip:
            care_steps.append(f"**Life-Stage Tip ({pet['age_stage'].title()}):** {stage_tip}")
        watch_signs.append("Any sudden change in appetite, thirst, bathroom habits, breathing effort, or energy lasting >24 hours.")

    if not watch_signs:
        watch_signs.append("Vomiting/diarrhea lasting >24 hours, refusal of food or water, breathing difficulty, or sudden lethargy.")

    if personalize and pet.get("medications"):
        care_steps.append(f"**Medication Check:** Verify any new treats or supplements with **{pet['name']}'s** active meds (*{pet['medications']}*). Never give human painkillers.")

    # Clean, friendly, scannable pet-chatbot card format
    pet_tag = f"{pet['name']} ({breed_name} {species_label}, {pet['weight_kg']} kg)" if personalize else f"General {species_label} Guidance"
    steps_md = "\n".join(f"- {p}" for p in care_steps)
    watch_md = "\n".join(f"- {w}" for w in watch_signs)
    text = (
        f"{direct_answer}\n\n"
        f"### 💡 Quick Care Guide — {pet_tag}\n"
        f"{steps_md}\n\n"
        f"### 👀 When to Call the Vet\n"
        f"{watch_md}\n\n"
        f"> **Urgency: {urgency}** — *Educational guidance only; consult your veterinarian for diagnosis or dosing.*"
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

    def _send_json(self, data: dict | list, status: int = 200) -> None:
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/bootstrap":
            with DB_LOCK:
                conn = get_conn()
                pets = [dict(r) for r in conn.execute("SELECT * FROM pets ORDER BY id ASC").fetchall()]
                settings = get_settings_dict(conn)
                safe_settings = dict(settings)
                has_key = bool(safe_settings.get("llm_api_key"))
                safe_settings["llm_api_key_masked"] = "••••••••" + safe_settings["llm_api_key"][-4:] if len(safe_settings.get("llm_api_key", "")) > 4 else ("Configured" if has_key else "")
                safe_settings.pop("llm_api_key", None)

                pet_data = {}
                for p in pets:
                    pid = p["id"]
                    msgs = [dict(r) for r in conn.execute("SELECT * FROM chat_messages WHERE pet_id = ? ORDER BY id ASC", (pid,)).fetchall()]
                    for m in msgs:
                        m["sources"] = json.loads(m.pop("sources_json", "[]") or "[]")
                        m["red_flags"] = json.loads(m.pop("red_flags_json", "[]") or "[]")
                    records = [dict(r) for r in conn.execute("SELECT * FROM health_records WHERE pet_id = ? ORDER BY record_date DESC, id DESC", (pid,)).fetchall()]
                    reminders = [dict(r) for r in conn.execute("SELECT * FROM reminders WHERE pet_id = ? ORDER BY id DESC", (pid,)).fetchall()]
                    habits = [dict(r) for r in conn.execute("SELECT * FROM habit_logs WHERE pet_id = ? ORDER BY id DESC", (pid,)).fetchall()]
                    behaviors = [dict(r) for r in conn.execute("SELECT * FROM behavior_logs WHERE pet_id = ? ORDER BY id DESC", (pid,)).fetchall()]
                    handoffs = [dict(r) for r in conn.execute("SELECT * FROM vet_handoffs WHERE pet_id = ? ORDER BY id DESC", (pid,)).fetchall()]
                    pet_data[str(pid)] = {
                        "messages": msgs,
                        "records": records,
                        "reminders": reminders,
                        "habits": habits,
                        "behaviors": behaviors,
                        "handoffs": handoffs,
                    }
                conn.close()

            port_num = self.server.server_port if hasattr(self.server, "server_port") else 8080
            self._send_json({
                "species_catalog": SPECIES_CATALOG,
                "vaccine_templates": VACCINE_PARASITE_TEMPLATES,
                "training_plans": TRAINING_PLANS,
                "post_visit_protocols": POST_VISIT_PROTOCOLS,
                "knowledge_base": VET_KNOWLEDGE_ARTICLES,
                "emergency_directory": EMERGENCY_DIRECTORY,
                "pets": pets,
                "pet_data": pet_data,
                "settings": safe_settings,
                "network_urls": get_lan_urls(port_num),
                "image_engine": "Pillow ROI + Exposure/Sharpness" if HAS_PIL else "Standard Metadata",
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
                ctx = get_pet_context(conn, pid)
                if not ctx:
                    conn.close()
                    self._send_json({"error": "Pet not found"}, 404)
                    return
                msgs = [dict(r) for r in conn.execute("SELECT id, role, content, urgency, created_at FROM chat_messages WHERE pet_id = ?", (pid,)).fetchall()]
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

        # Serve static files; fallback to index.html for clean SPA routing
        if path == "/":
            self.path = "/index.html"
        return super().do_GET()

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        data = self._read_json()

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
                cur = conn.cursor()
                cur.execute(
                    """
                    INSERT INTO pets (name, species, breed, age_years, age_stage, weight_kg, allergies, conditions, medications, food, activity_level, lifestyle, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                ctx = get_pet_context(conn, pet_id)
                if not ctx:
                    conn.close()
                    self._send_json({"error": "Pet not found."}, 404)
                    return
                settings = get_settings_dict(conn)

            personalize = settings.get("privacy_personalization", "true") == "true"
            retain_photo = settings.get("privacy_photo_retention", "true") == "true"

            red_flags = detect_red_flags(message)
            articles = retrieve_relevant_articles(ctx["pet"]["species"], f"{message} {body_area}", limit=3)
            sources = [{"source_type": a["source_type"], "source_title": a["source_title"]} for a in articles]
            image_analysis = analyze_uploaded_image(image_data_url, body_area) if image_data_url else None

            web_enabled = settings.get("internet_search_enabled", "true") == "true"
            web_results = []
            web_findings = []

            system_prompt = build_system_prompt(
                ctx, articles, red_flags, personalize, body_area,
                image_analysis=image_analysis,
            )
            # For urgent red-flag emergencies under auto internet_ai, prioritize deterministic NOW ER triage immediately
            if red_flags and settings.get("llm_provider", "internet_ai") == "internet_ai":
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
                # Only do a silent lookup if no active LLM answered and web search is enabled on text query
                if web_enabled and message and not image_data_url and not red_flags:
                    sp_lbl = ctx["species_info"].get("label", ctx["pet"]["species"])
                    br_nm = ctx["breed_info"].get("name", ctx["pet"]["breed"])
                    web_results = search_web_context(message, sp_lbl, br_nm, pet_name=ctx["pet"]["name"])
                    web_findings = extract_relevant_findings(message, sp_lbl, ctx["pet"]["name"], web_results, limit=3)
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
                    reply_text += f"\n\n> *Note: {llm_err}*"

            stored_img = image_data_url if (image_data_url and retain_photo and len(image_data_url) < 950000) else ""

            with DB_LOCK:
                conn = get_conn()
                cur = conn.cursor()
                cur.execute(
                    """
                    INSERT INTO chat_messages (pet_id, role, content, urgency, sources_json, red_flags_json, body_area, has_image, image_preview, created_at)
                    VALUES (?, 'user', ?, '', '[]', '[]', ?, ?, ?, ?)
                    """,
                    (pet_id, message or f"[Uploaded {body_area or 'care'} photo for visual check]", body_area, 1 if image_data_url else 0, stored_img, now_iso()),
                )
                cur.execute(
                    """
                    INSERT INTO chat_messages (pet_id, role, content, urgency, sources_json, red_flags_json, body_area, has_image, image_preview, created_at)
                    VALUES (?, 'assistant', ?, ?, ?, ?, ?, 0, '', ?)
                    """,
                    (pet_id, reply_text, urgency, json.dumps(sources), json.dumps(red_flags), body_area, now_iso()),
                )
                conn.commit()
                conn.close()

            self._send_json({
                "reply": reply_text,
                "urgency": urgency,
                "sources": sources,
                "red_flags": red_flags,
                "image_analysis": image_analysis,
                "emergency": bool(red_flags) or urgency == "Now",
                "emergency_directory": EMERGENCY_DIRECTORY if (red_flags or urgency == "Now") else None,
            })
            return

        if path == "/api/triage":
            pet_id = int(data.get("pet_id") or 0)
            with DB_LOCK:
                conn = get_conn()
                ctx = get_pet_context(conn, pet_id)
                if not ctx:
                    conn.close()
                    self._send_json({"error": "Pet not found"}, 404)
                    return
                result = evaluate_structured_triage(ctx["pet"], data)
                summary_md = (
                    f"### Structured Symptom Triage — Urgency: **{result['urgency']}**\n"
                    f"**Chief Concern:** {data.get('chief_complaint') or 'General check'}\n"
                    f"- **Appetite:** {data.get('appetite')} | **Drinking:** {data.get('drinking')} | **Bathroom:** {data.get('bathroom')}\n"
                    f"- **Energy:** {data.get('energy')} | **Visible Signs:** {data.get('injuries')}\n"
                    f"- **Meds/Exposures:** {data.get('medications_exposure') or 'None reported'}\n\n"
                    f"**Next Step:** {result['recommended_action']}\n\n"
                    f"*Key Factors:* {', '.join(result['reasons'])}"
                )
                sources = [{"source_type": "Vet-Reviewed Article", "source_title": "AAHA / WSAVA Acute Symptom Triage Consensus"}]
                cur = conn.cursor()
                cur.execute(
                    """
                    INSERT INTO chat_messages (pet_id, role, content, urgency, sources_json, red_flags_json, created_at)
                    VALUES (?, 'assistant', ?, ?, ?, ?, ?)
                    """,
                    (pet_id, summary_md, result["urgency"], json.dumps(sources), json.dumps(result["red_flags"]), now_iso()),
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
                ctx = get_pet_context(conn, pet_id)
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
                ctx = get_pet_context(conn, pet_id)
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
                ctx = get_pet_context(conn, pet_id)
                if not ctx:
                    conn.close()
                    self._send_json({"error": "Pet not found"}, 404)
                    return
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

        self._send_json({"error": "Endpoint not found"}, 404)

    def do_PUT(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        data = self._read_json()

        if path.startswith("/api/pets/"):
            pid = int(path.rsplit("/", 1)[-1])
            with DB_LOCK:
                conn = get_conn()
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
                rem = conn.execute("SELECT * FROM reminders WHERE id = ?", (rid,)).fetchone()
                if not rem:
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

        if path == "/api/settings/llm":
            with DB_LOCK:
                conn = get_conn()
                for key in ("llm_provider", "llm_model", "ollama_url"):
                    if key in data and data[key] is not None:
                        conn.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES (?, ?)", (key, str(data[key])))
                if "internet_search_enabled" in data:
                    val = "true" if data["internet_search_enabled"] in (True, "true", "1") else "false"
                    conn.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES ('internet_search_enabled', ?)", (val,))
                if "llm_api_key" in data and data["llm_api_key"] != "__KEEP__":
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

        if path.startswith("/api/pets/"):
            pid = int(path.rsplit("/", 1)[-1])
            self._wipe_pet_records(pid, delete_pet=True)
            self._send_json({"deleted": pid})
            return

        if path.startswith("/api/privacy/wipe/"):
            pid = int(path.rsplit("/", 1)[-1])
            self._wipe_pet_records(pid, delete_pet=False)
            self._send_json({"wiped_history_for": pid})
            return

        table_map = {
            "/api/records/": "health_records",
            "/api/reminders/": "reminders",
            "/api/habits/": "habit_logs",
            "/api/behaviors/": "behavior_logs",
            "/api/chat/": "chat_messages",
        }
        for prefix, table in table_map.items():
            if path.startswith(prefix):
                item_id = int(path.rsplit("/", 1)[-1])
                with DB_LOCK:
                    conn = get_conn()
                    conn.execute(f"DELETE FROM {table} WHERE id = ?", (item_id,))
                    conn.commit()
                    conn.close()
                self._send_json({"deleted": item_id})
                return

        self._send_json({"error": "Endpoint not found"}, 404)

    def _wipe_pet_records(self, pid: int, delete_pet: bool) -> None:
        with DB_LOCK:
            conn = get_conn()
            for tbl in ("chat_messages", "health_records", "reminders", "habit_logs", "behavior_logs", "vet_handoffs"):
                conn.execute(f"DELETE FROM {tbl} WHERE pet_id = ?", (pid,))
            if delete_pet:
                conn.execute("DELETE FROM pets WHERE id = ?", (pid,))
            conn.commit()
            conn.close()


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
