#!/usr/bin/env python3
"""Makes the two HIGH pages out of sender.html and receiver.html:

    sender_HIGH.html     receiver_HIGH.html

Same packets, code and pages, but every tone is above 10 kHz:
    AIR, WATER   10.25 ... 14.275 kHz, 175 Hz apart (40 and 20 ms per tone)
    HIGH         15.04 ... 15.96 kHz, 40 Hz apart, 40 ms per tone, and its mirror image, see below
No new firmware: DuburiSender has no such mode, but it plays any sound the PC sends (music), so the sender
page builds the sound of a packet itself (HighLink below). The receiver page listens with a microphone on
the computer; DuburiModem on an ESP32 cannot hear these bands.

The board takes 32 000 samples per second, so 16 kHz is the end. From 14.3 kHz on its filter gets weaker and
lets the mirror image through: a tone f also comes out at 32 kHz - f. AIR and WATER stay below that. HIGH uses
it: tone and image are both above 15 kHz, and the receiver adds up the two.

Never edit the two pages. Edit sender.html / receiver.html / this file, then run:  python3 pc/make_high.py
"""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
F0, DF, H0, HDF = 10250, 175, 15040, 40          # AIR and WATER; HIGH
BAND = "10 kHz+"
SENDER, RECEIVER = "sender_HIGH.html", "receiver_HIGH.html"


def change(text, pairs):
    """Every old text must be there exactly as often as said (once), so that nothing is missed silently."""
    for old, new, *times in pairs:
        n, want = text.count(old), times[0] if times else 1
        assert n == want, f"{n} times instead of {want}: {old[:90]!r}"
        text = text.replace(old, new)
    return text


