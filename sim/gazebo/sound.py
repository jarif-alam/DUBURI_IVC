#!/usr/bin/env python3
"""What the microphone hears during the Gazebo mission, and what the receiving ESP32 reads.

  python3 sound.py out_folder [mission|range]

The real firmware/DuburiSender plays every message (tests/sender_on_pc) -> amplifier -> exciter in the PETG
mug in the corner -> echoes of the pool, at the place the bot has in Gazebo at that moment, plus the noise of
its thrusters -> waterproof CCTV microphone on the bot -> AGC, LM386, ESP32 ADC -> the receiver code of firmware/DuburiModem. A calculation, not a measurement."""
import csv, ctypes as ct, json, os, subprocess, sys, tempfile, time
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
from multiprocessing import Pool
import numpy as np, scipy.signal as sg
from scipy.io import wavfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "../.."); sys.path[:0] = [os.path.join(HERE, "..")]; sys.dont_write_bytecode = True
import pool_sim as ps
from make_world import DEPTH, HEAD, L, MIC, SPEAKER, W, D, at
FA, C, FS_ADC = ps.FA, ps.C_SOUND, 50600.0
MODES = {"WATER": 0, "LOW": 2}
AMP_GAIN = float(os.environ.get("AMP_GAIN", "20"))        # VOL full, 26 dB: 0.30 V on D25 -> 6 V -> 4.5 W into 4 ohm. A guess, not measured
QUIET, THRUSTER = 90.0, 130.0                             # dB re 1 uPa, 2.9-8.9 kHz: a quiet pool; the bot's thrusters at 1 m when they push 8.3 N in all. A guess, not measured
THR_DIST = 0.3                                            # m from the thrusters to the microphone
thruster_db = lambda newton: THRUSTER + 20 * np.log10(max(newton, .01) / 8.3 / THR_DIST)
FACE = (np.cos(HEAD), np.sin(HEAD), 0.0)
MICS = {"cctv_hard": "Waterproof CCTV mic, hard case", "cctv_soft": "CCTV mic, thin silicone skin", "piezo": "Piezo disc hydrophone"}
TMP = os.path.join(tempfile.gettempdir(), "duburi_gz"); os.makedirs(TMP, exist_ok=True)
LIB, FW = os.path.join(TMP, "am.so"), os.path.join(ROOT, "firmware/DuburiModem/")
with np.load(os.path.join(HERE, "mug_response.npz")) as _m: mug = {k: _m[k] for k in _m.files}


