import json, os, tempfile, re, logging, io
from fastapi import APIRouter, File, Form, UploadFile, HTTPException, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from faster_whisper import WhisperModel
import httpx, psycopg
from menu import get_active_menu

logger = logging.getLogger("tableflow.voice")

router = APIRouter()
DB_URL = os.environ.get("DATABASE_URL", "postgresql://tableflow:tableflow_local_pass@db:5432/tableflow")
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://host.docker.internal:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "qwen2.5-coder:latest")
WHISPER_SIZE = os.environ.get("WHISPER_MODEL", "base")

whisper_model = WhisperModel(WHISPER_SIZE, device="cpu", compute_type="int8")

WHISPER_PROMPT_HINT = (
    "Masala Dosa, Plain Dosa, Onion Dosa, Ghee Roast, Rava Dosa, Idli, Sambar, Medu Vada, Poori Sagu, "
    "Filter Coffee, Masala Tea, Chai, Badam Milk, Buttermilk, majjige, chaas, Cappuccino, Sweet Lassi, "
    "Paneer Butter Masala, Palak Paneer, Kadai Paneer, Dal Makhani, Dal Tadka, Garlic Naan, Butter Naan, "
    "Malabar Parota, Aloo Paratha, Paneer Paratha, Tandoori Roti, Veg Burger, Cheese Burger, French Fries, "
    "Veg Pizza, Veg Sandwich, Veg Fried Rice, Hakka Noodles, Gobi Manchurian, Paneer Chilli, "
    "Butter Chicken, Chicken Biryani, Veg Biryani, Jeera Rice, Curd Rice."
)

class VoiceRequest(BaseModel):
    table_number: int
    transcript: str

class ParsedLine(BaseModel):
    menu_item_id: int = Field(description="Matched ID from the provided candidate menu.")
    quantity: int = Field(description="Final resolved quantity after any self-corrections.")
    modifiers: str = Field(default="", description="Preparation notes like extra chutney or less sugar. Do not include self-correction or change-of-mind phrases.")

class ParsedOrder(BaseModel):
    items: list[ParsedLine] = Field(default_factory=list)
    notes: str = Field(default="", description="Unmatched items, clarifications, or empty if all matched.")

def _clean_json_markdown(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text)
        if match:
            return match.group(1).strip()
        lines = text.splitlines()
        return "\n".join(lines[1:-1] if lines[-1].strip().startswith("```") else lines[1:]).strip()
    return text

def _select_candidate_menu(transcript: str, all_items: list) -> list:
    """
    Candidate selection from the active menu before querying Ollama:
    Filters the 45+ item catalog down to the specific relevant candidates
    based on keywords and regional aliases in the customer transcript.
    This guarantees lightning-fast LLM inference and prevents hallucinated matches.
    """
    t_lower = transcript.lower()
    words = set(re.findall(r"\b\w+\b", t_lower))
    candidates = []
    seen_ids = set()

    for item in all_items:
        item_id = item["id"]
        item_name = item["name"].lower()
        aliases = [a.lower() for a in item.get("aliases", [])]

        # 1. Alias exact match
        matched = False
        for a in aliases:
            if a in t_lower:
                candidates.append(item)
                seen_ids.add(item_id)
                matched = True
                break
        if matched:
            continue

        # 2. Item full name substring match
        if item_name in t_lower:
            candidates.append(item)
            seen_ids.add(item_id)
            continue

        # 3. Guard against confusing non-veg Butter Chicken with buttermilk or butter
        if "chicken" in item_name and "chicken" not in words and "murgh" not in words:
            continue

        # 4. Token match for distinctive dish words
        name_tokens = set(re.findall(r"\b\w+\b", item_name))
        skip_tokens = {"veg", "curry", "masala", "special", "roast", "rice", "plate", "hot", "cold", "sweet", "butter", "milk"}
        meaningful = name_tokens - skip_tokens

        if meaningful & words:
            candidates.append(item)
            seen_ids.add(item_id)

    # Fallback to popular items if transcript is conversational or unspecific
    if not candidates:
        return all_items[:10]

    return candidates

