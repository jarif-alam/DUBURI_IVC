/*
 * sender_test.js - pc/sender.html and firmware/DuburiSender together: the real page, the real sketch
 * (running on this PC, see board.js), and the receiving board's real decoder.
 *   make -C tests && node pc/test/sender_test.js          SHOTS=/dir saves screenshots
 */
const { chromium } = require("playwright"), path = require("path"), { board, parts } = require("./board.js");
const PAGE = "file://" + path.resolve(__dirname, "..", "sender.html"), SHOTS = process.env.SHOTS, FULL = 11.6;
let failed = 0; const check = (c, n, x) => { console.log((c ? "PASS " : "FAIL ") + n + (x === undefined ? "" : "  (" + x + ")")); failed += !c; };
const until = (pg, f, a, ms = 30000) => pg.waitForFunction(f, a, { timeout: ms, polling: 20 });
const has = (pg, sel, re, ms) => until(pg, ([q, r]) => new RegExp(r).test(document.querySelector(q).textContent), [sel, re.source], ms);

/* a song: `sec` seconds, 44.1 kHz stereo, one tone and some 30 Hz bass */
function song(name, sec, hz) {
  const n = Math.round(44100 * sec), b = Buffer.alloc(44 + 4 * n); b.write("RIFF", 0); b.writeUInt32LE(36 + 4 * n, 4); b.write("WAVEfmt ", 8); b.writeUInt32LE(16, 16); b.writeUInt16LE(1, 20);
  b.writeUInt16LE(2, 22); b.writeUInt32LE(44100, 24); b.writeUInt32LE(176400, 28); b.writeUInt16LE(4, 32); b.writeUInt16LE(16, 34); b.write("data", 36); b.writeUInt32LE(4 * n, 40);
  for (let i = 0; i < n; i++) { const v = Math.round(9000 * Math.sin(2 * Math.PI * hz * i / 44100) + 5000 * Math.sin(2 * Math.PI * 30 * i / 44100)); b.writeInt16LE(v, 44 + 4 * i); b.writeInt16LE(v, 46 + 4 * i); }
  return { name, mimeType: "audio/wav", buffer: b };
}
/* loudness (RMS) of y in steps of 10 ms; what is above 12 kHz in it: clicks and hiss */
const rms = (y, from, to) => { let m = 0, p = 0; for (let i = from; i < to; i++) m += y[i]; m /= to - from; for (let i = from; i < to; i++) p += (y[i] - m) ** 2; return Math.sqrt(p / (to - from)); };
const loud = (y) => Array.from({ length: Math.floor(y.length / 480) }, (_, k) => rms(y, 480 * k, 480 * k + 480));
const HP = Array.from({ length: 101 }, (_, k) => { const t = k - 50, w = 0.42 + 0.5 * Math.cos(Math.PI * t / 50.5) + 0.08 * Math.cos(2 * Math.PI * t / 50.5); return w * (t ? -Math.sin(2 * Math.PI * 12000 * t / 48000) / (Math.PI * t) : 0.5); });
const treble = (y) => { const z = new Float32Array(y.length); for (let i = 50; i < y.length - 50; i++) { let v = 0; for (let k = 0; k < 101; k++) v += HP[k] * y[i + k - 50]; z[i] = v; } return z; };
/* hear() takes a little away from high tones: put it back */
const heard = (hz) => { let v = 0; for (let k = 0; k < 48; k++) v += (0.5 - 0.5 * Math.cos(2 * Math.PI * (k + 0.5) / 48)) / 24 * Math.cos(2 * Math.PI * hz * (k - 23.5) / 768000); return v; };
const amp = (y, hz, from, to) => { let c = 0, s = 0; for (let i = from; i < to; i++) { c += y[i] * Math.cos(2 * Math.PI * hz * i / 48000); s += y[i] * Math.sin(2 * Math.PI * hz * i / 48000); } return 2 * Math.hypot(c, s) / (to - from) / heard(hz); };
const db = (v) => 20 * Math.log10(Math.max(v, 1e-9));

async function open(br, env) {
  const b = await board(env), pg = await br.newPage({ viewport: { width: 1366, height: 1000 } }), errs = [];
  pg.on("pageerror", (e) => errs.push(String(e))); pg.on("console", (m) => { if (m.type() === "error") errs.push(m.text()); });
  await pg.addInitScript(...b.serial); await pg.goto(PAGE); await pg.click("#btnConnect"); await has(pg, "#connPill", /Connected · node 1/, 8000);
  await pg.evaluate(() => { document.querySelector("details.log").open = true; });
  return { b, pg, errs, end: async () => { check(!errs.length, "no script errors", errs.join()); await pg.close(); b.stop(); } };
}

