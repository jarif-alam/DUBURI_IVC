#!/usr/bin/env python3
"""Puts the Gazebo camera pictures, the sound and the received text together: python3 video.py out_folder
Writes duburi_gazebo.mp4, distances.mp4 (what the CCTV mic gets at each distance, one after the other) and range.png.
The sound is as loud as it arrives: no automatic gain, and the same scale for every distance."""
import glob, json, math, os, subprocess, sys
import numpy as np, scipy.signal as sg
from scipy.io import wavfile
from PIL import Image, ImageDraw, ImageFont
from matplotlib import colormaps, font_manager
from make_world import MIC, SPEAKER, WIDE
OUT = sys.argv[1]; W, H, FPS, MODE = 1280, 720, 15, os.environ.get("VIDEO_MODE", "LOW")
BG, INK, DIM, GOOD, BAD, ACC, ORG = (14, 20, 28), (232, 238, 246), (150, 164, 182), (74, 205, 128), (242, 104, 92), (52, 190, 180), (250, 165, 60)
FONT, BOLD = (font_manager.findfont(font_manager.FontProperties(family="DejaVu Sans", weight=w)) for w in ("normal", "bold"))
F = lambda n, b=False: ImageFont.truetype(BOLD if b else FONT, n)
R = json.load(open(OUT + "/results.json")); sends = [r for r in R if r["mode"] == MODE]
track = np.loadtxt(OUT + "/track.csv", delimiter=",", skiprows=1)
cams = {c: sorted((int(f[-11:-4]) / 1000, f) for f in glob.glob(f"{OUT}/cam/{c}_*.rgb") if os.path.getsize(f) == 960 * 540 * 3) for c in ("wide", "chase", "speakercam")}
CT = {c: np.array([t for t, _ in v]) for c, v in cams.items()}


def cam(c, t, size):
    f = cams[c][int(np.argmin(abs(CT[c] - t)))][1]; return Image.frombytes("RGB", (960, 540), open(f, "rb").read()).resize(size, Image.LANCZOS)


def pixel(p, size, eye=WIDE[0], pitch=WIDE[1], fov=WIDE[2]):
    """Where a point of the pool appears in the wide picture (the camera of make_world.py, looking along +y)."""
    x, y, z = p[0] - eye[0], p[1] - eye[1], p[2] - eye[2]; f = y * math.cos(pitch) - z * math.sin(pitch); u = y * math.sin(pitch) + z * math.cos(pitch); k = size[0] / 2 / math.tan(fov / 2)
    return size[0] / 2 + k * x / f, size[1] / 2 - k * u / f


def heard(s): return wavfile.read(f"{OUT}/{s['text'].strip('!').replace('=', '')}_{MODE}.wav")[1].astype(float)


SCALE = .9 / max(np.percentile(abs(heard(s)), 99.95) for s in sends)          # one scale for all: the loudest message just fits


def spectrogram(y):
    f, t, S = sg.stft(y, 48000, nperseg=2048, noverlap=1536); k = f < 9500; S = 20 * np.log10(abs(S[k]) + 1e-6); S = np.clip((S + 95) / 65, 0, 1)
    return Image.fromarray((colormaps["magma"](S[::-1])[..., :3] * 255).astype(np.uint8)), t[-1]


log, frames, audio = [], 0, []
ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "21", "-pix_fmt", "yuv420p", OUT + "/silent.mp4"], stdin=subprocess.PIPE)


