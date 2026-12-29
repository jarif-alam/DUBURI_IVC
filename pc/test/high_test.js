/*
 * high_test.js - the two 10 kHz+ pages (pc/make_high.py) end to end: the real sender page, the real
 * DuburiSender sketch (see board.js), its sound with room echo and hiss into the real receiver page.
 *   make -C tests && python3 pc/make_high.py && node pc/test/high_test.js          SHOTS=/dir saves screenshots
 */
const { chromium } = require("playwright"), path = require("path"), fs = require("fs"), os = require("os"), { board, parts } = require("./board.js");
const PC = path.resolve(__dirname, ".."), S = "sender_HIGH.html", R = "receiver_HIGH.html", SHOTS = process.env.SHOTS;
const src = fs.readFileSync(path.join(PC, R), "utf8"), AM = new Function(src.slice(src.indexOf("var AMCore"), src.indexOf("if (typeof module")) + "return AMCore;")();
let failed = 0; const check0 = (who) => (c, n, x) => check(c, who + ": " + n, x), check = (c, n, x) => { console.log((c ? "PASS " : "FAIL ") + n + (x === undefined ? "" : "  (" + x + ")")); failed += !c; };
const has = (pg, sel, re, ms = 30000) => pg.waitForFunction(([q, r]) => new RegExp(r).test(document.querySelector(q).textContent), [sel, re.source], { timeout: ms, polling: 20 });
let seed = 5; const rnd = () => (seed = (seed * 1103515245 + 12345) & 0x7fffffff) / 0x7fffffff, gauss = () => Math.sqrt(-2 * Math.log(rnd() + 1e-12)) * Math.cos(6.2831853 * rnd());

/* what D25 does -> what a microphone gives: echoes that die away in 0.35 s, and hiss; noise 0.1 = a tenth of the tone */
function mic(y, noise, echo) {
  const taps = echo ? Array.from({ length: 40 }, () => { const t = 0.002 + 0.2 * rnd(); return [Math.round(48000 * t), echo * gauss() * Math.exp(-6.9 * t / 0.35)]; }) : [], out = new Float32Array(y.length);
  for (let i = 1; i < y.length; i++) { let v = (y[i] - 40) / 23.2; if (y[i] < 20) v = 0; for (const [d, g] of taps) if (i > d && y[i - d] > 20) v += g * (y[i - d] - 40) / 23.2; out[i] = 0.25 * (v + noise * gauss()); }
  return out;
}
function decode(x, mode) {
  const rx = new AM.Rx(48000, mode), t = new AM.TextRx(), msgs = [], q = []; const pad = new Float32Array(24000).map(() => 0.001 * gauss());
  const all = [pad]; for (let i = 0; i < x.length; i += 4800) all.push(x.subarray(i, i + 4800)); all.push(pad);
  for (const a of all) { rx.process(Array.from(a, (v) => 2048 + 2047 * v)); let r; while ((r = rx.pop())) { q.push(r.q_db); const o = t.feed(r.pkt, r.q_db, rx.n / 48); if (o !== -1) msgs.push(...o); } }
  return { text: msgs.map((m) => Buffer.from(m.data).toString() + (m.ok ? "" : " (broken)")).join("|"), ok: rx.stats.packets_ok, bad: rx.stats.crc_fail, q: q.reduce((a, b) => a + b, 0) / Math.max(1, q.length) };
}
/* hear() in board.js takes a little away from high tones: this much is left */
const left = (hz) => { let v = 0; for (let k = 0; k < 48; k++) v += (0.5 - 0.5 * Math.cos(2 * Math.PI * (k + 0.5) / 48)) / 24 * Math.cos(2 * Math.PI * hz * (k - 23.5) / 768000); return v; };
/* level between two frequencies, by a sum of Goertzel filters 10 Hz wide */
function level(y, f0, f1, from, n = 4800) { let e = 0; for (let f = f0; f <= f1; f += 10) { const c = 2 * Math.cos(2 * Math.PI * f / 48000); let a = 0, b = 0; for (let i = 0; i < n; i++) { const w = 0.5 - 0.5 * Math.cos(2 * Math.PI * i / n), s = w * y[from + i] + c * a - b; b = a; a = s; } e += a * a + b * b - c * a * b; } return 10 * Math.log10(e); }
function wav(file, x) {
  const b = Buffer.alloc(44 + 2 * x.length); b.write("RIFF", 0); b.writeUInt32LE(36 + 2 * x.length, 4); b.write("WAVEfmt ", 8); b.writeUInt32LE(16, 16); b.writeUInt16LE(1, 20); b.writeUInt16LE(1, 22);
  b.writeUInt32LE(48000, 24); b.writeUInt32LE(96000, 28); b.writeUInt16LE(2, 32); b.writeUInt16LE(16, 34); b.write("data", 36); b.writeUInt32LE(2 * x.length, 40); x.forEach((v, i) => b.writeInt16LE(Math.round(Math.max(-1, Math.min(1, v)) * 32767), 44 + 2 * i)); fs.writeFileSync(file, b);
}
async function open(br, env) {
  const b = await board(env), pg = await br.newPage({ viewport: { width: 1366, height: 1000 } }), errs = [];
  pg.on("pageerror", (e) => errs.push(String(e))); pg.on("console", (m) => { if (m.type() === "error") errs.push(m.text()); });
  await pg.addInitScript(...b.serial); await pg.goto("file://" + path.join(PC, S)); await pg.click("#btnConnect"); await has(pg, "#connPill", /Connected · node 1/, 8000);
  return { b, pg, end: async () => { check(!errs.length, "no script errors", errs.join()); await pg.close(); b.stop(); } };
}

