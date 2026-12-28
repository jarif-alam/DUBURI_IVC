/*
 * tab_test.js - "Play a tab's sound" of pc/sender.html with REAL tab capture: another tab plays 1 kHz,
 * the page is hidden behind it (as with YouTube), and the real sketch (see board.js), whose clock
 * runs a little fast or slow, plays it. In the end a message is sent while the tab still plays.
 *   make -C tests && xvfb-run -a node pc/test/tab_test.js
 */
const { chromium } = require("playwright"), path = require("path"), os = require("os"), fs = require("fs"), { spawn } = require("child_process"), { board, parts } = require("./board.js");
let failed = 0; const check = (c, n, x) => { console.log((c ? "PASS " : "FAIL ") + n + (x === undefined ? "" : "  (" + x + ")")); failed += !c; };
const wait = (ms) => new Promise((q) => setTimeout(q, ms));
async function run(clock) {
  /* A Chrome of its own, let go of while the sound plays: an attached Playwright keeps every tab awake. */
  const esp = await board({ MODE: "0", CLOCK: String(clock) }), dir = fs.mkdtempSync(path.join(os.tmpdir(), "tabtest-")), at = 9300 + Math.round(clock * 1000) % 100;
  const chrome = spawn(chromium.executablePath(), ["--user-data-dir=" + dir, "--remote-debugging-port=" + at, "--no-first-run", "--no-sandbox", "--auto-select-tab-capture-source-by-title=TONE",
    "--autoplay-policy=no-user-gesture-required", "about:blank"], { stdio: "ignore", detached: true });
  const attach = async () => { for (let i = 0; ; i++) try { return await chromium.connectOverCDP("http://127.0.0.1:" + at); } catch (e) { if (i > 40) throw e; await wait(200); } };
  const has = (pg, sel, re, ms = 10000) => pg.waitForFunction(([q, r]) => new RegExp(r).test(document.querySelector(q).textContent), [sel, re.source], { timeout: ms });
  let br = await attach(), b = br.contexts()[0]; const n = `ESP32 clock ${((clock - 1) * 100).toFixed(1)} %: `, errs = [], tone = await b.newPage();
  await tone.setContent("<title>TONE</title><script>const a=new AudioContext(),o=a.createOscillator(),g=a.createGain();g.gain.value=.4;o.frequency.value=1000;o.connect(g).connect(a.destination);o.start()</script>");
  let pg = await b.newPage(); pg.on("pageerror", (x) => errs.push(String(x))); await pg.addInitScript(...esp.serial); await pg.goto("file://" + path.resolve(__dirname, "..", "sender.html"));
  await pg.click("#btnConnect"); await pg.waitForFunction(() => !document.querySelector("#muTab").disabled, null, { timeout: 8000 }); await pg.click("#muTab");
  await has(pg, "#muStatus", /other tab/).catch(async () => { throw new Error("capture did not start: " + await pg.textContent("#muStatus")); });
  await tone.bringToFront(); await pg.evaluate(() => { window.ticks = 0; window.seen = document.hidden; setInterval(() => { window.ticks++; window.seen = window.seen || document.hidden; }, 50); });
  await br.close(); await wait(14000);
  const y = esp.hear().slice(-10 * 48000);
  br = await attach(); b = br.contexts()[0]; pg = b.pages().find((q) => /sender\.html/.test(q.url()));
  check(await pg.evaluate(() => window.seen), n + "the page really was hidden", `${await pg.evaluate(() => window.ticks)} timer ticks in 14 s, 280 when awake`);
  const up = []; let jump = 0, top = 0, dry = 0, run = 0;
  for (let i = 1; i < y.length; i++) { const v = y[i] - 40, u = y[i - 1] - 40; if (u < 0 && v >= 0) up.push(i - v / (v - u)); top = Math.max(top, Math.abs(v)); jump = Math.max(jump, Math.abs(v - u)); run = Math.abs(v) < 0.3 ? run + 1 : 0; dry = Math.max(dry, run); }
  const hz = (up.length - 1) * 48000 / (up[up.length - 1] - up[0]);
  check(dry < 10, n + "the sound never stops for a moment in 10 s", `longest quiet ${dry / 48} ms`);
  check(Math.abs(hz / 1000 - 1) < 0.003, n + "right pitch", hz.toFixed(2) + " Hz");
  check(top > 1 && jump < top * 0.15, n + "smooth, no clicks", `top ${top.toFixed(1)}, biggest step ${(jump / top).toFixed(3)}, a clean 1 kHz has 0.131`);
  await pg.bringToFront(); await pg.fill("#msg", "SOS"); await pg.selectOption("#rep", "1"); await pg.click("#btnSend"); await has(pg, "#sendStatus", /Done/); await wait(1500);
  const after = esp.hear().slice(-24000), l = after.reduce((m, v) => Math.max(m, Math.abs(v - 40)), 0);
  check(/text=SOS\n/.test(esp.read("decode", "water")), n + "a message sent while the tab plays arrives"); check(l > 0.7 * top && l < 1.3 * top, n + "and the tab's sound comes back after it", `loudest ${l.toFixed(1)}, before ${top.toFixed(1)}`);
  await pg.click("#muTab"); await has(pg, "#muStatus", /Stopped/); await wait(700); check(await pg.textContent("#muTab") === "Play a tab's sound" && esp.hear().slice(-2400).every((v, i, y) => !i || Math.abs(v - y[i - 1]) < 0.1), n + "stop button: silent");
  check(!errs.length, n + "no script errors", errs.join());
  await br.close(); process.kill(-chrome.pid, "SIGKILL"); esp.stop(); await wait(500); fs.rmSync(dir, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
}
const alone = (clock) => async () => { await run(clock); process.exit(failed ? 1 : 0); };
parts(__filename, { fast: alone(1.002), slow: alone(0.998) }).catch((e) => { console.error(e); process.exit(1); });
