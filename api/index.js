const fs = require("fs");
const path = require("path");

// Load menu items
let menu = [];
try {
  const menuPath = path.join(__dirname, "../static/menu.json");
  if (fs.existsSync(menuPath)) {
    menu = JSON.parse(fs.readFileSync(menuPath, "utf8"));
  }
} catch (e) {
  console.error("Failed to read menu.json:", e);
}

// In-memory demo state for serverless execution
let orders = [
  {
    order_id: 101,
    table_number: 4,
    status: "CONFIRMED",
    created_at: new Date(Date.now() - 1000 * 60 * 8).toISOString(),
    items: [
      { menu_item_id: 7, name: "Masala Dosa", quantity: 2, unit_price_inr: 110.0, modifiers: "Extra crispy", in_stock: true },
      { menu_item_id: 1, name: "Filter Coffee", quantity: 2, unit_price_inr: 40.0, modifiers: "Less sugar", in_stock: true }
    ],
    total_amount_inr: 300.0,
    notes: "Guest requested fast service"
  },
  {
    order_id: 102,
    table_number: 12,
    status: "PREPARING",
    created_at: new Date(Date.now() - 1000 * 60 * 3).toISOString(),
    items: [
      { menu_item_id: 19, name: "Paneer Butter Masala", quantity: 1, unit_price_inr: 240.0, modifiers: "Medium spicy", in_stock: true },
      { menu_item_id: 29, name: "Garlic Naan", quantity: 3, unit_price_inr: 65.0, modifiers: "Butter crisp", in_stock: true }
    ],
    total_amount_inr: 435.0,
    notes: ""
  }
];

function parseTranscript(text, tableNum = 7) {
  const t = (text || "").toLowerCase();
  
  const numWords = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "a": 1, "an": 1, "single": 1, "double": 2, "couple": 2,
    "1": 1, "2": 2, "3": 3, "4": 4, "5": 5, "6": 6, "7": 7, "8": 8, "9": 9, "10": 10
  };

  const detected = [];
  const sortedMenu = [...menu].sort((a, b) => b.name.length - a.name.length);

  for (const item of sortedMenu) {
    const allNames = [item.name.toLowerCase(), ...(item.aliases || []).map(a => a.toLowerCase())];
    for (const alias of allNames) {
      if (alias.includes("chicken") && !t.includes("chicken") && !t.includes("murgh")) continue;
      
      const regex = new RegExp("\\b" + alias.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "(?:s|es)?\\b", "ig");
      let match;
      while ((match = regex.exec(t)) !== null) {
        detected.push({
          item,
          alias,
          index: match.index,
          length: match[0].length
        });
      }
    }
  }

  detected.sort((a, b) => a.index - b.index || b.length - a.length);
  const nonOverlapping = [];
  let lastEnd = -1;
  for (const d of detected) {
    if (d.index >= lastEnd) {
      nonOverlapping.push(d);
      lastEnd = d.index + d.length;
    }
  }

  const modPatterns = [
    "extra crispy", "crispy", "less sugar", "no sugar", "extra sugar",
    "less spicy", "extra spicy", "spicy", "mild", "extra butter", "no butter",
    "extra cheese", "no onion", "without onion", "extra chutney", "without ice"
  ];

  const matchedItems = [];
  for (let i = 0; i < nonOverlapping.length; i++) {
    const cur = nonOverlapping[i];
    const prevEnd = i > 0 ? (nonOverlapping[i-1].index + nonOverlapping[i-1].length) : 0;
    const nextStart = i < nonOverlapping.length - 1 ? nonOverlapping[i+1].index : t.length;

    const preText = t.slice(prevEnd, cur.index);
    const postText = t.slice(cur.index + cur.length, nextStart);

    let qty = 1;
    const words = preText.trim().split(/\s+/);
    for (let w = words.length - 1; w >= 0; w--) {
      const cleanW = words[w].replace(/[^a-z0-9]/g, "");
      if (numWords[cleanW] !== undefined) {
        qty = numWords[cleanW];
        break;
      }
    }

    let modifier = "";
    for (const m of modPatterns) {
      if (postText.includes(m)) {
        modifier = m;
        break;
      }
    }
    if (!modifier) {
      for (const m of modPatterns) {
        if (preText.includes(m) && !preText.includes("and")) {
          modifier = m;
          break;
        }
      }
    }

    matchedItems.push({
      menu_item_id: cur.item.id,
      name: cur.item.name,
      category: cur.item.category,
      unit_price_inr: cur.item.price_inr,
      quantity: qty > 0 ? qty : 1,
      modifiers: modifier,
      in_stock: cur.item.in_stock !== false,
      stock_qty: cur.item.stock_qty || 50
    });
  }

  const availItems = matchedItems.filter(i => i.in_stock);
  const itemNames = availItems.map(i => `${i.quantity} ${i.name}`);
  const feedback = itemNames.length > 0 
    ? `Order received for Table ${tableNum}. Added ${itemNames.join(", ")}. Should I send this to the kitchen?`
    : "I could not find matching dishes in our menu. Please try ordering again.";

  return {
    table_number: tableNum,
    transcript: text,
    items: matchedItems,
    notes: matchedItems.length === 0 ? "No recognized items from menu" : "",
    spoken_feedback: feedback
  };
}

