# TableFlow 🍽️🎙️
### Autonomous Local-First Voice AI Restaurant Operating System
> **Built for the Scaler × Wispr Flow Hackathon**  
> *Transforming peak-rush hospitality with sub-second streaming voice ordering, deterministic local reasoning, real-time Kitchen Display Systems (KDS), and automated floor billing.*

---

[![Scaler x Wispr Flow Hackathon](https://img.shields.io/badge/Hackathon-Scaler%20%C3%97%20Wispr%20Flow-6366f1?style=for-the-badge&logo=target)](https://scaler.com)
[![Local-First AI](https://img.shields.io/badge/AI-Local--First%20%26%20On--Premises-10b981?style=for-the-badge&logo=ollama)](https://ollama.ai)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?style=for-the-badge&logo=fastapi)](https://fastapi.tiangolo.com)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16--Alpine-336791?style=for-the-badge&logo=postgresql)](https://www.postgresql.org/)
[![Docker Compose](https://img.shields.io/badge/Docker-Compose%20Ready-2496ED?style=for-the-badge&logo=docker)](https://docker.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=for-the-badge)](LICENSE)

---

## 📌 Executive Summary

During peak dinner rushes, high-volume restaurants face immense operational friction: waiters are stretched thin across 30+ tables, orders get misheard in noisy dining rooms, specialized preparation notes (*"extra crispy"*, *"less sugar"*, *"extra sambar"*) get lost, and table turnaround stalls.

**TableFlow** solves this with an autonomous, local-first conversational voice operating system:
1. **Diners** sit at any table, scan their table's QR code, tap the glowing microphone, and speak naturally in English or conversational Hinglish.
2. **TableFlow** handles dialect variations, resolves conversational self-corrections on the fly, checks real-time pantry inventory, and delivers immediate spoken confirmation.
3. **Live Tickets** are instantly dispatched to the kitchen brigade via **Server-Sent Events (SSE)** in under 1.5 seconds.
4. **Floor Managers** track real-time 30-table occupancy grids and settle GST-itemized bills in one click.

```
Guest Voice Input ──► Streaming STT ──► Candidate Pruning ──► LLM / Fallback ──► SSE Dispatch ──► Kitchen & Billing
  (Hinglish / English)  (Whisper)         (45+ Items → Top 5)  (Ollama or NLP)   (<1.5s latency)  (Real-Time KDS)
```

---

## 🧠 Two Operating Modes — Local vs. Cloud

TableFlow features an intelligent dual-engine architecture that automatically detects its environment with **zero configuration**.

> [!IMPORTANT]
> **Zero configuration required**: TableFlow auto-detects if Ollama is accessible at runtime. If present, it harnesses the local LLM; if absent (such as on Vercel or cloud serverless), it seamlessly falls back to the in-process deterministic NLP parser.

### Mode 1 — 🖥️ Local (Docker Stack with Ollama AI)

When running locally with Docker Compose or on a restaurant workstation, the entire stack runs self-contained on-premises:

| Component | Specification | Description |
| :--- | :--- | :--- |
| **Speech-to-Text** | Faster-Whisper (CPU `int8`) | On-premises transcription with VAD silence filtering |
| **LLM Inference** | Ollama (`qwen2.5:1.5b`) | Low-latency 1.5B parameter model (~986 MB) run inside Docker |
| **Context Pruning** | Exact & Semantic Matching | Prunes 45+ dishes down to relevant candidates to maximize speed |
| **Capabilities** | Complex Reasoning | Handles self-corrections, preparation modifiers, off-menu items, and FAQ answers |

```bash
# Start complete local stack with Docker Compose:
docker compose up -d
```

---

### Mode 2 — ☁️ Cloud / Vercel (Deterministic NLP Fallback)

When deployed to serverless environments like **Vercel, Railway, or AWS Lambda** where Ollama cannot be co-located:

| Component | Specification | Description |
| :--- | :--- | :--- |
| **Health Check** | Fast 2-second timeout | Pings Ollama endpoint; on connection refused, activates fallback |
| **NLP Engine** | Built-in Python Parser | Zero external dependencies, runs in-process with 0ms cold-start |
| **Accuracy** | High-precision regex | Supports word quantities, 20+ restaurant modifiers, and regional aliases |
| **Availability** | 100% Offline Resilience | Guarantees restaurant orders are processed without any external API failures |

---

### ⚙️ How the Automatic Switch Works

```mermaid
flowchart TD
    Req["Incoming Audio or Transcript"] --> Detect{"Ollama Reachable?<br/>(http://ollama:11434 / localhost)"}
    Detect -->|Yes — Local Machine| Ollama["🦙 Ollama LLM (qwen2.5:1.5b)<br/>Strict JSON Schema Validation"]
    Detect -->|No — Cloud / Vercel| NLP["⚡ In-Process Deterministic NLP<br/>Zero external network calls"]
    Ollama -->|On LLM Error| NLP
    Ollama --> Result["Enriched Structured Order<br/>{items, modifiers, notes, feedback}"]
    NLP --> Result
    Result --> KDS["📡 Broadcast Ticket via SSE to KDS & Floor Grid"]
```

The deterministic fallback covers:
* **Quantities**: Digits (`1`, `2`) and number words (`one`, `two`, `three`, `a`, `couple`).
* **20+ Modifiers**: `extra sambar`, `no sambar`, `less sugar`, `no sugar`, `extra crispy`, `no onion`, `extra butter`, `less spicy`, `mild`, etc.
* **Regional Aliases**: `masala dose`, `kaapi`, `murgh makhani`, `majjige`, `chaas`, `paneer makhani`.
* **Self-Corrections**: *"Two butter naan, no wait make that one"*.
* **Stock & 86 Awareness**: Immediate verbal feedback if a dish is out of stock.

---

## 🌟 Key Highlights & Innovations

### 1. 🎙️ Dual-Engine Streaming Speech Intelligence
* **Primary Engine**: Web Speech API for instantaneous interim speech-to-text token streaming in the mobile browser.
* **On-Premises Engine**: **Faster-Whisper (CPU int8)** with `beam_size=5`, `vad_filter=True`, and `language="en"` to eliminate hallucinations.
* **Silence Detection (VAD)**: Browser-based `AudioContext` / `AnalyserNode` automatically detects when the diner has finished speaking.

### 2. 🎯 High-Precision Candidate Menu Pruning
* The system indexes 45+ South and North Indian dishes with regional aliases.
* Prioritizes exact word-boundary name and alias matches before token overlap, preventing phonetic misclassifications (e.g., distinguishing *Butter Naan* from *Garlic Naan*).
* Reduces prompt token count by **~85%**, enabling sub-second inference even on standard CPUs.

### 3. 🍳 Real-Time Kitchen Display System (KDS) via SSE
* Zero-polling live order dispatch via `/api/v1/orders/events` using Server-Sent Events.
* Audible kitchen bell chime notifies cooks immediately when a new ticket arrives.
* **One-Click 86 (Out-of-Stock)** toggle directly from the KDS — the voice concierge immediately informs guests if an item is unavailable.

### 4. 📊 30-Table Floor Grid & GST Billing Engine
* Visual table occupancy state machine (`VACANT` → `SEATED` → `ORDER_PLACED` → `SERVED`).
* Dynamic table routing (`/table/{n}`) preserving the exact table number from customer QR codes.
* Automated 5% GST itemization with instant receipt generation and table settlement.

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
        TTS["🔊 Native Web Speech Synthesis"]
    end

    subgraph BackendCore ["FastAPI Backend (Port 8000)"]
        Filter["🔍 Candidate Menu Pruning"]
        Router["⚙️ Order, Voice & Menu Routers"]
        SSEHub["📡 SSE Event Dispatcher"]
        NLP["🔤 Deterministic NLP Fallback"]
    end

    subgraph StorageAI ["Data & Local Intelligence (Docker)"]
        PG[("🐘 PostgreSQL 16")]
        Ollama["🦙 Ollama: qwen2.5:1.5b (Port 11434)"]
        N8N["⚡ n8n Automation (Port 5678)"]
    end

    Guest -->|Microphone Audio| Whisper
    Whisper -->|Transcript| Router
    Router --> Filter
    Filter -->|Candidate Items| Ollama
    Filter -->|Candidate Items| NLP
    Ollama -->|Structured JSON| Router
    NLP -->|Structured JSON| Router
    Router -->|Persist Order| PG
    Router -->|Push Order Event| SSEHub
    SSEHub -->|Live Ticket Event| KDS
    SSEHub -->|Floor Status Update| Admin
    Router -->|Spoken Response| Guest
    Guest --> TTS
```

---

## 🖥️ Portals & Live Interfaces

| Portal | URL Path | Description |
| :--- | :--- | :--- |
| **Hospitality Portal** | [`http://localhost:8000/`](http://localhost:8000/) | Central system hub and navigation dashboard |
| **Guest Voice Concierge** | [`http://localhost:8000/table/{n}`](http://localhost:8000/table/4) | Mobile voice interface for Table `{n}` (e.g. `/table/4`) |
| **Kitchen Display (KDS)** | [`http://localhost:8000/kitchen`](http://localhost:8000/kitchen) | Real-time live ticket board with audio alerts |
| **Admin & Billing** | [`http://localhost:8000/admin`](http://localhost:8000/admin) | 30-table floor occupancy grid & 5% GST billing |
| **API Documentation** | [`http://localhost:8000/docs`](http://localhost:8000/docs) | Interactive Swagger UI for all REST endpoints |

---

## 🛠️ Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | Vanilla HTML5, Tailwind CSS, Lucide Icons, EventSource SSE |
| **Voice Processing** | Web Speech API, Faster-Whisper (`base` int8 CPU) |
| **Local LLM Engine** | Ollama (`qwen2.5:1.5b`) running inside Docker |
| **Deterministic NLP** | Pure Python regex parser with quantity & modifier extractors |
| **Backend Framework** | FastAPI 0.115+, Python 3.12, Uvicorn, HTTPX, Pydantic v2 |
| **Database** | PostgreSQL 16 Alpine with automatic schema seeding |
| **Automation** | n8n workflow engine |
| **Deployment** | Docker, Docker Compose, Vercel Serverless |

---

## 🚀 Quickstart Guide

### 1. Run Complete Local Stack (Docker Compose)

The easiest way to run TableFlow with the full local AI stack:

```bash
# 1. Clone repository
git clone https://github.com/BhuvanKumarHP0004/table_flow.git
cd table_flow

# 2. Start all services (Database, Backend, Ollama, n8n)
docker compose up -d

# 3. Verify running containers
docker compose ps
```

All four services will start:
* **Backend API & Web UI**: http://localhost:8000
* **Ollama AI Service**: http://localhost:11434
* **PostgreSQL Database**: Port `5432`
* **n8n Automation**: http://localhost:5678

> [!TIP]
> The Ollama container shares the model volume from `${HOME}/.ollama`. To pull the lightweight model manually if running outside Docker:
> ```bash
> ollama pull qwen2.5:1.5b
> ```

---

### 2. Run in Cloud / Vercel Mode (Without Ollama)

When deploying to Vercel or cloud platforms without Docker:

1. Push your repository to GitHub.
2. Import the project into **Vercel** (`vercel.json` is preconfigured).
3. The application will start immediately using the deterministic fallback:
   ```
   INFO:tableflow.voice:Ollama not reachable — using deterministic fallback (cloud mode).
   ```

---

## 🧪 Testing the Voice AI

You can test the voice parser directly from your terminal using `curl`:

```bash
curl -s -X POST http://localhost:8000/api/v1/voice/parse \
  -H "Content-Type: application/json" \
  -d '{
    "table_number": 4,
    "transcript": "two butter naan and one paneer butter masala with extra butter"
  }'
```

#### Expected JSON Output:
```json
{
  "table_number": 4,
  "transcript": "two butter naan and one paneer butter masala with extra butter",
  "items": [
    {
      "menu_item_id": 30,
      "name": "Butter Naan",
      "category": "Breads",
      "quantity": 2,
      "modifiers": "extra butter",
      "in_stock": true,
      "is_available": true,
      "unit_price_inr": 55.0
    },
    {
      "menu_item_id": 19,
      "name": "Paneer Butter Masala",
      "category": "Main Course",
      "quantity": 1,
      "modifiers": "",
      "in_stock": true,
      "is_available": true,
      "unit_price_inr": 240.0
    }
  ],
  "notes": "",
  "spoken_feedback": "Order received for Table 4. Added 2 Butter Naan, 1 Paneer Butter Masala."
}
```

---

## 📡 REST API Reference

### Voice & Transcription
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/v1/voice/parse` | Parse an order transcript (Ollama locally / deterministic fallback on cloud) |
| `POST` | `/api/v1/voice/transcribe` | Upload a raw `.wav` voice recording for Whisper STT and order parsing |

### Orders & Kitchen Stream (SSE)
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/v1/orders/confirm` | Confirm an order and broadcast KOT ticket to KDS via SSE |
| `GET` | `/api/v1/orders/events` | **Server-Sent Events (SSE)** live order stream for kitchen displays |
| `GET` | `/api/v1/orders` | Fetch recent order history and statuses |
| `PATCH` | `/api/v1/orders/{id}/status` | Update ticket status (`PREPARING`, `READY`, `SERVED`) |

### Menu & Stock Management
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/v1/menu` | Full 45+ item catalog with stock counts and categories |
| `PATCH` | `/api/v1/menu/{item_id}/toggle-availability` | Toggle dish availability (86 item) |
| `PATCH` | `/api/v1/menu/{item_id}/stock` | Update inventory stock levels |

### Table Settlement & Billing
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/v1/orders/table/{n}/bill` | Fetch itemized table bill with 5% GST calculation |
| `POST` | `/api/v1/orders/table/{n}/settle` | Settle table bill and mark table `VACANT` |

---

## 📂 Project Structure

```
table_flow/
├── docker-compose.yml          # Multi-container stack (Backend, DB, Ollama, n8n)
├── README.md                   # System documentation
├── vercel.json                 # Vercel deployment configuration
├── customer.html               # Table voice ordering web client
├── kitchen.html                # Kitchen Display System (KDS)
├── admin.html                  # Floor management & billing interface
├── index.html                  # Central hospitality portal
├── backend/
│   ├── Dockerfile              # Backend container specification
│   ├── requirements.txt        # Python dependencies
│   └── app/
│       ├── main.py             # FastAPI entrypoint, SSE dispatch, order routes
│       ├── voice.py            # Whisper STT · Ollama LLM · Deterministic NLP
│       ├── menu.py             # Database seed & in-memory menu catalog
│       └── templates/          # HTML interfaces served by FastAPI
├── db/
│   └── init/                   # PostgreSQL initialization scripts
└── n8n/                        # Kitchen notification workflows
```

---

## 🔒 Privacy & Local-First Philosophy

1. **Zero Cloud Audio Leakage**: Audio processing and Whisper speech recognition run 100% on-premises. Temporary audio buffers are destroyed immediately after inference.
2. **On-Premises Reasoning**: When operating locally, diner transcripts are processed entirely within the local Ollama container (`qwen2.5:1.5b`). No guest data is transmitted to third-party AI APIs.
3. **Resilience to Outages**: If the restaurant loses external internet connectivity, the local Docker network continues processing voice orders, updating the KDS, and managing bills without disruption.

---

## 🏆 Hackathon Submission

* **Hackathon**: Scaler × Wispr Flow Hackathon
* **Track**: Voice AI & Agentic Systems
* **Key Achievements**:
  * ⚡ **<1.5s End-to-End Latency**: Sub-second speech recognition and order resolution.
  * 🎯 **Zero Hallucination Ordering**: Candidate pruning and strict Pydantic JSON schemas.
  * 🔄 **Dynamic Dual-Mode Switching**: Runs with Ollama on local hardware, and automatically falls back to deterministic NLP on Vercel.
  * 🍳 **Zero Ticket Loss**: Instant kitchen synchronization powered by Server-Sent Events (SSE).

---

## 📄 License

Distributed under the MIT License. See [LICENSE](LICENSE) for more information.
