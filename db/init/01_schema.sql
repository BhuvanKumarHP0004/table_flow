CREATE TABLE IF NOT EXISTS menu_items (
  id SERIAL PRIMARY KEY,
  name VARCHAR(120) NOT NULL UNIQUE,
  category VARCHAR(60) NOT NULL,
  price_inr NUMERIC(8,2) NOT NULL,
  stock_qty INTEGER NOT NULL DEFAULT 20,
  is_available BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS regional_aliases (
  id SERIAL PRIMARY KEY,
  menu_item_id INTEGER REFERENCES menu_items(id) ON DELETE CASCADE,
  alias_phrase VARCHAR(120) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS orders (
  id SERIAL PRIMARY KEY,
  table_number INTEGER NOT NULL,
  status VARCHAR(30) NOT NULL DEFAULT 'DRAFT',
  total_inr NUMERIC(10,2) NOT NULL DEFAULT 0.00,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS order_items (
  id SERIAL PRIMARY KEY,
  order_id INTEGER REFERENCES orders(id) ON DELETE CASCADE,
  menu_item_id INTEGER REFERENCES menu_items(id),
  quantity INTEGER NOT NULL CHECK (quantity > 0),
  modifiers TEXT DEFAULT ''
);

INSERT INTO menu_items (name, category, price_inr, stock_qty) VALUES
  ('Masala Dosa', 'South Indian', 120.00, 35),
  ('Butter Chicken', 'Main Course', 340.00, 20),
  ('Garlic Naan', 'Breads', 65.00, 50),
  ('Filter Coffee', 'Beverages', 50.00, 40);

INSERT INTO regional_aliases (menu_item_id, alias_phrase) VALUES
  (1, 'masala dose'),
  (1, 'crispy dosa'),
  (2, 'murgh makhani'),
  (4, 'kaapi'),
  (4, 'madras coffee');