def common(text, role):
    text = change(text, [
        (f"<title>DUBURI {role}</title>", f"<title>HIGH · DUBURI {role} {BAND}</title>"),
        ('<div class="title">DUBURI Acoustic Modem</div>', f'<div class="title">DUBURI Acoustic Modem <span class="high">{BAND}</span></div>'),
        # another colour, so that the two kinds of page cannot be confused
        ("--accent: #0a7c76; --accent-ink: #ffffff; --accent-soft: #dff1ef;", "--accent: #7a2fc0; --accent-ink: #ffffff; --accent-soft: #f0e5fb;"),
        ("--accent: #2bb5ab; --accent-ink: #062321; --accent-soft: #123532;", "--accent: #c08cff; --accent-ink: #1e0a33; --accent-soft: #2f1b48;"),
        ("/* ===== COMMON CSS END ===== */", ".high { background: var(--accent); color: var(--accent-ink); border-radius: 6px; padding: 2px 8px; font-size: 13px; margin-left: 4px; white-space: nowrap; }\n/* ===== COMMON CSS END ===== */"),
        # the band
        ("const toneHz = (k) => 3000 + 250 * k;", f"""const BANDS = {{ air: [{F0}, {DF}], water: [{F0}, {DF}], high: [{H0}, {HDF}] }};
  /* HIGH: the 24 tones are only 40 Hz apart. In this order two tones that follow each other are at least
   * 80 Hz apart, so that the echo of one does not disturb the next. */
  const place = (k, df) => (df < 100 ? [0, 2, 4, 1, 5, 3][k % NSETS] + NSETS * Math.floor(k / NSETS) : k);
  const toneHz = (k, mode) => {{ const [f0, df] = BANDS[mode]; return f0 + df * place(k, df); }};"""),
        ('air: { name: "air", slot: 0.040, win: 0.032 },', 'air: { name: "air", slot: 0.040, win: 0.032 },\n    high: { name: "high", slot: 0.040, win: 0.032 },'),
        ("this.coef[k] = 2 * Math.cos(2 * Math.PI * toneHz(k) / fs);", """{
        this.coef[k] = 2 * Math.cos(2 * Math.PI * toneHz(k, this.mode) / fs);
        this.image[k] = 2 * Math.cos(2 * Math.PI * (32000 - toneHz(k, this.mode)) / fs);
      }"""),
        ("      this.coef = new Float64Array(NTONES);\n", "      this.coef = new Float64Array(NTONES);\n      this.image = new Float64Array(NTONES);       /* HIGH: the board plays every tone f at 32 kHz - f too */\n"),
        ("""        const c = this.coef[tones[t]];
        let s1 = 0, s2 = 0;
        for (let i = 0; i < W; i++) { const s0 = xw[i] + c * s1 - s2; s2 = s1; s1 = s0; }
        E[t] = s1 * s1 + s2 * s2 - c * s1 * s2 + 1e-3;
""", """        E[t] = 1e-3;
        for (const c of this.mode === "high" ? [this.coef[tones[t]], this.image[tones[t]]] : [this.coef[tones[t]]]) {
          let s1 = 0, s2 = 0;
          for (let i = 0; i < W; i++) { const s0 = xw[i] + c * s1 - s2; s2 = s1; s1 = s0; }
          E[t] += s1 * s1 + s2 * s2 - c * s1 * s2;
        }
"""),
        ("function renderPacket(tones, fs, slotS, amp) {", "function renderPacket(tones, fs, slotS, amp, mode) {"),
        ("ph += 2 * Math.PI * toneHz(tones[k]) / fs;", "ph += 2 * Math.PI * toneHz(tones[k], mode) / fs;"),
        ("    toneHz, crc16,", "    toneHz, place, crc16,"),
        ("AMCore.renderPacket(tones, this.fs, slot, this.amp)", "AMCore.renderPacket(tones, this.fs, slot, this.amp, this.mode)"),
        ("this._tone(AMCore.toneHz(k), 300)", "this._tone(AMCore.toneHz(k, this.mode), 300)"),
        ("SWEEP tone ${kk} = ${AMCore.toneHz(kk)} Hz", "SWEEP tone ${kk} = ${AMCore.toneHz(kk, this.mode)} Hz"),
        ("  toneHz: (k) => AM.f0 + AM.df * k,", "  toneHz: (k) => AM.f0 + AM.df * AMCore.place(k, AM.df),"),
        ("  f0: 3000, df: 250,\n", f"  f0: {F0}, df: {DF},\n"),
        ('if (m !== "air" && m !== "water") { this.out(`ERR usage: mode air|water (now', 'if (!AM.MODES[m]) { this.out(`ERR usage: mode air|water|high (now'),
        ("this.emit(`ERR usage: mode air|water (now", "this.emit(`ERR usage: mode air|water|high (now"),
        ('duty: 0.75, burst_s: 10.0, f0: 3000, df: 250, label: "AIR", what: "room: speaker → microphone"', f'duty: 0.50, burst_s: 8.0, f0: {F0}, df: {DF}, label: "AIR", what: "10–14 kHz, slow and safest, in a room or a pool"'),
        ('f0: 3000, df: 250, label: "WATER", what: "pool: speaker box → hydrophone"', f'f0: {F0}, df: {DF}, label: "WATER", what: "10–14 kHz, twice as fast, needs a stronger signal"'),
        ("Tones 3000..8750 Hz", f"Tones above 10 kHz"),
        ("     LOW needs an ESP32 with firmware 2.1+; the in-page boards (demo, computer\n     audio) only know AIR and WATER and answer \"mode low\" with ERR. */", "     This page has no LOW mode: it works above 10 kHz only. */"),
        ('low: "ERR LOW mode needs an ESP32 board (firmware 2.1 or newer)", test: "ERR the channel test (probe / spectrum) needs an ESP32 board (firmware 2.1 or newer)"',
         'low: "ERR this page works above 10 kHz only, it has no LOW mode", test: "ERR no channel test here: use Sweep on the sender and the live tone bars on the receiver"'),
        ("AIR <small>room</small>", "AIR <small>10–14 kHz, safest</small>"),
        ("WATER <small>pool</small>", "WATER <small>10–14 kHz, fast</small>"),
        ("Both boards must be in the same mode.", "Sender and receiver must be in the same mode, and both must be 10 kHz+ pages."),
        # every tone fades in and out by itself: without that, each change of tone ticks audibly far below 10 kHz
        ("      if (i < fade) g *= i / fade;\n      if (i > n - fade) g *= (n - i) / fade;\n",
         "      const u = i - k * slotS * fs, e = Math.min(u, slotS * fs - u);\n      if (e < fade) g *= 0.5 - 0.5 * Math.cos(Math.PI * Math.max(0, e) / fade);\n"),
        ("sine, one tone per slot, with a\n   * 3 ms fade at the very start and end (no clicks). */", "sine, one tone per slot, each\n   * with a soft start and end of 3 ms (no clicks). */"),
    ])
    for pattern, new in ((r'\n    <button class="segbtn" id="modeLow".*', '\n    <button class="segbtn" id="modeHigh" data-mode="high" disabled title="Only tones above 15 kHz, 40 ms each. Hardest to hear for people, and weakest: most exciters and microphones get weak up there.">HIGH <small>above 15 kHz</small></button>'),
                         (r'\n    low: \{ slot_ms.*', f'\n    high: {{ slot_ms: 40, pkt_ms: 2560, duty: 0.50, burst_s: 8.0, f0: {H0}, df: {HDF}, label: "HIGH", what: "only above 15 kHz, slow; the weakest of the three" }},'),
                         (r'data-mode="low"\] ', 'data-mode="high"] ')):
        text, n = re.subn(pattern, lambda _: new, text)
        assert n == 1, pattern
    return text


