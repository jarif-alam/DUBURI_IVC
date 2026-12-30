#!/usr/bin/env python3
"""DUBURI RGB receiver in Python: hears R, G, B (any order) from sender_RGB.html. For VS Code, a Raspberry Pi, a bot.

First time, in the terminal:    pip install numpy sounddevice pyserial
Then press Run, or:             python rgb_receiver.py                  microphone of this computer
                                python rgb_receiver.py --list           which microphones are there?
                                python rgb_receiver.py --mic 3          use number 3 of that list
                                python rgb_receiver.py --serial COM5    the ESP32 receiver (DuburiModem 2.3) does the listening
                                python rgb_receiver.py --wav test.wav   a recording
Stop with Ctrl+C.

In your own program:    from rgb_receiver import Receiver
                        rx = Receiver(48000)
                        for r in rx.process(samples): print(r["order"], r["sure"], r["clear"])
The same method as firmware/DuburiModem/rgb_core.c; rgb_core.h explains it."""
import argparse, queue, sys, time
import numpy as np

SLOTS, SUM, WIN, PER, HIST, PERIOD = 52, 4, 15, 8, 416, 832      # one burst = 52 slots of 160 ms; up to 4 bursts are added up
KEEP = HIST + (SUM - 1) * PERIOD                                 # steps of 20 ms that are remembered
SURE, GUESS, LEAD = 6.5, 5.5, 1.5
PLACE = np.array([int(c) for c in "1202120202021012021021020101201201201212121020202102"])       # low, middle or high tone in each slot
ORDERS = ["RGB", "RBG", "GRB", "GBR", "BRG", "BGR"]
HZ = np.array([[f + 150 * who for f in (2825, 5275, 6825)] for who in range(4)], float)          # [START R G B][low middle high]
WHO = np.array([[0] * 13 + [("SRGB".index(c)) for c in o for _ in range(13)] for o in ORDERS])  # who sounds in each slot, for each order