@router.post("/api/v1/voice/parse")
def parse_voice(req: VoiceRequest):
    if not req.transcript.strip():
        return {
            "table_number": req.table_number,
            "transcript": "",
            "items": [],
            "notes": "No order received."
        }

    # Fetch live menu from database
    full_menu = get_active_menu(DB_URL)
    candidate_menu = _select_candidate_menu(req.transcript, full_menu)

    # Format candidates compactly for prompt
    candidate_lines = []
    for c in candidate_menu:
        alias_str = ", ".join(c.get("aliases", []))
        candidate_lines.append(f"ID {c['id']}: {c['name']} ({c['category']}) - Aliases: [{alias_str}]")
    candidate_text = "\n".join(candidate_lines)

    prompt = (
        "You are TableFlow, an expert AI restaurant waiter.\n"
        "Accurately resolve the customer's order against these candidate menu items:\n\n"
        f"{candidate_text}\n\n"
        "STRICT MATCHING RULES:\n"
        "1. Map each ordered item to its exact ID from the candidate list.\n"
        "2. Handle self-corrections accurately (always use the final requested quantity and item, e.g. 'two, no make that one' -> 1).\n"
        "3. `modifiers` must contain ONLY custom preparation notes (e.g. 'less sugar', 'extra spicy', 'crispy', 'no onion'). Leave empty (\"\") if no preparation customization is requested. Do NOT put item names or change-of-mind phrases in `modifiers`.\n"
        "4. If an item requested by the customer is not in the candidate list or unavailable, place its name in `notes`.\n"
        "5. Output valid JSON strictly conforming to the requested schema.\n\n"
        f"Customer Transcript: \"{req.transcript}\""
    )

    parsed = None
    last_error = None

    try:
        with httpx.Client(timeout=180.0) as client:
            r = client.post(
                f"{OLLAMA_URL}/api/chat",
                json={
                    "model": OLLAMA_MODEL,
                    "messages": [{"role": "user", "content": prompt}],
                    "stream": False,
                    "format": ParsedOrder.model_json_schema(),
                    "options": {"temperature": 0, "num_predict": 180, "num_ctx": 2048},
                },
            )
            r.raise_for_status()
            content = _clean_json_markdown(r.json()["message"]["content"])
            parsed = ParsedOrder.model_validate_json(content)
    except Exception as e:
        last_error = e
        logger.warning(f"Ollama local parsing error: {e}")

    if parsed is None:
        logger.info(f"Ollama unavailable ({last_error}). Using deterministic candidate NLP fallback.")
        num_map = {
            "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
            "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
            "a": 1, "an": 1, "single": 1, "double": 2, "couple": 2
        }
        lines = []
        t_lower = req.transcript.lower()
        sorted_candidates = sorted(candidate_menu, key=lambda x: len(x["name"]), reverse=True)
        for item in sorted_candidates:
            names = [item["name"].lower()] + [a.lower() for a in item.get("aliases", [])]
            for alias in names:
                if "chicken" in alias and "chicken" not in t_lower and "murgh" not in t_lower:
                    continue
                if re.search(r"\b" + re.escape(alias) + r"(?:s|es)?\b", t_lower):
                    idx = t_lower.find(alias)
                    pre_slice = t_lower[max(0, idx - 40):idx]
                    tokens = re.findall(r"\b\w+\b", pre_slice)
                    qty = 1
                    for tok in reversed(tokens):
                        if tok.isdigit():
                            qty = int(tok)
                            break
                        if tok in num_map:
                            qty = num_map[tok]
                            break
                    mod = ""
                    for m in ["extra crispy", "crispy", "less sugar", "no sugar", "extra spicy", "spicy", "mild", "extra butter"]:
                        if m in t_lower:
                            mod = m
                            break
                    if not any(l.menu_item_id == item["id"] for l in lines):
                        lines.append(ParsedLine(menu_item_id=item["id"], quantity=qty if qty > 0 else 1, modifiers=mod))
                    break
        parsed = ParsedOrder(items=lines, notes="" if lines else "Item not matched in active catalog")

    stock_map = {m["id"]: m for m in full_menu}
    enriched = []

    for i in parsed.items:
        if i.menu_item_id in stock_map:
            item_data = stock_map[i.menu_item_id]
            is_item_avail = bool(item_data.get("is_available", True)) and (item_data.get("stock_qty", 0) >= i.quantity)
            enriched.append({
                "menu_item_id": i.menu_item_id,
                "name": item_data["name"],
                "category": item_data["category"],
                "quantity": i.quantity,
                "modifiers": i.modifiers,
                "in_stock": is_item_avail,
                "is_available": item_data.get("is_available", True),
                "unit_price_inr": item_data["price_inr"],
            })

    avail_items = [f"{i['quantity']} {i['name']}" for i in enriched if i["in_stock"]]
    unavail_items = [i["name"] for i in enriched if not i["in_stock"]]

    if avail_items and not unavail_items:
        feedback = f"Order received for Table {req.table_number}. Added {', '.join(avail_items)}."
    elif avail_items and unavail_items:
        feedback = f"Added {', '.join(avail_items)} for Table {req.table_number}. Please note: {', '.join(unavail_items)} is currently not available right now."
    elif unavail_items:
        feedback = f"Sorry Table {req.table_number}, {', '.join(unavail_items)} is currently out of stock and not available right now."
    else:
        feedback = "I did not recognize any items from the menu. Please order again."

    if parsed.notes and parsed.notes.strip():
        feedback += f" Also, {parsed.notes.strip()} is not available on our menu."

    return {
        "table_number": req.table_number,
        "transcript": req.transcript,
        "items": enriched,
        "notes": parsed.notes,
        "spoken_feedback": feedback
    }

@router.post("/api/v1/voice/transcribe")
async def transcribe_and_parse(table_number: int = Form(...), audio: UploadFile = File(...)):
    suffix = os.path.splitext(audio.filename or "audio.wav")[1] or ".wav"
    with tempfile.NamedTemporaryFile(delete=True, suffix=suffix) as tmp:
        tmp.write(await audio.read())
        tmp.flush()
        segments, _ = whisper_model.transcribe(
            tmp.name,
            beam_size=1,
            best_of=1,
            vad_filter=True,
            initial_prompt=WHISPER_PROMPT_HINT
        )
        transcript = " ".join(seg.text.strip() for seg in segments).strip()
    return parse_voice(VoiceRequest(table_number=table_number, transcript=transcript))

@router.get("/api/v1/voice/tts")
def text_to_speech(text: str = "Order received."):
    """100% offline feedback endpoint; client handles native speech synthesis."""
    return Response(status_code=204)