/* sender page -> sketch -> echo and hiss -> receiver page */
async function whole(mode) {
  const say = check0(mode.toUpperCase()), NAME = mode.toUpperCase(), high = mode === "high", from = high ? 15000 : 10000, to = high ? 17100 : 14500;
  { const check = say, br = await chromium.launch(), { b, pg, end } = await open(br, { MODE: "2" }), text = "Hi ড";    /* the board itself is in LOW: that must not matter */
  check(/AIR/.test(await pg.textContent("#modeDesc")) && await pg.locator(".segbtn").count() === 3 && await pg.locator("#modeLow").count() === 0, "starts in AIR, whatever mode the board is in; no LOW button");
  if (high) { await pg.click("#modeHigh"); await has(pg, "#modeDesc", /HIGH/); }
  await pg.fill("#msg", text); await pg.click("#btnSend"); await has(pg, "#txTitle", /Packet 2 of/); if (SHOTS) await pg.screenshot({ path: path.join(SHOTS, mode + "_sender.png"), fullPage: true });
  const plan = parseFloat((await pg.textContent("#airBig")).slice(2)); await has(pg, "#sendStatus", /Done/, 90000); const took = +/, ([\d.]+) s/.exec(await pg.textContent("#sendStatus"))[1];
  check(Math.abs(took - plan) < 1.5, "takes as long as the page said, rests of the heat guard included", took + " s, planned " + plan); await pg.waitForTimeout(200);
  const y = b.hear(), n = Math.ceil(Buffer.byteLength(text) / 2) * 2, clean = decode(mic(y, 0.01), mode); check(clean.text === text && clean.ok === n && !clean.bad, "every packet arrives, both copies, as one message", `${clean.ok} of ${n}, q ${clean.q.toFixed(1)} dB`);
  const on = y.findIndex((v) => Math.abs(v - 40) > 15 && v > 20), at = on + 96000, hi = level(y, from, to, at, 9600), lo = level(y, 100, from - 500, at, 9600);
  check(hi - lo > 38, `nothing below ${(from - 500) / 1000} kHz: only high tones`, `${(hi - lo).toFixed(0)} dB weaker`);
  let peak = 0; for (let i = at; i < at + 48000; i++) peak = Math.max(peak, Math.abs(y[i] - 40)); peak /= left(high ? 15500 : 12000); check(peak > 0.65 * 23.2 && peak < 1.05 * 23.2, "loud", `${(peak / 23.2 * 100).toFixed(0)} % of 0.30 V`);
  await end(); await br.close();

  const f = path.join(os.tmpdir(), "duburi_" + mode + "_mic.wav"), x = mic(y, 0.12, 0.35), pad = new Float32Array(48000 * 1.5).map(() => 0.03 * gauss()), all = new Float32Array(pad.length * 2 + x.length); all.set(pad); all.set(x, pad.length); all.set(pad, pad.length + x.length); wav(f, all);
  const b2 = await chromium.launch({ args: ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", `--use-file-for-fake-audio-capture=${f}%noloop`, "--autoplay-policy=no-user-gesture-required"] }), c = await b2.newContext({ permissions: ["microphone"], viewport: { width: 1366, height: 1000 } }), r = await c.newPage(), errs = [];
  r.on("pageerror", (e) => errs.push(String(e))); await r.goto("file://" + path.join(PC, R)); if (SHOTS) await r.screenshot({ path: path.join(SHOTS, mode + "_receiver_start.png") });
  check(await r.isHidden("#btnConnect") && await r.isVisible("#micHow") && await r.isHidden("#specCard"), "receiver: says where the microphone goes, offers nothing that cannot work");
  await r.click("#btnAudio"); await has(r, "#listenChip", /listening|receiving/); if (high) await r.click("#modeHigh"); await r.click("#btnScope");
  await has(r, "#msgList", new RegExp(text), (all.length / 48000 + 10) * 1000).catch(() => {}); check((await r.textContent("#msgList")).includes(text) && /complete/.test(await r.textContent("#msgList")), "receiver page: the message, through echo and hiss", (await r.textContent("#cOk")) + " OK, " + (await r.textContent("#cBad")) + " damaged");
  check(await r.locator("#micPick option").count() > 0 && (high ? /15\.04–15\.96 kHz/ : /10\.25–14\.275 kHz/).test(await r.textContent("#pktSub")), "receiver: lists the microphones and shows the band"); if (SHOTS) await r.screenshot({ path: path.join(SHOTS, mode + "_receiver.png"), fullPage: true });
  const other = await r.evaluate(() => [...document.querySelectorAll("#micPick option")].map((o) => o.value)); await r.click("#modeWater"); await has(r, "#modeDesc", /is in WATER/); await r.selectOption("#micPick", other[other.length - 1]); await r.waitForTimeout(800);
  check(await r.evaluate(() => conn.state === "audio" && conn.mode === "water"), "receiver: another microphone keeps the mode"); await r.setViewportSize({ width: 380, height: 800 }); check(await r.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "receiver: fits a narrow window");
  check(!errs.length, "receiver: no script errors", errs.join()); await b2.close(); }
}

/* fast mode, a song, Stop */
async function music() {
  const br = await chromium.launch(), { b, pg, end } = await open(br, { MODE: "0" }); await pg.click("#modeWater"); await has(pg, "#modeDesc", /WATER/);
  const w = new Float32Array(48000 * 6).map((_, i) => 0.5 * Math.sin(2 * Math.PI * 440 * i / 48000)), f = path.join(os.tmpdir(), "duburi_high_song.wav"); wav(f, w);
  await pg.setInputFiles("#muFile", f); await pg.waitForFunction(() => !document.querySelector("#muPlay").disabled); await pg.click("#muPlay"); await has(pg, "#muNow", /0:02/);
  await pg.fill("#msg", "SOS 7"); await pg.click("#btnSend"); await has(pg, "#sendStatus", /Done/); const pos = await pg.textContent("#muNow"); check(/0:0[23]/.test(pos), "a song waits while the message is sent", pos);
  await has(pg, "#muPlay", /^Play$/); await pg.waitForTimeout(200); let y = b.hear(), d = decode(mic(y, 0.01), "water"); check(d.text === "SOS 7" && d.ok === 6, "WATER: a message sent while a song plays arrives", `${d.ok} of 6, q ${d.q.toFixed(1)} dB`);
  let s = 0; for (let i = 0; i + 2400 < y.length; i += 2400) { let c = 0, z = 0; for (let k = 0; k < 2400; k++) { const v = y[i + k] - 40; c += v * Math.cos(2 * Math.PI * 440 * k / 48000); z += v * Math.sin(2 * Math.PI * 440 * k / 48000); } if (Math.hypot(c, z) / 1200 > 8) s += 0.05; }
  check(Math.abs(s - 6) < 0.2, "and the song goes on where it stopped", s.toFixed(2) + " of 6 s");
  await pg.fill("#msg", "x".repeat(20)); await pg.click("#btnSend"); await has(pg, "#txTitle", /Packet 1 of 10/); await pg.waitForTimeout(400); let from = b.now(); await pg.click("#btnStop"); await has(pg, "#sendStatus", /Stopped at packet 1/); await pg.waitForTimeout(300);
  y = b.hear().slice(from); let last = 0; for (let i = 1; i < y.length; i++) if (Math.abs(y[i] - y[i - 1]) > 1) last = i; check(last / 48 < 200, "Stop: silent at once", (last / 48).toFixed(0) + " ms");
  await pg.fill("#msg", "ok"); await pg.click("#btnSend"); await has(pg, "#sendStatus", /Done/); await pg.waitForTimeout(200); check(/ok$/.test(decode(mic(b.hear(), 0.01), "water").text), "the next message after a stop arrives"); await end(); await br.close();
}

async function long() {
  const br = await chromium.launch(), { b, pg, end } = await open(br, { MODE: "0" }); await pg.click("#modeWater"); await has(pg, "#modeDesc", /is in WATER/);
  await pg.fill("#msg", "Heat guard test"); await pg.click("#btnSend"); await has(pg, "#heat", /resting/, 40000); check(true, "a long message: the exciter gets its rest"); await has(pg, "#sendStatus", /Done/, 60000); await pg.waitForTimeout(200);
  check(/Heat guard test$/.test(decode(mic(b.hear(), 0.01), "water").text), "and it arrives completely"); await end(); await br.close();
}

/* the tools */
async function tools() {
  const br = await chromium.launch(), { b, pg, end } = await open(br, { MODE: "0" }); let y; await pg.waitForTimeout(300); let from = b.now(); await pg.click("#btnSweep"); await pg.waitForTimeout(500); await has(pg, "#logBox", /SWEEP tone 23 = 14275 Hz/, 60000); await pg.waitForTimeout(900); y = b.hear().slice(from);
  let tones = 0, low = 99; for (let k = 0; k < 24; k++) { const hz = 10250 + 175 * k; let best = 0; for (let i = 0; i + 4800 < y.length; i += 2400) { let c = 0, z = 0; for (let j = 0; j < 4800; j++) { c += y[i + j] * Math.cos(2 * Math.PI * hz * j / 48000); z += y[i + j] * Math.sin(2 * Math.PI * hz * j / 48000); } best = Math.max(best, Math.hypot(c, z) / 2400 / left(hz)); } tones += best > 0.75 * 23.2; low = Math.min(low, best); }
  check(tones === 24, "sweep: all 24 high tones, about equally loud", `the weakest ${(low / 23.2 * 100).toFixed(0)} %`); await pg.click("#btnTone"); await has(pg, "#logBox", /TONE 12000 Hz/); check(true, "tone test at 12 kHz");
  await pg.evaluate(() => { document.querySelector("details.log").open = true; }); await pg.fill("#cmdInput", "toggle"); await pg.press("#cmdInput", "Enter"); await has(pg, "#txErr", /low tones/); check(true, "commands that would play low tones are refused");
  await pg.setViewportSize({ width: 380, height: 800 }); check(await pg.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "sender: fits a narrow window"); await end(); await br.close();
}

/* a clock that is off, a weak signal, a cable that loses bytes, and no board at all */
async function hard() {
  const br = await chromium.launch(), { b, pg, end } = await open(br, { MODE: "1", CLOCK: "1.001" });
  await pg.fill("#msg", "Test"); await pg.click("#btnSend"); await has(pg, "#sendStatus", /Done/, 60000); await pg.waitForTimeout(200); const y = b.hear(); let d = decode(mic(y, 0.01), "air"); check(d.text === "Test" && d.ok === 4, "ESP32 clock 0.1 % fast: still fine", `q ${d.q.toFixed(1)} dB`);
  await pg.click("#modeHigh"); await has(pg, "#modeDesc", /HIGH/); const n0 = b.now(); await pg.click("#btnSend"); await has(pg, "#sendStatus", /Done/, 60000); await pg.waitForTimeout(200); const z = b.hear().slice(n0); d = decode(mic(z, 0.01), "high"); check(d.text === "Test" && d.ok === 4, "HIGH: ESP32 clock 0.1 % fast: still fine", `q ${d.q.toFixed(1)} dB`);
  for (const [m, w] of [["air", y], ["high", z]]) { const row = [1, 2, 3, 4, 6].map((n) => { let ok = 0; for (let k = 0; k < 3; k++) ok += decode(mic(w, n, 0.35), m).ok; return [ok, `noise ${n}x: ${ok} of 12`]; }); check(row[0][0] === 12, `${m.toUpperCase()}: with echo, and noise as loud as the tones`, row.map((v) => v[1]).join(", ")); }
  await pg.click("#modeWater"); await has(pg, "#modeDesc", /WATER/); await pg.fill("#msg", "Lossy"); await pg.selectOption("#rep", "3"); await pg.click("#btnSend"); await has(pg, "#txTitle", /Packet 1 of 3/); b.lose(1500); await has(pg, "#sendStatus", /Done/, 60000); await pg.waitForTimeout(200);
  check(/Lossy$/.test(decode(mic(b.hear(), 0.01), "water").text), "bytes lost on the cable: the repeats save the message"); await end();
  const p = await br.newPage(); await p.goto("file://" + path.join(PC, S)); await p.click("#btnAudio"); await has(p, "#connPill", /Computer audio/); await p.fill("#msg", "PC"); await p.click("#btnSend"); await has(p, "#sendStatus", /Done/);
  const a = await p.evaluate(() => conn.link.board.sent.map((v) => [Array.from(v), conn.link.board.fs])); const rx = new AM.Rx(a[0][1], "air"); rx.process(Array.from({ length: 24000 }, () => 2048 + gauss())); rx.process(a[0][0].map((v) => 2048 + 1500 * v + gauss())); rx.process(Array.from({ length: 9600 }, () => 2048 + gauss()));
  const r = rx.pop(); check(r && r.pkt.cmd === 80 && r.pkt.arg === 67, "this computer's speaker instead of a board: high tones too");
  await p.click("#btnDisconnect"); await p.evaluate(() => { document.querySelector("#demoToggle").click(); }); await has(p, "#connPill", /Demo board/); await p.close(); await br.close(); check(true, "demo works");
}
const alone = (f) => async () => { await f(); process.exit(failed ? 1 : 0); };
parts(__filename, { air: alone(() => whole("air")), high: alone(() => whole("high")), music: alone(music), long: alone(long), tools: alone(tools), hard: alone(hard) }).catch((e) => { console.error(e); process.exit(1); });
