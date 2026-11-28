/* Swasya alarm sound (Web Audio, no sound files).
   Browsers only allow sound after the person has clicked or typed on the page once, so the first
   pointerdown / keydown unlocks it. Used by the app and by the BenchTwin relay window.

     NNAlarm.play("sos")   siren that repeats until NNAlarm.stop() (or 60 s)
     NNAlarm.play("red")   three short beeps, twice
     NNAlarm.play("yellow") one soft beep
     NNAlarm.ready()       true once sound is allowed */
(function () {
  "use strict";
  let ctx = null, timer = null, until = 0;
  const muted = () => { try { return localStorage.getItem("nn_sound") === "off"; } catch { return false; } };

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

  function stop() { clearInterval(timer); timer = null; until = 0; }

  function play(level) {
    if (muted()) return false;
    unlock();
    if (!ctx || ctx.state !== "running") return false;   // not unlocked yet: the caller shows a "turn sound on" hint
    if (level === "sos") {
      stop(); siren(); until = Date.now() + 60000;
      timer = setInterval(() => { if (Date.now() > until) stop(); else siren(); }, 4000);
    } else if (level === "red") {
      beeps(3, 1000, 0.22); setTimeout(() => beeps(3, 1000, 0.22), 900);
    } else {
      beeps(1, 660, 0.12);
    }
    return true;
  }

  window.NNAlarm = {
    play, stop, unlock,
    ready: () => !!ctx && ctx.state === "running" && !muted(),
    setMuted(off) { try { localStorage.setItem("nn_sound", off ? "off" : "on"); } catch { /* private mode */ } if (off) stop(); },
    muted,
  };
})();