def frame(t, state, s=None, k=0.0, spec=None, shown=None):
    global frames
    im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im); P = track[min(np.searchsorted(track[:, 0], t), len(track) - 1)]; dist = math.dist(P[1:3], SPEAKER[:2])
    im.paste(cam("wide", t, (848, 477)), (0, 44)); im.paste(cam("chase", t, (424, 238)), (856, 44)); im.paste(cam("speakercam", t, (424, 238)), (856, 283))
    d.text((14, 11), "DUBURI IVC in Gazebo", font=F(19, True), fill=INK); d.text((262, 14), f"50 × 25 × 3 m pool   |   {MODE} mode   |   DuburiSender → speaker in the corner → CCTV mic on the bot → DuburiModem", font=F(13), fill=DIM)
    size = (848, 477); a, b = pixel(P[1:4], size), pixel(SPEAKER, size)
    if s:
        for n in range(4):                                        # rings: only a picture of "sound is on its way"
            r = ((k * .7 + n / 4) % 1); q = [pixel((SPEAKER[0] + 16 * r * math.cos(w), SPEAKER[1] + 16 * r * math.sin(w), SPEAKER[2]), size) for w in np.linspace(0, 2 * math.pi, 60)]
            c = tuple(int(BG[i] * r * .3 + ACC[i] * (1 - r * .3)) for i in range(3)); q = [(x, y + 44) for x, y in q]
            for u, v in zip(q, q[1:]):
                if all(0 <= x < 846 and 44 <= y < 519 for x, y in (u, v)): d.line([u, v], fill=c, width=2)
    for (x, y), n, c in ((b, "speaker", ORG), (a, "bot with the mic", GOOD)): d.ellipse([x - 13, y + 31, x + 13, y + 57], outline=c, width=3); d.text((x - 30, y + 60), n, font=F(13, True), fill=c, stroke_width=3, stroke_fill=BG)
    d.rectangle([10, 54, 218, 118], fill=BG); d.text((20, 58), f"{dist:.1f} m", font=F(32, True), fill=INK); d.text((20, 97), state, font=F(12, True), fill=ORG if s else DIM)
    d.text((866, 50), "the bot: the microphone has the red tip", font=F(12, True), fill=INK, stroke_width=3, stroke_fill=BG); d.text((866, 289), "behind the speaker, in the corner", font=F(12, True), fill=INK, stroke_width=3, stroke_fill=BG)
    d.text((14, 531), "What the CCTV mic hears  (0 to 9.5 kHz)", font=F(13, True), fill=DIM)
    if spec: im.paste(spec, (14, 552)); x = 14 + int(k / spec.sec * 620); d.line([(min(x, 634), 552), (min(x, 634), 708)], fill=(255, 255, 255), width=2)
    else: d.rectangle([14, 552, 634, 708], outline=(40, 52, 68))
    d.text((652, 531), "Text on the receiver", font=F(13, True), fill=DIM); d.text((652, 549), "distance", font=F(11), fill=DIM)
    for n, h in enumerate(("CCTV mic", "CCTV, soft cover", "piezo disc")): d.text((800 + 160 * n, 549), h, font=F(11), fill=DIM)
    for i, r in enumerate(log[-7:]):
        y = 566 + 20 * i; d.text((652, y), f"{r['d']:.0f} m" + (", driving" if r["what"] == "driving back" else ""), font=F(13, True), fill=INK)
        for n, m in enumerate(r["mics"].values()): ok = m["text"] == r["text"]; d.text((800 + 160 * n, y), (m["text"] or "nothing") + (f"  {m['snr']:.0f} dB" if m["snr"] is not None else ""), font=F(13, True), fill=GOOD if ok else BAD)
    if shown: d.rounded_rectangle([250, 62, 836, 112], 10, fill=(18, 60, 44) if shown[1] else (74, 26, 22)); d.text((268, 74), shown[0], font=F(20, True), fill=GOOD if shown[1] else BAD)
    ff.stdin.write(im.tobytes()); frames += 1


prev = max(0.0, sends[0]["t"] - 6)
for s in sends:
    for t in np.arange(prev, s["t"], 8 / FPS): frame(t, "driving (8× speed)")                # driving, fast
    audio.append(np.zeros(int(round(frames / FPS * 48000)) - sum(map(len, audio))))
    y = np.clip(heard(s) * SCALE, -1, 1); y = y[int(.45 * 48000):int(5.15 * 48000)]; im, sec = spectrogram(y); im = im.resize((620, 156), Image.BILINEAR); im.sec = sec
    for i in range(int(len(y) / 48000 * FPS)): frame(s["t"] + i / FPS, f"sending  {s['text']}", s, i / FPS, im)
    log.append(s); m = s["mics"]["cctv_hard"]; ok = m["text"] == s["text"]
    for i in range(int(1.6 * FPS)): frame(s["t"] + 17, "sent", None, sec, im, (f"received at {s['d']:.0f} m:  {m['text'] or 'nothing'}", ok))
    audio.append(y); prev = s["t"] + 24
for i in range(2 * FPS): frame(prev, "mission done")
ff.stdin.close(); ff.wait(); audio.append(np.zeros(max(0, int(frames / FPS * 48000) - sum(map(len, audio))))); y = (np.concatenate(audio) * 32000).astype("<i2")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", OUT + "/silent.mp4", "-f", "s16le", "-ar", "48000", "-ac", "1", "-i", "-", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", OUT + "/duburi_gazebo.mp4"], input=y.tobytes(), check=True); os.remove(OUT + "/silent.mp4")
print(f"duburi_gazebo.mp4: {frames / FPS:.0f} s")

