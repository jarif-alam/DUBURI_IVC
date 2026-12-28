/*
 * music_tab_test.js - "Play a tab's sound" of pc/music.html with REAL tab capture:
 * another tab plays 1 kHz, the music page is hidden behind it (as with YouTube), and a
 * fake ESP32 whose clock runs a little fast or slow eats the blocks in real time.
 *   make -C tests test_music && xvfb-run -a node pc/test/music_tab_test.js
 */
const { chromium } = require("playwright"), path = require("path"), os = require("os"), fs = require("fs"), { spawn, spawnSync } = require("child_process");
const ROOT = path.resolve(__dirname, "..", "..");
let failed = 0; const check = (c, n, x) => { console.log((c ? "PASS " : "FAIL ") + n + (x === undefined ? "" : "  (" + x + ")")); failed += !c; };
const FAKE = (speed) => {
  const e = window.esp = { sent: [], queue: 0, played: 0, dry: 0, low: 99, over: 0, t0: 0 }; let ctl, buf = [];
  const say = (t) => ctl.enqueue(new TextEncoder().encode(t));
  const w = new Worker(URL.createObjectURL(new Blob(["setInterval(() => postMessage(0), 4)"])));      /* a worker's clock keeps running in a hidden tab */
  w.onmessage = () => { if (!e.t0) return; const due = (performance.now() - e.t0) / 16 * speed;
    while (e.played + e.dry < due) { if (e.queue > 0) { e.queue--; e.played++; say("+"); if (e.played > 60) e.low = Math.min(e.low, e.queue); } else e.dry++; } };
  const port = { async open() { port.readable = new ReadableStream({ start(c) { ctl = c; } });
      port.writable = new WritableStream({ write(u) { for (const c of u) buf.push(c);
        while (buf.length >= 6) { const n = buf[2] === 65 ? 1030 : 6; if (buf.length < n) break; const f = buf.splice(0, n);
          if (f[2] === 83) { e.queue = 0; e.t0 = 0; e.played = e.dry = 0; e.sent = []; setTimeout(() => say("\nDUBURI-MUSIC v=1 rate=32000 block=512 slots=32\n"), 3); }
          else { e.sent.push(...f); if (++e.queue > 32) e.over++; if (!e.t0) e.t0 = performance.now() + 40; } } } }); }, async close() {}, addEventListener() {} };
  Object.defineProperty(navigator, "serial", { value: { requestPort: async () => port } });
};
async function run(speed) {
  /* A Chrome of its own, let go of while the sound plays: an attached Playwright keeps every tab awake. */
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "tabtest-")), at = 9300 + Math.round(speed * 1000) % 100, exe = chromium.executablePath();
  const chrome = spawn(exe, ["--user-data-dir=" + dir, "--remote-debugging-port=" + at, "--no-first-run", "--no-sandbox", "--auto-select-tab-capture-source-by-title=TONE",
    "--autoplay-policy=no-user-gesture-required", "about:blank"], { stdio: "ignore", detached: true });
  const attach = async () => { for (let i = 0; ; i++) try { return await chromium.connectOverCDP("http://127.0.0.1:" + at); } catch (e) { if (i > 40) throw e; await new Promise((q) => setTimeout(q, 200)); } };
  let br = await attach(), b = br.contexts()[0];
  const errs = [], tone = await b.newPage();
  await tone.setContent("<title>TONE</title><script>const a=new AudioContext(),o=a.createOscillator(),g=a.createGain();g.gain.value=.4;o.frequency.value=1000;o.connect(g).connect(a.destination);o.start()</script>");
  let pg = await b.newPage(); pg.on("pageerror", (x) => errs.push(String(x))); await pg.addInitScript(FAKE, speed); await pg.goto("file://" + path.join(ROOT, "pc", "music.html"));
  await pg.click("#connect"); await pg.waitForFunction(() => !document.querySelector("#tab").disabled, null, { timeout: 5000 }); await pg.click("#tab");
  await pg.waitForFunction(() => /other tab/.test(document.querySelector("#status").textContent), null, { timeout: 10000 }).catch(async () => { throw new Error("capture did not start: " + await pg.textContent("#status")); });
  await tone.bringToFront(); await pg.evaluate(() => { window.ticks = 0; window.seen = document.hidden; setInterval(() => { window.ticks++; window.seen = window.seen || document.hidden; }, 50); });
  await br.close(); await new Promise((q) => setTimeout(q, 14000));
  br = await attach(); b = br.contexts()[0]; pg = b.pages().find((q) => /music\.html/.test(q.url())); const hid = await pg.evaluate(() => window.seen);
  const ticks = await pg.evaluate(() => window.ticks);
  const e = await pg.evaluate(() => ({ ...window.esp, sent: undefined, })), raw = Buffer.from(await pg.evaluate(() => window.esp.sent));
  const r = spawnSync(path.join(ROOT, "tests", "test_music"), { input: raw, maxBuffer: 1e8 }), all = new Int16Array(r.stdout.buffer.slice(r.stdout.byteOffset, r.stdout.byteOffset + r.stdout.length));
  const x = all.slice(3 * 32000, 12 * 32000), n = `ESP32 clock ${((speed - 1) * 100).toFixed(1)} %: `;
  check(e.played > 780 && !errs.length, n + "sound keeps coming", e.played + " blocks" + errs);
  check(hid, n + "and the page really was hidden", `${ticks} timer ticks in 14 s, 280 when awake`);
  check(e.dry === 0 && e.over === 0, n + "never runs dry or overflows", `dry ${e.dry}, fewest waiting ${e.low}`);
  let up = [], jump = 0, top = 0; for (let i = 1; i < x.length; i++) { if (x[i - 1] < 0 && x[i] >= 0) up.push(i - x[i] / (x[i] - x[i - 1])); top = Math.max(top, Math.abs(x[i])); }
  for (let i = 1; i < x.length; i++) jump = Math.max(jump, Math.abs(x[i] - x[i - 1]));
  const hz = (up.length - 1) * 32000 / (up[up.length - 1] - up[0]);
  check(Math.abs(hz / 1000 - 1) < 0.006, n + "right pitch", hz.toFixed(2) + " Hz");
  check(top > 500 && jump < top * 0.21, n + "smooth, no clicks", `top ${top}, biggest step ${(jump / top).toFixed(3)}, a clean 1 kHz has 0.196`);
  await pg.bringToFront(); await pg.click("#tab"); await pg.waitForFunction(() => /Stopped/.test(document.querySelector("#status").textContent)); check(await pg.textContent("#tab") === "Play a tab's sound", n + "stop button");
  await br.close(); process.kill(-chrome.pid, "SIGKILL"); await new Promise((q) => setTimeout(q, 500)); fs.rmSync(dir, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
}
Promise.all([run(1.002), run(0.998)]).then(() => { console.log(failed ? failed + " FAILED" : "all passed"); process.exit(failed ? 1 : 0); }, (e) => { console.error(String(e)); process.exit(1); });
