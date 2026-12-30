#!/usr/bin/env python3
"""How far does the RGB mode reach, compared with text in LOW mode? The pool, mug, microphone and thruster noise of
sim/gazebo/sound.py, and the real receivers (firmware/DuburiModem/rgb_core.c and am_core.c). A calculation, not a
measurement: thruster noise, microphone and exciter are assumptions.   python3 sim/rgb_sim.py  (about a minute)"""
import ctypes as ct, os, subprocess, sys, tempfile
import numpy as np, scipy.signal as sg
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE + "/gazebo"); sys.dont_write_bytecode = True
import sound as S
FW, LIB, FS, FA = HERE + "/../firmware/DuburiModem/", os.path.join(tempfile.gettempdir(), "rgb.so"), 25000, S.FA
ORDERS = ("RGB", "RBG", "GRB", "GBR", "BRG", "BGR"); PLACE = "1202120202021012021021020101201201201212121020202102"
WEAK = (0, -6, -12, -18, -21, -24, -27); BURSTS = (1, 2, 4)


class Result(ct.Structure): _fields_ = [("order", ct.c_int), ("score", ct.c_float), ("lead", ct.c_float), ("clear", ct.c_float), ("bursts", ct.c_int), ("again", ct.c_int), ("sure", ct.c_int), ("cell", ct.c_uint8 * 48)]
def listen(x):
    """-> [(second, order, score, bursts, again)]"""
    A = ct.CDLL(LIB); A.rgb_rx_init.argtypes = [ct.c_void_p, ct.c_float]; A.rgb_rx_process.argtypes = [ct.c_void_p, ct.c_void_p, ct.c_int]; b = ct.create_string_buffer(65536); A.rgb_rx_init(b, FS); r = Result(); out = []; x = np.ascontiguousarray(np.clip(np.round(x), 0, 4095), np.uint16)
    for i in range(0, len(x), 512):
        A.rgb_rx_process(b, x[i:].ctypes.data, min(512, len(x) - i))
        if A.rgb_rx_pop(b, ct.byref(r)) and r.sure: out.append((i / FS, ORDERS[r.order], round(r.score, 1), r.bursts, r.again))
    return out


def beeps(f, slot, soft=.005):
    n = int(slot * FS); e = int(soft * FS); w = np.ones(n); w[:e] = .5 - .5 * np.cos(np.pi * np.arange(e) / e); w[-e:] = w[:e][::-1]
    return np.sin(2 * np.pi * np.cumsum(np.repeat(np.asarray(f, float), n)) / FS) * np.tile(w, len(f))
def burst(order):
    who = "S" + order; return beeps([(2825, 5275, 6825)[int(p)] + 150 * "SRGB".index(who[s // 13]) for s, p in enumerate(PLACE)], .16)


def shaped(n, rng, lo, hi, order): return sg.sosfilt(sg.butter(order, [lo, hi], "band", fs=FS, output="sos"), rng.standard_normal(n))
def level(x): return np.sqrt(np.mean(sg.sosfilt(sg.butter(4, [2900, 8900], "band", fs=FS, output="sos"), x) ** 2))
def noise(n, rng, newton, kind):
    q = shaped(n, rng, 200, 12000, 2); q *= 10 ** (S.QUIET / 20) / level(q)
    if newton: t = (shaped(n, rng, 300, 12000, 2) if kind == "flat" else shaped(n, rng, 300, 1500, 1)) * (1 + .5 * np.sin(2 * np.pi * 45 * np.arange(n) / FS)); q += t * 10 ** (S.thruster_db(newton) / 20) / level(t)
    pump = shaped(n, rng, 20, 1200, 2); return q + pump / np.sqrt(np.mean(pump ** 2)) * 10 ** ((S.QUIET + 20) / 20)


def heard(w, d, i, rng):
    """the speaker's sound at the microphone's capsule, uPa"""
    u = rng.uniform(-1, 1, 3); a, b = S.at(d + .5 * u[0]); side = u[1] * 2 * (d < 45); ir = S.pool_dir(S.SPEAKER, S.FACE, (a - side * np.sin(S.HEAD), b + side * np.cos(S.HEAD), S.DEPTH + .7 * u[2]))
    n = len(w) + int(.36 * FS); N = int(2 ** np.ceil(np.log2(n))); fq = np.fft.rfftfreq(N, 1 / FS); H = 0
    for k in range(9): h = sg.resample_poly(ir[k], 1, FA // FS) * (FA / FS); H = H + np.fft.rfft(h, N) * S.mug_filter(fq, k, i)
    return np.fft.irfft(np.fft.rfft(w * .3 * S.AMP_GAIN, N) * H, N)[:len(w)] * 1e6, fq, N


def case(a):
    d, i, kind, newton = a; rng = np.random.default_rng(1000 * d + i); order = ORDERS[rng.integers(6)]; b = burst(order); g = np.zeros(int(8.32 * FS)); w = np.r_[np.zeros(int(2.123 * FS)), b, g, b, g, b, g, b, np.zeros(9 * FS)]
    p, fq, N = heard(w, d, i, rng); loss = S.housing_loss(fq, "cctv_hard", rng); n = noise(len(p), rng, newton, kind); own = 10 ** ((94 + 26 - rng.uniform(50, 62)) / 20); res = {}
    for weak in WEAK:
        x = np.fft.irfft(np.fft.rfft(p * 10 ** (weak / 20) + n, N) * loss, N)[:len(p)] + rng.standard_normal(len(p)) * own * 1.4; x = sg.sosfilt(sg.butter(1, 720, "high", fs=FS, output="sos"), x); x = 1640 + x * 250 / np.sqrt(np.mean(x ** 2))
        R = listen(x); ends = [2.123 + 8.32 + 16.64 * k + 8.4 for k in range(4)]
        for k in BURSTS: h = [r[1] for r in R if r[0] < ends[k - 1]]; res[weak, k] = (bool(h) and h[-1] == order, bool(h) and h[-1] != order)
    return a, res


if __name__ == "__main__":
    subprocess.run(["cc", "-O2", "-std=c99", "-shared", "-fPIC", "-o", LIB, FW + "rgb_core.c", "-lm"], check=True)
    DRIVE = 9.0; J = [(d, i, kind, DRIVE) for kind in ("flat", "falling") for d in (15, 25, 40) for i in range(8)]
    with Pool() as P: R = P.map(case, J, 1)
    print(f"RGB, bot driving with {DRIVE} N, 15-40 m, 0.30 V: right order out of 24 (wrong)\nextra weakening   " + "".join(f"{w:>9d}" for w in WEAK))
    for kind in ("flat", "falling"):
        for k in BURSTS: print(f"{kind + ' noise, ' + str(k) + 'x':20s}" + "".join(f"{sum(r[w, k][0] for a, r in R if a[2] == kind):>6d}({sum(r[w, k][1] for a, r in R if a[2] == kind)})" for w in WEAK))
