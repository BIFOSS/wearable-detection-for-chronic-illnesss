/* Swasya BenchTwin bridge.
   Runs INSIDE the BenchTwin page (as a bookmarklet or pasted in the browser console).
   It reads the band's lines from BenchTwin's Serial monitor and uploads them, the way the real band would.

   Line format (firmware bridgeLine):  NN2,<boot>,<seq>,<pulse>,<spo2>,<skinTemp>,<steps>,<lat>,<lon>,<homeDist>,<status>;
   Older sketches print NNDATA,<seq>,... (no boot id); the bridge gives each run of those its own boot id.

   Reliability
     No duplicates  each reading keeps its (boot, seq); the bridge skips ones it already queued and the
                    server ignores any it already stored.
     No loss        a reading leaves the queue only when the server confirms it (acked_through).
     No overflow    readings go in batches of up to 200; on "429 slow down" the bridge waits and retries;
                    the queue survives a page reload (sessionStorage) and holds up to 20,000 readings.

   Transport 1 (direct): POST <server>/api/ingest.  Transport 2 (relay window): one click opens a small
   Swasya page that uploads from its own origin when the browser blocks benchtwin.com -> localhost.

   The app builds the bookmarklet from this function (nnBridge.toString()), so it must stay self-contained. */
function nnBridge(cfg) {
  "use strict";
  if (window.__nnBridge) { window.__nnBridge.show(); return; }
  const server = cfg.server.replace(/\/$/, "");
  const STORE = "nnBridge:" + cfg.key.slice(-6);
  const MAX_QUEUE = 20000, BATCH = 200;
  const saved = (() => { try { return JSON.parse(sessionStorage.getItem(STORE) || "{}"); } catch { return {}; } })();
  const state = {
    mode: "starting", queue: saved.queue || [], seen: new Set(saved.seen || []), sent: 0, dup: 0, rejected: 0,
    lastText: "", v1Boot: null, v1Last: 0, relay: null, timer: null, busy: false, wait: 0, last: "", gaps: 0, highest: {},
  };

  // ---------------- panel
  const box = document.createElement("div");
  box.style.cssText = "position:fixed;right:16px;bottom:16px;z-index:2147483647;width:340px;background:#fff;color:#18181b;" +
    "border:1px solid #dcdce6;border-top:4px solid #6a1fd6;font:13px/1.45 system-ui,Segoe UI,Roboto,sans-serif;" +
    "box-shadow:0 10px 30px rgba(20,10,40,.25);padding:12px 14px";
  box.innerHTML =
    '<div style="display:flex;justify-content:space-between;align-items:center;gap:8px">' +
    '<b style="font-size:14px">Swasya bridge</b><button data-x style="border:0;background:#f1f1f6;padding:2px 8px;cursor:pointer">Hide</button></div>' +
    '<div style="color:#8b8b97;margin:2px 0 8px">BenchTwin Serial monitor to ' + esc(cfg.name || "elder") + "</div>" +
    '<div data-status style="font-weight:600"></div>' +
    '<div data-warn style="display:none;margin-top:6px;padding:6px 8px;background:#fff4e5;color:#8a4b00;font-weight:600"></div>' +
    '<div data-count style="color:#8b8b97;margin-top:4px"></div>' +
    '<div data-home style="color:#157a46;margin-top:4px"></div>' +
    '<div data-last style="font-family:ui-monospace,Consolas,monospace;font-size:12px;margin-top:6px;word-break:break-all"></div>' +
    '<div style="display:flex;gap:6px;margin-top:10px;flex-wrap:wrap">' +
    '<button data-relay style="display:none;border:0;background:#6a1fd6;color:#fff;padding:8px 10px;cursor:pointer;font-weight:600">Connect through a window</button>' +
    '<button data-stop style="border:1px solid #dcdce6;background:#fff;padding:8px 10px;cursor:pointer">Stop bridge</button></div>';
  document.body.appendChild(box);
  const $ = (sel) => box.querySelector(sel);
  function esc(s) { return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }
  function paint(msg, colour) {
    if (msg) { $("[data-status]").textContent = msg; $("[data-status]").style.color = colour || "#18181b"; }
    $("[data-count]").textContent = "Saved " + state.sent + " · duplicates skipped " + state.dup + " · queued " + state.queue.length +
      (state.gaps ? " · lines missed " + state.gaps : "") + (state.rejected ? " · bad values " + state.rejected : "");
    $("[data-last]").textContent = state.last;
    $("[data-relay]").style.display = state.mode === "needs-window" ? "inline-block" : "none";
  }
  function persist() {
    try {
      sessionStorage.setItem(STORE, JSON.stringify({ queue: state.queue, seen: [...state.seen].slice(-MAX_QUEUE) }));
    } catch { /* storage full or blocked: the queue still lives in memory */ }
  }
  function randomBoot() { return "B" + Math.random().toString(36).slice(2, 9).toUpperCase(); }

  // ---------------- reading the Serial monitor
  function monitorText() {
    const mon = document.querySelector("pre.mon");
    if (mon) return mon.textContent;
    let text = "";                                       // fallback: an element that shows the band's lines
    document.querySelectorAll("pre, textarea").forEach((el) => {
      if (/NN(2|DATA),/.test(el.textContent) && !/Serial\.print/.test(el.textContent)) text = el.textContent;
    });
    return text;
  }
  function toReading(seq, parts) {
    const n = (v) => (v === "" || v === undefined ? null : Number(v));
    const [hr, spo2, temp, steps, lat, lon, dist, status] = parts.map(n);
    return { seq, hr, spo2, temp, steps, lat, lon, dist, status: status || 0 };
  }
  function enqueue(boot, seq, parts, raw) {
    const id = boot + ":" + seq;
    if (state.seen.has(id)) return;
    state.seen.add(id);
    const hi = state.highest[boot];
    if (hi !== undefined && seq > hi + 1) state.gaps += seq - hi - 1;     // the monitor scrolled past some lines
    state.highest[boot] = Math.max(hi ?? 0, seq);
    if (state.queue.length >= MAX_QUEUE) { paint("Queue full (20,000 readings). Connect to the server to empty it.", "#d0202f"); return; }
    const r = toReading(seq, parts);
    r.ts = Math.floor(Date.now() / 1000);              // when the line appeared: a batch sent later keeps true times
    state.queue.push({ boot, r });
    state.last = raw;
    state.lastLineAt = Date.now();
  }
  // BenchTwin's GPS always starts in San Francisco. Each time the band starts, tell it where the elder's real
  // home is (from the Swasya app) by typing "HOME <lat>,<lon>" into BenchTwin's Serial input.
  function sendSerial(line) {
    const input = document.querySelector("#mon-text"), form = document.querySelector("#mon-form");
    if (!input || !form) return false;
    input.value = line;
    if (form.requestSubmit) form.requestSubmit(); else form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    return true;
  }
  function setHome(text) {
    if (!cfg.home || !Number.isFinite(cfg.home.lat) || !Number.isFinite(cfg.home.lon)) return;
    const boots = [...text.matchAll(/Swasya sim boot ([A-Za-z0-9]+)/g)];
    const boot = boots.length ? boots[boots.length - 1][1] : null;
    if (!boot || state.homedBoot === boot) return;
    if (sendSerial("HOME " + cfg.home.lat.toFixed(6) + "," + cfg.home.lon.toFixed(6))) {
      state.homedBoot = boot;
      $("[data-home]").textContent = "Home set from Swasya: " + cfg.home.lat.toFixed(5) + ", " + cfg.home.lon.toFixed(5) +
        ". Move the GPS Lat by +0.003 (about 331 m) to test leaving home.";
    }
  }
  function scan() {
    const text = monitorText();
    if (text === state.lastText) return;
    state.lastText = text;
    setHome(text);
    const queuedBefore = state.queue.length, firstScan = !state.scanned;
    state.scanned = true;
    let m;
    const v2 = /NN2,([A-Za-z0-9]{1,16}),(\d+),([^;\n]*);/g;
    while ((m = v2.exec(text))) enqueue(m[1], Number(m[2]), m[3].split(","), m[0]);
    const v1 = /NNDATA,(\d+),([^;\n]*);/g;                                // older sketch: no boot id
    const v1Lines = [];
    while ((m = v1.exec(text))) v1Lines.push(m);
    if (v1Lines.length) {
      const first = Number(v1Lines[0][1]);
      if (!state.v1Boot || first < state.v1Last - 5) state.v1Boot = randomBoot();   // simulation restarted
      v1Lines.forEach((x) => enqueue(state.v1Boot, Number(x[1]), x[2].split(","), x[0]));
      state.v1Last = Number(v1Lines[v1Lines.length - 1][1]);
    }
    if (firstScan) {               // lines already on the monitor when the bridge started: space them 10 s apart
      const back = state.queue.slice(queuedBefore), now = Math.floor(Date.now() / 1000);
      back.forEach((q, i) => { q.r.ts = now - (back.length - 1 - i) * 10; });
    }
    if (!state.queue.length && !state.sent) paint("Waiting for NN2 lines. Start the simulation in BenchTwin.", "#a55f00");
    persist();
  }

  // ---------------- sending: one boot per batch, remove only what the server confirmed
  function nextBatch() {
    if (!state.queue.length) return null;
    const boot = state.queue[0].boot;
    const items = [];
    for (const q of state.queue) { if (q.boot === boot) { items.push(q.r); if (items.length >= BATCH) break; } }
    return { boot, readings: items };
  }
  function confirm(boot, ackedThrough, res) {
    const before = state.queue.length;
    if (ackedThrough !== null && ackedThrough !== undefined)
      state.queue = state.queue.filter((q) => !(q.boot === boot && q.r.seq <= ackedThrough));
    state.sent += res.accepted || 0; state.dup += res.duplicates || 0; state.rejected += res.rejected || 0;
    persist();
    return before - state.queue.length;
  }
  async function sendDirect(batch) {
    const r = await fetch(server + "/api/ingest", {
      method: "POST", mode: "cors", credentials: "omit",
      headers: { "Content-Type": "application/json", "X-Device-Key": cfg.key },
      body: JSON.stringify({ boot: batch.boot, transport: "bridge", readings: batch.readings }),
    });
    if (r.status === 401) throw Object.assign(new Error("key"), { key: true });
    if (r.status === 429) throw Object.assign(new Error("slow"), { wait: Number(r.headers.get("Retry-After") || 10) });
    if (!r.ok) throw Object.assign(new Error("http " + r.status), { wait: 10 });
    return r.json();
  }
  async function pump() {
    if (state.busy && state.mode === "window" && Date.now() > state.wait) { state.busy = false; state.pending = null; }  // no ack: re-send (server ignores repeats)
    if (state.busy || Date.now() < state.wait) return;
    const batch = nextBatch();
    if (!batch) { if (state.sent) paint(); return; }
    state.busy = true;
    try {
      if (state.mode === "window") {
        if (!state.relay || state.relay.closed) { state.mode = "needs-window"; paint("The relay window was closed. Click the button to open it again.", "#a55f00"); return; }
        state.pending = batch;
        state.relay.postMessage({ nn: "batch", key: cfg.key, eid: cfg.eid, name: cfg.name, boot: batch.boot, readings: batch.readings }, server);
        state.wait = Date.now() + 8000;                      // the ack clears this sooner
        return;
      }
      if (state.mode === "needs-window") return;
      const res = await sendDirect(batch);
      confirm(batch.boot, res.acked_through, res);
      state.mode = "direct";
      paint("Connected. Readings go to " + server, "#157a46");
    } catch (e) {
      if (e.key) { state.mode = "stopped"; paint("The server did not accept the device key. Copy a fresh bookmark from the app.", "#d0202f"); }
      else if (e.wait) { state.wait = Date.now() + e.wait * 1000; paint("Server asked to slow down. Retrying in " + e.wait + " s. Nothing is lost.", "#a55f00"); }
      else { state.mode = "needs-window"; paint("The browser blocked the direct link to your server (local network permission or certificate). Click the button below once.", "#a55f00"); }
    } finally { state.busy = state.mode === "window" && state.pending ? true : false; }
  }
  function onMessage(ev) {
    if (ev.origin !== server || !ev.data || ev.data.nn !== "ack") return;
    const b = state.pending; state.pending = null; state.busy = false; state.wait = 0;
    if (!b) return;
    if (ev.data.ok) { confirm(b.boot, ev.data.acked_through, ev.data); paint("Connected through the relay window.", "#157a46"); }
    else if (ev.data.retryAfter) { state.wait = Date.now() + ev.data.retryAfter * 1000; paint("Server asked to slow down. Retrying soon. Nothing is lost.", "#a55f00"); }
    else paint("Relay could not upload: " + ev.data.error + ". Retrying.", "#d0202f");
  }
  window.addEventListener("message", onMessage);

  $("[data-relay]").onclick = () => {
    state.relay = window.open(server + "/static/bridge-relay.html", "nn_relay", "width=460,height=760");
    if (!state.relay) { paint("The browser blocked the window. Allow pop-ups for benchtwin.com and click again.", "#d0202f"); return; }
    state.mode = "window"; state.busy = false; state.wait = Date.now() + 1500;
    paint("Relay window open. Keep it open while you simulate.", "#157a46");
  };
  $("[data-x]").onclick = () => { box.style.display = "none"; };
  $("[data-stop]").onclick = () => {
    clearInterval(state.timer); window.removeEventListener("message", onMessage);
    box.remove(); delete window.__nnBridge;
  };

  window.__nnBridge = { show() { box.style.display = "block"; }, state };
  // BenchTwin's page only allows connections to https addresses (its Content-Security-Policy),
  // so an http server (e.g. http://localhost:8000) can never be reached directly: go straight to the relay.
  if (!/^https:/i.test(server)) {
    state.mode = "needs-window";
    paint("BenchTwin only connects to https addresses, so readings go through a small relay window. " +
          "Click the button once (Chrome or Edge on a computer; allow pop-ups for benchtwin.com).", "#a55f00");
  } else
  paint(state.queue.length ? "Resuming with " + state.queue.length + " queued readings." : "Starting...", "#8b8b97");
  // BenchTwin runs the simulation only while its tab is visible: in a background tab no new readings
  // (and no alerts) are made. Say so instead of looking connected.
  function watchStall() {
    const w = $("[data-warn]");
    const quiet = state.lastLineAt ? Math.round((Date.now() - state.lastLineAt) / 1000) : 0;
    if (state.lastLineAt && quiet > 25) {
      w.style.display = "block";
      w.textContent = "No new reading for " + quiet + " s. Is the simulation running? BenchTwin pauses it while this tab is " +
        "hidden: keep this tab in front and watch Swasya in the relay window or in a separate browser window.";
    } else w.style.display = "none";
  }
  state.timer = setInterval(() => { scan(); pump(); watchStall(); }, 1000);
  scan(); pump();
}
