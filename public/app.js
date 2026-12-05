const $ = (id) => document.getElementById(id);
const chat = $("chat"), form = $("form"), input = $("text"), mic = $("mic");
const naira = (n) => "₦" + Number(n || 0).toLocaleString("en-NG");
const EXAMPLES = [
  "Sold 2 bags of rice to Mama Tunde on credit, 30,000 naira",
  "Mama Tunde paid 10000",
  "Bought 20 cartons of indomie for 40000",
  "Sold three tins of milk for N6000",
];

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  return e;
}
function say(kind, text) {
  const m = el("div", "msg " + kind, text);
  chat.append(m); chat.scrollTop = chat.scrollHeight;
  return m;
}
function describe(e) {
  const d = el("div");
  const who = e.customer ? " · " + e.customer : "";
  if (e.kind === "payment") {
    d.append(el("b", "", "Payment"), document.createTextNode(` ${naira(e.amount)}${who}`));
  } else {
    const label = e.kind === "sale" ? "Sale" : "Restock";
    d.append(el("b", "", label), document.createTextNode(` ${e.qty ?? "?"} × ${e.item}${who} · ${e.amount == null ? "amount not said" : naira(e.amount)} `));
    if (e.on_credit) d.append(el("span", "credit", "on credit"));
  }
  return d;
}

function render(state) {
  const t = state.totals;
  $("t-cash").textContent = naira(t.cash);
  $("t-credit").textContent = naira(t.credit);
  $("t-collected").textContent = naira(t.collected);
  const debts = $("debts"); debts.replaceChildren();
  const dEntries = Object.entries(state.debts);
  if (!dEntries.length) debts.append(el("li", "empty", "Nobody owes you. Nice."));
  for (const [who, n] of dEntries) {
    const li = el("li"); li.append(el("span", "", who), el("span", "amt", naira(n))); debts.append(li);
  }
  const stock = $("stock"); stock.replaceChildren();
  const sEntries = Object.entries(state.stock);
  if (!sEntries.length) stock.append(el("li", "empty", "No stock recorded yet."));
  const max = Math.max(1, ...sEntries.map(([, u]) => Math.abs(u)));
  for (const [item, units] of sEntries) {
    const li = el("li"); const left = el("div"); left.style.flex = "1";
    const row = el("div"); row.style.cssText = "display:flex;justify-content:space-between";
    row.append(el("span", "", item), el("span", units <= 0 ? "low" : "", units < 0 ? "count unknown · log a purchase" : String(units)));
    const bar = el("div", "bar"); const i = el("i"); i.style.width = Math.max(4, Math.round(Math.max(0, units) / max * 100)) + "%"; bar.append(i);
    left.append(row, bar); li.append(left); stock.append(li);
  }
}

const KEY = "sola.events.v1";
let events = [];
try { events = JSON.parse(localStorage.getItem(KEY) || "[]"); } catch { events = []; }
const save = () => { try { localStorage.setItem(KEY, JSON.stringify(events)); } catch {} };
const EMPTY = { debts: {}, stock: {}, totals: { cash: 0, credit: 0, collected: 0 } };

async function api(path, body) {
  const r = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : undefined);
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.error || "Something went wrong");
  return data;
}

async function send(text) {
  text = text.trim(); if (!text) return;
  say("me", text); input.value = "";
  const wait = say("bot", "Writing it down…");
  try {
    const res = await api("/api/message", { text, events });
    events = res.events; save();
    $("mode").textContent = res.source === "ai" ? "AI reader" : "offline reader · simple sentences";
    wait.textContent = "";
    if (!res.recorded.length && !res.skipped.length) {
      wait.textContent = "I did not find a sale, purchase or payment in that. Try: “Sold 2 bags of rice to Mama Tunde on credit, 30,000 naira”.";
    } else {
      wait.append(document.createTextNode(res.recorded.length ? "Done. I recorded:" : "I need more detail:"));
      const box = el("div", "rec");
      res.recorded.forEach((e) => box.append(describe(e)));
      res.skipped.forEach((s) => box.append(el("div", "", `Skipped: ${s.reason}. Please say it again with that detail.`)));
      wait.append(box);
    }
    render(res.state);
  } catch (err) {
    wait.className = "msg err"; wait.textContent = err.message;
  }
  chat.scrollTop = chat.scrollHeight;
}

form.addEventListener("submit", (e) => { e.preventDefault(); send(input.value); });
const chips = $("chips");
EXAMPLES.forEach((t) => { const b = el("button", "", t.length > 34 ? t.slice(0, 32) + "…" : t); b.type = "button"; b.title = t; b.onclick = () => send(t); chips.append(b); });
$("reset").onclick = () => { events = []; save(); render(EMPTY); say("bot", "Cleared. Your book on this device is empty."); };

const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
if (!SR) { mic.disabled = true; mic.title = "Voice input needs Chrome or Edge. You can still type."; }
else {
  let rec = null;
  mic.onclick = () => {
    if (rec) { rec.stop(); return; }
    rec = new SR(); rec.lang = $("lang").value; rec.interimResults = true;
    rec.onstart = () => mic.classList.add("live");
    rec.onresult = (ev) => { input.value = [...ev.results].map((r) => r[0].transcript).join(" "); };
    rec.onerror = (ev) => say("err", ev.error === "language-not-supported" || ev.error === "no-speech"
      ? "I could not hear or understand that language. Try English, or type it." : "Voice input failed (" + ev.error + "). You can type instead.");
    rec.onend = () => { mic.classList.remove("live"); rec = null; if (input.value.trim()) send(input.value); };
    rec.start();
  };
}
if (events.length) api("/api/message", { text: "", events }).then((r) => { events = r.events; render(r.state); }).catch(() => render(EMPTY));
else render(EMPTY);
