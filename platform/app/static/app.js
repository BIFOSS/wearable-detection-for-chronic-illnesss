/* Swasya family app: one responsive page for phones, tablets and laptops. No build step. */
"use strict";

const $ = (s, r = document) => r.querySelector(s);
const app = $("#app");
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const store = {
  get(k, d) { try { return localStorage.getItem(k) ?? d; } catch { return d; } },
  set(k, v) { try { localStorage.setItem(k, v); } catch { /* private mode */ } },
};

// ------------------------------------------------------------ language (dictionaries in i18n.js)
const LANG_CODES = LANGS.map((l) => l.code);
let LANG = store.get("nn_lang", "en");
if (!LANG_CODES.includes(LANG)) LANG = "en";
const t = (k, vars = {}) => String(I18N[LANG]?.[k] ?? I18N.en[k] ?? k).replace(/\{(\w+)\}/g, (_, v) => vars[v] ?? "");
function setLang(code) {
  LANG = LANG_CODES.includes(code) ? code : "en";
  store.set("nn_lang", LANG);
  const meta = LANGS.find((l) => l.code === LANG);
  document.documentElement.lang = LANG;
  document.documentElement.dir = meta.dir || "ltr";
}

// ------------------------------------------------------------ line icons (square caps, no emoji)
const svg = (d) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="square" stroke-linejoin="miter" aria-hidden="true">${d}</svg>`;
const IC = {
  grid: svg('<path d="M3 3h8v8H3zM13 3h8v8h-8zM3 13h8v8H3zM13 13h8v8h-8z"/>'),
  plus: svg('<path d="M12 4v16M4 12h16"/>'),
  key: svg('<circle cx="8" cy="15" r="4"/><path d="M11 12l9-9M17 6l3 3M15 8l2 2"/>'),
  user: svg('<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-6 8-6s8 2 8 6"/>'),
  out: svg('<path d="M15 4h5v16h-5M10 8l-4 4 4 4M6 12h10"/>'),
  heart: svg('<path d="M12 20s-8-5-8-11a4 4 0 0 1 8-1 4 4 0 0 1 8 1c0 6-8 11-8 11z"/>'),
  drop: svg('<path d="M12 3s6 7 6 11a6 6 0 0 1-12 0c0-4 6-11 6-11z"/>'),
  thermo: svg('<path d="M10 4h4v10a4 4 0 1 1-4 0z"/>'),
  steps: svg('<path d="M7 4h4v9H7zM13 11h4v9h-4z"/>'),
  pin: svg('<path d="M12 21s7-6 7-12a7 7 0 0 0-14 0c0 6 7 12 7 12z"/><circle cx="12" cy="9" r="2.5"/>'),
  chip: svg('<path d="M7 7h10v10H7zM10 3v4M14 3v4M10 17v4M14 17v4M3 10h4M3 14h4M17 10h4M17 14h4"/>'),
  compass: svg('<circle cx="12" cy="12" r="9"/><path d="M15 9l-2 4-4 2 2-4z"/>'),
  back: svg('<path d="M15 5l-7 7 7 7"/>'),
  moon: svg('<path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/>'),
};

const CONDITIONS = ["Hypertension", "Diabetes", "Heart failure", "Heart disease", "COPD / Asthma",
  "Alzheimer's / Dementia", "Parkinson's", "Kidney disease", "Past stroke", "Frailty / falls"];

// ------------------------------------------------------------ helpers
async function api(path, opts = {}) {
  const res = await fetch(path, {
    method: opts.method || "GET", credentials: "same-origin",
    headers: opts.body ? { "Content-Type": "application/json" } : {},
    body: opts.body ? JSON.stringify(opts.body) : undefined,
  });
  if (res.status === 401 && !path.startsWith("/api/auth")) { location.hash = "#/login"; throw new Error("login"); }
  const data = res.headers.get("content-type")?.includes("json") ? await res.json() : await res.text();
  if (!res.ok) {
    const d = data?.detail;
    throw new Error(Array.isArray(d) ? d.map((x) => `${x.loc?.slice(-1)[0]}: ${x.msg}`).join("; ") : d || "Something went wrong");
  }
  return data;
}
const ago = (ts) => {
  if (!ts) return "-";
  const s = Math.max(0, Date.now() / 1000 - ts);
  if (s < 90) return t("now");
  if (s < 3600) return t("minAgo", { n: Math.round(s / 60) });
  if (s < 86400) return t("hAgo", { n: Math.round(s / 3600) });
  return t("dAgo", { n: Math.round(s / 86400) });
};
const fmtTime = (ts) => new Date(ts * 1000).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const num = (v, d = 0) => (v === null || v === undefined || Number.isNaN(v) ? "-" : Number(v).toFixed(d));
const pill = (s) => `<span class="pill s-${esc(s ?? "null")}">${esc(s ? t(s) : t("none"))}</span>`;
const dist = (m) => (m === null || m === undefined ? "-" : m >= 1000 ? `${(m / 1000).toFixed(1)} km` : `${Math.round(m)} m`);

let charts = [], map = null, refreshTimer = null;
function cleanup() {
  charts.forEach((c) => c.destroy()); charts = [];
  if (map) { map.remove(); map = null; }
  clearInterval(refreshTimer); refreshTimer = null;
}

// ------------------------------------------------------------ router
const routes = [
  [/^#\/login$/, viewLogin], [/^#\/register$/, viewRegister], [/^#\/add$/, viewAdd], [/^#\/join$/, viewJoin],
  [/^#\/e\/(\d+)(?:\/(\w+))?$/, viewElder], [/^#\/account$/, viewAccount], [/^#?\/?$/, viewHome],
];
async function render() {
  cleanup();
  const h = location.hash || "#/";
  for (const [re, fn] of routes) {
    const m = h.match(re);
    if (m) { try { await fn(...m.slice(1)); } catch (e) { if (e.message !== "login") app.innerHTML = `<div class="empty">${esc(e.message)}</div>`; } return; }
  }
  location.hash = "#/";
}
window.addEventListener("hashchange", render);

$("#lang").onchange = (ev) => {
  setLang(ev.target.value); paintChrome(); render();
  if (me) api("/api/me", { method: "PATCH", body: { lang: LANG } }).catch(() => {});      // remember per person
};
$("#logout").onclick = async () => { await api("/api/auth/logout", { method: "POST" }); me = null; paintChrome(); location.hash = "#/login"; };
let me = null;
function paintChrome() {
  const sel = $("#lang");
  sel.innerHTML = LANGS.map((l) => `<option value="${l.code}" ${l.code === LANG ? "selected" : ""}>${l.label}</option>`).join("");
  sel.setAttribute("aria-label", t("language"));
  $("#logout").innerHTML = IC.out; $("#logout").title = t("logout"); $("#logout").hidden = !me;
  $("#user").hidden = !me;
  $("#nav").hidden = !me;
  if (me) {
    $("#avatar").textContent = me.name.split(/\s+/).map((w) => w[0]).join("").slice(0, 2).toUpperCase();
    $("#uname").textContent = me.name; $("#urole").textContent = t("familyAccount");
    const h = location.hash || "#/";
    const items = [["#/", "grid", "nav_dashboard"], ["#/add", "plus", "add"], ["#/join", "key", "join"], ["#/account", "user", "account"]];
    $("#nav").innerHTML = items.map(([href, ic, k]) => {
      const on = href === "#/" ? (h === "#/" || h === "" || h.startsWith("#/e/")) : h.startsWith(href);
      return `<a href="${href}" class="${on ? "on" : ""}">${IC[ic]}<span>${esc(t(k))}</span></a>`;
    }).join("");
  }
}
window.addEventListener("hashchange", paintChrome);

// ------------------------------------------------------------ my account (every person has their own login)
async function viewAccount() {
  const u = await api("/api/me");
  app.innerHTML = `<h1>My account</h1><div class="two">
    <form class="card" id="pf"><h2>Profile</h2>
      <div class="field"><label>Email (login)</label><div class="code">${esc(u.email)}</div></div>
      <div class="field"><label for="name">${esc(t("name"))}</label><input id="name" name="name" value="${esc(u.name)}" minlength="2" maxlength="60" required></div>
      <div class="field"><label for="phone">${esc(t("phone"))}</label><input id="phone" name="phone" type="tel" value="${esc(u.phone || "")}" pattern="\\+?[0-9 ]{0,15}"></div>
      <div class="field"><label for="plang">${esc(t("language"))}</label><select id="plang" name="lang">
        ${LANGS.map((l) => `<option value="${l.code}" ${u.lang === l.code ? "selected" : ""}>${l.label}</option>`).join("")}</select></div>
      <p class="err" id="perr"></p><button class="btn">Save profile</button></form>
    <div class="card"><h2>Security</h2>
      <div class="kv"><span>Elders you can see</span><span>${u.elders}</span><span>Signed-in devices</span><span>${u.active_sessions}</span></div>
      <form id="pw" style="margin-top:14px">
        <div class="field"><label for="cur">Current password</label><input id="cur" type="password" autocomplete="current-password" required></div>
        <div class="field"><label for="nw">New password (8+ characters)</label><input id="nw" type="password" minlength="8" autocomplete="new-password" required></div>
        <p class="err" id="pwerr"></p><button class="btn">Change password</button></form>
      <p class="hint">Changing the password signs you out on every other phone and laptop.</p>
      <button class="btn ghost" id="all" style="margin-top:8px">Sign out on all devices</button></div></div>
    <div class="card" style="margin-top:16px" id="alertset"><h2>Alerts on this phone</h2>
      <div class="switch-row"><div><b>Phone notifications</b><div class="hint" id="pushhint">Checking...</div></div>
        <div class="row" style="gap:6px"><button class="btn small" id="pushon" hidden>Turn on</button>
        <button class="btn small ghost" id="pushtest" hidden>Send a test</button><button class="btn small ghost" id="pushoff" hidden>Turn off</button></div></div>
      <label class="switch-row"><div><b>Alarm sound</b><div class="hint">Siren for SOS, beeps for urgent alerts while Swasya is open.</div></div>
        <input type="checkbox" id="snd"></label>
      <label class="switch-row"><div><b>Vibration</b><div class="hint" id="vibhint">The phone vibrates with every SOS and urgent alert.</div></div>
        <input type="checkbox" id="vib"></label>
      <p class="hint" style="margin:8px 0 0">An alert raised by mistake (an SOS pressed by accident) can be cancelled from the alert pop-up,
        the notification or the Alerts tab: every family member's alarm stops and the alert is kept as a mistake.</p></div>`;
  $("#pf").onsubmit = async (ev) => {
    ev.preventDefault();
    const b = Object.fromEntries(new FormData(ev.target));
    try {
      await api("/api/me", { method: "PATCH", body: b });
      me = await api("/api/me"); setLang(me.lang || LANG); paintChrome(); render();
    } catch (x) { $("#perr").textContent = x.message; }
  };
  $("#pw").onsubmit = async (ev) => {
    ev.preventDefault();
    try { await api("/api/me/password", { method: "POST", body: { current: $("#cur").value, new: $("#nw").value } }); $("#pwerr").textContent = "Password changed."; ev.target.reset(); }
    catch (x) { $("#pwerr").textContent = x.message; }
  };
  $("#snd").checked = !NNAlarm.muted();
  $("#snd").onchange = () => { NNAlarm.setMuted(!$("#snd").checked); if ($("#snd").checked) { NNAlarm.unlock(); NNAlarm.play("yellow"); } };
  $("#vib").checked = NNAlarm.vibrates();
  $("#vib").disabled = !NNAlarm.canVibrate();
  if (!NNAlarm.canVibrate()) $("#vibhint").textContent = "This phone or browser does not allow vibration from web apps (iPhones do not).";
  $("#vib").onchange = () => { NNAlarm.setVibrate($("#vib").checked); if ($("#vib").checked) navigator.vibrate?.([200, 100, 200]); };
  const paintPush = async () => {
    const st = await pushState().catch(() => "unsupported");
    $("#pushon").hidden = st !== "off"; $("#pushoff").hidden = $("#pushtest").hidden = st !== "on";
    $("#pushhint").textContent = {
      on: "On. SOS and urgent alerts arrive with vibration even when Swasya is closed or the phone is locked.",
      off: "Off. Turn on to get SOS and urgent alerts even when Swasya is closed.",
      blocked: "Blocked for this site. Allow notifications in the browser's site settings, then reload.",
      unsupported: window.isSecureContext ? "This browser does not support web notifications. On iPhone: add Swasya to the Home Screen first (iOS 16.4 or newer)."
        : "Needs the https address of Swasya. This page is plain http, so alerts show only while the app is open.",
    }[st];
  };
  $("#pushon").onclick = async () => { try { await pushEnable(); await api("/api/push/test", { method: "POST" }); } catch (x) { alert(x.message); } paintPush(); };
  $("#pushoff").onclick = async () => { await pushDisable(); paintPush(); };
  $("#pushtest").onclick = async () => { const r = await api("/api/push/test", { method: "POST" }); $("#pushhint").textContent = `Test sent to ${r.devices} device(s).`; };
  paintPush();
  $("#all").onclick = async () => {
    if (!confirm("Sign out on every phone and laptop, including this one?")) return;
    await api("/api/auth/logout-all", { method: "POST" }); me = null; paintChrome(); location.hash = "#/login";
  };
}

