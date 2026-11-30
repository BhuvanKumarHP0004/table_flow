import os, sys, logging
from typing import List, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
import psycopg

logger = logging.getLogger("tableflow.menu")

router = APIRouter(prefix="/api/v1/menu", tags=["Menu"])
DB_URL = os.environ.get("DATABASE_URL", "")

DEFAULT_MENU = [
    # --- Beverages ---
    {
        "name": "Filter Coffee",
        "category": "Beverages",
        "price_inr": 40.00,
        "stock_qty": 50,
        "aliases": ["kaapi", "filter coffee", "madras coffee", "hot coffee", "coffee"]
    },
    {
        "name": "Masala Tea",
        "category": "Beverages",
        "price_inr": 30.00,
        "stock_qty": 60,
        "aliases": ["chai", "tea", "hot tea", "cutting chai", "masala chai", "ginger tea", "chaha"]
    },
    {
        "name": "Badam Milk",
        "category": "Beverages",
        "price_inr": 60.00,
        "stock_qty": 40,
        "aliases": ["badam drink", "almond milk", "hot badam milk", "badam paal", "badam milk"]
    },
    {
        "name": "Buttermilk",
        "category": "Beverages",
        "price_inr": 35.00,
        "stock_qty": 50,
        "aliases": ["chaas", "majjige", "moru", "spiced buttermilk", "masala majjige", "butter milk", "cold buttermilk"]
    },
    {
        "name": "Cappuccino",
        "category": "Beverages",
        "price_inr": 90.00,
        "stock_qty": 35,
        "aliases": ["cappuccino coffee", "cappuccino", "latte", "espresso", "cold coffee"]
    },
    {
        "name": "Sweet Lassi",
        "category": "Beverages",
        "price_inr": 70.00,
        "stock_qty": 30,
        "aliases": ["lassi", "sweet lassi", "punjabi lassi", "mango lassi"]
    },

    # --- South Indian & Veg Breakfast ---
    {
        "name": "Masala Dosa",
        "category": "South Indian",
        "price_inr": 110.00,
        "stock_qty": 45,
        "aliases": ["masala dose", "crispy dosa", "masala roast", "potato dosa"]
    },
    {
        "name": "Plain Dosa",
        "category": "South Indian",
        "price_inr": 80.00,
        "stock_qty": 40,
        "aliases": ["plain dose", "sada dosa", "roast dosa", "khali dosa"]
    },
    {
        "name": "Onion Dosa",
        "category": "South Indian",
        "price_inr": 100.00,
        "stock_qty": 35,
        "aliases": ["onion dose", "onion roast", "eerulli dose", "onion uttapam"]
    },
    {
        "name": "Ghee Roast Dosa",
        "category": "South Indian",
        "price_inr": 130.00,
        "stock_qty": 30,
        "aliases": ["ghee roast", "tuppa dose", "ghee dosa", "neyyappam"]
    },
    {
        "name": "Rava Dosa",
        "category": "South Indian",
        "price_inr": 110.00,
        "stock_qty": 30,
        "aliases": ["rava roast", "onion rava dosa", "rava dose"]
    },
    {
        "name": "Idli Sambar",
        "category": "South Indian",
        "price_inr": 60.00,
        "stock_qty": 50,
        "aliases": ["idli", "idly", "iddly", "steamed idli", "idli sambar", "two idlis", "plate idli"]
    },
    {
        "name": "Medu Vada",
        "category": "South Indian",
        "price_inr": 50.00,
        "stock_qty": 40,
        "aliases": ["vada", "wada", "crispy vada", "medhu vada", "sambar vada"]
    },
    {
        "name": "Idli Vada Combo",
        "category": "South Indian",
        "price_inr": 95.00,
        "stock_qty": 35,
        "aliases": ["idli vada", "combo", "idli vada combo", "one idli one vada"]
    },
    {
        "name": "Poori Sagu",
        "category": "South Indian",
        "price_inr": 90.00,
        "stock_qty": 35,
        "aliases": ["poori", "puri", "poori bhaji", "puri sagu", "poori masala"]
    },
    {
        "name": "Khara Bath",
        "category": "South Indian",
        "price_inr": 55.00,
        "stock_qty": 30,
        "aliases": ["upma", "uppittu", "khara bath", "kharabath", "rava upma"]
    },
    {
        "name": "Kesari Bath",
        "category": "South Indian",
        "price_inr": 55.00,
        "stock_qty": 30,
        "aliases": ["kesaribath", "kesari", "sheera", "sooji halwa"]
    },
    {
        "name": "Curd Rice",
        "category": "South Indian",
        "price_inr": 70.00,
        "stock_qty": 30,
        "aliases": ["mosaranna", "thayir sadam", "dahi chawal", "curd rice"]
    },

    # --- North Indian & Veg Curries ---
    {
        "name": "Paneer Butter Masala",
        "category": "Main Course",
        "price_inr": 240.00,
        "stock_qty": 30,
        "aliases": ["paneer makhani", "butter paneer", "paneer butter masala", "paneer curry"]
    },
    {
        "name": "Palak Paneer",
        "category": "Main Course",
        "price_inr": 230.00,
        "stock_qty": 25,
        "aliases": ["spinach paneer", "saag paneer", "palak paneer"]
    },
    {
        "name": "Kadai Paneer",
        "category": "Main Course",
        "price_inr": 240.00,
        "stock_qty": 25,
        "aliases": ["spicy paneer", "capsicum paneer", "kadai paneer"]
    },
    {
        "name": "Dal Makhani",
        "category": "Main Course",
        "price_inr": 200.00,
        "stock_qty": 30,
        "aliases": ["black dal", "makhani dal", "dal makhani"]
    },
    {
        "name": "Dal Tadka",
        "category": "Main Course",
        "price_inr": 170.00,
        "stock_qty": 35,
        "aliases": ["yellow dal", "dal fry", "dal tadka"]
    },
    {
        "name": "Mixed Veg Curry",
        "category": "Main Course",
        "price_inr": 190.00,
        "stock_qty": 25,
        "aliases": ["veg curry", "mixed veg", "veg korma"]
    },
    {
        "name": "Chana Masala",
        "category": "Main Course",
        "price_inr": 180.00,
        "stock_qty": 25,
        "aliases": ["chole", "channa curry", "chole masala"]
    },

    # --- Breads & Parotas ---
    {
        "name": "Malabar Parota",
        "category": "Breads",
        "price_inr": 45.00,
        "stock_qty": 50,
        "aliases": ["parota", "parotta", "porotta", "kerala parotta", "malabar parotta", "layered parota"]
    },
    {
        "name": "Aloo Paratha",
        "category": "Breads",
        "price_inr": 90.00,
        "stock_qty": 30,
        "aliases": ["alu paratha", "stuffed paratha", "potato paratha", "aloo paratha"]
    },
    {
        "name": "Paneer Paratha",
        "category": "Breads",
        "price_inr": 120.00,
        "stock_qty": 25,
        "aliases": ["stuffed paneer paratha", "paneer paratha"]
    },
    {
        "name": "Garlic Naan",
        "category": "Breads",
        "price_inr": 65.00,
        "stock_qty": 50,
        "aliases": ["garlic bread", "naan with garlic", "garlic naan"]
    },
    {
        "name": "Butter Naan",
        "category": "Breads",
        "price_inr": 55.00,
        "stock_qty": 50,
        "aliases": ["plain naan", "butter naan"]
    },
    {
        "name": "Tandoori Roti",
        "category": "Breads",
        "price_inr": 30.00,
        "stock_qty": 60,
        "aliases": ["roti", "butter roti", "tandoori roti", "tandoor roti"]
    },

    # --- Rice & Biryani ---
    {
        "name": "Veg Biryani",
        "category": "Rice",
        "price_inr": 200.00,
        "stock_qty": 30,
        "aliases": ["vegetable biryani", "dum veg biryani", "veg biryani", "veg pulao"]
    },
    {
        "name": "Paneer Biryani",
        "category": "Rice",
        "price_inr": 230.00,
        "stock_qty": 25,
        "aliases": ["paneer dum biryani", "paneer biryani"]
    },
    {
        "name": "Jeera Rice",
        "category": "Rice",
        "price_inr": 150.00,
        "stock_qty": 35,
        "aliases": ["cumin rice", "jeera chawal", "jeera rice"]
    },

    # --- Fast Food & Indo-Chinese ---
    {
        "name": "Veg Burger",
        "category": "Fast Food",
        "price_inr": 110.00,
        "stock_qty": 30,
        "aliases": ["burger", "veg burger", "aloo tikki burger"]
    },
    {
        "name": "Cheese Burger",
        "category": "Fast Food",
        "price_inr": 130.00,
        "stock_qty": 25,
        "aliases": ["cheese burger", "veg cheese burger"]
    },
    {
        "name": "French Fries",
        "category": "Fast Food",
        "price_inr": 90.00,
        "stock_qty": 40,
        "aliases": ["fries", "potato fries", "finger chips"]
    },
    {
        "name": "Veg Pizza",
        "category": "Fast Food",
        "price_inr": 220.00,
        "stock_qty": 20,
        "aliases": ["pizza", "cheese pizza", "margherita", "veg pizza"]
    },
    {
        "name": "Veg Sandwich",
        "category": "Fast Food",
        "price_inr": 95.00,
        "stock_qty": 30,
        "aliases": ["sandwich", "grilled sandwich", "cheese sandwich", "veg sandwich"]
    },
    {
        "name": "Veg Fried Rice",
        "category": "Indo-Chinese",
        "price_inr": 170.00,
        "stock_qty": 30,
        "aliases": ["fried rice", "chinese fried rice", "veg fried rice"]
    },
    {
        "name": "Hakka Noodles",
        "category": "Indo-Chinese",
        "price_inr": 170.00,
        "stock_qty": 30,
        "aliases": ["noodles", "veg noodles", "chow mein", "hakka noodles"]
    },
    {
        "name": "Gobi Manchurian",
        "category": "Indo-Chinese",
        "price_inr": 160.00,
        "stock_qty": 35,
        "aliases": ["gobi", "cauliflower manchurian", "gobi manchurian", "dry gobi", "gobi 65"]
    },
    {
        "name": "Paneer Chilli",
        "category": "Indo-Chinese",
        "price_inr": 200.00,
        "stock_qty": 25,
        "aliases": ["chilli paneer", "dry chilli paneer", "paneer manchurian"]
    },

    # --- Non-Veg Specials ---
    {
        "name": "Butter Chicken",
        "category": "Main Course",
        "price_inr": 340.00,
        "stock_qty": 25,
        "aliases": ["murgh makhani", "chicken makhani", "butter chicken"]
    },
    {
        "name": "Chicken Biryani",
        "category": "Rice",
        "price_inr": 280.00,
        "stock_qty": 30,
        "aliases": ["murgh biryani", "chicken dum biryani", "chicken biryani"]
    }
]

