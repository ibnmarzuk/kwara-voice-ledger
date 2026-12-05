import sqlite3
from contextlib import closing

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY,
  ts TEXT DEFAULT CURRENT_TIMESTAMP,
  kind TEXT NOT NULL CHECK (kind IN ('sale','payment','restock')),
  item TEXT, qty INTEGER, customer TEXT,
  amount INTEGER NOT NULL DEFAULT 0,      -- whole naira
  on_credit INTEGER NOT NULL DEFAULT 0
);
"""

def connect(path=":memory:"):
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con

def add_event(con, e: dict):
    kind = e["kind"]
    if kind not in ("sale", "payment", "restock"):
        raise ValueError(f"unknown event kind: {kind!r}")
    amount = e.get("amount") or 0
    qty = e.get("qty")
    if not isinstance(amount, int) or amount < 0:
        raise ValueError("amount must be a non-negative integer (naira)")
    if qty is not None and (not isinstance(qty, int) or qty <= 0):
        raise ValueError("qty must be a positive integer")
    if kind in ("sale", "restock") and not e.get("item"):
        raise ValueError(f"{kind} needs an item")
    if kind == "payment" and not e.get("customer"):
        raise ValueError("payment needs a customer")
    if e.get("on_credit") and not e.get("customer"):
        raise ValueError("credit sale needs a customer")
    with con:
        con.execute(
            "INSERT INTO events(kind,item,qty,customer,amount,on_credit) VALUES (?,?,?,?,?,?)",
            (kind, (e.get("item") or "").lower() or None, qty,
             (e.get("customer") or "").strip().title() or None, amount, int(bool(e.get("on_credit")))))

def debts(con):
    """Naira each customer owes: credit sales minus payments."""
    rows = con.execute("""
      SELECT customer,
             SUM(CASE WHEN kind='sale' AND on_credit=1 THEN amount ELSE 0 END)
           - SUM(CASE WHEN kind='payment' THEN amount ELSE 0 END) AS owed
      FROM events WHERE customer IS NOT NULL GROUP BY customer HAVING owed > 0
      ORDER BY owed DESC""").fetchall()
    return {r["customer"]: r["owed"] for r in rows}

def stock(con):
    """Units per item: restocks minus sales. Can go negative if restocks were never logged."""
    rows = con.execute("""
      SELECT item, SUM(CASE kind WHEN 'restock' THEN qty WHEN 'sale' THEN -COALESCE(qty,0) ELSE 0 END) AS units
      FROM events WHERE item IS NOT NULL GROUP BY item ORDER BY item""").fetchall()
    return {r["item"]: r["units"] for r in rows}

def totals(con):
    r = con.execute("""SELECT
      COALESCE(SUM(CASE WHEN kind='sale' AND on_credit=0 THEN amount END),0) AS cash,
      COALESCE(SUM(CASE WHEN kind='sale' AND on_credit=1 THEN amount END),0) AS credit,
      COALESCE(SUM(CASE WHEN kind='payment' THEN amount END),0) AS collected
      FROM events""").fetchone()
    return dict(r)

def state(con):
    return {"debts": debts(con), "stock": stock(con), "totals": totals(con)}

def reset(con):
    with con:
        con.execute("DELETE FROM events")

def report(con):
    owed = [f"  {c}: N{n:,}" for c, n in debts(con).items()]
    lines = ["Debts:"] + (owed or ["  none"])
    lines += ["Stock:"] + [f"  {i}: {u}" for i, u in stock(con).items()]
    return "\n".join(lines)

def undo_last(con):
    """Remove and return the most recent event, or None. Lets a trader fix a mis-heard entry."""
    row = con.execute("SELECT * FROM events ORDER BY id DESC LIMIT 1").fetchone()
    if row:
        with con:
            con.execute("DELETE FROM events WHERE id=?", (row["id"],))
        return dict(row)
    return None

def get_setting(con, key, default=None):
    r = con.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return r["value"] if r else default

def set_setting(con, key, value):
    with con:
        con.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    (key, str(value)))

WAT = "'+1 hour'"  # Nigeria is UTC+1, no daylight saving; timestamps are stored in UTC

def today(con):
    """Totals for today in Nigerian time."""
    r = con.execute(f"""SELECT
      COALESCE(SUM(kind='sale'),0) AS sales,
      COALESCE(SUM(CASE WHEN kind='sale' AND on_credit=0 THEN amount END),0) AS cash,
      COALESCE(SUM(CASE WHEN kind='sale' AND on_credit=1 THEN amount END),0) AS credit,
      COALESCE(SUM(CASE WHEN kind='payment' THEN amount END),0) AS collected,
      COUNT(*) AS entries
      FROM events WHERE date(ts, {WAT}) = date('now', {WAT})""").fetchone()
    return dict(r)

def low_stock(con, threshold=3):
    return {i: u for i, u in stock(con).items() if u <= threshold}

def today_wat():
    import datetime as dt
    return (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=1)).date().isoformat()
