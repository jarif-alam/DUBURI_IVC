/*
 * board.js - lets a test connect the real page to the real sketch: starts tests/sender_on_pc (firmware/
 * DuburiSender running on this PC, built by `make -C tests`) and gives the page a navigator.serial
 * whose cable leads to it, at the true speed of 921600 baud.
 *   const b = await board({ MODE: 0 });  await page.addInitScript(...b.serial);  ...  b.stop();
 *   b.hear() = the sound so far, b.read("decode", "water") = what the receiving board makes of it,
 *   b.now() = how long it is so far, b.lose(n) drops the next n bytes on their way to the board
 */
const http = require("http"), path = require("path"), fs = require("fs"), os = require("os"), { spawn, spawnSync } = require("child_process");
const TESTS = path.resolve(__dirname, "..", "..", "tests");
const SERIAL = (url) => {
  const st = window.usb = { opened: [], open: false, written: 0 };
  const port = {
    readable: null, writable: null,
    async open(o) {
      st.opened.push(o.baudRate); st.open = true;
      const right = o.baudRate === 921600, r = await fetch(url + (right ? "/rx" : "/none"));
      port.readable = r.body;
      port.writable = new WritableStream({ async write(u) { st.written += u.length; if (right) await fetch(url + "/tx", { method: "POST", body: u }); } });
    },
    async close() { if (port.readable && port.readable.locked) throw new Error("the port is still being read"); st.open = false; port.readable = port.writable = null; },
    async setSignals() {}, addEventListener() {}, removeEventListener() {},
  };
  Object.defineProperty(navigator, "serial", { configurable: true, value: { requestPort: async () => port, getPorts: async () => [port], addEventListener() {}, removeEventListener() {} } });
};
async function board(env = {}) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "esp32-")), dac = path.join(dir, "dac.bin");
  const esp = spawn(path.join(TESTS, "sender_on_pc"), { env: { ...process.env, ...env, DAC: dac }, stdio: ["pipe", "pipe", "inherit"] });
  let cable = Buffer.alloc(0), sent = 0, t0 = 0, lose = 0, rx = null, early = [];
  esp.stdout.on("data", (d) => { if (rx) rx.write(d); else { early.push(d); early = early.slice(-20); } });
  esp.stdin.on("error", () => {});
  const wire = setInterval(() => {                                        /* 92.16 bytes per millisecond */
    if (!cable.length) { t0 = 0; return; }
    if (!t0) { t0 = performance.now(); sent = 0; }
    const n = Math.min(cable.length, Math.floor((performance.now() - t0) * 92.16) - sent); if (n <= 0) return;
    sent += n; const cut = Math.min(lose, n); lose -= cut; esp.stdin.write(cable.subarray(cut, n)); cable = cable.subarray(n);
  }, 1);
  const server = http.createServer((q, r) => {
    r.setHeader("Access-Control-Allow-Origin", "*"); r.setHeader("Access-Control-Allow-Private-Network", "true"); r.setHeader("Access-Control-Allow-Headers", "*");
    if (q.method === "OPTIONS") r.end();
    else if (q.url === "/tx") { const c = []; q.on("data", (d) => c.push(d)); q.on("end", () => { cable = Buffer.concat([cable, ...c]); r.end("ok"); }); }
    else { r.writeHead(200, { "Content-Type": "application/octet-stream", "Cache-Control": "no-store" }); r.flushHeaders(); if (q.url === "/rx") { rx = r; r.on("close", () => { if (rx === r) rx = null; }); } }
  });
  await new Promise((ok) => server.listen(0, "127.0.0.1", ok));
  /* what an ear or a microphone gets from D25: 48 000 numbers per second, 40 = rest level, 23.2 = the loudest swing */
  const hear = () => {
    const d = fs.readFileSync(dac), n = Math.floor((d.length - 48) / 16), y = new Float32Array(n), w = Array.from({ length: 48 }, (_, k) => (0.5 - 0.5 * Math.cos(2 * Math.PI * (k + 0.5) / 48)) / 24);
    for (let i = 0; i < n; i++) { let v = 0; for (let k = 0; k < 48; k++) v += d[16 * i + k] * w[k]; y[i] = v; }
    return y;
  };
  const read = (...a) => String(spawnSync(path.join(TESTS, "test_sender"), a, { input: fs.readFileSync(dac), maxBuffer: 1e8 }).stdout);
  return { dac, read, hear, serial: [SERIAL, "http://127.0.0.1:" + server.address().port], lose: (n) => { lose = n; }, now: () => Math.floor((fs.statSync(dac).size - 48) / 16),
    stop() { clearInterval(wire); server.closeAllConnections(); server.close(); esp.kill(); fs.rmSync(dir, { recursive: true, force: true }); } };
}
/* Runs the parts of a test at the same time, each in a process of its own: working out a recording
 * stops everything else in the process, the pretend USB cable too. */
async function parts(file, all) {
  if (process.argv[2]) return all[process.argv[2]]();
  const codes = await Promise.all(Object.keys(all).map((k) => new Promise((ok) => {
    const c = spawn(process.execPath, [file, k], { stdio: ["ignore", "pipe", "inherit"] }); let t = ""; c.stdout.on("data", (d) => { t += d; }); c.on("close", (code) => { process.stdout.write(t); ok(code); });
  })));
  console.log(codes.some(Boolean) ? "FAILED" : "all passed"); process.exit(codes.some(Boolean) ? 1 : 0);
}
module.exports = { board, parts };
