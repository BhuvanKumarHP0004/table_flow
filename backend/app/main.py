import asyncio, json, os, logging
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import httpx, psycopg
from voice import router as voice_router
from menu import router as menu_router, seed_default_menu

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("tableflow.main")

app = FastAPI(title="TableFlow Local-First AI Waiter API")
app.include_router(voice_router)
app.include_router(menu_router)

STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")
if os.path.exists(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

DB_URL = os.environ.get("DATABASE_URL", "postgresql://tableflow:tableflow_local_pass@db:5432/tableflow")
N8N_WEBHOOK = os.environ.get("N8N_WEBHOOK_URL", "http://n8n:5678/webhook/kot-dispatch")
TEMPLATES_DIR = os.path.join(os.path.dirname(__file__), "templates")
subscribers: list[asyncio.Queue] = []

@app.on_event("startup")
async def on_startup():
    def _seed():
        try:
            logger.info("Initializing restaurant menu in local PostgreSQL database...")
            seed_default_menu(DB_URL)
            logger.info("Menu successfully verified/seeded.")
        except Exception as e:
            logger.warning(f"Startup menu seeding notice: {e}")
    asyncio.create_task(asyncio.to_thread(_seed))

class OrderLine(BaseModel):
    menu_item_id: int
    quantity: int
    modifiers: str = ""

class ConfirmRequest(BaseModel):
    table_number: int
    items: list[OrderLine]

class StatusUpdate(BaseModel):
    status: str

@app.get("/promo.mp4")
def get_promo_video():
    video_path = os.path.join(os.path.dirname(__file__), "tableflow_final.mp4")
    if os.path.exists(video_path):
        return FileResponse(video_path, media_type="video/mp4")
    raise HTTPException(status_code=404, detail="Promo video not found")

@app.get("/demo.mp4")
def get_demo_video():
    video_path = os.path.join(os.path.dirname(__file__), "demo.mp4")
    if os.path.exists(video_path):
        return FileResponse(video_path, media_type="video/mp4")
    raise HTTPException(status_code=404, detail="Demo video not found")

@app.get("/pitch-deck.pdf")
def get_pitch_deck():
    pdf_path = os.path.join(os.path.dirname(__file__), "pitch-deck.pdf")
    if os.path.exists(pdf_path):
        return FileResponse(pdf_path, media_type="application/pdf", filename="TableFlow_Executive_Pitch_Deck.pdf")
    raise HTTPException(status_code=404, detail="Pitch deck not found")

@app.get("/thumbnail.jpg")
def get_thumbnail():
    thumb_path = os.path.join(os.path.dirname(__file__), "thumbnail.jpg")
    if os.path.exists(thumb_path):
        return FileResponse(thumb_path, media_type="image/jpeg")
    raise HTTPException(status_code=404, detail="Thumbnail not found")

@app.get("/thumbnail.png")
def get_thumbnail_png():
    thumb_path = "/home/bhuvankumarhp/tableflow-mvp/video_production/thumbnails/thumbnail_tableflow.png"
    if os.path.exists(thumb_path):
        return FileResponse(thumb_path, media_type="image/png")
    raise HTTPException(status_code=404, detail="Thumbnail not found")

@app.get("/health")
def health():
    return {"status": "ok"}

# --- Web Interface Routes ---

@app.get("/", response_class=HTMLResponse)
def get_portal():
    with open(os.path.join(TEMPLATES_DIR, "index.html"), "r") as f:
        return f.read()

@app.get("/table", response_class=HTMLResponse)
@app.get("/table/{table_number}", response_class=HTMLResponse)
def get_table_ui(table_number: int = 7):
    with open(os.path.join(TEMPLATES_DIR, "customer.html"), "r") as f:
        return f.read()

@app.get("/kitchen", response_class=HTMLResponse)
def get_kitchen_ui():
    with open(os.path.join(TEMPLATES_DIR, "kitchen.html"), "r") as f:
        return f.read()

@app.get("/admin", response_class=HTMLResponse)
@app.get("/billing", response_class=HTMLResponse)
def get_admin_ui():
    with open(os.path.join(TEMPLATES_DIR, "admin.html"), "r") as f:
        return f.read()

# --- Order & KDS Endpoints ---

@app.get("/api/v1/orders")
def get_orders(limit: int = 50):
    with psycopg.connect(DB_URL) as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT id, table_number, status, total_inr, created_at
                FROM orders
                ORDER BY created_at DESC
                LIMIT %s;
            """, (limit,))
            orders = []
            for r in cur.fetchall():
                oid = r[0]
                cur.execute("""
                    SELECT m.name, oi.quantity, oi.modifiers, m.price_inr
                    FROM order_items oi
                    JOIN menu_items m ON oi.menu_item_id = m.id
                    WHERE oi.order_id = %s;
                """, (oid,))
                items = [{"name": it[0], "quantity": it[1], "modifiers": it[2], "price_inr": float(it[3])} for it in cur.fetchall()]
                orders.append({
                    "id": r[0],
                    "table_number": r[1],
                    "status": r[2],
                    "total_inr": float(r[3]) if r[3] else 0.0,
                    "created_at": r[4].isoformat() if r[4] else None,
                    "items": items
                })
    return {"orders": orders}

@app.put("/api/v1/orders/{order_id}/status")
def update_order_status(order_id: int, req: StatusUpdate):
    with psycopg.connect(DB_URL) as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE orders SET status = %s WHERE id = %s RETURNING id, status;", (req.status, order_id))
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Order not found")
            conn.commit()
            return {"status": "success", "order_id": row[0], "new_status": row[1]}

@app.post("/api/v1/orders/confirm")
async def confirm_order(req: ConfirmRequest):
    total, kot_lines = 0.0, []
    with psycopg.connect(DB_URL) as conn:
        with conn.cursor() as cur:
            cur.execute("INSERT INTO orders (table_number, status) VALUES (%s, 'CONFIRMED') RETURNING id;", (req.table_number,))
            order_id = cur.fetchone()[0]
            for line in req.items:
                cur.execute("SELECT name, price_inr, stock_qty FROM menu_items WHERE id = %s FOR UPDATE;", (line.menu_item_id,))
                row = cur.fetchone()
                if not row or row[2] < line.quantity:
                    raise HTTPException(status_code=409, detail=f"Insufficient stock for item {line.menu_item_id}")
                cur.execute("UPDATE menu_items SET stock_qty = stock_qty - %s WHERE id = %s;", (line.quantity, line.menu_item_id))
                cur.execute("INSERT INTO order_items (order_id, menu_item_id, quantity, modifiers) VALUES (%s, %s, %s, %s);",
                            (order_id, line.menu_item_id, line.quantity, line.modifiers))
                total += float(row[1]) * line.quantity
                kot_lines.append({"item": row[0], "qty": line.quantity, "modifiers": line.modifiers})
            cur.execute("UPDATE orders SET total_inr = %s WHERE id = %s;", (total, order_id))
            conn.commit()
    payload = {"order_id": order_id, "table_number": req.table_number, "total_inr": total, "lines": kot_lines}
    async with httpx.AsyncClient(timeout=5.0) as client:
        try:
            await client.post(N8N_WEBHOOK, json=payload)
        except httpx.HTTPError:
            pass
    for q in subscribers:
        await q.put(json.dumps(payload))
    return payload

@app.get("/api/v1/kitchen/stream")
async def kitchen_stream():
    q: asyncio.Queue = asyncio.Queue()
    subscribers.append(q)
    async def event_gen():
        try:
            while True:
                yield f"data: {await q.get()}\n\n"
        finally:
            subscribers.remove(q)
    return StreamingResponse(event_gen(), media_type="text/event-stream")