async function songs(br) {
  const { b, pg, end } = await open(br, { MODE: "0" });
  check(JSON.stringify(await pg.evaluate(() => window.usb.opened)) === "[921600]", "connects at 921600 baud");
  check(await pg.isHidden("#btnScope"), "no microphone buttons for a board without a receiver");
  await pg.setInputFiles("#muFile", [song("one.wav", 2, 1000), song("two.wav", 1, 1000)]);
  await until(pg, () => !document.querySelector("#muPlay").disabled); await pg.waitForTimeout(500);
  check(b.hear().every((v) => v === 0), "before the first sound D25 is at exactly 0 V");
  await pg.click("#muPlay"); await has(pg, "#muStatus", /two\.wav/); await has(pg, "#muPlay", /Pause/); check(true, "the next song starts by itself");
  if (SHOTS) await pg.screenshot({ path: path.join(SHOTS, "sender_music.png"), fullPage: true });
  await has(pg, "#muPlay", /^Play$/); await pg.waitForTimeout(2600);
  let y = b.hear(), on = loud(y).map((v) => v > 1), at = on.indexOf(true), sec = on.filter(Boolean).length / 100, mid = (at + 100) * 480;
  const v = amp(y, 1000, mid, mid + 19200), low = amp(y, 30, mid, mid + 19200), z = treble(y), step = y.slice(1).reduce((m, x, i) => Math.max(m, Math.abs(x - y[i])), 0);
  check(Math.abs(sec - 3) < 0.05, "both songs were played completely", sec.toFixed(2) + " of 3 s");
  check(v / FULL > 0.85 && v / FULL < 1 && low < v / 100, "right pitch, full signal, bass taken out", `${(v / FULL * 100).toFixed(0)} % of 0.15 V, 30 Hz ${db(low / v).toFixed(0)} dB`);
  check(step / v < 0.145, "smooth, no clicks from start to end", `biggest step ${(step / v).toFixed(3)}, a clean 1 kHz has 0.131`);
  check(y.slice(-4800).every((q) => q === 0), "a second after the last song D25 is back at exactly 0 V");
  const hiss = rms(z, mid, mid + 19200); check(db(hiss / (v / Math.SQRT2)) < -45, "hardly any hiss while it plays (this measures up to 24 kHz)", db(hiss / (v / Math.SQRT2)).toFixed(0) + " dB");

  await pg.setInputFiles("#muFile", [song("three.wav", 6, 500)]); await pg.click("#muList li:nth-child(3) button"); await has(pg, "#muPlay", /Pause/); await has(pg, "#muNow", /0:01/);
  const n0 = b.now(); await pg.click("#muPlay"); await pg.waitForTimeout(400); y = b.hear().slice(n0);
  const last = loud(y).map((q) => q > 0.05).lastIndexOf(true) * 10; check(last < 130, "Pause: silent at once", last + " ms");
  await pg.click("#muPlay"); await has(pg, "#muNow", /0:02/); b.lose(3000); await pg.waitForTimeout(300); b.lose(1500);
  await has(pg, "#muPlay", /^Play$/, 12000); check(true, "bytes lost on the cable: the song still goes on to its end");
  await pg.fill("#cmdInput", "stats"); await pg.check("#logStatus"); await pg.press("#cmdInput", "Enter"); await has(pg, "#logBox", /STATS node=1/); const bad = +/bad=(\d+)/.exec(await pg.textContent("#logBox"))[1];
  check(bad >= 4 && bad < 12, "the board noticed the lost blocks and asked for others", bad);
  await pg.click("#muList li:nth-child(3) button"); await has(pg, "#muNow", /0:01/); await pg.click("#btnDisconnect"); await has(pg, "#connPill", /Not connected/);
  check(/Connect the board/.test(await pg.textContent("#muStatus")) && await pg.isDisabled("#muPlay") && await pg.isDisabled("#muTab"), "Disconnect while a song plays: the music buttons are off");
  await pg.click("#btnConnect"); await has(pg, "#connPill", /Connected · node 1/, 8000); check(!(await pg.isDisabled("#muPlay")), "and it connects again");
  await pg.setViewportSize({ width: 380, height: 800 }); check(await pg.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "fits a narrow window");
  await end();
}

