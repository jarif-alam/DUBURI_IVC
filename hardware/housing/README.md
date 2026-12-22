# Exciter housing (PETG 3D print)

পানির নিচের sender-এর exciter রাখার বাক্স। **একটা mug আর একটা টাইট ঢাকনা**, দুটোই PETG। Screw নেই।

**এখনো print করে পানিতে পরীক্ষা করা হয়নি।** মাপ, জোড়া আর শক্তি হিসাব করে দেখা (`mug.py`)। Exciter লাগানোর আগে অবশ্যই leak test করো।

| কেটে দেখানো | খুলে দেখানো |
|---|---|
| ![Cut](mug/img/cut.png) | ![Exploded](mug/img/exploded.png) |

## কোন file কী কাজে

| File | কাজ |
|---|---|
| [`mug/step/00_assembly.step`](mug/step/00_assembly.step) | পুরোটা একসাথে, CAD-এ খোলার জন্য (Fusion 360, SolidWorks, FreeCAD, Onshape) |
| [`mug/step/01_mug.step`](mug/step/01_mug.step), [`02_lid.step`](mug/step/02_lid.step) | আলাদা part, বদলাতে চাইলে |
| [`mug/stl/01_mug.stl`](mug/stl/01_mug.stl), [`02_lid.stl`](mug/stl/02_lid.stl) | Print করার file, ঠিক দিকে শোয়ানো |
| [`mug.py`](mug.py) | সব মাপ এক জায়গায়। বদলে চালালে নতুন file হয় |
| [`vibration_sim.py`](vibration_sim.py) | পানিতে বাক্স কীভাবে কাঁপে, তার simulation |
| [`acrylic/`](acrylic/README.md) | বিকল্প: acrylic জানালা + 6টা rod |

## মাপ

| | |
|---|---|
| Mug | বাইরে 90 mm, ভেতরে 66 mm, উঁচু 76 mm |
| যে মুখটা কাঁপে (mug-এর তলা) | 6 mm পুরু |
| দেয়াল | 12 mm (মুখের কাছে 7 mm) |
| ঢাকনা | 98 mm, 17 mm ভেতরে ঢোকে |

## কেন এই design

| সিদ্ধান্ত | কারণ |
|---|---|
| **মুখ আর body এক টুকরা** | সামনে কোনো জোড়া নেই, তাই ওখান দিয়ে পানি ঢোকার পথ নেই |
| **মুখ 6 mm, দেয়াল 12 mm** | Simulation-এ সামনের শব্দ 5 mm মুখ + 8 mm দেয়ালের চেয়ে গড়ে ~5 dB বেশি (3–8.75 kHz) |
| **ঢাকনার গায়ে 2টা O-ring** | ঢাকনা ঢুকলেই O-ring চেপে বসে। একটা ফেল করলে আরেকটা আছে |
| **লক লাগে না** | পানির চাপই ঢাকনা ভেতরে ঠেলে: 1 m-এ ~45 N, 5 m-এ ~220 N (~22 kg) |
| **ঢাকনার ধার 4 mm বেরিয়ে থাকে** | আঙুল দিয়ে টেনে খোলার জন্য |
| **ভেতরে নিচু গোল বেড়া** | Exciter মাঝখানে বসে, epoxy পাশ থেকেও ধরে |
| **ওজন ≈ সরানো পানি (~520 g)** | প্রায় ভাসেও না, ডোবেও না (exciter 150 g ধরে) |

**পুরো body কি কাঁপে?** হ্যাঁ। Simulation-এ body কাঁপে মুখের প্রায় অর্ধেক গতিতে। Body একদম স্থির রাখতে পারলে সামনে ~2.5 dB বেশি শব্দ যেত। Simulation-এ exciter-কে সমান জোরের ধাক্কা ধরা হয়েছে, আসল মাপ না। তাই এটা এক design-এর সাথে আরেকটার তুলনার জন্য, আসল শব্দের পরিমাণ না।

## কী কিনবে

| জিনিস | পরিমাণ |
|---|---|
| PETG filament | ~400 g |
| O-ring **70 × 3 mm** (ভেতরের ব্যাস 70, মোটা 3) | 2টা + বাড়তি |
| PG7 cable gland | 1টা |
| 2-part epoxy, silicone grease, silica gel, electrical tape | |

## Print setting

- Layer 0.2 mm, nozzle 0.4 mm, **infill 100%**, wall 6 বা বেশি
- **Support লাগবে না**, STL যেভাবে আছে সেভাবেই রাখো
- Fan কম (30–50%), nozzle temperature filament-এর উপরের দিকে
- Filament শুকনো রাখো, ভেজা PETG-তে ছোট ছিদ্র হয়
- **আগে lid print করো** (ছোট), O-ring খাঁজে বসে কিনা দেখো

## বানানো

1. **মসৃণ করো:** mug-এর মুখের ভেতরের 20 mm আর ঢাকনার খাঁজের তলা 400 নম্বর শিরিষ কাগজে ঘষো। Print-এর লম্বা seam-এর দাগ থাকলে পাতলা epoxy মাখিয়ে আবার ঘষো। **পানি ঢুকলে এই দাগ দিয়েই ঢুকবে।**
2. Mug-এর বাইরে, বিশেষ করে তলায়, পাতলা epoxy মাখাও। ছোট ছিদ্র বন্ধ হয়।
3. O-ring-এ silicone grease মাখিয়ে খাঁজে বসাও। Gland আর তার লাগাও।
4. **ঢাকনা লাগানো:** gland-এর nut ঢিলা রেখে ঢাকনা সোজা চেপে ঢোকাও (ভেতরের বাতাস তারের পাশ দিয়ে বের হয়), তারপর nut টাইট করো। খোলার সময়ও আগে nut ঢিলা করো।
5. **খালি অবস্থায় leak test:** ভেতরে শুকনো টিস্যু, বালতিতে 30 মিনিট, তারপর কাজের গভীরতায় 1 ঘণ্টা।
6. শুকনো থাকলে exciter লাগাও: বেড়ার ভেতরটা 120 নম্বর কাগজে ঘষে alcohol দিয়ে মোছো, পাতলা epoxy, ভার দিয়ে 24 ঘণ্টা। Exciter-এর পা আর শরীরের মাঝের ফাঁকে epoxy যেন না ঢোকে।
7. তার solder করো, silica gel দাও, বন্ধ করে আবার ছোট leak test।
8. ঢাকনা আর mug-এর জোড়ায় electrical tape পেঁচাও। পানির উপরে রোদে ভেতরের বাতাস গরম হলে ঢাকনাকে বাইরে ঠেলে (15 °C বাড়লে ~23 N)।

**গরম:** exciter-এর পা PETG-তে লেগে থাকে, আর PETG ~75 °C-এ নরম হয়। Firmware-এর WATER heat guard (50%) বন্ধ কোরো না।

**Exciter হাতে পেলে মাপো:** পা 34 mm আর মোট উচ্চতা 38 mm পর্যন্ত ধরা আছে। না মিললে `mug.py`-এর `RIM_ID` বা `DEPTH` বদলাও।

## মাপ বদলানো

```bash
pip install cadquery matplotlib scikit-fem
```

```bash
python3 hardware/housing/mug.py
```

```bash
python3 hardware/housing/render.py
```