// ------------------------------------------------------------ auth views
function authForm(title, fields, submit, alt) {
  app.innerHTML = `<div class="auth card"><h1>${esc(title)}</h1>
    <form id="f">${fields.map(([n, label, type, extra]) => `<div class="field"><label for="${n}">${esc(label)}</label>
      <input id="${n}" name="${n}" type="${type}" ${extra || ""} required></div>`).join("")}
      <p class="err" id="err"></p><button class="btn" style="width:100%">${esc(title)}</button></form>
    <p class="hint" style="text-align:center;margin-top:16px">${alt}</p></div>`;
  $("#f").onsubmit = async (ev) => {
    ev.preventDefault();
    const body = Object.fromEntries(new FormData(ev.target));
    try { await submit(body); me = await api("/api/me"); if (me.lang) setLang(me.lang); paintChrome(); location.hash = "#/"; }
    catch (e) { $("#err").textContent = e.message; }
  };
}
function viewLogin() {
  authForm(t("login"), [["email", t("email"), "email", 'autocomplete="username"'], ["password", t("password"), "password", 'autocomplete="current-password"']],
    (b) => api("/api/auth/login", { method: "POST", body: b }), `${esc(t("newHere"))} <a href="#/register">${esc(t("register"))}</a>`);
  const card = document.querySelector(".auth");
  card.insertAdjacentHTML("afterbegin", `<p class="hint" style="margin:0 0 14px">Swasya warns families when an elder's
    pulse, oxygen, sleep, activity or location changes from their own normal, and says why.</p>`);
  card.insertAdjacentHTML("beforeend", `<div class="demo-box"><b>First time here?</b>
    <p class="hint" style="margin:4px 0 10px">See it working with three demo elders. No sign-up, nothing to install.</p>
    <button class="btn ghost" id="guest" style="width:100%">Try the demo</button><p class="err" id="gerr"></p></div>`);
  $("#guest").onclick = async () => {
    $("#guest").disabled = true; $("#guest").textContent = "Preparing 3 weeks of demo data...";
    try { await api("/api/demo/guest", { method: "POST" }); me = await api("/api/me"); paintChrome(); location.hash = "#/"; render(); }
    catch (e) { $("#gerr").textContent = e.message; $("#guest").disabled = false; $("#guest").textContent = "Try the demo"; }
  };
}
function viewRegister() {
  authForm(t("register"), [["name", t("name"), "text", 'autocomplete="name"'], ["phone", t("phone"), "tel", 'placeholder="+91 98765 43210" autocomplete="tel"'],
    ["email", t("email"), "email", 'autocomplete="username"'], ["password", t("password") + " (8+ characters)", "password", 'minlength="8" autocomplete="new-password"']],
    (b) => api("/api/auth/register", { method: "POST", body: b }), `${esc(t("haveAccount"))} <a href="#/login">${esc(t("login"))}</a>`);
}