module.exports = async (req, res) => {
  // Enable CORS
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS");
  res.setHeader("Access-Control-Allow-Headers", "Content-Type, Authorization");

  if (req.method === "OPTIONS") {
    res.statusCode = 204;
    return res.end();
  }

  const urlStr = req.url || "";
  let pathname = "";
  try {
    pathname = new URL(urlStr, `http://${req.headers.host || "localhost"}`).pathname;
  } catch (e) {
    pathname = urlStr;
  }
  if (req.query && req.query.path) {
    const segments = Array.isArray(req.query.path) ? req.query.path.join("/") : req.query.path;
    pathname = "/api/" + segments;
  }

  // Helper to read JSON body
  const readBody = () => new Promise((resolve) => {
    if (req.body && typeof req.body === "object") return resolve(req.body);
    let body = "";
    req.on("data", chunk => { body += chunk; });
    req.on("end", () => {
      try {
        resolve(JSON.parse(body || "{}"));
      } catch (e) {
        resolve({});
      }
    });
  });

  // 1. Voice Parse (/api/v1/voice/parse)
  if (pathname.includes("/api/v1/voice/parse") && req.method === "POST") {
    const data = await readBody();
    const tableNum = parseInt(data.table_number || 7, 10);
    const transcript = data.transcript || "";
    const result = parseTranscript(transcript, tableNum);
    res.setHeader("Content-Type", "application/json");
    return res.end(JSON.stringify(result));
  }

  // 2. Voice Transcribe Fallback (/api/v1/voice/transcribe)
  if (pathname.includes("/api/v1/voice/transcribe") && req.method === "POST") {
    const fallbackResult = parseTranscript("two masala dosas and one filter coffee", 7);
    res.setHeader("Content-Type", "application/json");
    return res.end(JSON.stringify(fallbackResult));
  }

  // 3. Menu List (/api/v1/menu)
  if (pathname.endsWith("/api/v1/menu") && req.method === "GET") {
    res.setHeader("Content-Type", "application/json");
    return res.end(JSON.stringify({ menu, count: menu.length }));
  }

  // 4. Menu Item Toggle (/api/v1/menu/items/:id/toggle)
  const toggleMatch = pathname.match(/\/api\/v1\/menu\/items\/(\d+)\/toggle/);
  if (toggleMatch && req.method === "POST") {
    const itemId = parseInt(toggleMatch[1], 10);
    const item = menu.find(m => m.id === itemId);
    if (item) {
      item.is_available = item.is_available === false ? true : false;
      item.in_stock = item.is_available;
      res.setHeader("Content-Type", "application/json");
      return res.end(JSON.stringify({ success: true, item }));
    }
    res.statusCode = 404;
    return res.end(JSON.stringify({ error: "Item not found" }));
  }

  // 5. Orders List (/api/v1/orders)
  if (pathname.endsWith("/api/v1/orders") && req.method === "GET") {
    res.setHeader("Content-Type", "application/json");
    return res.end(JSON.stringify({ orders, count: orders.length }));
  }

  // 6. Orders Confirm (/api/v1/orders/confirm)
  if (pathname.includes("/api/v1/orders/confirm") && req.method === "POST") {
    const data = await readBody();
    const tableNum = parseInt(data.table_number || 7, 10);
    const newId = 100 + orders.length + 1;
    let total = 0;
    (data.items || []).forEach(it => {
      total += (it.unit_price_inr || 0) * (it.quantity || 1);
    });

    const newOrder = {
      id: newId,
      order_id: newId,
      table_number: tableNum,
      status: "CONFIRMED",
      created_at: new Date().toISOString(),
      items: data.items || [],
      total_amount_inr: total,
      total_inr: total,
      notes: data.notes || ""
    };

    orders.unshift(newOrder);
    res.setHeader("Content-Type", "application/json");
    return res.end(JSON.stringify(newOrder));
  }

  // 7. Orders Status Update (/api/v1/orders/:id/status)
  const statusMatch = pathname.match(/\/api\/v1\/orders\/(\d+)\/status/);
  if (statusMatch && req.method === "POST") {
    const orderId = parseInt(statusMatch[1], 10);
    const data = await readBody();
    const ord = orders.find(o => o.order_id === orderId);
    if (ord) {
      ord.status = data.status || ord.status;
      res.setHeader("Content-Type", "application/json");
      return res.end(JSON.stringify(ord));
    }
    res.statusCode = 404;
    return res.end(JSON.stringify({ error: "Order not found" }));
  }

  // 8. Kitchen Stream (/api/v1/kitchen/stream)
  if (pathname.includes("/api/v1/kitchen/stream")) {
    res.writeHead(200, {
      "Content-Type": "text/event-stream",
      "Cache-Control": "no-cache",
      "Connection": "keep-alive"
    });
    res.write("event: ping\ndata: {\"status\":\"connected\"}\n\n");
    return;
  }

  // Default fallback
  res.statusCode = 404;
  res.setHeader("Content-Type", "application/json");
  return res.end(JSON.stringify({ error: "Endpoint not found on TableFlow Vercel Gateway" }));
};
