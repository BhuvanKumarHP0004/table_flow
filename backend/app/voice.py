import os
import re
import tempfile
import logging

from fastapi import APIRouter, File, Form, UploadFile, Response
from pydantic import BaseModel, Field
from faster_whisper import WhisperModel
import httpx

try:
    from app.menu import DEFAULT_MENU
except ImportError:
    from menu import DEFAULT_MENU


logger = logging.getLogger("tableflow.voice")

router = APIRouter()

# ---------------------------------------------------------------------------
# Configuration
#
# LOCAL (single-machine) mode
#   - OLLAMA_URL is set (default: http://host.docker.internal:11434)
#   - _ollama_available() returns True
#   - Every order goes through the Ollama LLM for accurate natural-language
#     understanding, modifier extraction, and conversational replies.
#
# CLOUD / VERCEL mode
#   - Ollama does not exist in a Vercel serverless environment.
#   - _ollama_available() returns False in <2 s.
#   - The deterministic NLP fallback kicks in automatically — no errors,
#     no timeouts, full order processing.
#
# To force cloud mode locally (for testing): set OLLAMA_URL=""
# ---------------------------------------------------------------------------

OLLAMA_URL   = os.environ.get("OLLAMA_URL",   "http://ollama:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "qwen2.5:1.5b")
WHISPER_SIZE = os.environ.get("WHISPER_MODEL", "base")


def _check_endpoint(url: str) -> bool:
    if not url:
        return False
    try:
        with httpx.Client(timeout=1.5) as client:
            r = client.get(f"{url.rstrip('/')}/api/tags")
            return r.status_code < 400
    except Exception:
        return False


def _get_active_ollama_url() -> str | None:
    """
    Finds the active Ollama endpoint.
    Checks:
    1. Configured OLLAMA_URL (e.g. http://ollama:11434 in docker)
    2. http://localhost:11434 (if running directly on host)
    3. http://host.docker.internal:11434 (if container connects to host)
    Returns the active base URL, or None if Ollama is unreachable.
    """
    candidates = [
        OLLAMA_URL,
        "http://ollama:11434",
        "http://localhost:11434",
        "http://host.docker.internal:11434",
    ]
    seen = set()
    for u in candidates:
        if u and u not in seen:
            seen.add(u)
            if _check_endpoint(u):
                return u.rstrip('/')
    return None


def _ollama_available() -> bool:
    """Return True if any Ollama server endpoint is reachable."""
    return _get_active_ollama_url() is not None


# ---------------------------------------------------------------------------
# Whisper (loaded once at startup)
# ---------------------------------------------------------------------------

whisper_model = WhisperModel(WHISPER_SIZE, device="cpu", compute_type="int8")

WHISPER_PROMPT_HINT = (
    "Masala Dosa, Plain Dosa, Onion Dosa, Ghee Roast, Rava Dosa, Idli, Sambar, Medu Vada, Poori Sagu, "
    "Filter Coffee, Masala Tea, Chai, Badam Milk, Buttermilk, majjige, chaas, Cappuccino, Sweet Lassi, "
    "Paneer Butter Masala, Palak Paneer, Kadai Paneer, Dal Makhani, Dal Tadka, Garlic Naan, Butter Naan, "
    "Malabar Parota, Aloo Paratha, Paneer Paratha, Tandoori Roti, Veg Burger, Cheese Burger, French Fries, "
    "Veg Pizza, Veg Sandwich, Veg Fried Rice, Hakka Noodles, Gobi Manchurian, Paneer Chilli, "
    "Butter Chicken, Chicken Biryani, Veg Biryani, Jeera Rice, Curd Rice."
)


# ---------------------------------------------------------------------------
# Pydantic models
# ---------------------------------------------------------------------------

class VoiceRequest(BaseModel):
    table_number: int
    transcript: str


class ParsedLine(BaseModel):
    menu_item_id: int = Field(description="Matched ID from the provided candidate menu.")
    quantity: int     = Field(description="Final resolved quantity after any self-corrections.")
    modifiers: str    = Field(
        default="",
        description=(
            "Preparation notes like extra chutney or less sugar. "
            "Do not include self-correction or change-of-mind phrases."
        ),
    )


class ParsedOrder(BaseModel):
    items: list[ParsedLine] = Field(default_factory=list)
    notes: str = Field(
        default="",
        description="Unmatched items, clarifications, or empty if all matched.",
    )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _clean_json_markdown(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text)
        if match:
            return match.group(1).strip()
        lines = text.splitlines()
        return "\n".join(
            lines[1:-1] if lines[-1].strip().startswith("```") else lines[1:]
        ).strip()
    return text


def _select_candidate_menu(transcript: str, all_items: list) -> list:
    """
    Filter the full 45+ item catalog down to dishes that likely appear in
    the transcript. This shrinks the LLM prompt by ~85 % and prevents
    hallucinated matches.
    """
    t_lower = transcript.lower()
    words   = set(re.findall(r"\b\w+\b", t_lower))
    exact_candidates: list = []
    fuzzy_candidates: list = []
    seen_ids:   set  = set()

    for item in all_items:
        item_id   = item["id"]
        item_name = item["name"].lower()
        aliases   = [a.lower() for a in item.get("aliases", [])]

        # 1. Alias exact word-boundary match
        matched = False
        for a in aliases:
            if re.search(r"\b" + re.escape(a) + r"(?:s|es)?\b", t_lower) and item_id not in seen_ids:
                exact_candidates.append(item)
                seen_ids.add(item_id)
                matched = True
                break
        if matched:
            continue

        # 2. Full item-name exact word-boundary match
        if re.search(r"\b" + re.escape(item_name) + r"(?:s|es)?\b", t_lower) and item_id not in seen_ids:
            exact_candidates.append(item)
            seen_ids.add(item_id)
            continue

        # 3. Guard: don't match chicken dishes unless chicken/murgh is said
        if "chicken" in item_name and "chicken" not in words and "murgh" not in words:
            continue

        # 4. Token overlap on distinctive words
        name_tokens = set(re.findall(r"\b\w+\b", item_name))
        skip_tokens = {
            "veg", "curry", "masala", "special", "roast", "rice", "plate",
            "hot", "cold", "sweet", "butter", "milk", "naan", "roti",
            "paratha", "dosa", "idli", "vada", "bhature", "kulcha"
        }
        if (name_tokens - skip_tokens) & words and item_id not in seen_ids:
            fuzzy_candidates.append(item)
            seen_ids.add(item_id)

    candidates = exact_candidates + fuzzy_candidates
    return candidates if candidates else all_items[:10]



# Modifier list — ordered longest-first so multi-word phrases match before
# their component words (e.g. "extra sambar" before "sambar").
_KNOWN_MODIFIERS = [
    "extra sambar",   "no sambar",   "less sambar",
    "extra chutney",  "no chutney",
    "extra sugar",    "less sugar",  "no sugar",
    "extra spicy",    "less spicy",  "not spicy",   "no spice",
    "extra butter",   "no butter",   "less butter",
    "extra crispy",   "crispy",
    "extra onion",    "no onion",
    "extra cheese",   "no cheese",
    "extra sauce",    "no sauce",
    "well done",      "half done",
    "mild",           "spicy",
]


def _extract_modifier(text: str) -> str:
    """Return the first recognised modifier found in `text`, or ''."""
    for m in _KNOWN_MODIFIERS:
        if re.search(r"\b" + re.escape(m) + r"\b", text):
            return m
    return ""


# ---------------------------------------------------------------------------
# Deterministic NLP fallback (used when Ollama is unreachable)
# ---------------------------------------------------------------------------

def _deterministic_parse(transcript: str, candidate_menu: list) -> ParsedOrder:
    num_map = {
        "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
        "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
        "a": 1, "an": 1, "single": 1, "double": 2, "couple": 2,
    }

    t_lower = transcript.lower()
    lines: list[ParsedLine] = []
    # Sort by name length desc so longer / more specific names match first
    sorted_candidates = sorted(candidate_menu, key=lambda x: len(x["name"]), reverse=True)

    for item in sorted_candidates:
        names = [item["name"].lower()] + [a.lower() for a in item.get("aliases", [])]
        for alias in names:
            # Skip chicken aliases unless transcript mentions chicken/murgh
            if "chicken" in alias and "chicken" not in t_lower and "murgh" not in t_lower:
                continue
            if re.search(r"\b" + re.escape(alias) + r"(?:s|es)?\b", t_lower):
                idx       = t_lower.find(alias)
                pre_slice = t_lower[max(0, idx - 50) : idx]
                tokens    = re.findall(r"\b\w+\b", pre_slice)

                # Quantity — look backwards from the item mention
                qty = 1
                for tok in reversed(tokens):
                    if tok.isdigit():
                        qty = int(tok)
                        break
                    if tok in num_map:
                        qty = num_map[tok]
                        break

                # Modifier — search a window around the item mention
                window = t_lower[max(0, idx - 50) : idx + len(alias) + 60]
                mod = _extract_modifier(window)

                if not any(pl.menu_item_id == item["id"] for pl in lines):
                    lines.append(
                        ParsedLine(
                            menu_item_id=item["id"],
                            quantity=max(qty, 1),
                            modifiers=mod,
                        )
                    )
                break  # stop checking other aliases for this item

    notes = "" if lines else "Item not matched in active catalog"
    return ParsedOrder(items=lines, notes=notes)


# ---------------------------------------------------------------------------
# Voice parse endpoint
# ---------------------------------------------------------------------------

@router.post("/api/v1/voice/parse")
def parse_voice(req: VoiceRequest):
    if not req.transcript.strip():
        return {
            "table_number": req.table_number,
            "transcript": "",
            "items": [],
            "notes": "No order received.",
        }

    full_menu      = DEFAULT_MENU
    candidate_menu = _select_candidate_menu(req.transcript, full_menu)

    # Build LLM prompt (used only when Ollama is available)
    candidate_lines = []
    for c in candidate_menu:
        alias_str = ", ".join(c.get("aliases", []))
        candidate_lines.append(
            f"ID {c['id']}: {c['name']} ({c['category']}) - Aliases: [{alias_str}]"
        )
    candidate_text = "\n".join(candidate_lines)

    prompt = (
        "You are TableFlow, an expert AI restaurant waiter.\n"
        "Accurately resolve the customer's order against these candidate menu items:\n\n"
        f"{candidate_text}\n\n"
        "STRICT MATCHING RULES:\n"
        "1. Map each ordered food or drink item to the candidate ID whose name or alias most closely matches the customer's exact spoken words (e.g. 'Butter Naan' maps to Butter Naan, NOT Garlic Naan).\n"
        "2. Put ordered items into the `items` array with:\n"
        "   - `menu_item_id`: integer matching candidate list ID\n"
        "   - `quantity`: integer count (resolve self-corrections like 'two, make that one' to 1)\n"
        "   - `modifiers`: preparation note (e.g. 'extra butter', 'less sugar', 'no onion', or empty string '')\n"
        "3. Leave `notes` as empty string (\"\") for normal orders. Do NOT put ordered menu items in notes.\n"
        "4. Only use `notes` if the customer requests an off-menu item, or asks an unrelated question (e.g. 'what is the wifi password?').\n"
        "5. Output valid JSON matching the schema.\n\n"
        f"Customer Transcript: \"{req.transcript}\""
    )


    parsed: ParsedOrder | None = None

    # ------------------------------------------------------------------ #
    #  LOCAL mode — Ollama is running on the same machine                 #
    #  The health check takes ≤2 s and confirms the server is up.         #
    # ------------------------------------------------------------------ #
    active_ollama = _get_active_ollama_url()
    if active_ollama:
        logger.info(f"Ollama reachable at {active_ollama} — using LLM parser ({OLLAMA_MODEL}).")
        try:
            with httpx.Client(timeout=180.0) as client:
                r = client.post(
                    f"{active_ollama}/api/chat",
                    json={
                        "model":   OLLAMA_MODEL,
                        "messages": [{"role": "user", "content": prompt}],
                        "stream":   False,
                        "format":   ParsedOrder.model_json_schema(),
                        "options":  {
                            "temperature": 0,
                            "num_predict": 256,
                            "num_ctx":     2048,
                        },
                    },
                )
                r.raise_for_status()
                content = _clean_json_markdown(r.json()["message"]["content"])
                parsed  = ParsedOrder.model_validate_json(content)
                logger.info("Ollama parsed order successfully.")
        except Exception as exc:
            logger.warning(f"Ollama error — falling back to deterministic parser: {exc}")
            parsed = None

    # ------------------------------------------------------------------ #
    #  CLOUD / VERCEL mode — Ollama is not available                      #
    #  Deterministic NLP runs in-process with zero external dependencies. #
    # ------------------------------------------------------------------ #
    else:
        logger.info("Ollama not reachable — using deterministic fallback (cloud mode).")

    if parsed is None:
        parsed = _deterministic_parse(req.transcript, candidate_menu)

    # Enrich with stock info from in-memory menu
    stock_map = {m["id"]: m for m in full_menu}
    enriched:  list = []

    for line in parsed.items:
        if line.menu_item_id not in stock_map:
            continue
        item_data = stock_map[line.menu_item_id]
        in_stock  = (
            bool(item_data.get("is_available", True))
            and item_data.get("stock_qty", 0) >= line.quantity
        )
        enriched.append({
            "menu_item_id":   line.menu_item_id,
            "name":           item_data["name"],
            "category":       item_data["category"],
            "quantity":       line.quantity,
            "modifiers":      line.modifiers,
            "in_stock":       in_stock,
            "is_available":   item_data.get("is_available", True),
            "unit_price_inr": item_data["price_inr"],
        })

    avail_items   = [f"{i['quantity']} {i['name']}" for i in enriched if     i["in_stock"]]
    unavail_items = [                    i["name"]   for i in enriched if not i["in_stock"]]

    # Always use the table number sent by the client — never hardcode
    tbl = req.table_number

    if avail_items and not unavail_items:
        feedback = f"Order received for Table {tbl}. Added {', '.join(avail_items)}."
    elif avail_items and unavail_items:
        feedback = (
            f"Added {', '.join(avail_items)} for Table {tbl}. "
            f"Please note: {', '.join(unavail_items)} is currently not available."
        )
    elif unavail_items:
        feedback = f"Sorry Table {tbl}, {', '.join(unavail_items)} is currently out of stock."
    else:
        feedback = "I did not recognise any items from the menu. Could you please repeat your order?"

    if parsed.notes and parsed.notes.strip():
        feedback += f" Also noted: {parsed.notes.strip()}"

    return {
        "table_number":    req.table_number,
        "transcript":      req.transcript,
        "items":           enriched,
        "notes":           parsed.notes,
        "spoken_feedback": feedback,
    }


# ---------------------------------------------------------------------------
# Audio transcription endpoint
# ---------------------------------------------------------------------------

@router.post("/api/v1/voice/transcribe")
async def transcribe_and_parse(
    table_number: int      = Form(...),
    audio:        UploadFile = File(...),
):
    suffix = os.path.splitext(audio.filename or "audio.wav")[1] or ".wav"
    with tempfile.NamedTemporaryFile(delete=True, suffix=suffix) as tmp:
        tmp.write(await audio.read())
        tmp.flush()
        segments, _ = whisper_model.transcribe(
            tmp.name,
            beam_size=5,          # higher beam = better accuracy
            best_of=5,
            vad_filter=True,
            initial_prompt=WHISPER_PROMPT_HINT,
            language="en",        # force English to minimise hallucinations
        )
        transcript = " ".join(seg.text.strip() for seg in segments).strip()

    return parse_voice(VoiceRequest(table_number=table_number, transcript=transcript))


# ---------------------------------------------------------------------------
# TTS stub (client uses native Web Speech Synthesis)
# ---------------------------------------------------------------------------

@router.get("/api/v1/voice/tts")
def text_to_speech(text: str = "Order received."):
    """Offline feedback stub — client handles native speech synthesis."""
    return Response(status_code=204)