// ------------------------------------------------------------ home
async function viewHome() {
  const elders = await api("/api/elders");
  const ps = await pushState().catch(() => "unsupported");
  const notifBtn = ps === "off" ? `<button class="btn ghost" id="notif">${esc(t("alertsOn"))}</button>` : "";
  const card = (e) => {
    const l = e.latest || {};
    return `<a class="card elder s-${esc(e.state)}" href="#/e/${e.id}/overview">
      <div class="row"><span class="name">${esc(e.name)}</span>${e.age ? `<span class="hint">${esc(t("years", { n: e.age }))}</span>` : ""}
        ${e.simulated ? '<span class="badge">DEMO</span>' : ""}<span class="spacer"></span>${pill(e.state)}</div>
      ${e.headline ? `<div>${esc(e.headline)}</div>` : `<div class="hint">${e.state === "green" ? esc(t("noChange")) : ""}</div>`}
      <div class="minis">
        <div class="mini"><b>${num(l.hr)}</b><span>${esc(t("pulse"))}</span></div>
        <div class="mini"><b>${num(l.spo2)}%</b><span>SpO2</span></div>
        <div class="mini"><b>${num(l.temp, 1)}°</b><span>${esc(t("temp"))}</span></div>
        <div class="mini"><b>${dist(l.home_dist)}</b><span>${esc(t("home"))}</span></div></div>
      <div class="hint">${esc(t("lastSeen"))}: ${ago(l.ts)}${e.phase === "learning" ? ` · ${esc(t("learning"))}` : ""}${e.open_alerts ? ` · <b style="color:var(--alert)">${esc(t("openAlerts", { n: e.open_alerts }))}</b>` : ""}</div></a>`;
  };
  app.innerHTML = `<div class="page-head"><div><h1>${esc(t("elders"))}</h1><p class="sub">${esc(t("elders_sub"))}</p></div>
    <div class="row"><a class="btn" href="#/add">${IC.plus} ${esc(t("add"))}</a><a class="btn ghost" href="#/join">${esc(t("join"))}</a>${notifBtn}</div></div>
    ${elders.length ? `<div class="list">${elders.map(card).join("")}</div>`
      : `<div class="card empty"><h2>${esc(t("noOne"))}</h2><p>${esc(t("noOneHint"))}</p>
          <p class="hint" style="margin-top:14px">No band yet? Add three demo elders to see alerts, trends and the map working.</p>
          <button class="btn ghost" id="demo">Add demo elders</button><p class="err" id="derr"></p></div>`}`;
  if ($("#demo")) $("#demo").onclick = async () => {
    $("#demo").disabled = true; $("#demo").textContent = "Preparing 3 weeks of demo data...";
    try { await api("/api/demo", { method: "POST" }); render(); }
    catch (e) { $("#derr").textContent = e.message; $("#demo").disabled = false; $("#demo").textContent = "Add demo elders"; }
  };
  if ($("#notif")) $("#notif").onclick = async () => {
    try { await pushEnable(); await api("/api/push/test", { method: "POST" }); render(); } catch (x) { alert(x.message); }
  };
  refreshTimer = setInterval(() => { if (location.hash === "#/" || location.hash === "") render(); }, 15000);
}

// ------------------------------------------------------------ add / join
function conditionBoxes(selected = []) {
  return `<div class="grid2">${CONDITIONS.map((c) => `<label class="row" style="gap:8px"><input type="checkbox" name="cond" value="${esc(c)}"
    ${selected.includes(c) ? "checked" : ""} style="width:22px;height:22px"> ${esc(c)}</label>`).join("")}</div>`;
}
function homeFields(lat, lon, radius) {
  return `<div class="grid2"><div class="field"><label for="home_lat">Home latitude</label><input id="home_lat" name="home_lat" type="number" step="any" value="${lat ?? ""}"></div>
    <div class="field"><label for="home_lon">Home longitude</label><input id="home_lon" name="home_lon" type="number" step="any" value="${lon ?? ""}"></div></div>
    <button type="button" class="btn ghost small" id="here">Use my location (stand at their home)</button>
    <div class="field" style="margin-top:14px"><label for="radius_m">Safe-zone radius (metres)</label><input id="radius_m" name="radius_m" type="number" min="50" max="5000" value="${radius ?? 200}">
    <span class="hint">An SMS and app alert is sent when they go further than this. Halved automatically at night (10 pm – 6 am).</span></div>`;
}
function wireHere() {
  $("#here").onclick = () => navigator.geolocation?.getCurrentPosition(
    (p) => { $("#home_lat").value = p.coords.latitude.toFixed(6); $("#home_lon").value = p.coords.longitude.toFixed(6); },
    (e) => alert("Location not available: " + e.message), { enableHighAccuracy: true, timeout: 15000 });
}
function readHome(f) {
  const v = (n) => (f.get(n) === "" || f.get(n) === null ? null : Number(f.get(n)));
  return { home_lat: v("home_lat"), home_lon: v("home_lon"), radius_m: v("radius_m") || 200, conditions: f.getAll("cond") };
}
function deviceBox(e, key) {
  const server = location.origin;
  return `<div class="field"><label>Device ID</label><div class="code">${esc(e.device_id)}</div></div>
    <div class="field"><label>Device key (secret)</label><div class="code">${esc(key)}</div></div>
    <p class="hint">Put these two lines in the firmware (<code>swasya.ino</code>, section 2), then upload it to the device:</p>
    <div class="code">#define CLOUD_URL     "${esc(server.replace("https://", "http://"))}/api/update"<br>#define TS_WRITE_KEY  "${esc(key)}"</div>`;
}
// ------------------------------------------------------------ BenchTwin simulator link (prototype)
function bridgeCode(e) {
  const cfg = { server: location.origin, key: e.device_key, name: e.name, eid: e.id,
                home: e.home_lat != null && e.home_lon != null ? { lat: e.home_lat, lon: e.home_lon } : null };
  return `(${nnBridge.toString()})(${JSON.stringify(cfg)});`;
}
function benchTwinCard(e) {
  if (!e.device_key || typeof nnBridge !== "function") return "";
  const href = "javascript:" + encodeURIComponent(bridgeCode(e));
  return `<div class="card" style="margin-top:14px"><h2>BenchTwin simulator</h2>
    <p class="hint">The simulated band has no internet in BenchTwin, so a small bridge reads the <b>NN2</b> lines from BenchTwin's
      Serial monitor and sends them here as ${esc(e.name)}'s readings. Use Chrome or Edge on a computer.</p>
    <ol style="margin:10px 0 14px;padding-inline-start:20px;line-height:1.9">
      <li>Drag this button to your bookmarks bar: <a class="btn small" href="${esc(href)}" onclick="event.preventDefault()" title="Drag me to the bookmarks bar">Swasya bridge: ${esc(e.name)}</a></li>
      <li>Open <a href="https://benchtwin.com/#app" target="_blank" rel="noopener">BenchTwin</a>, open your Swasya project and press <b>Upload &amp; simulate</b>.</li>
      <li>Click the bookmark while the BenchTwin tab is open. A small panel shows each reading it sends.</li>
      <li>Click <b>Connect through a window</b> once and keep the small window open. BenchTwin only connects to https addresses,
        so a server on <code>http://localhost</code> is always reached through this window. Allow pop-ups for benchtwin.com if asked.</li>
    </ol>
    <div class="row"><button class="btn small ghost" id="copyBridge">Copy code for the browser console</button>
      <span class="hint">Use this if bookmarks are not an option: press F12 in the BenchTwin tab, open Console, paste, press Enter.</span></div>
    <textarea id="bridgeCode" hidden readonly style="width:100%;height:90px;margin-top:8px;font-family:ui-monospace,Consolas,monospace;font-size:12px"></textarea>
    <p class="hint" style="margin-top:10px">The bookmark contains this elder's device key. Do not share it. Make a new device key to cancel old bookmarks.</p></div>`;
}

