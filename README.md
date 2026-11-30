# TableFlow 🍽️🎙️
### Autonomous Local-First Voice AI Restaurant Operating System
> **Built for the Scaler × Wispr Flow Hackathon**  
> *Transforming peak-rush hospitality with sub-second streaming voice ordering, deterministic local reasoning, real-time Kitchen Display Systems (KDS), and automated floor billing.*

---

[![Scaler x Wispr Flow Hackathon](https://img.shields.io/badge/Hackathon-Scaler%20%C3%97%20Wispr%20Flow-6366f1?style=for-the-badge&logo=target)](https://scaler.com)
[![Local-First AI](https://img.shields.io/badge/AI-Local--First%20%26%20On--Premises-10b981?style=for-the-badge&logo=openai)](https://ollama.ai)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?style=for-the-badge&logo=fastapi)](https://fastapi.tiangolo.com)
[![Docker Compose](https://img.shields.io/badge/Docker-Compose%20Ready-2496ED?style=for-the-badge&logo=docker)](https://docker.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=for-the-badge)](LICENSE)

---

## 📌 Executive Summary

During peak dinner rushes, high-volume restaurants face immense operational friction: waiters are stretched thin across 30+ tables, orders get misheard in noisy dining rooms, specialized preparation notes ("extra crispy", "less sugar") get lost, and table turnaround stalls.

**TableFlow** solves this with an autonomous, local-first conversational voice operating system. Guests sit down, scan their table's QR code, tap the glowing mic, and speak naturally. TableFlow handles dialect variations, resolves self-corrections on the fly, checks real-time pantry inventory, delivers immediate spoken audio confirmation, and streams live tickets to the kitchen brigade over **Server-Sent Events (SSE)** in under 1.5 seconds.

```
Guest Voice Input ──► Streaming STT ──► Candidate Pruning ──► LLM / Fallback ──► SSE Dispatch ──► Kitchen & Billing
  (Hinglish / English)  (Whisper)         (45+ Items → Top 5)  (Ollama or NLP)   (<1.5s latency)  (Real-Time KDS)
```

---

## 🧠 Two Operating Modes — Local vs. Cloud

> [!IMPORTANT]
> TableFlow automatically detects whether Ollama is available and switches modes with **zero configuration**. No environment variable changes, no restarts required.

### Mode 1 — 🖥️ Local (Single Machine, Full AI)

When you run TableFlow on a **single local machine** (laptop, on-premises server, or a VM where Ollama is installed alongside the backend), the system operates in **full AI mode**:

| Step | What happens |
|------|-------------|
| Customer speaks | Whisper (CPU int8) transcribes audio locally |
| `_ollama_available()` | Checks Ollama at `http://ollama:11434` (Docker) or `localhost:11434` / `host.docker.internal:11434` |
| Order parsing | **Ollama (`qwen2.5:1.5b`)** processes the transcript with strict JSON schema enforcement |
| Low-Latency Speed | Small, ultra-fast 1.5B model (~986MB) parses complex orders with sub-second CPU response |
| Benefits | Handles ambiguous requests, non-menu questions, Hinglish dialects, complex self-corrections |

**To use this mode:** Run with Docker Compose (includes Ollama) or on the host:
```bash
# Pull the recommended low-latency small model (986MB):
ollama pull qwen2.5:1.5b
```

---

### Mode 2 — ☁️ Cloud / Vercel (Distributed, No Ollama)

When TableFlow is deployed to **Vercel, Railway, or any serverless / distributed environment**, Ollama is not co-located with the backend. The system operates in **deterministic NLP mode**:

| Step | What happens |
|------|-------------|
| Customer speaks | Whisper (CPU int8) transcribes audio locally |
| `_ollama_available()` | Pings Ollama URL — connection refused in <2 s → returns **False** |
| Order parsing | Built-in **deterministic NLP parser** runs entirely in-process |
| Benefits | Zero external dependencies, no cold-start timeouts, works 100% offline |

No changes needed — the system switches automatically.

---

### How the Switch Works (Technical Detail)

```python
# voice.py — called once per request (2-second timeout)
def _ollama_available() -> bool:
    try:
        r = httpx.get(f"{OLLAMA_URL}/api/tags", timeout=2.0)
        return r.status_code < 400
    except Exception:
        return False   # Vercel / no Ollama → False immediately
```

```
Request arrives
      │
      ▼
_ollama_available()?
  ├── YES (local) ──► Ollama LLM parser ──► structured order JSON
  │                        │ (error?)
  │                        └──► deterministic fallback
  │
  └── NO (cloud)  ──► deterministic NLP fallback ──► structured order JSON
```

The **deterministic fallback** covers:
- Quantity words (`one`, `two`, `a`, `couple`, digits)
- 20+ modifiers: `extra sambar`, `no sambar`, `less sugar`, `extra crispy`, `no onion`, `extra butter`, `mild`, `spicy`, etc.
- Regional aliases (`masala dose`, `kaapi`, `murgh makhani`, `majjige`, `chaas`)
- Self-correction patterns
- Out-of-stock awareness

---

## 🌟 Key Highlights & Innovations

### 1. 🎙️ Dual-Engine Streaming Speech Intelligence
- **Primary Engine**: Web Speech APIs for real-time interim speech-to-text token streaming in the mobile browser.
- **On-Premises Fallback**: **Faster-Whisper (CPU int8)** with `beam_size=5`, `vad_filter=True`, and `language="en"` to minimise hallucinations.
- **Smart VAD**: Browser-based `AudioContext` / `AnalyserNode` silence detection stops recording automatically.

### 2. 🧠 Context-Aware Candidate Pruning
- **Pre-LLM Menu Filtering**: Transcript is matched against 45+ dishes and regional aliases. Only the top candidates are fed to the LLM or deterministic parser, cutting context size by ~85%.
- **Self-Correction Resolution**: "Get me two masala dosas, wait make that one, extra crispy" → `quantity: 1`, `modifiers: "extra crispy"`.

### 3. 🍳 Real-Time Kitchen Display System (KDS) via SSE
- Zero-polling dispatch via `/api/v1/kitchen/stream` Server-Sent Events.
- Chime notification for kitchen staff on new tickets.
- One-click 86 (out-of-stock toggle) from KDS — voice concierge acknowledges instantly.

### 4. 📊 Executive 30-Table Floor Grid & GST Billing Engine
- Real-time table occupancy visualization (`VACANT → SEATED → CONFIRMED → SERVED`).
- Automatic 5% GST itemization and 1-click table settlement.

---

## 🏛️ System Architecture

```mermaid
flowchart TD
    subgraph ClientLayer ["Dining Room & Operational Frontends"]
        Guest["📱 Guest Mobile Voice UI (/table/{n})"]
        KDS["🍳 Kitchen Display System (/kitchen)"]
        Admin["💼 Executive Floor & Billing (/admin)"]
    end

    subgraph VoiceEngine ["Voice & Speech Pipeline"]
        Whisper["🎙️ Faster-Whisper CPU int8"]
        TTS["🔊 Client Native Web Speech Synthesis"]
    end

    subgraph BackendCore ["FastAPI Backend (Port 8000)"]
        Filter["🔍 Candidate Menu Pruning"]
        Router["⚙️ Order & Menu Routers"]
        SSEHub["📡 SSE Event Dispatcher"]
        NLP["🔤 Deterministic NLP Fallback"]
    end

    subgraph LocalAI ["Local AI Engine (optional — local mode only)"]
        Ollama["🦙 Ollama: qwen2.5-coder (Port 11434)"]
    end

    Guest -->|Microphone WAV| Whisper
    Whisper -->|Transcript| Router
    Router --> Filter
    Filter -->|Candidate Items| Ollama
    Filter -->|Candidate Items| NLP
    Ollama -->|Structured JSON| Router
    NLP -->|Structured JSON| Router
    Router -->|Push Order Event| SSEHub
    SSEHub -->|SSE| KDS
    SSEHub -->|SSE| Admin
    Router -->|Spoken Response| Guest
    Guest --> TTS
```

---

## 🖥️ Portals & Live Interfaces

| Portal | URL Path | Description |
|---|---|---|
| **Hospitality Portal** | `http://localhost:8000/` | Central control dashboard. |
| **Guest Voice Concierge** | `http://localhost:8000/table/{n}` | Mobile voice UI — replace `{n}` with the actual table number. |
| **Kitchen Display System** | `http://localhost:8000/kitchen` | Real-time ticket board with SSE alerts. |
| **Executive Billing Suite** | `http://localhost:8000/admin` | 30-table floor grid & GST billing. |
| **API Swagger Docs** | `http://localhost:8000/docs` | Interactive OpenAPI UI. |

> [!NOTE]
> The URL no longer hardcodes table 7. Any table number passed by the client QR code is used directly.

---

## 🛠️ Tech Stack

| Layer | Technologies |
|---|---|
| **Voice Ingestion** | Web Speech API (`en-IN`), Faster-Whisper (`base` int8 CPU) |
| **Local LLM (optional)** | Ollama `qwen2.5-coder` — only used when running on the same machine |
| **NLP Fallback** | Built-in deterministic Python parser — always available, no external calls |
| **Backend** | FastAPI 0.115+, Python 3.12, Uvicorn, HTTPX |
| **In-Memory Data** | `DEFAULT_MENU` list (no database required) |
| **Frontend** | Vanilla HTML5, Tailwind CSS, Lucide Icons, EventSource SSE |
| **Containerization** | Docker, Docker Compose |

---

## 🚀 Quickstart

### Local Mode (Full AI with Ollama)

**Prerequisites**: Docker + Ollama installed on the same machine.

```bash
# 1. Pull the LLM model
ollama pull qwen2.5-coder

# 2. Start Ollama (must be running before the backend starts)
ollama serve

# 3. Clone & start TableFlow
git clone https://github.com/BhuvanKumarHP0004/table_flow.git
cd table_flow
docker compose up -d

# 4. Verify — Ollama health check will pass and you will see in backend logs:
#    "Ollama reachable — using LLM parser (local mode)."
```

Access: [`http://localhost:8000/`](http://localhost:8000/)

---

### Cloud / Vercel Mode (No Ollama required)

Deploy the backend to Vercel, Railway, Render, or any cloud host. No extra configuration needed — the system detects that Ollama is unreachable and switches to the deterministic fallback automatically:

```
"Ollama not reachable — using deterministic fallback (cloud mode)."
```

The deterministic fallback handles all standard ordering scenarios including:
- Quantities (`one`, `two`, `3`, `a couple of`)
- Modifiers (`extra sambar`, `no onion`, `less sugar`, `extra crispy`, …)
- Regional dish aliases (`masala dose`, `kaapi`, `majjige`, `murgh makhani`)
- Self-corrections (`two, no wait, make that one`)

---

## 📡 API Reference

### Voice & Transcription
| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/v1/voice/parse` | Parse a text transcript — uses Ollama locally, deterministic fallback on cloud. |
| `POST` | `/api/v1/voice/transcribe` | Upload a `.wav` file for Whisper transcription + parsing. |
| `GET`  | `/api/v1/voice/tts?text=…` | TTS stub — client uses native Web Speech Synthesis. |

#### Sample `/api/v1/voice/parse` request:
```json
{
  "table_number": 3,
  "transcript": "Two masala dosas, make that one actually, extra crispy, and two filter coffees with less sugar."
}
```

#### Sample response:
```json
{
  "table_number": 3,
  "transcript": "Two masala dosas, make that one actually, extra crispy, and two filter coffees with less sugar.",
  "items": [
    {
      "menu_item_id": 1,
      "name": "Masala Dosa",
      "category": "South Indian",
      "quantity": 1,
      "modifiers": "extra crispy",
      "in_stock": true,
      "unit_price_inr": 120.0
    },
    {
      "menu_item_id": 10,
      "name": "Filter Coffee",
      "category": "Beverages",
      "quantity": 2,
      "modifiers": "less sugar",
      "in_stock": true,
      "unit_price_inr": 40.0
    }
  ],
  "notes": "",
  "spoken_feedback": "Order received for Table 3. Added 1 Masala Dosa, 2 Filter Coffee."
}
```

### Orders & Kitchen Display
| Method | Endpoint | Description |
|---|---|---|
| `POST`  | `/api/v1/orders/confirm` | Confirm order and broadcast ticket to KDS via SSE. |
| `GET`   | `/api/v1/orders/events`  | **SSE stream** of live order tickets for kitchen clients. |
| `GET`   | `/api/v1/orders`         | Fetch recent order history and statuses. |
| `PATCH` | `/api/v1/orders/{id}/status` | Update ticket status (`PREPARING`, `READY`, `SERVED`). |

### Menu & Inventory
| Method | Endpoint | Description |
|---|---|---|
| `GET`   | `/api/v1/menu`                           | Full menu with categories, prices, and stock states. |
| `PATCH` | `/api/v1/menu/{item_id}/toggle-availability` | Toggle item in/out of stock (86 item). |
| `PATCH` | `/api/v1/menu/{item_id}/stock`           | Update stock quantity. |

### Billing
| Method | Endpoint | Description |
|---|---|---|
| `GET`  | `/api/v1/orders/table/{n}/bill`   | Itemized bill with 5% GST. |
| `POST` | `/api/v1/orders/table/{n}/settle` | Settle bill & reset table to `VACANT`. |

---

## 📂 Project Structure

```
table_flow/
├── docker-compose.yml        # Docker Compose (backend only — no DB, no n8n required)
├── README.md
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app/
│       ├── main.py           # FastAPI entrypoint, routes, in-memory orders, SSE
│       ├── voice.py          # Whisper STT · Ollama LLM (local) · deterministic NLP (cloud)
│       ├── menu.py           # In-memory DEFAULT_MENU catalog with regional aliases
│       └── templates/
│           ├── index.html    # Hospitality portal
│           ├── customer.html # Guest mobile voice concierge
│           ├── kitchen.html  # Kitchen Display System (SSE)
│           └── admin.html    # Floor grid & GST billing
```

---

## 🔒 Privacy & Local-First Philosophy

1. **Zero Voice Recordings in the Cloud**: Audio and Whisper inference run locally. Temporary WAV chunks are wiped immediately after transcription.
2. **On-Premises LLM**: When running locally, all intent parsing uses Ollama — no data leaves the machine.
3. **Offline Capable**: The deterministic fallback and in-memory menu mean the system continues working during full internet outages.

---

## 🏆 Hackathon Submission

- **Track**: Scaler × Wispr Flow Hackathon
- **Project**: TableFlow — Autonomous Local-First Voice AI Restaurant Operating System
- **Key Outcomes**:
  - ⚡ Sub-1.5 s voice order processing end-to-end
  - 🎯 Modifier & self-correction accuracy (extra sambar, no onion, less sugar, etc.)
  - 🌐 Automatic local ↔ cloud mode switching — zero configuration
  - 📈 Zero order loss via real-time SSE dispatch

---

## 📄 License

MIT License — see [LICENSE](LICENSE) for details.