HIGH_LINK = """
/* =================== The high band, with the ordinary DuburiSender ===================
   The sketch knows no tones above 8.75 kHz, but it plays any sound: music. So this page builds the
   sound of the packets, sends it like music, and tells the rest of the page what the sketch would
   have said (TXMSG, TXPKT, HEAT-GUARD, TXDONE). Pauses are part of the sound, and so exactly right. */
const job = () => (conn.link && conn.link.job) || null;          /* tones being played, or null */
class HighLink extends SerialLink {
  constructor(onLine, onClose, opts) {
    super((l) => this._heard(l), onClose, opts);
    this.say = (l) => queueMicrotask(() => onLine(l));           /* like a real board: the answer comes after the question */
    this.board = {}; this.mode = "air"; this.job = null;
    this.seq = Math.floor(Math.random() * 16);
    this.heat = 0; this.heatT = performance.now();               /* the exciter's rest, see heatPlan() */
    this.freeAt = 0;                                             /* until then a receiver may still wait for the end of a packet that was stopped */
  }
  _heard(line) {
    if (!/^INFO\\b/.test(line)) { this.say(line); return; }
    this.board = parseLine(line).f; this.info();
  }
  info() {
    const b = this.board, m = AM.MODES[this.mode];
    this.say(`INFO node=${b.node} peer=${b.peer} fw=${b.fw} mode=${this.mode} text_max=${AM.TEXT_MAX} slot_ms=${m.slot_ms} pkt_ms=${m.pkt_ms} duty=${m.duty.toFixed(2)} burst_s=${m.burst_s.toFixed(1)} f0=${m.f0} df=${m.df} rx=0 music=${b.music === "1" ? 1 : 0}`);
  }
  send(line) {
    const w = line.trim().split(/\\s+/), c = w[0];
    if (c === "!" && this.job) this._stop();
    else if (["", "!", "info", "music", "stats"].includes(c)) return super.send(line);
    else if (this.job) { /* busy, like the board */ }
    else if (c === "mode") { if (AM.MODES[w[1]]) this.mode = w[1]; else this.say(`ERR usage: mode air|water|high (now ${this.mode})`); this.info(); }
    else if (c === "msg") this._text(+this.board.peer, 2, Array.from(utf8(line.trim().slice(4))));
    else if (c === "msghex") this._text(+w[1], +w[2], hexToBytes(w[3] || ""));
    else if (c === "sweep") this._sweep();
    else if (["on", "off", "toggle", "ping", "send", "probe"].includes(c)) this.say(`ERR "${c}" would play low tones: not in this page`);
    else return super.send(line);
    return Promise.resolve();
  }
  /* ---- what to play: a list of { n samples, line to say when it begins, tones } ---- */
  _plan() {
    const m = AM.MODES[this.mode], now = performance.now(), items = [];
    let heat = Math.max(0, this.heat - (now - this.heatT) / 1000 * m.duty);
    const add = (sec, line, tones) => {
      heat = tones ? heat + sec * (1 - m.duty) : Math.max(0, heat - sec * m.duty);
      items.push({ n: Math.round(sec * RATE), line, tones, heat });
    };
    add(Math.max(0.3, (this.freeAt - now) / 1000));              /* meanwhile the board's store fills up */
    return { items, quiet: add, sound: (sec, line, tones) => {
      const need = heat + (sec - m.burst_s) * (1 - m.duty);
      if (need > 0) add(need / m.duty, `HEAT-GUARD wait ${Math.ceil(need / m.duty * 1000)} ms`);
      add(sec, line, tones);
    } };
  }
  _text(dst, rep, bytes) {
    if (this.board.music !== "1") { this.say("ERR the high band needs firmware/DuburiSender on this board"); return; }
    if (bytes.length < 1 || bytes.length > AM.TEXT_MAX) { this.say(`ERR message must be 1..${AM.TEXT_MAX} bytes (got ${bytes.length})`); return; }
    if (bytes.some((b) => !b)) { this.say("ERR message may not contain byte 00"); return; }
    if (!(dst >= 1 && dst <= 15) || !(rep >= 1 && rep <= 3)) { this.say("ERR usage: msghex <dst 1..15> <repeats 1..3> <hex>"); return; }
    const pk = textPackets(bytes, dst, +this.board.node, this.seq), n = pk.length, p = this._plan();
    pk.forEach((q, i) => {
      const tones = amTones(q.frame), data = hex2(q.b0) + (q.nb === 2 ? hex2(q.b1) : "");
      for (let k = 1; k <= rep; k++) {
        p.sound(AM.MODES[this.mode].pkt_ms / 1000, `TXPKT i=${i + 1} n=${n} try=${k} seq=${q.seq} flags=${q.flags.toString(16).toUpperCase()} data=${data} tones=${tones.join(",")}`, tones);
        p.items[p.items.length - 1].seq = q.seq; p.items[p.items.length - 1].i = i + 1;
        if (i < n - 1 || k < rep) p.quiet(AM.GAP_S);
      }
    });
    this.say(`TXMSG dst=${dst} len=${bytes.length} n=${n} rep=${rep}`);
    this._play(p.items, n);
  }
  _sweep() {
    if (this.board.music !== "1") { this.say("ERR the high band needs firmware/DuburiSender on this board"); return; }
    const p = this._plan();
    for (let k = 0; k < AM.NTONES; k++) { p.sound(0.3, `SWEEP tone ${k} = ${AM.toneHz(k)} Hz`, [k]); p.quiet(0.15); }
    this.say(`SWEEP: high band, each tone 300 ms. Watch the live tone bars on the receiver.`);
    this._play(p.items, 0);
  }
  /* ---- playing it ---- */
  _play(items, n) {
    let at = 0;
    for (const it of items) { it.at = at; at += it.n; }
    songs.pos = songPos(); store.clear(true);                    /* a song goes on from here afterwards */
    this.job = { items, n, end: at, i: 0, k: 0, sent: 0, said: 0, t0: performance.now() };
    this.guard = setInterval(() => {
      if (performance.now() - store.last < 1500) return;         /* blocks or an answer got lost on the cable */
      if (this.job.sent >= this.job.end) this._over(); else { this._drop(); store.asked = 0; store.clear(); this.say("ERR the board stopped taking the sound. Check the USB cable and send again."); }
    }, 200);
  }
  pump() {
    const j = this.job;
    while (store.room > 0 && j.sent < j.end) {
      const s = new Int16Array(BLOCK);
      for (let a = 0; a < BLOCK && j.i < j.items.length;) {
        const it = j.items[j.i], m = Math.min(BLOCK - a, it.n - j.k);
        if (it.tones) {
          if (!it.x) it.x = AMCore.renderPacket(it.tones, RATE, it.n / it.tones.length / RATE, 1, this.mode);
          for (let i = 0; i < m; i++) s[a + i] = Math.round(32767 * it.x[j.k + i]);
        }
        a += m; j.k += m;
        if (j.k >= it.n) { it.x = null; j.i++; j.k = 0; }
      }
      j.sent += BLOCK; store.send(s);
    }
    const played = this._played();
    for (; j.said < j.items.length && j.items[j.said].at <= played; j.said++) {
      const it = j.items[j.said];
      if (it.seq !== undefined) this.seq = (it.seq + 1) & 15;    /* this number is used up, even if Stop comes now */
      if (it.line) this.say(it.line);
      if (this.job !== j) return;
    }
    if (j.sent >= j.end && !store.waiting) this._over();
  }
  _played() { return this.job.sent - store.waiting * BLOCK; }
  _drop() {                                                      /* the end, one way or another */
    const j = this.job, it = j.items[Math.max(0, Math.min(j.said, j.items.length) - 1)];
    clearInterval(this.guard); this.job = null;
    this.heat = it.heat; this.heatT = performance.now();
    return it;
  }
  _over() {
    const j = this.job; this._drop();
    if (j.n) this.say(`TXDONE n=${j.n} ms=${Math.round(performance.now() - j.t0)}`); else musicResume();
  }
  _stop() {
    const j = this.job, played = this._played(), it = this._drop(), last = j.items.slice(0, j.said).reverse().find((q) => q.i);
    if (it.tones) this.freeAt = performance.now() + (it.at + it.n - played) / RATE * 1000 + 1000 * AM.GAP_S;
    store.clear();                                               /* silent at once */
    if (j.n) this.say(`TXABORT i=${last ? last.i : 1} n=${j.n}`); else musicResume();
  }
  async reset() { if (this.job) this._stop(); store.asked = 0; await super.reset(); }
  async _cleanup() { if (this.job) this._drop(); await super._cleanup(); }
}
"""


