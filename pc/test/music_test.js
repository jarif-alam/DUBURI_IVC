/*
 * music_test.js - pc/music.html against a fake ESP32, then the bytes it sent
 * through the real firmware reader (tests/test_music, built by make -C tests).
 *   make -C tests test_music && node pc/test/music_test.js        SHOTS=/dir saves a screenshot
 */
const { chromium } = require("playwright"), path = require("path"), { spawnSync } = require("child_process");
const ROOT = path.resolve(__dirname, "..", "..");
let failed = 0; const check = (c, n, x) => { console.log((c ? "PASS " : "FAIL ") + n + (c || x === undefined ? "" : "  -> " + JSON.stringify(x))); failed += !c; };

/* two seconds, 44.1 kHz stereo: 1 kHz and 30 Hz in both ears */
function wav(sec) {
  const n = 44100 * sec, b = Buffer.alloc(44 + 4 * n); b.write("RIFF", 0); b.writeUInt32LE(36 + 4 * n, 4); b.write("WAVEfmt ", 8); b.writeUInt32LE(16, 16); b.writeUInt16LE(1, 20);
  b.writeUInt16LE(2, 22); b.writeUInt32LE(44100, 24); b.writeUInt32LE(176400, 28); b.writeUInt16LE(4, 32); b.writeUInt16LE(16, 34); b.write("data", 36); b.writeUInt32LE(4 * n, 40);
  for (let i = 0; i < n; i++) { const v = Math.round(9000 * Math.sin(2 * Math.PI * 1000 * i / 44100) + 9000 * Math.sin(2 * Math.PI * 30 * i / 44100)); b.writeInt16LE(v, 44 + 4 * i); b.writeInt16LE(v, 46 + 4 * i); }
  return b;
}
const FAKE = () => {
  const SLOTS = 32, e = window.esp = { sent: [], hellos: 0, over: 0, lose: 0, mute: false, queue: 0, played: 0 }; let ctl, buf = [];
  const say = (t) => ctl && ctl.enqueue(new TextEncoder().encode(t));
  setInterval(() => { for (let k = 0; k < 3 && e.queue > 0; k++) { e.queue--; e.played++; say("+"); } }, 5);
  const port = {
    async open(o) { e.baud = o.baudRate; port.readable = new ReadableStream({ start(c) { ctl = c; } }); setTimeout(() => say("\x00\xffrst:0x1 (POWERON)++!\n"), 5);
      port.writable = new WritableStream({ write(u) { if (e.dead) throw new Error("gone"); for (const c of u) { e.sent.push(c); buf.push(c); }
        while (buf.length >= 6) { const n = buf[2] === 65 ? 1030 : 6; if (buf.length < n) break; const f = buf.splice(0, n);
          if (f[2] === 83) { e.hellos++; e.queue = 0; if (!e.mute) setTimeout(() => say("\nDUBURI-MUSIC v=1 rate=32000 block=512 slots=32\n"), 3); }
          else if (e.lose > 0) e.lose--; else { e.queue++; if (e.queue > SLOTS) e.over++; } } } }); },
    async close() { e.closed = true; }, addEventListener() {},
  };
  e.unplug = () => { e.dead = true; const c = ctl; ctl = null; port.readable = null; c.error(new Error("lost")); };
  Object.defineProperty(navigator, "serial", { value: { requestPort: async () => port } });
};
(async () => {
  const b = await chromium.launch(), pg = await b.newPage({ viewport: { width: 760, height: 1000 } }), errs = []; pg.on("pageerror", (x) => errs.push(String(x)));
  await pg.addInitScript(FAKE); const url = "file://" + path.join(ROOT, "pc", "music.html"); await pg.goto(url);
  const st = () => pg.textContent("#status"), esp = (k) => pg.evaluate((q) => window.esp[q], k), until = (f, a) => pg.waitForFunction(f, a, { timeout: 8000 });
  await pg.click("#connect"); await until(() => /Board ready/.test(document.querySelector("#status").textContent));
  check(await esp("baud") === 921600, "connects at 921600 baud, ignores the boot message");
  await pg.setInputFiles("#file", [{ name: "one.wav", mimeType: "audio/wav", buffer: wav(2) }, { name: "two.wav", mimeType: "audio/wav", buffer: wav(1) }]);
  await until(() => !document.querySelector("#play").disabled);
  await pg.evaluate(() => { window.esp.sent.length = 0; }); await pg.click("#play");
  await until(() => window.esp.played >= 125);
  const raw = Buffer.from(await pg.evaluate(() => window.esp.sent.slice(0, 125 * 1030)));
  const r = spawnSync(path.join(ROOT, "tests", "test_music"), { input: raw, maxBuffer: 1e8 });
  check(/audio 125 bad 0 stop 0/.test(String(r.stderr)), "the firmware's reader accepts every block", String(r.stderr));
  const x = new Int16Array(r.stdout.buffer.slice(r.stdout.byteOffset, r.stdout.byteOffset + r.stdout.length)).slice(16000, 48000);
  const tone = (f) => { let c = 0, s = 0; x.forEach((v, i) => { c += v * Math.cos(2 * Math.PI * f * i / 32000); s += v * Math.sin(2 * Math.PI * f * i / 32000); }); return 2 * Math.hypot(c, s) / x.length; };
  check(tone(1000) > 22000 && tone(1000) < 32767, "1 kHz arrives at the right pitch, close to full scale", tone(1000));
  check(tone(30) < tone(1000) / 30, "30 Hz bass is taken out", tone(30) / tone(1000));
  await until(() => /two\.wav/.test(document.querySelector("#status").textContent)); check(true, "the next song starts by itself");
  await until(() => document.querySelector("#play").textContent === "Play"); check(true, "stops after the last song");
  check(await esp("over") === 0, "never sends more than the board can hold");
  await pg.click("#list li:first-child button"); await until(() => document.querySelector("#play").textContent === "Pause");
  await pg.evaluate(() => { window.esp.lose = 40; }); await pg.waitForTimeout(2600); const h = await esp("played"); await pg.waitForTimeout(300);
  check(await esp("played") > h || (await pg.textContent("#play")) === "Pause", "blocks lost on the way: it starts afresh by itself");
  await pg.click("#list li:first-child button"); await until(() => document.querySelector("#play").textContent === "Pause"); await pg.waitForTimeout(150); await pg.click("#play"); await pg.waitForTimeout(80);
  const q = await esp("played"); await pg.waitForTimeout(200); check(await esp("played") === q && await esp("queue") === 0, "pause is silent at once");
  if (process.env.SHOTS) await pg.screenshot({ path: path.join(process.env.SHOTS, "music_page.png"), fullPage: true });
  await pg.click("#play"); await pg.waitForTimeout(100); await pg.evaluate(() => window.esp.unplug()); await until(() => /unplugged/.test(document.querySelector("#status").textContent));
  check(await pg.isVisible("#connect"), "unplugging is noticed");
  await pg.goto(url); await pg.evaluate(() => { window.esp.mute = true; }); await pg.click("#connect"); await until(() => /Upload firmware/.test(document.querySelector("#status").textContent)); check(true, "says so when the ESP32 has another firmware");
  const lim = await pg.evaluate(() => { const L = new Function(LIMITER + "; return Limiter;")(), l = new L(0.95), at = (i) => (i > 20000 && i < 30000 ? 2.2 : 0.3) * Math.sin(2 * Math.PI * 1000 * i / 32000);
    let top = 0, soft = 0, step = 0, last = 0; for (let i = 0; i < 90000; i++) { const y = l.next(at(i)); top = Math.max(top, Math.abs(y)); step = Math.max(step, Math.abs(y - last)); last = y; if (i > 200 && i < 19000) soft = Math.max(soft, Math.abs(y - at(i - 160))); } return { top, soft, step }; });
  check(lim.top <= 0.9501 && lim.top > 0.9, "a sound far too loud is turned down, never cut off", lim); check(lim.soft < 1e-3, "a normal sound passes through untouched", lim); check(lim.step < 0.21, "no click where it turns down", lim);
  await pg.setViewportSize({ width: 380, height: 800 }); check(await pg.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "fits a narrow window");
  check(errs.length === 0, "no script errors", errs); await b.close(); console.log(failed ? failed + " FAILED" : "all passed"); process.exit(failed ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
