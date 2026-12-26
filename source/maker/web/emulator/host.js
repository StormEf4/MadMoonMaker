// The host page's script (play.html; maker/web/editor/README.md, "Test-play"): EmulatorJS for one ROM, given by the
// parent page (the editor's play view, or the player's page) with postMessage, on the same origin.
//
//   parent to host   {type: "rom", bytes: ArrayBuffer, name, live: {address, magic, size} | null}   the game, once
//                    {type: "pause"}, {type: "resume"}, {type: "reset"} (the console's reset), {type: "stop"}
//   host to parent   {type: "ready"}                  loaded: send the ROM
//                    {type: "started"}                the game runs (again, after it stopped and its frames went on)
//                    {type: "live", ...}              about twice a second, once RDRAM is found: emuFrames (the
//                                                     emulator's frames since the game started or was reset; its
//                                                     own count goes on through a reset), and the live block's
//                                                     fields while its magic is there (magic: true, frames, sceneId,
//                                                     room, booted, entrance, makerScene, health, pos [x, y, z]);
//                                                     magic: false and none: true with no live block given
//                    {type: "keys", keys: {id: name}}   the keys as they are, by EmulatorJS's button numbers, its names of
//                                                     them ("space", "up arrow"): as it starts, and at each change
//                    {type: "stopped", reason, message}   reason "frames" (no frame for 3 s while it ran, shown and not
//                                                     paused), "failed" (the core didn't start), or "stop" (asked)
//
// The keys are the maker's own (KEYS), not EmulatorJS's (which walk on T, F, G and H). What a player changes in the
// emulator's own bar, of the keys and the sound, is kept in this browser for the next game; nothing of the game is.
//
// RDRAM is found in the core's memory (EJS_emulator.Module.HEAPU8: no RAM call is exported). The N64's boot code
// (IPL3) copies the ROM from 0x1000 to its entry point (the header's word at 8, 0x80080000), so the ROM's words from
// there are in RDRAM at that address: from 0x100 in, since the game clears its entry stub (the first 0x60 bytes) once
// it has run. The core keeps RDRAM as 32-bit words in its own byte order (the wasm's, little endian). A place in the
// heap where those words are, whose RDRAM then has the next 1 KB of them there too and osMemSize (0x80000318, written by
// the boot code) 4 or 8 MB, is RDRAM's start: never the core's copy of the ROM (its header 0x1100 before the words, in
// the same order). A byte at an address is then heap[base + ((address & 0x1FFFFFFF) ^ 3)].
//
// window.MakerHost is what the tests read: its state, the RDRAM found (base, size), read(address, n) (bytes in the
// N64's order) and find(bytes) (every address in RDRAM where they are).
(function () {
  "use strict";
  const SCRIPTS = ["emulator.js", "nipplejs.js", "shaders.js", "storage.js", "gamepad.js", "GameManager.js",
                   "socket.io.min.js", "compression.js"];  // (the order EmulatorJS's own loader.js loads them in)
  const DATA = new URL("data/", location.href).href;
  const TICK = 500;
  const STALL = 3000;
  const FROM = 0x100;         // (where in the boot code it's looked for: past the entry stub the game clears)
  const CHECKED_WORDS = 256;  // (1 KB of it)
  // The keys, by EmulatorJS's button number: its name of the key, then of the gamepad's button. The left hand walks and
  // acts, the right fights, and the arrows are the C buttons, as the screen draws them; a pad's A acts and its X (left of
  // it, as the N64's B is) swings the sword.
  const KEYS = {
    0: ["space", "BUTTON_1"], 1: ["j", "BUTTON_3"], 3: ["enter", "START"],  // A, B, Start
    10: ["m", "LEFT_TOP_SHOULDER"], 11: ["k", "RIGHT_TOP_SHOULDER"], 12: ["l", "LEFT_BOTTOM_SHOULDER"],  // L, R, Z
    16: ["d", "LEFT_STICK_X:+1"], 17: ["a", "LEFT_STICK_X:-1"], 18: ["s", "LEFT_STICK_Y:+1"], 19: ["w", "LEFT_STICK_Y:-1"],
    20: ["right arrow", "RIGHT_STICK_X:+1"], 21: ["left arrow", "RIGHT_STICK_X:-1"],  // the C buttons
    22: ["down arrow", "RIGHT_STICK_Y:+1"], 23: ["up arrow", "RIGHT_STICK_Y:-1"],
    4: ["numpad 8", "DPAD_UP"], 5: ["numpad 2", "DPAD_DOWN"], 6: ["numpad 4", "DPAD_LEFT"], 7: ["numpad 6", "DPAD_RIGHT"],
    24: ["1"], 25: ["2"], 26: ["3"], 27: ["f"], 28: [""], 29: [""],  // a moment saved, gone back to, its slot; faster
  };
  const KEPT = "maker-play";  // (this browser's: {keys: {id: [key, pad]} (the changed ones), volume, muted})

  const host = {
    state: "waiting",   // waiting, loading, running, stopped
    name: null,
    rdram: null,        // {base, size}: where RDRAM starts in the core's heap, and how big it is
    live: null,         // {address, magic, size} or null: the live block, as the parent said
    last: null,         // the last "live" message
    emuFrames: 0,
    looks: 0,           // how many times RDRAM was looked for
    error: null,
    read,
    find,
  };
  window.MakerHost = host;

  const toParent = window.parent !== window ? window.parent : null;
  const post = (msg) => {
    if (toParent) toParent.postMessage(msg, location.origin);
  };

  let rom = null;       // the ROM's start (its header, and the boot code to look for)
  let emu = null;
  let timer = 0;
  let lastFrame = -1;
  let frame0 = 0;  // (the emulator's count at the last reset)
  let lastChange = 0;
  let stopped = false;
  let nextLook = 0;

  function loadScript(file) {
    return new Promise((resolve, reject) => {
      const s = document.createElement("script");
      s.src = DATA + "src/" + file;
      s.onload = resolve;
      s.onerror = () => reject(new Error("the emulator's " + file + " didn't load"));
      document.head.appendChild(s);
    });
  }

  function loadStyle(file) {
    return new Promise((resolve, reject) => {
      const l = document.createElement("link");
      l.rel = "stylesheet";
      l.href = DATA + file;
      l.onload = resolve;
      l.onerror = () => reject(new Error("the emulator's " + file + " didn't load"));
      document.head.appendChild(l);
    });
  }

  const be32 = (b, at) => ((b[at] << 24) | (b[at + 1] << 16) | (b[at + 2] << 8) | b[at + 3]) >>> 0;

  function heap() {
    return emu && emu.Module && emu.Module.HEAPU8 ? emu.Module.HEAPU8 : null;  // (a new view once the heap grows)
  }

  // RDRAM in the heap: {base, size} or null (not yet: the boot code hasn't been copied)
  function findRdram() {
    const h = heap();
    if (!h || !rom) return null;
    const at = (be32(rom, 8) & 0x1FFFFFFF) + FROM;
    const words = new Uint32Array(CHECKED_WORDS);
    for (let k = 0; k < CHECKED_WORDS; k++) words[k] = be32(rom, 0x1000 + FROM + 4 * k);
    const h32 = new Uint32Array(h.buffer, h.byteOffset, h.byteLength >>> 2);
    const header = (0x1000 + FROM) >>> 2;
    for (let i = h32.indexOf(words[0]); i >= 0; i = h32.indexOf(words[0], i + 1)) {
      const base = i * 4 - at;
      if (base < 0 || (i >= header && h32[i - header] === 0x80371240)) continue;  // (the core's copy of the ROM)
      const size = h32[(base + 0x318) >>> 2];  // osMemSize
      if ((size !== 0x400000 && size !== 0x800000) || base + size > h.byteLength) continue;
      let k = 1;
      while (k < CHECKED_WORDS && h32[i + k] === words[k]) k++;
      if (k === CHECKED_WORDS) return { base, size };
    }
    return null;
  }

  // n bytes of RDRAM from an address (0x80000000 and on: KSEG0), in the N64's order
  function read(address, n) {
    const h = heap();
    const r = host.rdram;
    if (!h || !r) return null;
    const a = address & 0x1FFFFFFF;
    if (a + n > r.size) return null;
    const out = new Uint8Array(n);
    for (let i = 0; i < n; i++) out[i] = h[r.base + ((a + i) ^ 3)];
    return out;
  }

  // Every address in RDRAM where these bytes are (in the N64's order)
  function find(bytes) {
    const h = heap();
    const r = host.rdram;
    if (!h || !r || !bytes.length) return [];
    const b = Uint8Array.from(bytes);
    const found = [];
    for (let a = 0; a + b.length <= r.size; a++) {
      if (h[r.base + (a ^ 3)] !== b[0]) continue;
      let k = 1;
      while (k < b.length && h[r.base + ((a + k) ^ 3)] === b[k]) k++;
      if (k === b.length) found.push((0x80000000 + a) >>> 0);
    }
    return found;
  }

  const s8 = (v) => (v << 24) >> 24;
  const s16 = (v) => (v << 16) >> 16;

  // The live block (maker/FINISH.md, part 1: ModMakerLive, 0x18 bytes) while its magic is there, else null
  function readLive() {
    const L = host.live;
    if (!L) return null;
    const b = read(L.address >>> 0, Math.max(0x18, L.size || 0));
    if (!b || be32(b, 0) !== L.magic >>> 0) return null;
    const u16 = (at) => (b[at] << 8) | b[at + 1];
    return { frames: be32(b, 4), sceneId: s16(u16(8)), room: s8(b[0x0A]), booted: b[0x0B], entrance: u16(0x0C),
             makerScene: b[0x0E], health: b[0x0F], pos: [s16(u16(0x10)), s16(u16(0x12)), s16(u16(0x14))] };
  }

  function stop(reason, message) {
    if (stopped) return;
    stopped = true;
    host.state = "stopped";
    post({ type: "stopped", reason, message: message || "" });
  }

  function tick() {
    if (!emu) return;
    if (emu.failedToStart) {
      const t = emu.textElem && emu.textElem.innerText;
      stop("failed", t || host.error || "the emulator didn't start");
      clearInterval(timer);
      return;
    }
    if (!emu.started || !emu.gameManager) return;
    let f;
    try {
      f = emu.gameManager.getFrameNum();
    } catch (e) {
      stop("failed", "the core stopped: " + (e.message || e));
      clearInterval(timer);
      return;
    }
    const now = performance.now();
    host.emuFrames = f - frame0;
    if (f !== lastFrame || emu.paused || document.hidden) {
      if (f !== lastFrame && stopped && host.state === "stopped" && !host.ended) {
        stopped = false;  // (its frames went on: after a reset, say)
        host.state = "running";
        post({ type: "started" });
      }
      lastFrame = f;
      lastChange = now;
    } else if (now - lastChange > STALL) {
      stop("frames", "no frame for " + STALL / 1000 + " seconds" + (host.error ? ": " + host.error : ""));
    }
    if (!host.rdram && now >= nextLook) {
      host.rdram = findRdram();
      host.looks++;
      nextLook = now + (host.looks < 4 ? 0 : 2000);  // (a look costs a moment: after a few, one each 2 s)
    }
    if (!host.rdram) return;
    const live = readLive();
    const msg = live ? Object.assign({ type: "live", magic: true, emuFrames: host.emuFrames }, live) :
      { type: "live", magic: false, none: !host.live, emuFrames: host.emuFrames };
    host.last = msg;
    post(msg);
  }

  const kept = () => {
    try {
      return JSON.parse(localStorage.getItem(KEPT)) || {};
    } catch (e) {
      return {};
    }
  };

  // EmulatorJS's table of the keys (its defaultControllers), a player's four of them, the first with keys
  function controllers() {
    const mine = {};
    for (const [id, [value, value2]] of Object.entries(KEYS)) mine[id] = value2 ? { value, value2 } : { value };
    return { 0: mine, 1: {}, 2: {}, 3: {} };
  }

  // The keys and the sound as the player left them, put back; from then on each change is kept and said to the parent
  function takeKeys() {
    const nameOf = (v) => (typeof v === "number" ? emu.keyMap[v] || "" : v || "");
    const say = () => post({ type: "keys", keys: Object.fromEntries(Object.entries(emu.controls[0]).map(([id, c]) =>
      [id, nameOf(c.value)])) });
    const was = kept();
    for (const [id, [value, value2]] of Object.entries(was.keys || {})) {
      if (KEYS[id]) emu.controls[0][id] = value2 ? { value, value2 } : { value };
    }
    emu.setupKeys();
    emu.checkGamepadInputs();
    if (typeof was.volume === "number") {
      emu.volume = was.volume;
      emu.muted = !!was.muted;
      emu.setVolume(emu.muted ? 0 : emu.volume);
    }
    emu.saveSettings = () => {
      const keys = {};
      for (const [id, [value, value2]] of Object.entries(KEYS)) {
        const c = emu.controls[0][id] || {};
        const now = [nameOf(c.value), c.value2];
        if (now[0] !== value || now[1] !== value2) keys[id] = now;
      }
      try {
        localStorage.setItem(KEPT, JSON.stringify({ keys, volume: emu.volume, muted: emu.muted }));
      } catch (e) {
        // (a browser that keeps nothing: the keys are as they are for this game)
      }
      say();
    };
    say();
  }

  async function start(bytes, name, live) {
    if (host.state !== "waiting") return;
    host.state = "loading";
    const data = new Uint8Array(bytes);
    rom = data.slice(0, 0x1000 + FROM + 4 * CHECKED_WORDS);
    host.name = String(name || "game").replace(/[^\w\-. ]+/g, "").replace(/\.(z64|n64|v64|bps)$/i, "") || "game";
    host.live = live && typeof live.address === "number" ? { address: live.address >>> 0, magic: live.magic >>> 0,
                                                             size: live.size | 0 } : null;
    try {
      for (const s of SCRIPTS) await loadScript(s);
      await loadStyle("emulator.css");
    } catch (e) {
      host.error = e.message;
      stop("failed", e.message);
      return;
    }
    const wait = document.getElementById("wait");
    if (wait) wait.remove();
    const config = {
      gameUrl: new File([data], host.name + ".z64"),
      dataPath: DATA,
      system: "n64",
      gameName: host.name,
      startOnLoad: true,
      disableDatabases: true,     // (nothing kept: no saves, no cache in the browser)
      disableLocalStorage: true,  // (nor its settings: takeKeys keeps the keys and the sound)
      defaultControllers: controllers(),
      color: "#2f8f88",
      backgroundColor: "#000000",
      buttonOpts: { exitEmulation: false, cacheManager: false, netplay: false },
      shaders: Object.assign({}, window.EJS_SHADERS),
    };
    try {
      emu = new window.EmulatorJS("#game", config);
    } catch (e) {
      host.error = e.message;
      stop("failed", "the emulator didn't start: " + e.message);
      return;
    }
    window.EJS_emulator = emu;
    emu.on("start", () => {
      host.state = "running";
      lastChange = performance.now();
      try {
        takeKeys();
      } catch (e) {
        host.error = "the keys: " + e.message;  // (the game goes on with the emulator's)
      }
      hear();
      post({ type: "started" });
    });
    timer = setInterval(tick, TICK);
  }

  // The core asks for the screen to stay awake without waiting for the answer, so a "no" (a headless browser, or a
  // frame that may not ask) would be an error of the page's: its answer is taken here, yes or no
  const wake = navigator.wakeLock;
  if (wake && typeof wake.request === "function") {
    const request = wake.request.bind(wake);
    try {
      wake.request = (type) => request(type).catch(() => null);
    } catch (e) {
      // (kept as it is)
    }
  }

  // EmulatorJS hears the keys on its own element, once that's been clicked: it's given them whenever this page has them,
  // so a game that has just started, or a click beside it, needs no click on the game first
  const hear = () => {
    const at = document.activeElement;
    if (emu && emu.started && (!at || at === document.body)) emu.elements.parent.focus({ preventScroll: true });
  };
  window.addEventListener("focus", () => setTimeout(hear, 0));
  for (const type of ["keydown", "keyup"]) {
    document.addEventListener(type, (e) => {
      if (!emu || !emu.started || (e.target !== document.body && e.target !== document.documentElement)) return;
      hear();
      emu.keyChange(e);
    });
  }

  window.addEventListener("error", (e) => {
    host.error = String(e.message || e.error || "an error");
  });

  window.addEventListener("message", (e) => {
    if (e.origin !== location.origin || e.source !== toParent || !e.data || typeof e.data !== "object") return;
    const m = e.data;
    if (m.type === "rom" && m.bytes) start(m.bytes, m.name, m.live);
    else if (!emu) return;
    else if (m.type === "pause") emu.pause();
    else if (m.type === "resume") emu.play();
    else if (m.type === "reset") {
      if (emu.gameManager) {
        emu.gameManager.restart();
        frame0 = emu.gameManager.getFrameNum();
        host.emuFrames = 0;
      }
      emu.play();
      lastChange = performance.now();
    } else if (m.type === "stop") {
      host.ended = true;
      emu.pause();
      clearInterval(timer);
      stop("stop", "");
    }
  });

  post({ type: "ready" });
})();