function viewAdd() {
  app.innerHTML = `<h1>${esc(t("add"))}</h1><form class="card" id="f">
    <div class="field"><label for="name">Name they are called by</label><input id="name" name="name" required maxlength="60" placeholder="Appa, Amma, Ajji…"></div>
    <div class="grid2"><div class="field"><label for="age">Age</label><input id="age" name="age" type="number" min="40" max="120"></div>
      <div class="field"><label for="sex">Sex</label><select id="sex" name="sex"><option value="">-</option><option value="F">Female</option><option value="M">Male</option><option value="O">Other</option></select></div></div>
    <h3>Known conditions</h3><p class="hint">Used to explain alerts. Never used to diagnose.</p>${conditionBoxes()}
    <h3 style="margin-top:18px">Home and safe zone</h3>${homeFields()}
    <p class="err" id="err"></p><button class="btn">Save and get device key</button></form>`;
  wireHere();
  $("#f").onsubmit = async (ev) => {
    ev.preventDefault();
    const f = new FormData(ev.target);
    try {
      const r = await api("/api/elders", { method: "POST", body: { name: f.get("name"), age: f.get("age") ? Number(f.get("age")) : null, sex: f.get("sex") || null, ...readHome(f) } });
      app.innerHTML = `<h1>Saved</h1><div class="card">${deviceBox(r, r.device_key)}
        <p class="hint">The key is also in <b>Family & device</b> later.</p><a class="btn" href="#/e/${r.id}/overview">Open dashboard</a></div>`;
    } catch (e) { $("#err").textContent = e.message; }
  };
}
function viewJoin() {
  app.innerHTML = `<h1>${esc(t("join"))}</h1><form class="card" id="f">
    <div class="field"><label for="code">Invite code from a family member</label><input id="code" name="code" required maxlength="12" style="text-transform:uppercase;letter-spacing:2px"></div>
    <p class="err" id="err"></p><button class="btn">Join</button></form>`;
  $("#f").onsubmit = async (ev) => {
    ev.preventDefault();
    try { const r = await api("/api/invites/accept", { method: "POST", body: { code: $("#code").value } }); location.hash = `#/e/${r.elder_id}/overview`; }
    catch (e) { $("#err").textContent = e.message; }
  };
}

// ------------------------------------------------------------ elder detail
async function viewElder(id, tab = "overview") {
  const e = await api(`/api/elders/${id}`);
  const a = e.assessment || { state: null, signals: [] };
  const tabs = ["overview", "trends", "map", "alerts", "family"];
  app.innerHTML = `
    ${e.simulated ? `<div class="sim">${esc(t("simulated"))}</div>` : ""}
    <a class="back" href="#/">${IC.back} ${esc(t("back"))}</a>
    <div class="page-head" style="margin-top:10px"><div><h1>${esc(t("healthOf", { name: e.name }))}</h1>
      <p class="sub">${e.age ? esc(t("years", { n: e.age })) + " · " : ""}${e.conditions.map((c) => `<span class="badge">${esc(c)}</span>`).join(" ")}</p></div></div>
    <div class="banner s-${esc(a.state)}"><div class="row">${pill(a.state)}<span class="big">${esc(a.state ? t("b_" + a.state) : t("none"))}</span></div>
      ${a.reason ? `<p style="margin:8px 0 0">${esc(a.reason)}</p>` : ""}
      ${a.explain ? `<p class="msg">${esc(a.explain.text)}</p>` : ""}
      ${a.signals?.length ? `<ul class="signals">${a.signals.slice(0, 6).map((s) => `<li><b>${esc(s.title)}</b>${esc(s.detail)}</li>`).join("")}</ul>` : ""}
      ${a.state === "sos" ? `<p style="margin:12px 0 0"><b>${esc(t("callNow"))}</b></p>` : ""}
      <p class="hint" style="margin:12px 0 0;color:inherit;opacity:.85">${esc(t("disclaimer", { name: e.name }))}</p></div>
    <nav class="tabs">${tabs.map((k) => `<a href="#/e/${id}/${k}" class="${k === tab ? "on" : ""}">${esc(t(k))}</a>`).join("")}</nav>
    <section id="tab"></section>`;
  const el = $("#tab");
  if (tab === "overview") await tabOverview(el, e, a);
  else if (tab === "trends") await tabTrends(el, e, a);
  else if (tab === "map") await tabMap(el, e);
  else if (tab === "alerts") await tabAlerts(el, e);
  else await tabFamily(el, e);
  if (tab === "overview" || tab === "alerts") refreshTimer = setInterval(render, 10000);   // the band sends every 10 s
}