# Ensure each menu item in DEFAULT_MENU has a unique ID and availability status
for _idx, _item in enumerate(DEFAULT_MENU, start=1):
    if "id" not in _item:
        _item["id"] = _idx
    if "is_available" not in _item:
        _item["is_available"] = True
    if "in_stock" not in _item:
        _item["in_stock"] = _item.get("stock_qty", 0) > 0

class MenuItemCreate(BaseModel):
    name: str = Field(..., description="Item name (e.g., Masala Dosa)")
    category: str = Field("General", description="Category (Beverages, South Indian, Fast Food, etc.)")
    price_inr: float = Field(..., gt=0, description="Price in INR")
    stock_qty: int = Field(50, ge=0, description="Available stock quantity")
    aliases: List[str] = Field(default_factory=list, description="Regional or colloquial alias phrases")

class MenuItemUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    price_inr: Optional[float] = None
    stock_qty: Optional[int] = None
    is_available: Optional[bool] = None
    aliases: Optional[List[str]] = None

def seed_default_menu(db_url: str = DB_URL) -> int:
    """Seeds the full restaurant menu into Supabase if not already present."""
    if not db_url:
        logger.error("DATABASE_URL is not set.")
        return 0

    count = 0
    with psycopg.connect(db_url) as conn:
        with conn.cursor() as cur:
            for item in DEFAULT_MENU:
                cur.execute(
                    """
                    INSERT INTO menu_items (name, category, price_inr, stock_qty, is_available)
                    VALUES (%s, %s, %s, %s, TRUE)
                    ON CONFLICT DO NOTHING
                    RETURNING id;
                    """,
                    (item["name"], item["category"], item["price_inr"], item["stock_qty"])
                )
                row = cur.fetchone()
                if row:
                    item_id = row[0]
                    count += 1
                else:
                    cur.execute("SELECT id FROM menu_items WHERE name = %s LIMIT 1;", (item["name"],))
                    found = cur.fetchone()
                    item_id = found[0] if found else None

                if item_id and "aliases" in item:
                    for alias in item["aliases"]:
                        cur.execute(
                            """
                            INSERT INTO regional_aliases (menu_item_id, alias_phrase)
                            VALUES (%s, %s)
                            ON CONFLICT (alias_phrase) DO UPDATE SET menu_item_id = EXCLUDED.menu_item_id;
                            """,
                            (item_id, alias.lower().strip())
                        )
        conn.commit()
    logger.info(f"Seeded/updated {len(DEFAULT_MENU)} menu items.")
    return count

