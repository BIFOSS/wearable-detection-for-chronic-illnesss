/* Swasya alarm sound (Web Audio, no sound files).
   Browsers only allow sound after the person has clicked or typed on the page once, so the first
   pointerdown / keydown unlocks it. Used by the app and by the BenchTwin relay window.

     NNAlarm.play("sos")   siren that repeats until NNAlarm.stop() (or 60 s)
     NNAlarm.play("red")   three short beeps, twice
     NNAlarm.play("yellow") one soft beep
     NNAlarm.ready()       true once sound is allowed
   Phones also vibrate (Android: iPhones do not support web vibration). Sound and vibration can each be
   turned off on the Account page (stored on this device only). */
(function () {
  "use strict";
  let ctx = null, timer = null, until = 0;
  const pref = (k) => { try { return localStorage.getItem(k) !== "off"; } catch { return true; } };
  const muted = () => !pref("nn_sound");
  const buzzOn = () => pref("nn_vibrate") && "vibrate" in navigator;     // Android; iPhones have no web vibration
  const PATTERN = { sos: [600, 200, 600, 200, 600, 200, 1200], red: [400, 150, 400, 150, 400], yellow: [200] };
  function vibrate(level) { if (buzzOn()) try { navigator.vibrate(PATTERN[level] || PATTERN.red); } catch { /* not allowed yet */ } }

  function unlock() {
    try {
      ctx = ctx || new (window.AudioContext || window.webkitAudioContext)();
      if (ctx.state === "suspended") ctx.resume();
    } catch { /* no audio on this device */ }
  }
  ["pointerdown", "keydown", "touchstart"].forEach((ev) => window.addEventListener(ev, unlock, { capture: true, passive: true }));

  function tone(freq, start, dur, vol, type) {
    const o = ctx.createOscillator(), g = ctx.createGain();
    o.type = type || "square";
    o.frequency.setValueAtTime(freq, start);
    g.gain.setValueAtTime(0.0001, start);
    g.gain.exponentialRampToValueAtTime(vol, start + 0.01);
    g.gain.setValueAtTime(vol, start + dur - 0.03);
    g.gain.exponentialRampToValueAtTime(0.0001, start + dur);
    o.connect(g); g.connect(ctx.destination);
    o.start(start); o.stop(start + dur + 0.02);
  }

  function siren() {                          // 3 s of two-tone siren
    const t = ctx.currentTime + 0.05;
    for (let i = 0; i < 6; i++) { tone(960, t + i * 0.5, 0.25, 0.25); tone(720, t + i * 0.5 + 0.25, 0.25, 0.25); }
  }
  function beeps(n, freq, vol) {
    const t = ctx.currentTime + 0.05;
    for (let i = 0; i < n; i++) tone(freq, t + i * 0.22, 0.14, vol);
  }

  function stop() { clearInterval(timer); timer = null; until = 0; try { navigator.vibrate?.(0); } catch { /* */ } }

  // Sound and vibration for one alert. Returns true if the sound played (false = muted or not unlocked yet).
  function play(level) {
    vibrate(level);
    if (muted()) { if (level === "sos") repeat(level, false); return false; }
    unlock();
    const sound = !!ctx && ctx.state === "running";      // not unlocked yet: the caller shows a "tap to turn on" hint
    if (level === "sos") { if (sound) siren(); repeat(level, sound); }
    else if (sound && level === "red") { beeps(3, 1000, 0.22); setTimeout(() => beeps(3, 1000, 0.22), 900); }
    else if (sound) beeps(1, 660, 0.12);
    return sound;
  }
  function repeat(level, sound) {                        // an SOS keeps going for 60 s or until stopped
    clearInterval(timer); until = Date.now() + 60000;
    timer = setInterval(() => { if (Date.now() > until) stop(); else { vibrate(level); if (sound && !muted()) siren(); } }, 4000);
  }

  window.NNAlarm = {
    play, stop, unlock, muted,
    playing: () => !!timer,
    ready: () => !!ctx && ctx.state === "running" && !muted(),
    setMuted(off) { try { localStorage.setItem("nn_sound", off ? "off" : "on"); } catch { /* private mode */ } if (off) stop(); },
    vibrates: buzzOn,
    canVibrate: () => "vibrate" in navigator,
    setVibrate(on) { try { localStorage.setItem("nn_vibrate", on ? "on" : "off"); } catch { /* private mode */ } if (!on) try { navigator.vibrate?.(0); } catch { /* */ } },
  };
})();
