"""
Furry Friend - Pet Care AI Chatbot Server (Python 3.15 Standard Library)
Provides SQLite persistence, Vet-Reviewed Knowledge Base RAG, Red-Flag Detection,
Structured Symptom Triage, Photo-Based Checks, Multi-Provider LLM Integration
(Gemini, OpenAI, Anthropic, Ollama, + Built-in Clinical Engine), and PWA hosting.
"""

from __future__ import annotations

import base64
from datetime import datetime, timedelta
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
import re
import sqlite3
import threading
import urllib.error
import urllib.request
from urllib.parse import urlparse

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


def now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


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
            "llm_provider": "builtin",
            "llm_model": "gemini-2.5-flash",
            "llm_api_key": "",
            "ollama_url": "http://localhost:11434/api/chat",
            "privacy_personalization": "true",
            "privacy_photo_retention": "true",
            "privacy_vet_sharing": "true",
            "privacy_clinic_name": "Furry Friend Partner Veterinary Network",
        }
        for k, v in defaults.items():
            cur.execute("INSERT OR IGNORE INTO app_settings (key, value) VALUES (?, ?)", (k, v))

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


def build_system_prompt(ctx: dict, articles: list[dict], red_flags: list[dict], personalize: bool, body_area: str = "") -> str:
    pet = ctx["pet"]
    breed_info = ctx["breed_info"]
    species_label = ctx["species_info"].get("label", pet["species"])

    lines = [
        "You are Furry Friend, a warm, clinically careful veterinary triage & pet care AI assistant.",
        "SAFETY RULES:",
        "1. Always state clearly when appropriate that you provide general guidance and CANNOT diagnose or prescribe medications.",
        "2. If urgent red flags are present, put emergency action FIRST (recommend immediate 24-hour ER vet care).",
        "3. Classify symptom urgency explicitly as one of: **Now**, **Soon**, or **Monitor**.",
        "4. Ground your answer in the Vet-Reviewed Knowledge Base excerpts provided below and avoid guessing dosages for prescription drugs.",
        "5. Keep formatting scannable with crisp bullet points and plain language.",
    ]

    if personalize:
        lines.append("\nACTIVE PET PROFILE & HISTORY (Personalize your answer directly to this pet):")
        lines.append(
            f"- Name: {pet['name']} | Species: {species_label} | Breed: {breed_info.get('name', pet['breed'])} | "
            f"Age: {pet['age_years']} yrs ({pet['age_stage']}) | Weight: {pet['weight_kg']} kg"
        )
        lines.append(f"- Allergies: {pet['allergies'] or 'None reported'}")
        lines.append(f"- Existing Conditions: {pet['conditions'] or 'None reported'}")
        lines.append(f"- Current Medications: {pet['medications'] or 'None reported'}")
        lines.append(f"- Diet / Food: {pet['food'] or 'Not specified'} | Activity: {pet['activity_level']} | Lifestyle: {pet['lifestyle']}")
        if breed_info.get("watchouts"):
            lines.append(f"- Breed Watchouts: {breed_info['watchouts']}")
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

    if body_area:
        lines.append(f"\nPHOTO CHECK FOCUS AREA: {body_area.upper()}. Provide preliminary visual observations (redness, discharge, symmetry, swelling, texture) and clarify that photos cannot replace an in-person exam or lab test.")

    if red_flags:
        lines.append("\nDETECTED RED FLAGS (CRITICAL): " + ", ".join(rf["category"] for rf in red_flags))

    lines.append("\nVET-REVIEWED KNOWLEDGE BASE REFERENCES:")
    for art in articles:
        lines.append(f"- [{art['source_type']}] {art['source_title']}: {art['summary']}")

    return "\n".join(lines)