/* a message in the middle of a song */
async function both(br) {
  const { b, pg, end } = await open(br, { MODE: "0" });
  await pg.setInputFiles("#muFile", [song("long.wav", 5, 440)]); await until(pg, () => !document.querySelector("#muPlay").disabled);
  await pg.click("#muPlay"); await has(pg, "#muNow", /0:02/);
  await pg.fill("#msg", "গান"); await pg.selectOption("#rep", "1"); await pg.click("#btnSend"); await has(pg, "#sendStatus", /Done/); const pos = await pg.textContent("#muNow");
  check(/0:0[23]/.test(pos), "the song waits while the message is sent", pos);
  await has(pg, "#muPlay", /^Play$/); await pg.waitForTimeout(100);
  const y = b.hear(), got = b.read("decode", "water"); check(/ok=1 .*text=গান\n/.test(got), "a message sent while a song plays arrives", got.split("\n")[0]);
  let k = 0, low = 0; for (; 2400 * k + 2400 < y.length; k++) if (amp(y, 440, 2400 * k, 2400 * k + 2400) > 6) low++;
  check(Math.abs(low * 0.05 - 5) < 0.11, "nothing of the song is missing", (low * 0.05).toFixed(2) + " of 5 s");
  /* 10 ms steps: near the song, and inside the message (changing from tone to tone always spreads a little) */
  const t = loud(treble(y)).map((v) => db(v / FULL)), near = loud(y).map((l, i) => Math.sqrt(Math.max(0, l * l - amp(y, 440, 480 * i, 480 * i + 480) ** 2 / 2)) < 1);
  const edge = Math.max(...t.filter((_, i) => near[i])), inside = Math.max(...t.filter((_, i) => !near[i]));
  check(edge < -50 && inside < -40, "no click where the song stops, where the tones begin and where the song goes on", `${edge.toFixed(0)} dB, tones ${inside.toFixed(0)} dB; a jump of a fifth of full swing would give -50`);

  await pg.fill("#msg", "x".repeat(20)); await pg.click("#btnSend"); await has(pg, "#txTitle", /Packet 1 of 10/); await pg.waitForTimeout(400);
  const n0 = b.now(); await pg.click("#btnStop"); await has(pg, "#sendStatus", /Stopped at packet 1/); await pg.waitForTimeout(200);
  const q = loud(b.hear().slice(n0)).map((v) => v > 0.05).lastIndexOf(true) * 10; check(q < 150, "Stop ends a message at once", q + " ms");
  await pg.fill("#msg", "ok"); check(/start at 6/.test(await pg.textContent("#seqNote")), "the page knows the next packet number after a stop", await pg.textContent("#seqNote"));
  await pg.click("#btnSend"); await has(pg, "#sendStatus", /Done/); await pg.waitForTimeout(200); check(/text=ok\n/.test(b.read("decode", "water")), "and the next message arrives");
  await end();
}

/* the other modes and the tools */
async function modes(br) {
  const { b, pg, end } = await open(br, { MODE: "1" });
  check(/AIR/.test(await pg.textContent("#modeDesc")), "starts in the remembered mode"); await pg.click("#modeLow"); await has(pg, "#modeDesc", /Board is in LOW/);
  await pg.fill("#msg", "Hey"); await pg.selectOption("#rep", "2"); await pg.click("#btnSend"); await has(pg, "#sendStatus", /Done/); await pg.waitForTimeout(200);
  const got = b.read("decode", "low"); check(/dst=2 ok=1 .*text=Hey\n/.test(got) && /ok=4/.test(got), "LOW: the message arrives, both copies are good", got.trim().split("\n").pop());
  await pg.click("#modeAir"); await has(pg, "#modeDesc", /Board is in AIR/); await pg.fill("#cmdInput", "toggle"); await pg.press("#cmdInput", "Enter"); await has(pg, "#logBox", /SENT twice/); await pg.waitForTimeout(200);
  check((b.read("decode", "air").match(/RX src=1 dst=2 cmd=3 arg=0/g) || []).length === 2, "LED command: sent twice, both arrive");
  const n0 = b.now(); await pg.click("#btnProbe"); await has(pg, "#probeText", /Channel test done/); const y = b.hear().slice(n0);
  let tones = 0; for (let f = 1; f <= 19; f++) for (let i = 0; i + 4800 < y.length; i += 2400) if (amp(y, 500 * f, i, i + 4800) > 0.93 * FULL) { tones++; break; }
  check(tones === 19, "channel test: all 19 tones, equally loud", tones);
  await pg.fill("#cmdInput", "tone 20000 300"); await pg.press("#cmdInput", "Enter"); await has(pg, "#logBox", /TONE 20000 Hz/); await pg.waitForTimeout(700); await pg.fill("#cmdInput", "scope on"); await pg.press("#cmdInput", "Enter"); await has(pg, "#txErr", /only sends/); check(true, "asking for the microphone gives a clear answer");
  await end();
}
const alone = (f) => async () => { const br = await chromium.launch(); await f(br); await br.close(); process.exit(failed ? 1 : 0); };
parts(__filename, { songs: alone(songs), both: alone(both), modes: alone(modes) }).catch((e) => { console.error(e); process.exit(1); });