// Gemini second opinion. The engine decides SOS/red; the review can only raise green to "watch".
function aiReviewCard(a) {
  const r = a.ai_review;
  if (!r) return "";
  const word = { green: "As usual", yellow: "Worth a check today", red: "Ask a doctor today" };
  return `<div class="card"><div class="panel-head"><h2>AI review (Gemini)</h2><span class="ico">${IC.chip}</span></div>
    <div class="kv">
      <span>Second opinion</span><span>${pill(r.risk)} <b>${esc(word[r.risk] || r.risk)}</b> · confidence ${Math.round((r.confidence || 0) * 100)}%</span>
      <span>Pattern</span><span>${esc(String(r.pathway || "-").replace(/_/g, " "))}</span>
      <span>Agrees with the engine</span><span>${r.agrees ? "Yes" : "No"}${r.raised ? " · raised this to watch" : ""}${r.current ? "" : " · picture has changed since"}</span>
      <span>Model</span><span>${esc(r.model || "-")} · ${ago(r.ts)}</span>
    </div>
    ${r.reasons?.length ? `<ul class="signals">${r.reasons.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}
    ${r.check_next?.length ? `<p class="hint"><b>Check:</b> ${r.check_next.map(esc).join(" · ")}</p>` : ""}
    <p class="hint">Numbers are checked against the readings${r.dropped_reasons ? `; ${r.dropped_reasons} unsupported reason(s) removed` : ""}.
      The AI review can never cancel or lower a safety alert.</p></div>`;
}

async function tabOverview(el, e, a) {
  const [r, link] = await Promise.all([api(`/api/elders/${e.id}/readings?hours=24`), api(`/api/elders/${e.id}/link`).catch(() => null)]);
  const l = a.latest || {};
  const bl = a.baseline || {};
  const steps24 = r.steps.reduce((s, v) => s + (v || 0), 0);
  const tile = (ic, label, v, u, b) => `<div class="card tile"><div class="head"><span class="ico">${IC[ic]}</span><span class="l">${esc(label)}</span></div>
    <div class="v">${v}<span class="u"> ${u}</span></div><div class="b">${b || ""}</div></div>`;
  const normal = (k, d = 0) => (bl[k]?.median != null ? `${esc(t("usual"))} ${num(bl[k].median, d)} ± ${num(2 * bl[k].mad, d)}` : "");
  const ai = a.ai || {}, dr = a.drift || {}, zz = a.z || {}, dm = a.dementia || {};
  const zrow = (k, label) => `<span>${label}</span><span>${zz[k] == null ? "-" : (zz[k] > 0 ? "+" : "") + zz[k]}</span>`;
  const pulses = r.hr.filter((v) => v != null && v > 0);
  const avg = pulses.length ? pulses.reduce((s, v) => s + v, 0) / pulses.length : null;
  el.innerHTML = `<div class="card" id="week"><div class="panel-head"><h2>Summary</h2><span class="ico">${IC.compass}</span></div><p class="hint" style="margin:0">Writing the summary...</p></div><div class="split"><div class="stack"><div class="tiles">
      ${tile("heart", t("pulse"), num(l.hr), "bpm", normal("hr"))}
      ${tile("drop", t("oxygen"), num(l.spo2), "%", normal("spo2", 1))}
      ${tile("thermo", t("temp"), num(l.temp, 1), "°C", normal("temp", 1))}
      ${tile("steps", t("steps"), Math.round(steps24), "", a.steps ? `${esc(t("usual"))} ${a.steps.per_day_baseline}` : "")}
      ${tile("pin", t("home"), dist(l.home_dist), "", l.pos_src === "P" ? esc(t("estimated")) : l.pos_src === "G" ? t("gps") : "")}
      ${tile("moon", "Sleep last night", a.sleep?.last_h != null ? num(a.sleep.last_h, 1) : "-", "h", a.sleep?.usual_h != null ? `${esc(t("usual"))} ${num(a.sleep.usual_h, 1)} h` : "estimated from stillness at night")}
    </div>
    <p class="hint" style="margin:0">${esc(t("lastSeen"))}: ${ago(l.ts)} · data coverage last 6 h: ${a.coverage != null ? Math.round(a.coverage * 100) + "%" : "-"}</p>
      <div class="card"><div class="panel-head"><h2>${esc(t("aiEngine"))}</h2><span class="ico">${IC.chip}</span></div>
        ${a.phase !== "active" ? `<p>${esc(t("learning"))}: <b>${a.learning_pct ?? 0}%</b>. Needs about 2 days of normal data before personal alerts start.
           Safety alerts (fall, SOS, wandering, low oxygen) work from day one.</p>`
        : `<div class="kv">
            <span>Personal anomaly model</span><span>${esc(ai.model || "-")}</span>
            <span>Trained on</span><span>${ai.trained_on ?? "-"} readings</span>
            <span>Unusual, last 6 h</span><span><b>${ai.frac_6h != null ? Math.round(ai.frac_6h * 100) + "%" : "-"}</b></span>
            <span>Unusual, last 24 h</span><span>${ai.frac_24h != null ? Math.round(ai.frac_24h * 100) + "%" : "-"}</span>
            <span>Most different</span><span>${esc((ai.top || []).join(", ") || "-")}</span>
            ${zrow("hr", "Resting pulse vs normal (z)")}${zrow("spo2", "SpO2 vs normal (z)")}${zrow("temp", "Skin temp vs normal (z)")}
            <span>Pulse drift (CUSUM, alarm &gt; 5)</span><span>${num(dr.cusum_hr, 1)}</span>
            <span>SpO2 drift (CUSUM, alarm &gt; 5)</span><span>${num(dr.cusum_spo2, 1)}</span>
            <span>Early-warning score (NEWS2, pulse + SpO2)</span><span>${a.news2 ?? "-"}</span>
            <span>Personal sensitivity (from family feedback)</span><span>${num(a.sensitivity, 2)}</span>
            <span>Family message written by</span><span>${esc(a.explain?.source || "-")}</span>
            <span>Overall concern score</span><span><b>${a.score ?? "-"}/100</b></span></div>`}
      </div>
      ${aiReviewCard(a)}
      <div class="card"><div class="panel-head"><h2>${esc(t("wandering"))}</h2><span class="ico">${IC.compass}</span></div><div class="kv">
        <span>Safe-zone radius</span><span>${e.radius_m} m (night ${Math.round(e.radius_m / 2)} m)</span>
        <span>Night exits, last 7 days</span><span><b>${dm.night_exits_7d ?? "-"}</b> (week before: ${dm.night_exits_prev_7d ?? "-"})</span>
        <span>Time outside zone, 24 h</span><span>${dm.hours_outside_24h ?? "-"} h</span>
        <span>Furthest from home, 24 h</span><span>${dist(dm.max_dist_24h)}</span>
        <span>Location source now</span><span>${l.pos_src === "G" ? "GPS" : l.pos_src === "P" ? "Dead reckoning (no GPS)" : "-"}</span></div>
        <p class="hint">The band sends SMS to family for falls, SOS and leaving the safe zone, even when this server is down.</p></div>
      ${link ? `<div class="card"><div class="panel-head"><h2>Device link</h2><span class="ico">${IC.chip}</span></div><div class="kv">
        <span>Readings, last 24 h</span><span>${link.readings}</span>
        <span>Complete (no missing lines)</span><span>${link.completeness == null ? "-" : Math.round(link.completeness * 100) + "%"}${link.missing ? ` · ${link.missing} missing` : ""}</span>
        <span>Duplicates ignored</span><span>${link.duplicates_ignored}</span>
        <span>Bad values dropped</span><span>${link.values_rejected}</span>
        <span>Slow-down replies (rate limit)</span><span>${link.rate_limited}</span>
        <span>Last path</span><span>${esc(link.transport || "-")}${link.last_boot ? ` · boot ${esc(link.last_boot)} #${link.last_seq}` : ""}</span></div>
        <p class="hint">Each reading carries the band's boot id and a sequence number, so a reading sent twice is stored once.</p></div>` : ""}
    </div>
    <div class="card"><div class="panel-head"><h2>${esc(t("pulse24"))}</h2><span class="ico">${IC.heart}</span></div>
      <div class="stat3">
        <div><div class="l"><i></i>${esc(t("average"))}</div><span class="v num">${num(avg)}</span> <span class="u">bpm</span></div>
        <div><div class="l"><i></i>${esc(t("lowest"))}</div><span class="v num">${pulses.length ? num(Math.min(...pulses)) : "-"}</span> <span class="u">bpm</span></div>
        <div><div class="l"><i></i>${esc(t("highest"))}</div><span class="v num">${pulses.length ? num(Math.max(...pulses)) : "-"}</span> <span class="u">bpm</span></div></div>
      <div class="chart tall"><canvas id="c_range"></canvas></div>
      <p class="hint">${esc(t("rangeHint"))}</p></div>
    </div>`;
  if (!window.Chart || !pulses.length) return;
  const hours = new Map();
  r.ts.forEach((s, i) => {
    const v = r.hr[i];
    if (v == null || v <= 0) return;
    const h = Math.floor(s / 3600) * 3600000;
    const cur = hours.get(h) || [v, v];
    hours.set(h, [Math.min(cur[0], v), Math.max(cur[1], v)]);
  });
  const css = getComputedStyle(document.documentElement);
  const ink = css.getPropertyValue("--brand").trim(), grey = css.getPropertyValue("--bar-grey").trim(),
        soft = css.getPropertyValue("--line").trim(), muted = css.getPropertyValue("--muted").trim();
  const alert = css.getPropertyValue("--alert").trim();
  const usual = bl.hr?.median, spread = bl.hr?.mad;
  const OFF = 9 * 60000;                                     // grey and violet bars side by side, like the reference
  const bars = [...hours].map(([x, [lo, hi]]) => ({ x: x + OFF, y: [lo, hi] }));
  const greys = usual != null ? [...hours].map(([x]) => ({ x: x - OFF, y: [Math.round(usual - 2 * spread), Math.round(usual + 2 * spread)] })) : [];
  const thin = { borderWidth: 0, barThickness: 5, borderSkipped: false, parsing: { xAxisKey: "x", yAxisKey: "y" } };
  charts.push(new Chart($("#c_range"), {
    type: "bar",
    data: { datasets: [
      { ...thin, data: greys, backgroundColor: grey, label: "usual" },
      { ...thin, data: bars, backgroundColor: bars.map((b) => (b.y[1] > 120 || b.y[0] < 45 ? alert : ink)), label: "actual" },
    ] },
    options: { animation: false, maintainAspectRatio: false, plugins: { legend: { display: false },
        tooltip: { callbacks: { label: (c) => `${c.dataset.label === "usual" ? t("usual") : t("pulse")}: ${c.raw.y[0]} to ${c.raw.y[1]} bpm` } } },
      scales: { x: { type: "linear", grid: { display: false }, border: { display: false },
          ticks: { color: muted, maxTicksLimit: 8, callback: (v) => new Date(v).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" }) } },
        y: { beginAtZero: false,
          min: Math.max(30, Math.floor((Math.min(...pulses, ...greys.map((g) => g.y[0])) - 10) / 10) * 10),
          max: Math.ceil((Math.max(...pulses, ...greys.map((g) => g.y[1])) + 10) / 10) * 10, grid: { color: soft }, border: { display: false }, ticks: { color: muted, maxTicksLimit: 5 } } } },
  }));
  api(`/api/elders/${e.id}/summary`).then((w) => {
    const box = $("#week");
    if (!box) return;
    const lvl = { sos: "SOS", red: "Urgent", yellow: "Watch", green: "Info" };
    const table = w.rows?.length ? `<table class="sum-table"><thead><tr><th></th><th>${w.mode === "today" ? "Latest" : "This week"}</th>
        <th>${w.mode === "today" ? "Today" : "Usual"}</th></tr></thead><tbody>${w.rows.map((r) =>
        `<tr><td>${esc(r.label)}</td><td><b>${esc(r.value)}</b></td><td class="hint">${esc(r.compare)}</td></tr>`).join("")}</tbody></table>` : "";
    const events = w.mode === "today" && w.events?.length ? `<ol class="sum-events">${w.events.map((v) =>
        `<li class="lv-${esc(v.level)}"><span class="t">${esc(v.time)}</span><span class="tag">${esc(lvl[v.level] || v.level)}</span>${esc(v.title)}</li>`).join("")}</ol>` : "";
    box.innerHTML = `<div class="panel-head"><h2>${esc(w.title || "This week")}</h2><span class="ico">${IC.compass}</span></div>
      <p class="sum-text">${esc(w.text)}</p>${events}${table}
      <p class="hint" style="margin:8px 0 0">${w.source === "template" ? "Written from the readings." : `Wording by AI (${esc(w.source)}).`}
      Every number is checked against the band's readings.</p>`;
  }).catch(() => { const box = $("#week"); if (box) box.remove(); });
}