def get_active_menu(db_url: str = DB_URL, only_available: bool = False):
    """Retrieves menu items and their regional aliases."""
    with psycopg.connect(db_url) as conn:
        with conn.cursor() as cur:
            where_clause = "WHERE m.is_available = TRUE" if only_available else ""
            cur.execute(f"""
                SELECT m.id, m.name, m.category, m.price_inr, m.stock_qty, m.is_available,
                       COALESCE(array_agg(r.alias_phrase) FILTER (WHERE r.alias_phrase IS NOT NULL), '{{}}')
                FROM menu_items m
                LEFT JOIN regional_aliases r ON m.id = r.menu_item_id
                {where_clause}
                GROUP BY m.id ORDER BY m.category, m.name;
            """)
            items = [
                {
                    "id": r[0],
                    "name": r[1],
                    "category": r[2],
                    "price_inr": float(r[3]),
                    "stock_qty": r[4],
                    "is_available": r[5],
                    "aliases": r[6]
                }
                for r in cur.fetchall()
            ]
    return items

# --- Hotel Administrator Endpoints ---

@router.get("")
def list_menu(only_available: bool = False):
    """Retrieve full restaurant menu with aliases, categories, and stock."""
    return {"menu": get_active_menu(DB_URL, only_available=only_available)}