# ---- the same message part at every distance, one after the other
pick = [s for d in (3, 10, 20, 30, 40, 50) for s in sends if s["what"] == "holding still" and round(s["d"]) == d]
if len(pick) > 1:
    Y = [np.clip(heard(s) * SCALE, -1, 1)[int(.45 * 48000):int(6.0 * 48000)] for s in pick]; loss = [s["level"] - pick[0]["level"] for s in pick]; gap = np.zeros(int(.8 * 48000)); n = len(pick); h = 590 // n
    base = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(base); d.text((40, 22), "What the waterproof CCTV mic on the bot gets", font=F(26, True), fill=INK)
    d.text((40, 60), f"{MODE} mode, 4.5 W. Calculated, not recorded. No automatic gain, one scale for all: far away it really is this quiet.", font=F(15), fill=DIM)
    d.text((40, 80), "What stays the same is the noise of the pool, the thrusters and the microphone itself.", font=F(15), fill=DIM)
    for i, (s, y) in enumerate(zip(pick, Y)):
        m = 112 + h * i + h // 2; d.text((40, m - 20), f"{s['d']:.0f} m", font=F(28, True), fill=INK); d.text((1140, m - 12), "loudest" if i == 0 else f"{loss[i]:.0f} dB", font=F(18, True), fill=DIM)
        for x, q in enumerate(np.array_split(y, 960)): d.line([(160 + x, m - q.max() * (h / 2 - 5)), (160 + x, m - q.min() * (h / 2 - 5))], fill=(38, 116, 112))
    a = np.concatenate([v for y in Y for v in (y, gap)])
    wavfile.write(OUT + "/distances.wav", 48000, (a * 32000).astype("<i2")); seg = len(Y[0]) + len(gap)
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", OUT + "/distances.wav", "-c:v", "libx264", "-crf", "22", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", OUT + "/distances.mp4"], stdin=subprocess.PIPE)
    for f in range(int(len(a) / 48000 * FPS)):
        im = base.copy(); d = ImageDraw.Draw(im); i, k = divmod(int(f / FPS * 48000), seg); y0 = 112 + h * i
        if i < n: d.rounded_rectangle([24, y0 + 3, W - 24, y0 + h - 3], 10, outline=ORG, width=3); x = 160 + min(960, 960 * k / len(Y[i])); d.line([(x, y0 + 8), (x, y0 + h - 8)], fill=INK, width=2)
        p.stdin.write(im.tobytes())
    p.stdin.close(); p.wait(); print("distances.mp4, distances.wav:", "  ".join(f"{s['d']:.0f} m {r:+.0f} dB" for s, r in zip(pick, loss)))

if os.path.exists(OUT + "/range.json"):
    q = json.load(open(OUT + "/range.json")); D, P = (5, 10, 20, 30, 40, 50), ("off", "holding still", "driving", "full power"); im = Image.new("RGB", (1690, 780), (255, 255, 255)); d = ImageDraw.Draw(im)
    d.text((40, 24), f"Messages read out of {q['N']}, 4.5 W from the corner, by what the bot's thrusters do (calculated)", font=F(24, True), fill=(25, 25, 25))
    for i, (m, name) in enumerate((("cctv_hard", "Waterproof CCTV mic"), ("cctv_soft", "CCTV mic, thin silicone cover"), ("piezo", "Piezo disc hydrophone"))):
        x0 = 40 + 550 * i; d.text((x0, 80), name, font=F(18, True), fill=(25, 25, 25))
        for a, D_ in enumerate(D): d.text((x0 + 150 + 62 * a, 116), f"{D_} m", font=F(14), fill=(100, 100, 100))
        for b, (mode, w) in enumerate((m_, w) for m_ in ("LOW", "WATER") for w in P):
            y0 = 142 + 74 * b + (18 if b > 3 else 0); d.text((x0, y0 + 14), mode, font=F(15, True), fill=(25, 25, 25)); d.text((x0, y0 + 36), w, font=F(14), fill=(100, 100, 100))
            for a, D_ in enumerate(D):
                v = q["table"][f"{m}|{w}|{mode}|{D_}"]; k = v / q["N"]; c = tuple(int(u + (g - u) * k) for u, g in zip((250, 214, 205), (28, 140, 96))); d.rounded_rectangle([x0 + 146 + 62 * a, y0, x0 + 202 + 62 * a, y0 + 64], 6, fill=c)
                d.text((x0 + 167 + 62 * a, y0 + 19), str(v), font=F(21, True), fill=(255, 255, 255) if k > .55 else (60, 20, 15))
    im.save(OUT + "/range.png"); print("range.png")