const RANGES = [["24 h", 24], ["3 days", 72], ["7 days", 168], ["14 days", 336]];
async function tabTrends(el, e, a, hours = Number(store.get("nn_range", 72))) {
  const [r, alertList] = await Promise.all([api(`/api/elders/${e.id}/readings?hours=${hours}`), api(`/api/elders/${e.id}/alerts?limit=500`)]);
  const start = r.ts.length ? r.ts[0] : Date.now() / 1000 - hours * 3600;
  const firsts = new Map();                                   // first time each kind of finding fired in this range
  alertList.filter((x) => x.ts >= start).sort((x, y) => x.ts - y.ts).forEach((x) => { if (!firsts.has(x.kind)) firsts.set(x.kind, x); });
  const marks = [...firsts.values()].slice(0, 8);
  const markColour = (lvl) => getComputedStyle(document.documentElement).getPropertyValue(lvl === "yellow" ? "--watch" : "--alert").trim();
  el.innerHTML = `${marks.length ? `<div class="card" style="margin-bottom:14px"><div class="panel-head"><h2>First noticed</h2><span class="hint">numbers match the markers on the charts</span></div>
      <div style="display:grid;gap:8px">${marks.map((m, i) => `<div class="row" style="gap:10px"><span class="pill s-${esc(m.level)}">${i + 1}</span>
        <b>${esc(m.title)}</b><span class="hint">${fmtTime(m.ts)} · ${ago(m.ts)}</span></div>`).join("")}</div></div>` : ""}
    <div class="row" style="margin-bottom:12px"><div class="seg">${RANGES.map(([l, h]) => `<button data-h="${h}" class="${h === hours ? "on" : ""}">${l}</button>`).join("")}</div>
      <span class="hint">Dashed lines = ${esc(e.name)}'s usual range (median ± 2 MAD of the last 14 days) · ${r.resolution === "hour" ? "hourly averages" : "every reading"}</span></div>
    <div class="card"><h3>${esc(t("pulse"))} (bpm)</h3><div class="chart"><canvas id="c_hr"></canvas></div>
      <h3>${esc(t("oxygen"))} (%)</h3><div class="chart"><canvas id="c_o2"></canvas></div>
      <h3>${esc(t("temp"))} (°C)</h3><div class="chart"><canvas id="c_t"></canvas></div>
      <h3>Steps per hour</h3><div class="chart"><canvas id="c_s"></canvas></div></div>`;
  el.querySelectorAll(".seg button").forEach((b) => (b.onclick = () => { store.set("nn_range", b.dataset.h); cleanup(); tabTrends(el, e, a, Number(b.dataset.h)); }));
  if (!window.Chart) { el.insertAdjacentHTML("beforeend", '<p class="err">Charts need an internet connection.</p>'); return; }
  const css = getComputedStyle(document.documentElement);
  const brand = css.getPropertyValue("--brand").trim(), muted = css.getPropertyValue("--muted").trim(), line = css.getPropertyValue("--line").trim();
  const xs = r.ts.map((s) => s * 1000);
  const xScale = { type: "linear", min: xs[0], max: xs[xs.length - 1], grid: { color: line }, ticks: { color: muted, maxTicksLimit: 6,
    callback: (v) => new Date(v).toLocaleString("en-IN", hours > 48 ? { day: "numeric", month: "short" } : { hour: "2-digit", minute: "2-digit" }) } };
  const band = (k) => {
    const b = a.baseline?.[k];
    if (!b || b.median == null || !xs.length) return [];
    const mk = (y, label) => ({ label, data: [{ x: xs[0], y }, { x: xs[xs.length - 1], y }], borderColor: muted, borderDash: [6, 6], borderWidth: 1, pointRadius: 0 });
    return [mk(b.median + 2 * b.mad, "usual high"), mk(b.median - 2 * b.mad, "usual low")];
  };
  const markerPlugin = {                                       // vertical line + number at each first-noticed time
    id: "nnMarks",
    afterDatasetsDraw(chart) {
      const { ctx, chartArea: ca, scales: { x } } = chart;
      marks.forEach((m, i) => {
        const px = x.getPixelForValue(m.ts * 1000);
        if (px < ca.left || px > ca.right) return;
        ctx.save(); ctx.strokeStyle = markColour(m.level); ctx.setLineDash([4, 3]); ctx.lineWidth = 1.5;
        ctx.beginPath(); ctx.moveTo(px, ca.top); ctx.lineTo(px, ca.bottom); ctx.stroke();
        ctx.setLineDash([]); ctx.fillStyle = markColour(m.level); ctx.fillRect(px - 8, ca.top, 16, 16);
        ctx.fillStyle = "#fff"; ctx.font = "bold 11px sans-serif"; ctx.textAlign = "center"; ctx.fillText(String(i + 1), px, ca.top + 12);
        ctx.restore();
      });
    },
  };
  const lineChart = (id, k) => charts.push(new Chart($(id), {
    plugins: [markerPlugin],
    type: "line",
    data: { datasets: [{ label: k, data: xs.map((x, i) => ({ x, y: r[k][i] })), borderColor: brand, borderWidth: 2, pointRadius: 0, spanGaps: false }, ...band(k)] },
    options: { animation: false, maintainAspectRatio: false, parsing: false, plugins: { legend: { display: false }, tooltip: { mode: "nearest", intersect: false } },
      scales: { x: xScale, y: { grid: { color: line }, ticks: { color: muted } } } },
  }));
  lineChart("#c_hr", "hr"); lineChart("#c_o2", "spo2"); lineChart("#c_t", "temp");
  const hourly = new Map();
  r.ts.forEach((s, i) => { const h = Math.floor(s / 3600) * 3600000; hourly.set(h, (hourly.get(h) || 0) + (r.steps[i] || 0)); });
  charts.push(new Chart($("#c_s"), {
    type: "bar", plugins: [markerPlugin], data: { datasets: [{ data: [...hourly].map(([x, y]) => ({ x, y })), backgroundColor: brand, barPercentage: 1, categoryPercentage: 1 }] },
    options: { animation: false, maintainAspectRatio: false, parsing: false, plugins: { legend: { display: false } },
      scales: { x: xScale, y: { grid: { color: line }, ticks: { color: muted } } } },
  }));
}