@router.post("/items/{item_id}/toggle")
def toggle_item_availability(item_id: int):
    """Toggle availability of an item between in-stock and out-of-stock."""
    with psycopg.connect(DB_URL) as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE menu_items SET is_available = NOT is_available WHERE id = %s RETURNING id, name, is_available;", (item_id,))
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Item not found")
            conn.commit()
            return {"status": "success", "id": row[0], "name": row[1], "is_available": row[2]}

@router.post("/seed")
def seed_menu():
    """Admin endpoint to populate or update the default comprehensive menu."""
    seeded = seed_default_menu(DB_URL)
    return {"status": "success", "message": f"Processed {len(DEFAULT_MENU)} menu items (new items: {seeded})"}

@router.post("/items")
def create_menu_item(item: MenuItemCreate):
    """Admin endpoint to add a new menu item with custom regional aliases."""
    with psycopg.connect(DB_URL) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO menu_items (name, category, price_inr, stock_qty, is_available)
                VALUES (%s, %s, %s, %s, TRUE)
                RETURNING id;
                """,
                (item.name, item.category, item.price_inr, item.stock_qty)
            )
            item_id = cur.fetchone()[0]
            for alias in item.aliases:
                cur.execute(
                    """
                    INSERT INTO regional_aliases (menu_item_id, alias_phrase)
                    VALUES (%s, %s)
                    ON CONFLICT (alias_phrase) DO UPDATE SET menu_item_id = EXCLUDED.menu_item_id;
                    """,
                    (item_id, alias.lower().strip())
                )
            conn.commit()
    return {"status": "created", "item_id": item_id, "name": item.name}

@router.put("/items/{item_id}")
def update_menu_item(item_id: int, item: MenuItemUpdate):
    """Admin endpoint to update item price, stock quantity, or availability."""
    with psycopg.connect(DB_URL) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM menu_items WHERE id = %s;", (item_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Item not found")

            updates = []
            params = []
            if item.name is not None:
                updates.append("name = %s")
                params.append(item.name)
            if item.category is not None:
                updates.append("category = %s")
                params.append(item.category)
            if item.price_inr is not None:
                updates.append("price_inr = %s")
                params.append(item.price_inr)
            if item.stock_qty is not None:
                updates.append("stock_qty = %s")
                params.append(item.stock_qty)
            if item.is_available is not None:
                updates.append("is_available = %s")
                params.append(item.is_available)

            if updates:
                params.append(item_id)
                cur.execute(f"UPDATE menu_items SET {', '.join(updates)} WHERE id = %s;", tuple(params))

            if item.aliases is not None:
                cur.execute("DELETE FROM regional_aliases WHERE menu_item_id = %s;", (item_id,))
                for a in item.aliases:
                    cur.execute(
                        "INSERT INTO regional_aliases (menu_item_id, alias_phrase) VALUES (%s, %s) ON CONFLICT DO NOTHING;",
                        (item_id, a.lower().strip())
                    )
            conn.commit()
    return {"status": "updated", "item_id": item_id}

@router.delete("/items/{item_id}")
def delete_menu_item(item_id: int):
    """Admin endpoint to remove an item from the menu."""
    with psycopg.connect(DB_URL) as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM menu_items WHERE id = %s RETURNING id;", (item_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Item not found")
            conn.commit()
    return {"status": "deleted", "item_id": item_id}

if __name__ == "__main__":
    url = os.environ.get("DATABASE_URL")
    if not url:
        print("Please export DATABASE_URL to run menu.py CLI.")
        sys.exit(1)
    print(f"Seeding full restaurant menu into Supabase...")
    count = seed_default_menu(url)
    print(f"Success! Active items in menu: {len(get_active_menu(url))}")