# ------------------------------------------------------------------ sender: the real sketch
def firmware(jobs):
    """[(mode, text, repeats)] -> D25 voltage at 200 kHz. All at once, in real time (about 25 s).
    The sketch is compiled exactly as it is uploaded to the board."""
    T, exe = os.path.join(ROOT, "tests"), os.path.join(TMP, "sender"); subprocess.run(["g++", "-O2", "-std=gnu++17", "-I", T + "/esp32", "-o", exe, T + "/sender_on_pc.cpp", "-lpthread"], check=True)
    run = []
    for i, (mode, text, rep) in enumerate(jobs):
        f = os.path.join(TMP, f"dac{i}.bin")
        p = subprocess.Popen([exe], env=dict(os.environ, DAC=f, MODE=str(MODES[mode])), stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        p.stdin.write(f"msghex 2 {rep} {text.encode().hex()}\n"); p.stdin.flush(); run.append((p, f))
    out = []
    for p, f in run:
        for line in p.stdout:
            if line.startswith("TXDONE"): break
        time.sleep(.2); p.kill()
        x = np.fromfile(f, np.uint8).astype(np.float32); x = x[:len(x) // 96 * 96]
        y = sg.resample_poly(x - 40, 25, 96, padtype="edge"); y = sg.sosfiltfilt(sg.butter(2, 300, "high", fs=FA, output="sos"), y)   # 768 kHz -> 200 kHz, without the slow glides from and to 0 V
        a = np.flatnonzero(abs(y) > 2); y = y[max(0, a[0] - 200):a[-1] + 200]
        out.append(np.r_[np.zeros(FA // 2), y * (3.3 / 255), np.zeros(FA // 2)].astype(np.float32))
    return out


# ------------------------------------------------------------------ water
def pool_dir(src, face, rcv, tmax=.35):
    """Echoes of the pool (mirror images), sorted by the direction in which each left the mug (9 cones)."""
    s, r, dims = (src[0], src[1], -src[2]), (rcv[0], rcv[1], -rcv[2]), (L, W, D); n = [int(tmax * C / (2 * q)) + 2 for q in dims]; ir = np.zeros((9, int(tmax * FA) + 2))
    g = np.meshgrid(*[np.arange(-k, k + 1) for k in n], indexing="ij", sparse=True)
    for px in (0, 1):
        for py in (0, 1):
            for pz in (0, 1):
                q = (px, py, pz); dd = [r[i] - ((1 - 2 * q[i]) * s[i] + 2 * g[i] * dims[i]) for i in range(3)]; d = np.sqrt(sum(v ** 2 for v in dd)); ok = d < tmax * C
                c = sum((1 - 2 * q[i]) * face[i] * dd[i] for i in range(3))[ok] / d[ok]
                a = np.broadcast_to(.85 ** (abs(g[0] - px) + abs(g[0]) + abs(g[1] - py) + abs(g[1])) * (-.9) ** abs(g[2]) * .85 ** abs(g[2] - pz), d.shape)[ok] / np.maximum(d[ok], .5)
                np.add.at(ir, (np.clip(np.degrees(np.arccos(np.clip(c, -1, 1))) // 20, 0, 8).astype(int), np.round(d[ok] / C * FA).astype(int)), a)
    return ir


def mug_filter(fq, k, i):
    f, G = mug["f"], mug["G"][i][:, k]; a = np.interp(fq, f, G.real) + 1j * np.interp(fq, f, G.imag)
    return a * np.where(fq < f[0], np.clip((fq - 700) / 800, 0, 1), np.where(fq > f[-1], np.clip(1 - (fq - f[-1]) / 4000, 0, 1), 1))


def through(v, ir, i):
    n = len(v) + ir.shape[1]; N = int(2 ** np.ceil(np.log2(n))); fq = np.fft.rfftfreq(N, 1 / FA); V = np.fft.rfft(v, N)
    return np.fft.irfft(V * sum(np.fft.rfft(ir[k], N) * mug_filter(fq, k, i) for k in range(9) if ir[k].any()), N)[:n] * 1e6


def travel(v, pose, i):
    """v played while the bot moves: pose(t) -> place of the microphone. Pieces of 0.25 s when moving, 3 s when standing."""
    p0, p1 = pose(0), pose(len(v) / FA); hop = int((.25 if np.linalg.norm(np.subtract(p1, p0)) > .5 else 3) * FA); fade = int(.02 * FA)
    out = np.zeros(len(v) + int(.36 * FA)); r = np.linspace(0, 1, fade)
    for a in range(0, len(v), hop):
        b = min(len(v), a + hop + fade); w = v[a:b].copy()
        if a: w[:min(fade, len(w))] *= r[:len(w)]
        if a + hop < len(v): w[hop:] *= (1 - r)[:len(w) - hop]
        ir = pool_dir(SPEAKER, FACE, pose((a + hop / 2) / FA)); y = through(w, ir, i); m = min(len(y), len(out) - a); out[a:a + m] += y[:m]
    return out[:len(v)]


def noise(n, thr_db, rng):
    q = ps.pool_noise(n, rng, thrusters=False, whine_hz=None, clicks=True, pinger_hz=None); q *= 10 ** (QUIET / 20) / np.sqrt(ps.band_power(q))
    if thr_db > 60:
        t = ps.shaped_noise(n, rng, 300, 12000) * (1 + .5 * np.sin(2 * np.pi * 45 * np.arange(n) / FA)); q += t * 10 ** (thr_db / 20) / np.sqrt(ps.band_power(t))
    return q


# ------------------------------------------------------------------ microphones
def housing_loss(fq, kind, rng):
    """Pressure at the capsule / pressure in the water. The capsule itself hears 20 Hz - 20 kHz; what counts under
    water is its cover: water has to push the cover in to squeeze the air behind it (stiffness, water mass, air)."""
    if kind == "piezo": return np.ones_like(fq, complex)
    w = 2 * np.pi * np.maximum(fq, 1); P0 = 1.4 * (101325 + 998 * 9.81 * -DEPTH)
    if kind == "cctv_soft": V = rng.uniform(.2, 1.0) * 1e-6; r = (3 * V / (4 * np.pi)) ** (1 / 3); M = 998 / (4 * np.pi * r); K = rng.uniform(0, 2) * P0 / V; q = rng.uniform(3, 8)
    else:
        a, h, E = rng.uniform(.010, .015), rng.uniform(.0015, .0025), 2.2e9; V = rng.uniform(3, 10) * 1e-6
        K = 16 * E * h ** 3 / (np.pi * a ** 6 * .87); M = 998 * 8 / (3 * np.pi ** 2 * a) + 1050 * h / (np.pi * a * a); q = rng.uniform(5, 15)
    Ka = P0 / V; R = np.sqrt((K + Ka) * M) / q; return Ka / (Ka + K - w * w * M + 1j * w * R)


class Average:
    """A microphone in the middle of what is likely, the same one for every distance. (The range table varies it.)"""
    def __init__(self, seed): self.r = np.random.default_rng(seed)
    def uniform(self, a, b): return (a + b) / 2
    def __getattr__(self, name): return getattr(self.r, name)


def hp1(x, fc): b, a = sg.bilinear([1 / (2 * np.pi * fc), 0], [1 / (2 * np.pi * fc), 1], FA); return sg.lfilter(b, a, x)
def lp1(x, fc): b, a = sg.bilinear([1.], [1 / (2 * np.pi * fc), 1.], FA); return sg.lfilter(b, a, x)


def microphone(p, kind, rng):
    """Sound in the water (uPa) -> the numbers the ESP32's ADC gives, and the sound at the capsule in Pa, before any
    automatic gain: as loud as it really arrives (for listening)."""
    N = int(2 ** np.ceil(np.log2(len(p)))); fq = np.fft.rfftfreq(N, 1 / FA); x = np.fft.irfft(np.fft.rfft(p, N) * housing_loss(fq, kind, rng), N)[:len(p)]
    own = rng.uniform(70, 80) if kind == "piezo" else 94 + 26 - rng.uniform(50, 62)      # own noise, dB re 1 uPa: cheap capsules have 50-62 dB signal to noise at 94 dB SPL
    g = rng.standard_normal(len(x)); x = sg.sosfilt(sg.butter(2, 20000, fs=FA, output="sos"), x + g * 10 ** (own / 20) / np.sqrt(ps.band_power(g, 100, 16000)))
    act = slice(FA // 2, -FA // 2); raw = hp1(x, 80); v = np.clip(raw * .3 / np.sqrt(np.mean(raw[act] ** 2)), -3, 3)     # automatic gain
    v = hp1(v, 720); v = np.clip(v * 1.7 / np.percentile(abs(v[act]), 99.9), -1.9, 1.9)                             # 22 nF, LM386 just below clipping
    y = lp1(hp1(v, 20), 10300) / 4.67
    return ps.adc(y / .00075, FS_ADC, rng, offset=1.32 / .00075), raw * 1e-6


# ------------------------------------------------------------------ receiver: the real code
class TextMsg(ct.Structure): _fields_ = [(k, ct.c_uint8) for k in ("src", "dst", "ok", "lost", "len")] + [("data", ct.c_uint8 * 64), ("lostmask", ct.c_uint8 * 64), ("q_db", ct.c_float)]
def lib():
    if not os.path.exists(LIB) or os.path.getmtime(LIB) < os.path.getmtime(FW + "am_core.c"): subprocess.run(["cc", "-O2", "-std=c99", "-shared", "-fPIC", "-o", LIB, FW + "am_core.c", FW + "am_text.c", "-lm"], check=True)
    A = ct.CDLL(LIB); A.am_rx_init.argtypes = [ct.c_void_p, ct.c_float]; A.am_rx_set_mode.argtypes = [ct.c_void_p, ct.c_int]; A.am_rx_process.argtypes = [ct.c_void_p, ct.c_void_p, ct.c_int]
    A.am_rx_pop.argtypes = [ct.c_void_p, ct.POINTER(ps.Result)]; A.am_text_rx_feed.argtypes = [ct.c_void_p, ct.POINTER(ps.Packet), ct.c_float, ct.c_uint32, ct.POINTER(TextMsg)]; return A


def receive(x, mode):
    """-> text ('_' = lost letter), SNR of the best packet, packets read"""
    A = lib(); b = (ct.c_uint8 * A.am_rx_sizeof())(); A.am_rx_init(b, FS_ADC * 1.0002); A.am_rx_set_mode(b, MODES[mode])
    t = (ct.c_uint8 * 8192)(); r, out, text, q = ps.Result(), (TextMsg * 2)(), "", []; x = np.ascontiguousarray(np.r_[x, np.full(5000, x[-1])], np.uint16)
    for i in range(0, len(x), 512):
        A.am_rx_process(b, x[i:].ctypes.data, min(512, len(x) - i))
        while A.am_rx_pop(b, ct.byref(r)):
            q.append(r.q_db)
            for m in out[:max(0, A.am_text_rx_feed(t, ct.byref(r.pkt), r.q_db, int(i / FS_ADC * 1000), out))]: text += "".join("_" if m.lostmask[k] else chr(m.data[k]) for k in range(m.len))
    m = TextMsg()
    if A.am_text_rx_poll(t, ct.c_uint32(10 ** 8), ct.byref(m)): text += "".join("_" if m.lostmask[k] else chr(m.data[k]) for k in range(m.len))
    return text, (round(float(np.median(q)), 1) if q else None), len(q)


# ------------------------------------------------------------------ steps
def _mission(a):
    s, mode, v, track, out = a; T, i = np.array(track), 0; rng = np.random.default_rng(int(s["t"] * 10) + MODES[mode])
    def pose(t):
        j = min(np.searchsorted(T[:, 0], s["t"] + t), len(T) - 1); x, y, z, yaw = T[j, 1:5]; return x + MIC[0] * np.cos(yaw), y + MIC[0] * np.sin(yaw), z + MIC[2]
    p = travel(v * AMP_GAIN, pose, i); w = T[(T[:, 0] >= s["t"]) & (T[:, 0] <= s["t"] + len(v) / FA)]
    thr = thruster_db(w[:, 5].mean()); n = noise(len(p), thr, rng); res = {}
    for k in MICS:
        x, y = microphone(p + n, k, Average(3)); text, snr, npk = receive(x, mode); res[k] = dict(text=text, snr=snr, packets=npk)
        if k == "cctv_hard":
            wavfile.write(f"{out}/{s['text'].strip('!').replace('=', '')}_{mode}.wav", 48000, sg.resample_poly(y, 6, 25).astype(np.float32))   # in Pa: not made equally loud
    return dict(s, mode=mode, level=round(20 * np.log10(np.sqrt(np.mean(p[abs(np.interp(np.arange(len(p)), np.arange(len(v)), v)) > .01] ** 2))), 1), thruster=round(float(thr), 1), mics=res)


def mission(out):
    sends = json.load(open(out + "/sends.json")); track = [list(map(float, r)) for r in list(csv.reader(open(out + "/track.csv")))[1:]]
    jobs = [(m, s["text"], 2) for s in sends for m in MODES]; V = firmware(jobs)
    with Pool() as p: R = p.map(_mission, [(s, m, v, track, out) for (s, m), v in zip([(s, m) for s in sends for m in MODES], V)], 1)
    json.dump(R, open(out + "/results.json", "w"), indent=1)
    print(f"{'':8s}{'':6s}{'sound at mic':>13s}  " + "  ".join(f"{v:30s}" for v in MICS.values()))
    for r in R: print(f"{r['d']:4.0f} m  {r['mode']:6s}{r['level']:9.0f} dB   " + "  ".join(f"{(m['text'] or '-'):8s} SNR {m['snr'] if m['snr'] is not None else '-':<5}          " for m in r["mics"].values()) + f" sent {r['text']} ({r['what']}, thruster noise {r['thruster']:.0f} dB)")


THRUST = {"off": 0, "holding still": .7, "driving": 9.0, "full power": 28.0}      # N, all thrusters together
DIST = (5, 10, 20, 30, 40, 50)
def _range(a):
    d, mode, k, v = a; rng = np.random.default_rng(1000 * d + k * 10 + MODES[mode]); u = rng.uniform(-1, 1, 3); a, b = at(d + .5 * u[0]); side = u[1] * min(3, .2 * d) * (d < 45)
    mic = (a - side * np.sin(HEAD), b + side * np.cos(HEAD), DEPTH + .7 * u[2]); p = travel(v * AMP_GAIN, lambda t: mic, k); s = rng.integers(1 << 30, size=2)
    N = {w: noise(len(p), thruster_db(g), np.random.default_rng(s[0])) for w, g in THRUST.items()}
    return d, mode, {(m, w): receive(microphone(p + N[w], m, np.random.default_rng(s[1]))[0], mode)[0] == "Hi" for m in MICS for w in THRUST}


def range_(out, N=8):
    V = dict(zip(MODES, firmware([(m, "Hi", 2) for m in MODES])))
    J = [(d, m, k, V[m]) for d in DIST for m in MODES for k in range(N)]
    with Pool() as p: R = p.map(_range, J, 1)
    T = {f"{m}|{w}|{mode}|{d}": sum(r[2][m, w] for r in R if r[:2] == (d, mode)) for m in MICS for w in THRUST for mode in MODES for d in DIST}
    json.dump(dict(N=N, table=T), open(out + "/range.json", "w"), indent=1)
    print(f"messages read out of {N}, every packet twice; different mugs, places and microphones\n{'':32s}{'thrusters':15s}{'':7s}" + "".join(f"{d:>5d} m" for d in DIST))
    for m in MICS:
        for w in THRUST:
            for mode in MODES: print(f"{MICS[m]:32s}{w:15s}{mode:7s}" + "".join(f"{T[f'{m}|{w}|{mode}|{d}']:>7d}" for d in DIST))


if __name__ == "__main__":
    for step in sys.argv[2:] or ("mission", "range"): t = time.time(); {"mission": mission, "range": range_}[step](sys.argv[1]); print(f"[{step}: {time.time() - t:.0f} s]\n", flush=True)