def sender(text):
    return change(common(text, "Sender"), [
        ("Sender · type text, the board plays it as tones · or play music", "Sender · text as tones above 10 kHz · firmware: DuburiSender, unchanged"),
        ("open <b>receiver.html</b> and press <b>Use this computer's microphone</b>", f"open <b>{RECEIVER}</b> and press <b>Listen with the microphone</b>"),
        ("new SerialLink((l) => this._line(l)", "new HighLink((l) => this._line(l)"),
        ('<button class="btn" id="btnTone" disabled title="Plays 5000 Hz for half a second">Tone test (5 kHz)</button>', '<button class="btn" id="btnTone" disabled title="Plays one tone for half a second: 12 kHz, in HIGH mode 15.5 kHz">Tone test</button>'),
        ('conn.send("tone 5000 500")', 'conn.send(conn.mode === "high" ? "tone 15500 500" : "tone 12000 500")'),
        ('<button class="btn" id="btnProbe" disabled', '<button class="btn" id="btnProbe" hidden disabled'),
        ("(about 20 s). Watch the tone bars on the receiver.", "(about 20 s). On the receiver page press Show live tone bars."),
        ("Is DuburiSender (or DuburiModem 2) on it?", "Is firmware/DuburiSender on it?"),
        ("It is exactly what the board will build.", "It is exactly what will be played."),
        ("USB serial 921600 baud (DuburiSender) or 115200 (DuburiModem) · protocol: docs/SERIAL_PROTOCOL.md", "tones above 10 kHz · board: firmware/DuburiSender · made by pc/make_high.py"),
        # the picture of the tones: by frequency, not by number (HIGH mixes the two)
        ('(AM.toneHz(k) / 1000).toFixed(1) + " kHz"', '((AM.f0 + AM.df * k) / 1000).toFixed(AM.df < 100 ? 2 : 1) + (AM.df < 100 ? "" : " kHz")'),
        ("kHz(AM.toneHz(23))", "kHz(AM.f0 + 23 * AM.df)"),
        ("const k = tones[c], x = L + c * cw, y = T + (23 - k) * rh;", "const k = AMCore.place(tones[c], AM.df), x = L + c * cw, y = T + (23 - k) * rh;"),
        # music and packets share one cable and one store of blocks
        ("  ok: false, ready: false, room: 0, slots: 0, seq: 0, last: 0,", "  ok: false, ready: false, room: 0, slots: 0, seq: 0, last: 0, asked: 0,      /* asked: how many times the board still has to answer MUSIC */"),
        ("  clear(on) { this.ready = false;", "  clear(on) { if (job()) return; this.ready = false; this.asked++;"),
        ("  begin(m) { if (+m.f.rate !== RATE || +m.f.block !== BLOCK) return;", "  begin(m) { if (+m.f.rate !== RATE || +m.f.block !== BLOCK || --this.asked > 0) return; this.asked = 0;"),
        ("const waits = () => S.sending || S.probing;", "const waits = () => S.sending || S.probing || job();"),
        ("const songPos = () => Math.max(0, songs.pos - store.waiting * BLOCK);", "const songPos = () => Math.max(0, songs.pos - (job() ? 0 : store.waiting * BLOCK));"),
        ("function pump() {\n  if (!store.ready || waits()) return;", "function pump() {\n  if (!store.ready) return;\n  if (job()) { conn.link.pump(); return; }\n  if (waits()) return;"),
        ("if (store.stuck) restartTab();", "if (store.stuck) { store.asked = 0; restartTab(); }"),
        ("if (p.playing && store.stuck) { p.pos = songPos();", "if (p.playing && store.stuck) { store.asked = 0; p.pos = songPos();"),
        ("    store.ready = false; songs.playing = false; stopTab();", "    store.ready = false; store.asked = 0; songs.playing = false; stopTab();"),
        ("it can only send text. To play music, upload firmware/DuburiSender to it.", "it cannot play the high band. Upload firmware/DuburiSender to it."),
        ("\n/* ---------- songs from this PC ---------- */", HIGH_LINK + "\n/* ---------- songs from this PC ---------- */"),
    ])