def call_external_llm(settings: dict, system_prompt: str, history: list[dict], user_message: str, image_data_url: str = "") -> tuple[str | None, str | None]:
    """Call configured LLM provider (Gemini, OpenAI, Anthropic, or Ollama). Returns (text, error)."""
    provider = settings.get("llm_provider", "builtin")
    model = settings.get("llm_model", "").strip()
    api_key = settings.get("llm_api_key", "").strip()

    # Allow environment fallbacks if user didn't enter key in UI
    if not api_key:
        if provider == "gemini":
            api_key = os.environ.get("GEMINI_API_KEY", "")
        elif provider == "openai":
            api_key = os.environ.get("OPENAI_API_KEY", "")
        elif provider == "anthropic":
            api_key = os.environ.get("ANTHROPIC_API_KEY", "")

    if provider == "builtin":
        return None, None

    # Parse optional base64 image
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
                "generationConfig": {"temperature": 0.35, "maxOutputTokens": 900},
            }
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            return text, None

        elif provider == "openai":
            if not api_key:
                return None, "OpenAI API key not configured; using built-in vet-reviewed clinical engine."
            m = model or "gpt-4o-mini"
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
            payload = {"model": m, "messages": messages, "temperature": 0.35, "max_tokens": 900}
            req = urllib.request.Request(
                "https://api.openai.com/v1/chat/completions",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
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
            payload = {"model": m, "system": system_prompt, "messages": messages, "max_tokens": 900}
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
            with urllib.request.urlopen(req, timeout=30) as resp:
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
            with urllib.request.urlopen(req, timeout=30) as resp:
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
) -> tuple[str, str]:
    """
    Built-in Vet-Reviewed Clinical Response Engine (zero external key required).
    Tailors guidance to pet species, breed, weight, allergies, meds, habit history, and photo area.
    Returns (response_markdown, urgency_level).
    """
    pet = ctx["pet"]
    breed_info = ctx["breed_info"]
    species = pet["species"]
    species_label = ctx["species_info"].get("label", species)
    q = (user_message or "").lower()

    # 1. Emergency Red Flag Escalation
    if red_flags:
        flag_names = ", ".join(f["category"] for f in red_flags)
        text = (
            f"### 🚨 URGENCY: **NOW** (Immediate Emergency Care)\n\n"
            f"For **{pet['name']}** ({breed_info.get('name', pet['breed'])} {species_label}), I detected critical warning signs: **{flag_names}**.\n\n"
            f"**Immediate Actions:**\n"
            f"- **Go to the nearest 24-hour emergency veterinary hospital right now** (see the Emergency Routing panel above/beside this chat).\n"
            f"- Call the clinic while on your way so they can prepare triage/oxygen.\n"
            f"- Keep {pet['name']} calm, warm, and avoid giving food, water, or human medications unless a veterinarian instructs you.\n"
        )
        if pet.get("medications") and personalize:
            text += f"- Bring {pet['name']}'s current medication list: **{pet['medications']}**.\n"
        if pet.get("allergies") and personalize:
            text += f"- Alert the ER team to documented allergies/sensitivities: **{pet['allergies']}**.\n"
        text += "\n*Medical Disclaimer: Furry Friend provides general triage guidance only and cannot diagnose or prescribe. Use the **Hand Off to Vet** button to send this summary directly.*"
        return text, "Now"

    # 2. Photo-based check guidance
    if has_image or body_area:
        area = (body_area or "skin").lower()
        area_guides = {
            "skin": "Look for circular hair loss, moist hot spots, hives, crusting, ticks/fleas, or spreading redness. Keep the area dry and prevent licking with an e-collar until evaluated.",
            "coat": "Check parting the fur for flea dirt (black specks turning red on wet paper), flaky dander, matting, or symmetrical thinning.",
            "eyes": "Note squinting, pawing, cloudy cornea, green/yellow discharge, or unequal pupils. Eye injuries worsen rapidly—squinting or sudden cloudiness warrants a **Soon/Now** vet visit.",
            "ears": "Watch for dark coffee-ground debris, yeasty odor, head shaking, or tilted head. Never pour hydrogen peroxide or alcohol into ear canals.",
            "paws": "Inspect between paw pads for foxtails, thorns, cracked pads, swollen nail beds, or interdigital cysts.",
            "teeth": "Look for dark brown tartar, red gumlines (gingivitis), broken teeth, facial swelling, or drooling.",
            "stool": "Note consistency (watery vs soft), bright red blood vs black tarry stool, mucus, or visible worms/foreign material. Bring a fresh sample if visiting the vet.",
        }
        guide = area_guides.get(area, area_guides["skin"])
        urgency = "Soon" if area in ("eyes", "ears", "teeth") or any(w in q for w in ("blood", "swollen", "pus", "limp", "pain")) else "Monitor"
        personal_note = ""
        if personalize and pet.get("allergies"):
            personal_note = f"\n- **Profile Context for {pet['name']}**: Remember {pet['name']}'s sensitivity to **{pet['allergies']}** and current meds (**{pet['medications'] or 'none'}**), which can relate to flare-ups."
        text = (
            f"### 📸 Preliminary Photo Check — **{area.title()}** ({pet['name']})\n"
            f"**Preliminary Urgency:** **{urgency}**\n\n"
            f"Thank you for sharing a photo of **{pet['name']}'s {area}**. Because lighting and angle limit what an image reveals, here is your structured visual pre-screen:\n"
            f"- **What to assess closely:** {guide}"
            f"{personal_note}\n"
            f"- **When to escalate to Soon/Now:** Rapid swelling, foul odor, bleeding, squinting, fever/lethargy, or if {pet['name']} stops eating.\n\n"
            f"*Tip: Connect a multimodal LLM key (Gemini / GPT-4o / Claude) in **LLM Settings** for detailed pixel-level visual commentary, or click **Hand Off to Vet** to forward this photo with {pet['name']}'s chart.*\n\n"
            f"*Disclaimer: Photo checks offer preliminary educational guidance only and cannot diagnose.*"
        )
        return text, urgency

    # 3. Topic-based personalized clinical guidance
    urgency = "Monitor"
    soon_triggers = ["vomit", "diarrhea", "limp", "not eating", "won't eat", "letharg", "cough", "sneez", "eye", "ear", "itch", "scratch", "lump", "swelling", "pain", "stasis", "fin rot", "cloudy", "shake"]
    if any(t in q for t in soon_triggers):
        urgency = "Soon"

    intro_context = ""
    if personalize:
        intro_context = (
            f"Tailored for **{pet['name']}** ({breed_info.get('name', pet['breed'])} {species_label}, "
            f"{pet['age_years']} yrs, {pet['weight_kg']} kg"
        )
        if pet.get("conditions"):
            intro_context += f", conditions: {pet['conditions']}"
        if pet.get("allergies"):
            intro_context += f", allergies: {pet['allergies']}"
        intro_context += "):"
    else:
        intro_context = f"General {species_label} guidance (personal history paused by privacy settings):"

    body_points = []
    if any(w in q for w in ["food", "eat", "diet", "feed", "portion", "weight", "nutrition", "hungry"]):
        nut = compute_nutrition_guidance(
            species,
            pet["weight_kg"],
            pet["age_stage"],
            pet["activity_level"],
            pet.get("conditions", ""),
            pet.get("allergies", ""),
        )
        body_points.append(f"**Nutrition & Portion Guidance:** {nut['summary']}")
        body_points.append(f"**Foods/Substances to Avoid:** {nut['avoid_toxins']}")
        if nut["condition_notes"] and personalize:
            body_points.extend(f"**Profile Note:** {c}" for c in nut["condition_notes"])
    elif any(w in q for w in ["vaccine", "shot", "booster", "spay", "neuter", "surgery", "stitches", "cone", "recover"]):
        body_points.append("**Post-Visit & Recovery Guidance:** Mild sleepiness or slight soreness for 24–48 hours after vaccines is normal. Keep surgical cones on 24/7 and inspect incisions twice daily for redness or discharge.")
        body_points.append("**Escalation Trigger:** Seek immediate vet care for facial swelling, hives, repeated vomiting, or an open incision.")
    elif any(w in q for w in ["bark", "bite", "scratch", "chew", "train", "leash", "litter", "crate", "anxious", "scared", "aggress", "scream", "behavior"]):
        body_points.append("**Behavior vs. Pain Triage:** Sudden behavior changes (hiding, growling when touched, litter box avoidance, feather plucking) can indicate **pain or medical discomfort**—rule out illness first if the behavior started abruptly.")
        body_points.append(f"**Breed & Enrichment Fit:** {breed_info.get('name', pet['breed'])} has **{breed_info.get('energy', 'moderate')}** energy. Use short 5-minute positive-reinforcement sessions and mental foraging rather than punishment.")
    elif any(w in q for w in ["vomit", "diarrhea", "stool", "poop", "appetite", "sick", "cough", "limp", "letharg", "rash", "itch", "ear", "eye"]):
        body_points.append("**Structured Symptom Check:** To narrow down urgency, check these 6 areas: *(1) Appetite, (2) Water intake, (3) Stool/urine output, (4) Energy level, (5) Any visible swelling/redness, (6) Recent meds or new foods.* (You can also click **Start Structured Triage** for a guided checklist!)")
        if species == "rabbit":
            body_points.append("**Rabbit Critical Rule:** If a rabbit stops eating or passing fecal pellets for 8–12 hours, seek an exotic vet **Soon/Now** for possible GI stasis.")
        elif species == "fish":
            body_points.append("**Aquarium First Step:** Test Ammonia (0 ppm), Nitrite (0 ppm), Nitrate (<20 ppm), and water temperature right away—most fish symptoms start with water chemistry.")
        elif species == "bird":
            body_points.append("**Avian Caution:** Birds mask illness until serious. Fluffed feathers at the cage bottom or tail-bobbing means **Now** emergency care.")
        elif personalize and ctx["habits"]:
            last_h = ctx["habits"][0]
            body_points.append(f"**Recent Habit Context:** Yesterday's log noted *{last_h['summary']}* (Reaction: *{last_h['reaction_notes'] or 'None'}*).")
    else:
        # General species/breed care summary using matched KB articles
        body_points.append(f"**Key Species & Breed Care:** For a {breed_info.get('name', pet['breed'])}, watch for: *{breed_info.get('watchouts') or 'routine dental, weight, and preventive checks'}*.")
        if articles:
            body_points.append(f"**Veterinary Consensus Summary:** {articles[0]['summary']}")

    if personalize and pet.get("medications"):
        body_points.append(f"**Medication Safety Check:** Always verify new supplements or OTC items against **{pet['name']}'s** active meds (*{pet['medications']}*). Never give human pain relievers (ibuprofen, naproxen, acetaminophen).")

    formatted_points = "\n".join(f"- {p}" for p in body_points)
    text = (
        f"### Urgency Classification: **{urgency}**\n"
        f"{intro_context}\n\n"
        f"{formatted_points}\n\n"
        f"*Disclaimer: Furry Friend provides general educational guidance and cannot diagnose or prescribe. Need a human professional? Click **Hand Off to Vet** anytime.*"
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

            system_prompt = build_system_prompt(ctx, articles, red_flags, personalize, body_area)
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
                reply_text, urgency = generate_builtin_clinical_response(
                    ctx,
                    message,
                    articles,
                    red_flags,
                    personalize,
                    body_area=body_area,
                    has_image=bool(image_data_url),
                )
                if llm_err:
                    reply_text += f"\n\n> *Note: {llm_err}*"

            stored_img = image_data_url if (image_data_url and retain_photo and len(image_data_url) < 450000) else ""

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


def run_server(host: str = "127.0.0.1", port: int = 8080) -> None:
    init_db()
    server = ThreadingHTTPServer((host, port), FurryFriendHandler)
    print(f"Furry Friend running at http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down Furry Friend...")
        server.server_close()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    run_server(port=port)