class Receiver:
    def __init__(self, fs):
        self.fs, self.w = float(fs), 2 * np.pi * HZ.ravel() / fs
        self.wave = np.exp(-1j * np.outer(np.arange(int(.01 * fs) + 2), self.w))
        self.rest, self.n, self.pieces, self.step, self.dc = np.zeros(0), 0, 0, 0, None
        self.z, self.win = np.zeros((WIN, 12), complex), .5 - .5 * np.cos(2 * np.pi * np.arange(1, WIN + 1) / (WIN + 1))
        self.median, self.level = np.ones(12), np.full(12, 1.4427)
        self.share = np.full((KEEP, 4, 3), .25)
        self.ago = np.array([k * PERIOD + (SLOTS - 1 - np.arange(SLOTS)) * PER for k in range(SUM)])
        self.best, self.best_at, self.waiting, self.last, self.last_at = None, 0, -1, None, 0

    def process(self, samples):
        """Sound samples (any loudness). Returns the messages that became complete: dicts with order, sure, clear, ..."""
        x, out = np.concatenate([self.rest, np.asarray(samples, float).ravel()]), []
        at = 0
        while True:
            m = int((self.pieces + 1) * .01 * self.fs) - self.n              # samples in this piece of 10 ms
            if at + m > len(x): break
            r = self._piece(x[at:at + m])
            if r: out.append(r)
            at += m
        self.rest = x[at:]
        return out

    def levels(self):
        """dB above the noise: [START R G B][low middle high]"""
        return 10 * np.log10(.6931 * self.level + 1e-3).reshape(4, 3)

    def _piece(self, x):
        self.dc = x.mean() if self.dc is None else self.dc + (x.mean() - self.dc) * min(1, len(x) / 1024)
        self.z[self.pieces % WIN] = ((x - self.dc) @ self.wave[:len(x)]) * np.exp(-1j * ((self.w * self.n) % (2 * np.pi)))
        self.n += len(x); self.pieces += 1
        if self.pieces % 2 or self.pieces < WIN: return None
        e = np.abs(self.win @ self.z[(self.pieces + np.arange(WIN)) % WIN]) ** 2 + 1e-12          # energy of each tone over 150 ms
        creep = 1.05 if self.step < 250 else 1.01                            # the usual energy (noise) is learned slowly
        self.median = e.copy() if self.step == 0 else np.where(e > self.median, self.median * creep, self.median / creep)
        self.level = e / self.median
        z = self.level.reshape(4, 3); self.share[self.step % KEEP] = z / z.sum(0)
        r = self._judge(self._try()); self.step += 1
        return r

    def _try(self):
        """Could a burst have ended right now? Compares what was heard with all six orders."""
        sh = self.share[(self.step - self.ago) % KEEP][:, np.arange(SLOTS), :, PLACE].transpose(1, 0, 2)      # [burst][slot][who]
        each = sh[:, np.arange(SLOTS)[None], WHO].sum(2)                     # [burst][order]
        best = None
        for k in range(1, SUM + 1):
            v = each[:k].sum(0); i = int(np.argmax(v)); second = np.delete(v, i).max(); sd = np.sqrt(k * SLOTS * .0375)
            score = (v[i] - k * SLOTS / 4) / sd
            if best is None or score > best["score"]:
                best = dict(order=ORDERS[i], score=float(score), lead=float((v[i] - second) / sd), clear=float((v[i] / (k * SLOTS) - .25) / .75), bursts=k)
        return best

    def _judge(self, c):
        if c["score"] >= GUESS and c["lead"] >= LEAD and (self.waiting < 0 or c["score"] > self.best["score"]):
            self.best, self.best_at, self.waiting = c, self.step, 0; return None
        if self.waiting < 0: return None
        self.waiting += 1
        if self.waiting < (50 if self.best["clear"] > .45 else HIST): return None      # maybe a better one follows
        self.waiting = -1; b, l = self.best, self.last
        dt = self.best_at - self.last_at; k = (dt + PERIOD // 2) // PERIOD
        same = l is not None and (dt < HIST or (k < SUM and abs(dt - k * PERIOD) <= 3))
        b.update(sure=b["score"] >= SURE, again=same)                        # again: the same transmission as before, heard better
        if same and b["score"] <= l["score"]:
            if dt >= HIST and b["order"] == l["order"]: self.last_at = self.best_at
            if b["bursts"] > 1 or dt < HIST or b["order"] != l["order"]: return None
            b = dict(l, again=True)
        self.last, self.last_at = b, self.best_at
        return b


# ---------------------------------------------------------------- the program
COLOR = {"R": "\033[97;41m R \033[0m", "G": "\033[97;42m G \033[0m", "B": "\033[97;44m B \033[0m"}
def show(r):
    line = "".join(COLOR[c] for c in r["order"]); extra = f", {r['bursts']} rounds added up" if r["bursts"] > 1 else ""
    print(f"\r\033[K{time.strftime('%H:%M:%S')}  {line}  {r['order']}  {'sure' if r['sure'] else 'only a guess'}, {100 * r['clear']:.0f} % clear{extra}{' (same message, heard better)' if r['again'] else ''}", flush=True)
def bars(db):
    text = "  ".join(name + " " + "".join(f"{c}{' .:-=+*#%@'[int(np.clip(v / 3, 0, 9))]}" for c, v in zip("SRGB", db[:, i])) for i, name in enumerate(("low", "middle", "high")))
    print("\r\033[Klistening   " + text, end="", flush=True)


def sound():
    try: import sounddevice as sd; return sd
    except ImportError: sys.exit("Missing: in the terminal run   pip install numpy sounddevice")
    except OSError: sys.exit("PortAudio is missing: on Linux run   sudo apt install libportaudio2")


def from_microphone(number):
    sd = sound()
    try: d = sd.query_devices(number, "input")
    except Exception as e: sys.exit(f"No such microphone ({e}). See: python rgb_receiver.py --list")
    fs = int(d["default_samplerate"]); rx, q = Receiver(fs), queue.Queue(); n = 0
    if fs < 16000: sys.exit(f"{d['name']} gives only {fs} samples per second (a Bluetooth headset?). Choose another one with --mic.")
    print(f"Microphone: {d['name']}, {fs} Hz. Ctrl+C stops.\nSRGB = START, R, G, B. While the sender plays, one sign at a time becomes darker, in low, middle and high in turn.")
    with sd.InputStream(device=number, channels=1, samplerate=fs, blocksize=fs // 10, callback=lambda x, *_: q.put(x[:, 0].copy())):
        while True:
            for r in rx.process(q.get()): show(r)
            n += 1
            if n % 3 == 0: bars(rx.levels())


def from_board(port):
    try: import serial
    except ImportError: sys.exit("Missing: in the terminal run   pip install pyserial")
    try: s = serial.Serial(port, 115200, timeout=1)
    except Exception as e: sys.exit(f"Could not open {port}: {e}\nClose the web page and the Arduino Serial Monitor, they use the same port.")
    print(f"ESP32 on {port}. Ctrl+C stops."); time.sleep(2); s.write(b"\ninfo\nrgb on\n"); known = False; t0 = time.time()
    while True:
        line = s.readline().decode("utf-8", "replace").strip()
        if line.startswith("INFO"):
            known = "rgb=1" in line
            if not known: sys.exit("This board does not know RGB. Upload firmware/DuburiModem 2.3 to the receiver.")
        elif line.startswith("RGBBAR"):
            v = line.split()[1:]
            if len(v) == 12: bars(np.array(v, float).reshape(4, 3))
        elif line.startswith("RGB "):
            f = dict(p.split("=", 1) for p in line.split()[1:] if "=" in p)
            show(dict(order=f["order"], sure=f["sure"] == "1", clear=float(f["clear"]), bursts=int(f["bursts"]), again=f["again"] == "1"))
        if not known and time.time() - t0 > 8: sys.exit("The board does not answer. Is it the right port, and the receiver's board?")


def from_file(name):
    import wave
    with wave.open(name) as w:
        if w.getsampwidth() != 2: sys.exit("The recording must be a WAV file with 16 bits.")
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, w.getnchannels())[:, 0] / 32768; fs = w.getframerate()
    rx, some = Receiver(fs), False
    for i in range(0, len(x) + 9 * fs, fs):                                   # 9 s of silence at the end: the receiver waits before it decides
        for r in rx.process(x[i:i + fs] if i < len(x) else np.random.default_rng(i).normal(0, 1e-4, fs)): show(r); some = True
    if not some: print("Nothing heard in this recording.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="DUBURI RGB receiver"); p.add_argument("--list", action="store_true"); p.add_argument("--mic", type=int); p.add_argument("--serial"); p.add_argument("--wav"); a = p.parse_args()
    try:
        if a.list: print("\n".join(f"{i:3d}  {d['name']}" for i, d in enumerate(sound().query_devices()) if d["max_input_channels"] > 0) or "no microphone found")
        elif a.wav: from_file(a.wav)
        elif a.serial: from_board(a.serial)
        else: from_microphone(a.mic)
    except KeyboardInterrupt: print("\nStopped.")