MIC = """
/* ---------- which microphone? ---------- */
async function fillMics() {
  const b = conn.link && conn.link.board, all = (await navigator.mediaDevices.enumerateDevices()).filter((d) => d.kind === "audioinput" && !["default", "communications"].includes(d.deviceId));
  if (!b || !b.stream) return;
  const now = b.stream.getAudioTracks()[0].getSettings().deviceId, name = b.micName;
  $("micPick").replaceChildren(...all.map((d, i) => { const o = document.createElement("option"); o.value = d.deviceId; o.textContent = d.label || "Microphone " + (i + 1); o.selected = d.deviceId === now || (["default", "communications"].includes(now) && name.includes(d.label)); return o; }));
}
$("micPick").onchange = async () => { conn.audioOpts.deviceId = $("micPick").value; conn.audioOpts.mode = conn.mode || "air"; await conn.setAudio(); };
"""


def receiver(text):
    return change(common(text, "Receiver"), [
        ("Receiver · PC 2 · shows what the microphone hears", "Receiver · hears tones above 10 kHz with a microphone on this computer"),
        ('<button id="btnConnect" class="btn primary">Connect board</button>', '<button id="btnConnect" hidden></button>'),
        ('<button id="btnAudio" class="btn" title="No ESP32? Listen with this computer\'s own microphone">Use this computer\'s microphone</button>', '<button id="btnAudio" class="btn primary">Listen with the microphone</button>'),
        ('$("btnConnect").hidden = this.connected;', ""),
        ('$("noSerialBanner").hidden = this.hasSerial;', '$("noSerialBanner").hidden = true;'),
        ("Turn Demo off and press <b>Connect board</b> to use your ESP32.", "Turn Demo off and press <b>Listen with the microphone</b> for the real thing."),
        ('<div id="connError" class="banner bad" hidden></div>', '<div id="micHow" class="banner audio"><b>The microphone goes into this computer</b>, not into the ESP32: its audio wire into the mic socket or a USB sound card. '
         'The ESP32 receiver only hears 1.5–8.75 kHz.</div>\n<div id="connError" class="banner bad" hidden></div>'),
        ("<b>No board:</b> listening with <b>this computer's microphone</b>. Keep it pointed at the speaker that plays <b>sender.html</b> (another computer, or a second window on this one). Turn on <b>live tone bars</b> to see the tones arrive. Both must show the same mode.",
         f'<label><b>Listening with:</b> <select id="micPick" aria-label="Microphone"></select></label> The sender must be <b>{SENDER}</b>, in the same mode. Turn on <b>live tone bars</b> to see the tones arrive.'),
        ("autoGainControl: false, channelCount: 1 }", "autoGainControl: false, channelCount: 1, ...(this.deviceId ? { deviceId: { exact: this.deviceId } } : {}) }"),
        ('this.mode = opts.mode || "air";\n    this.emit = null; this.seq = Math.floor', 'this.mode = opts.mode || "air"; this.deviceId = opts.deviceId;\n    this.emit = null; this.seq = Math.floor'),
        ("Connect the board to start listening.", "Press “Listen with the microphone” to start.", 2),
        ("Mode unknown · connect the board (or use this computer's audio) to see it.", "Not listening yet."),
        ("Mode unknown · connect the board to see it.", "Not listening yet."),
        ("Microphone level (ADC)", "Microphone level"),
        ("The page asks the board every 3 s.", "Measured every 3 s."),
        ("Board totals since power-on:", "Since you pressed Listen:"),
        ('<div class="card" id="specCard">', '<div class="card" id="specCard" hidden>'),
        ("USB serial 115200 baud · protocol: docs/SERIAL_PROTOCOL.md", "tones above 10 kHz · made by pc/make_high.py"),
        ("function onState(st) {\n", "function onState(st) {\n  $(\"micHow\").hidden = st === \"audio\" || st === \"demo\";\n  if (st === \"audio\") fillMics().catch(() => {});\n"),
        ("/* ---------- channel test card ---------- */", MIC.strip() + "\n\n/* ---------- channel test card (hidden in this page) ---------- */"),
        ("  const hi = AM.MODES.water, lo = AM.MODES.low;", "  const hi = AM.MODES.water, lo = hi;"),
    ])


for name, new, make in (("sender.html", SENDER, sender), ("receiver.html", RECEIVER, receiver)):
    out = make(open(os.path.join(HERE, name), encoding="utf-8").read())
    open(os.path.join(HERE, new), "w", encoding="utf-8").write(out)
    print(new, len(out) // 1024, "kB")