async function tabMap(el, e, hours = 24) {
  const r = await api(`/api/elders/${e.id}/readings?hours=${hours}&raw=1`);
  el.innerHTML = `<div class="row" style="margin-bottom:12px"><div class="seg">${[["24 h", 24], ["3 days", 72], ["7 days", 168]].map(([l, h]) => `<button data-h="${h}" class="${h === hours ? "on" : ""}">${l}</button>`).join("")}</div>
      <span class="hint">Solid = GPS · dashed = estimated without GPS · circle = safe zone</span></div><div id="map"></div>`;
  el.querySelectorAll(".seg button").forEach((b) => (b.onclick = () => { cleanup(); tabMap(el, e, Number(b.dataset.h)); }));
  if (!window.L) { el.insertAdjacentHTML("beforeend", '<p class="err">The map needs an internet connection.</p>'); return; }
  const pts = r.ts.map((ts, i) => ({ ts, lat: r.lat[i], lon: r.lon[i], src: r.pos_src[i] })).filter((p) => p.lat != null && p.lon != null);
  const center = pts.length ? [pts[pts.length - 1].lat, pts[pts.length - 1].lon] : e.home_lat != null ? [e.home_lat, e.home_lon] : [12.9716, 77.5946];
  map = L.map("map").setView(center, 15);
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: "© OpenStreetMap contributors" }).addTo(map);
  const brand = getComputedStyle(document.documentElement).getPropertyValue("--brand").trim();
  if (e.home_lat != null) {
    L.circle([e.home_lat, e.home_lon], { radius: e.radius_m, color: brand, weight: 2, fillOpacity: 0.08 }).addTo(map);
    L.circleMarker([e.home_lat, e.home_lon], { radius: 7, color: brand, fillOpacity: 1 }).addTo(map).bindPopup("Home");
  }
  for (let i = 1; i < pts.length; i++) {
    const p = pts[i - 1], q = pts[i];
    if (q.ts - p.ts > 3 * 3600) continue;                        // don't join across long gaps
    L.polyline([[p.lat, p.lon], [q.lat, q.lon]], { color: brand, weight: 3, opacity: 0.9, dashArray: q.src === "P" ? "6 8" : null }).addTo(map);
  }
  if (pts.length > 1) {
    const b = L.latLngBounds(pts.map((p) => [p.lat, p.lon]));
    if (e.home_lat != null) b.extend([e.home_lat, e.home_lon]);
    map.fitBounds(b.pad(0.15), { maxZoom: 17 });
  }
  if (pts.length) {
    const last = pts[pts.length - 1];
    L.circleMarker([last.lat, last.lon], { radius: 9, color: brand, fillColor: brand, fillOpacity: 1 }).addTo(map)
      .bindPopup(`${esc(e.name)} · ${fmtTime(last.ts)}${last.src === "P" ? " (estimated)" : ""}<br><a href="https://maps.google.com/?q=${last.lat},${last.lon}" target="_blank" rel="noopener">Open in Google Maps</a>`).openPopup();
  }
}

async function tabAlerts(el, e) {
  const list = await api(`/api/elders/${e.id}/alerts`);
  el.innerHTML = `<div class="card">${list.length ? list.map((a) => `<div class="alert-row"><span class="dot ${esc(a.level)}"></span>
      <div><b>${esc(a.title)}</b><div class="hint">${fmtTime(a.ts)} · ${esc(t(a.level))}</div><div>${esc(a.detail || "")}</div>
        ${a.feedback === "mistake" ? `<div class="hint"><b>Cancelled: raised by mistake</b> (${esc(a.acked_by_name || "family")} ${ago(a.acked_at)})</div>`
          : a.acked_at ? `<div class="hint">Seen by ${esc(a.acked_by_name || "family")} ${ago(a.acked_at)}</div>` : ""}
        ${a.feedback === "mistake" ? ""
          : a.feedback ? `<div class="hint">Marked as ${a.feedback === "useful" ? "useful" : "a false alarm"}. The AI uses this</div>`
          : e.role !== "viewer" && a.level !== "sos" ? `<div class="row" style="gap:6px;margin-top:6px"><span class="hint">${esc(t("wasRight"))}</span>
            <button class="btn small ghost" data-fb="${a.id}" data-useful="1">${esc(t("useful"))}</button>
            <button class="btn small ghost" data-fb="${a.id}" data-useful="0">${esc(t("falseAlarm"))}</button></div>` : ""}</div>
      ${!a.acked_at && e.role !== "viewer" ? `<div class="stack" style="gap:6px"><button class="btn small ghost" data-ack="${a.id}">${esc(t("seen"))}</button>
        ${a.level === "sos" || a.level === "red" ? `<button class="btn small ghost" data-mistake="${a.id}">Raised by mistake</button>` : ""}</div>` : "<span></span>"}</div>`).join("")
    : `<p class="empty">${esc(t("noAlerts"))}</p>`}</div>`;
  el.querySelectorAll("[data-ack]").forEach((b) => (b.onclick = async () => { b.disabled = true; await api(`/api/elders/${e.id}/alerts/${b.dataset.ack}/ack`, { method: "POST" }); render(); }));
  el.querySelectorAll("[data-mistake]").forEach((b) => (b.onclick = async () => {
    if (await cancelAlert(e.id, Number(b.dataset.mistake))) { if (alarmFor && alarmFor.id === Number(b.dataset.mistake)) stopAlarm(); render(); }
  }));
  el.querySelectorAll("[data-fb]").forEach((b) => (b.onclick = async () => {
    b.disabled = true;
    await api(`/api/elders/${e.id}/alerts/${b.dataset.fb}/feedback`, { method: "POST", body: { useful: b.dataset.useful === "1" } });
    render();
  }));
}

async function tabFamily(el, e) {
  const canEdit = e.role !== "viewer", owner = e.role === "owner";
  el.innerHTML = `<div class="two">
    <div class="card"><h2>People who can see ${esc(e.name)}</h2>
      ${e.members.map((m) => `<div class="row" style="padding:8px 0;border-bottom:1px solid var(--line)"><span>${esc(m.name)}</span><span class="badge">${esc(m.role)}</span>
        <span class="spacer"></span>${owner && m.role !== "owner" ? `<button class="btn small ghost" data-rm="${m.id}">Remove</button>` : ""}</div>`).join("")}
      ${canEdit ? `<h3 style="margin-top:16px">Invite family</h3><div class="row">
        ${owner ? '<button class="btn small" data-inv="guardian">Invite guardian</button>' : ""}
        <button class="btn small ghost" data-inv="viewer">Invite viewer (read-only)</button></div><div id="inv" style="margin-top:10px"></div>
        <p class="hint">Guardians get alerts and can change settings. Viewers (e.g. family doctor, ASHA worker) can only look.</p>` : ""}
    </div>
    ${canEdit ? `<form class="card" id="f"><h2>Home, safe zone & conditions</h2>${homeFields(e.home_lat, e.home_lon, e.radius_m)}
      <h3>Known conditions</h3>${conditionBoxes(e.conditions)}<p class="err" id="err"></p><button class="btn">Save</button></form>` : ""}
  </div>
  ${owner ? `<div class="card" style="margin-top:14px"><h2>Device</h2>${deviceBox(e, e.device_key)}
      <div class="row" style="margin-top:12px"><button class="btn small ghost" id="rotate">New device key</button></div></div>
    ${benchTwinCard(e)}
    <div class="card" style="margin-top:14px"><h2>Delete profile</h2><p>Deletes ${esc(e.name)}'s profile, all readings and alerts for everyone. This cannot be undone.</p>
      <button class="btn danger" id="del">Delete all data</button></div>` : ""}`;
  el.querySelectorAll("[data-inv]").forEach((b) => (b.onclick = async () => {
    const r = await api(`/api/elders/${e.id}/invites`, { method: "POST", body: { role: b.dataset.inv } });
    $("#inv").innerHTML = `<div class="code" style="font-size:24px;letter-spacing:3px;text-align:center">${esc(r.code)}</div>
      <p class="hint">Share this ${esc(r.role)} code. They create an account, tap “${esc(t("join"))}”, enter it. Valid ${r.expires_days} days, one use.</p>`;
  }));
  el.querySelectorAll("[data-rm]").forEach((b) => (b.onclick = async () => { if (confirm("Remove this person's access?")) { await api(`/api/elders/${e.id}/members/${b.dataset.rm}`, { method: "DELETE" }); render(); } }));
  if ($("#f")) {
    wireHere();
    $("#f").onsubmit = async (ev) => {
      ev.preventDefault();
      try { await api(`/api/elders/${e.id}`, { method: "PATCH", body: readHome(new FormData(ev.target)) }); render(); }
      catch (x) { $("#err").textContent = x.message; }
    };
  }
  if ($("#copyBridge")) $("#copyBridge").onclick = async () => {
    const code = bridgeCode(e);
    try { await navigator.clipboard.writeText(code); $("#copyBridge").textContent = "Copied"; }
    catch { $("#bridgeCode").hidden = false; $("#bridgeCode").value = code; $("#bridgeCode").select(); }
  };
  if ($("#rotate")) $("#rotate").onclick = async () => {
    if (!confirm("The old key stops working. You must re-flash the device with the new key. Continue?")) return;
    await api(`/api/elders/${e.id}/device/rotate-key`, { method: "POST" }); render();
  };
  if ($("#del")) $("#del").onclick = async () => {
    if (prompt(`Type ${e.name} to permanently delete all data`) !== e.name) return;
    await api(`/api/elders/${e.id}`, { method: "DELETE" }); location.hash = "#/";
  };
}

// ------------------------------------------------------------ phone notifications (Web Push)
// Push needs a secure page (https, or localhost on the laptop). Over plain http on the local network the app
// still shows pop-ups, sound and vibration while it is open.
const pushOK = () => "serviceWorker" in navigator && "PushManager" in window && "Notification" in window && window.isSecureContext;
function b64uToBytes(s) {
  const b = atob((s + "=".repeat((4 - (s.length % 4)) % 4)).replace(/-/g, "+").replace(/_/g, "/"));
  return Uint8Array.from(b, (c) => c.charCodeAt(0));
}
async function pushSub() { return pushOK() ? (await navigator.serviceWorker.ready).pushManager.getSubscription() : null; }
async function pushState() {
  if (!pushOK()) return "unsupported";
  if (Notification.permission === "denied") return "blocked";
  return (await pushSub()) ? "on" : "off";
}
async function pushEnable() {
  if (!pushOK()) throw new Error("Phone notifications need the https address of Swasya (or localhost on this computer).");
  if ((await Notification.requestPermission()) !== "granted")
    throw new Error("Notifications are blocked for this site. Allow them in the browser's site settings, then try again.");
  const reg = await navigator.serviceWorker.ready;
  const { key } = await api("/api/push/key");
  let sub = await reg.pushManager.getSubscription();
  try { if (!sub) sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: b64uToBytes(key) }); }
  catch { await sub?.unsubscribe(); sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: b64uToBytes(key) }); }
  await api("/api/push/subscribe", { method: "POST", body: sub.toJSON() });
}
async function pushDisable() {
  const sub = await pushSub();
  if (!sub) return;
  await api("/api/push/unsubscribe", { method: "POST", body: { endpoint: sub.endpoint } }).catch(() => {});
  await sub.unsubscribe();
}

// ------------------------------------------------------------ live alerts (all screens)
let feedSince = Number(store.get("nn_feed", Math.floor(Date.now() / 1000) - 600));
let alarmFor = null;                 // the alert whose alarm is sounding: { id, elder_id, since }

function stopAlarm(note) {
  NNAlarm.stop();
  const div = document.querySelector(".toast");
  if (div && note) {
    div.querySelector(".toast-text").textContent = note;
    div.querySelector(".toast-acts")?.remove();
    setTimeout(() => div.remove(), 6000);
  }
  alarmFor = null;
}

async function cancelAlert(elderId, alertId) {
  if (!confirm("Cancel this alert as raised by mistake? Every family member's alarm stops and the alert is kept in the history as a mistake.")) return false;
  try { await api(`/api/elders/${elderId}/alerts/${alertId}/cancel`, { method: "POST" }); return true; }
  catch (x) { alert(x.message); return false; }
}

function showAlertToast(top) {
  const text = `${top.level === "sos" ? "SOS" : "ALERT"} / ${top.elder_name}: ${top.title}`;
  document.querySelector(".toast")?.remove();
  const div = document.createElement("div");
  div.className = "toast";
  div.innerHTML = `<div class="toast-text"></div><div class="toast-acts">
    <button type="button" data-a="open">Open</button><button type="button" data-a="stop">Stop alarm</button>
    <button type="button" data-a="mistake">Raised by mistake</button></div>`;
  div.querySelector(".toast-text").textContent = text;
  div.querySelector('[data-a="open"]').onclick = () => { stopAlarm(); div.remove(); location.hash = `#/e/${top.elder_id}/overview`; };
  div.querySelector('[data-a="stop"]').onclick = () => { NNAlarm.stop(); div.querySelector('[data-a="stop"]').remove(); };
  div.querySelector('[data-a="mistake"]').onclick = async () => {
    if (await cancelAlert(top.elder_id, top.id)) { stopAlarm("Cancelled: raised by mistake. The family has been told."); render(); }
  };
  document.body.appendChild(div);
  const sound = NNAlarm.play(top.level);
  if (!sound && !NNAlarm.muted()) div.querySelector(".toast-text").textContent += " (tap anywhere once to turn on the alarm sound)";
  alarmFor = { id: top.id, elder_id: top.elder_id, since: Math.floor(Date.now() / 1000) - 5 };
  if (top.level !== "sos") setTimeout(() => { if (document.body.contains(div)) div.remove(); }, 15000);   // SOS stays until handled
}

async function pollFeed() {
  if (!me) return;
  try {
    const items = await api(`/api/feed?since=${feedSince}`);
    if (items.length) {
      feedSince = Math.max(...items.map((i) => i.ts)); store.set("nn_feed", feedSince);
      const top = items[0];
      showAlertToast(top);
      if ("Notification" in window && Notification.permission === "granted" && !(await pushSub())) {
        // no push on this device: the open page shows the notification itself (same tag a push would use)
        const reg = await navigator.serviceWorker?.getRegistration();
        const text = `${top.level === "sos" ? "SOS" : "ALERT"} / ${top.elder_name}: ${top.title}`;
        const opts = { body: "Tap to open Swasya", data: { url: `/#/e/${top.elder_id}/overview`, alert_id: top.id, elder_id: top.elder_id },
                       tag: `nn-${top.id}`, requireInteraction: top.level === "sos",
                       vibrate: top.level === "sos" ? [600, 200, 600, 200, 1200] : [400, 150, 400] };
        reg ? reg.showNotification(text, opts) : new Notification(text, opts);
      }
      if (location.hash.includes(`/e/${top.elder_id}/`) || location.hash === "#/" || !location.hash) render();
    }
    if (alarmFor) {                    // someone else saw it or cancelled it: stop the alarm here too
      const done = (await api(`/api/feed/handled?since=${alarmFor.since}`)).find((h) => h.id === alarmFor.id);
      if (done) stopAlarm(done.cancelled ? "Cancelled: raised by mistake." : "Someone in the family has seen this alert.");
    }
  } catch { /* offline: try again next tick */ }
}

// ------------------------------------------------------------ start
(async () => {
  if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});
  try { me = await api("/api/me"); } catch { me = null; }
  setLang(me?.lang && !store.get("nn_lang", null) ? me.lang : LANG);   // each person's own language
  paintChrome();
  if (!me && !/#\/(login|register)/.test(location.hash)) location.hash = "#/login";
  render();
  setInterval(pollFeed, 5000);   // alerts reach the screen within 5 s of the server seeing them
  navigator.serviceWorker?.addEventListener("message", (ev) => {
    if (ev.data?.nn === "handled" && alarmFor && ev.data.alert_id === alarmFor.id) stopAlarm(ev.data.body);
    else if (ev.data?.nn === "alert") pollFeed();
  });
  if (me && pushOK() && Notification.permission === "granted") pushSub().then((sub) => sub &&
    api("/api/push/subscribe", { method: "POST", body: sub.toJSON() }).catch(() => {}));   // this phone now belongs to this login
})();
