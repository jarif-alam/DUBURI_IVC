# Exciter housing (PETG 3D print)

পানির নিচের sender-এর exciter রাখার বাক্স। **একটা mug আর একটা ঘুরিয়ে লাগানো ঢাকনা**, দুটোই PETG। Screw নেই, O-ring নেই। পানি আটকায় পুরনো tyre tube কেটে বানানো একটা rubber ring।

**এখনো print করে পানিতে পরীক্ষা করা হয়নি।** মাপ, জোড়া আর শক্তি হিসাব করে দেখা (`mug.py`)। Exciter লাগানোর আগে অবশ্যই leak test করো।

| কেটে দেখানো | খুলে দেখানো |
|---|---|
| ![Cut](mug/img/cut.png) | ![Exploded](mug/img/exploded.png) |

## কোন file কী কাজে

| File | কাজ |
|---|---|
| [`mug/step/00_assembly.step`](mug/step/00_assembly.step) | পুরোটা একসাথে, CAD-এ খোলার জন্য (Fusion 360, SolidWorks, FreeCAD, Onshape) |
| [`mug/stl/03_test_ring.stl`](mug/stl/03_test_ring.stl) | **আগে এটা print করো।** শুধু প্যাঁচের অংশ, ঢাকনা মেলে কিনা দেখার জন্য |
| [`mug/stl/02_lid.stl`](mug/stl/02_lid.stl) | ঢাকনা |
| [`mug/stl/01_mug.stl`](mug/stl/01_mug.stl) | Mug |
| [`mug/stl/04_gasket_template.stl`](mug/stl/04_gasket_template.stl) | এটা বসিয়ে দাগ দিয়ে rubber কাটো; পরে শিরিষ কাগজ লাগিয়ে ঢাকনার খাঁজ সমান করো |
| [`mug/step/`](mug/step/) | আলাদা part, CAD-এ বদলাতে চাইলে |
| [`mug.py`](mug.py) | সব মাপ এক জায়গায়। বদলে চালালে নতুন file হয় |
| [`vibration_sim.py`](vibration_sim.py) | পানিতে বাক্স কীভাবে কাঁপে, তার simulation (আকার তুলনার জন্য) |
| [`sound_sim.py`](sound_sim.py), [`sound/`](sound/) | Exciter সহ পুরো mug-এর শব্দ, পানির নিচে (নিচে দেখো) |
| [`acrylic/`](acrylic/README.md) | বিকল্প: acrylic জানালা + 6টা rod |

## মাপ আর tolerance

| | |
|---|---|
| Mug | বাইরে 90 mm (প্যাঁচসহ 93.6), ভেতরে 66 mm, উঁচু 67 mm |
| যে মুখটা কাঁপে (mug-এর তলা) | 6 mm পুরু |
| দেয়াল | 12 mm |
| ঢাকনা | বাইরে 107 mm, উঁচু 23 mm |
| প্যাঁচ | ডান দিকে ঘোরালে লাগে, 2টা মুখ, এক পাকে 12 mm |
| প্যাঁচের মাথায় ফাঁক | প্রতি পাশে 0.50 mm |
| প্যাঁচের উপরে-নিচে ফাঁক | প্রতি পাশে 0.65 mm |
| **Printer-এর ভুল কতটা সয়** | **দুই part-ই সব দিকে 0.2 mm মোটা হলেও লাগে।** 0.2 mm চিকন হলেও 0.9 mm ধরে থাকে |
| Rubber ring | ভেতরে 69 mm, বাইরে 87 mm, **1.5–2.5 mm মোটা** |

## কেন এই design

| সিদ্ধান্ত | কারণ |
|---|---|
| **মুখ আর body এক টুকরা** | সামনে কোনো জোড়া নেই, তাই ওখান দিয়ে পানি ঢোকার পথ নেই |
| **মুখ 6 mm, দেয়াল 12 mm** | Simulation-এ সামনের শব্দ 5 mm মুখ + 8 mm দেয়ালের চেয়ে গড়ে ~4 dB বেশি (3–8.75 kHz) |
| **প্যাঁচ শুধু টানে, rubber পানি আটকায়** | Print করা প্যাঁচে ফাঁক থাকবেই, নাহলে ঘুরবে না। তাই শুধু প্যাঁচ দিয়ে পানি আটকানো যায় না |
| **Mug-এর মুখে 1.2 mm সরু উঁচু দাগ** | সব জোর এক সরু জায়গায় পড়ে, হাতে ঘুরিয়েই rubber চাপা যায় |
| **প্যাঁচের দুই পাশ 45°** | Support ছাড়া print হয় |
| **Mug-এর গা সমান** | Print সহজ, ঝুলে যাওয়ার জায়গা নেই |
| **ভেতরে নিচু গোল বেড়া** | Exciter মাঝখানে বসে, epoxy পাশ থেকেও ধরে |

পানির চাপ ঢাকনাকে mug-এর দিকেই ঠেলে (5 m-এ ~230 N), তাই নিচে গেলে rubber আরও চেপে বসে। পুরোটার ওজন সরানো পানির চেয়ে ~25 g বেশি, তাই আস্তে ডোবে (exciter 150 g ধরে)।

**পুরো body কি কাঁপে?** হ্যাঁ। Simulation-এ body কাঁপে মুখের প্রায় অর্ধেক গতিতে। Body একদম স্থির রাখতে পারলে সামনে ~2 dB বেশি শব্দ যেত। Simulation-এ exciter-কে সমান জোরের ধাক্কা ধরা হয়েছে, আসল মাপ না। তাই এটা এক design-এর সাথে আরেকটার তুলনার জন্য, আসল শব্দের পরিমাণ না।

## পানির নিচে শব্দ কেমন আসে (simulation)

![Waves](sound/waves.gif)

![Level](sound/sound_level.png)

Amp থেকে receiver পর্যন্ত পুরোটা হিসাব করা: 15 W → exciter → mug → 25×25×8 m পুলের echo → CCTV mic → firmware-এর নিজের receiver code। Exciter হিসেবে ধরা আছে [Dayton DAEX25FHE-4](https://soundimports.eu/en/dayton-audio-daex25fhe-4.html) (25 W, 4 Ω, 50.5 mm), কারণ আমাদেরটার datasheet নেই। **এটা হিসাব, পানিতে মাপা না।**

| শোনো ("HELLO") | WATER | LOW |
|---|---|---|
| Amp থেকে যা বের হয় | [mp3](sound/WATER_1_from_amp.mp3) | [mp3](sound/LOW_1_from_amp.mp3) |
| পানিতে, সামনে 1 m দূরে | [mp3](sound/WATER_2_water_1m.mp3) | [mp3](sound/LOW_2_water_1m.mp3) |
| পুলে 10 m দূরে, echo সহ | [mp3](sound/WATER_3_pool_10m.mp3) | [mp3](sound/LOW_3_pool_10m.mp3) |
| একই, পাশে thruster চলছে | [mp3](sound/WATER_4_pool_10m_thrusters.mp3) | [mp3](sound/LOW_4_pool_10m_thrusters.mp3) |

সব file-এর volume সমান করা, তাই কোনটা কত জোরে সেটা শুনে বোঝা যাবে না। সংখ্যা আছে [`sound/results.txt`](sound/results.txt)-এ।

- সামনে 1 m-এ গড়ে **149–155 dB re 1 µPa** (পানির dB, বাতাসের dB-র সাথে মেলানো যায় না)।
- PETG কত শক্ত, coil কত জোরালো, এসব এলোমেলো বদলে 16টা mug দেখা হয়েছে। 5–30 m দূরে, যেকোনো দিকে ঘোরানো, একবার পাঠানো packet: 15 W-এ **LOW 96-এর মধ্যে 96**, WATER 96-এর মধ্যে 94। Firmware প্রতিটা packet দুইবার পাঠায়।
- **LOW বেশি নির্ভরযোগ্য।** WATER-এর 8 kHz-এর উপরের কিছু tone কোনো কোনো mug-এ খুব দুর্বল।
- 15 W-এর বদলে 1.5 W দিলেও প্রায় সব packet আসে, তাই volume কমিয়ে শুরু করো। Exciter কম গরম হবে।

**যা জানা নেই:** আসল exciter-এর জোর, mic পানির নিচে কতটা শোনে, আঠা কেমন লাগল। Exciter-এর মাপ পেলে `sound_sim.py`-এর `RE ... MMAG` বদলে আবার চালাও (~4 মিনিট)।

## কী লাগবে

| জিনিস | পরিমাণ |
|---|---|
| PETG filament | ~430 g (test ring আর template সহ) |
| Tyre tube-এর rubber, 1.5–2.5 mm মোটা | 1 টুকরা, কমপক্ষে 9 × 9 cm |
| PG7 cable gland | 1টা |
| 2-part epoxy, silicone grease, rubber solution (puncture-এর আঠা), শিরিষ কাগজ, silica gel | |

**Tube কোনটা:** গাড়ি বা motorcycle-এর। Cycle-এর tube সাধারণত বেশি পাতলা আর সরু। এমন জায়গা কাটো যেখানে উঁচু দাগ, লেখা বা জোড়া নেই।

## Print setting

- Layer 0.2 mm, nozzle 0.4 mm, **infill 100%**, wall 6 বা বেশি
- **Top/bottom pattern: Concentric।** সোজা দাগ হলে rubber-এর নিচ দিয়ে পানি যাওয়ার পথ হয়
- **Support লাগবে না**, STL যেভাবে আছে সেভাবেই রাখো
- Fan কম (30–50%), nozzle temperature filament-এর উপরের দিকে
- Filament শুকনো রাখো, ভেজা PETG-তে ছোট ছিদ্র হয়

**ক্রম:** test ring → ঢাকনা → দুটো ঘুরিয়ে মেলাও → তারপর mug। আটকে গেলে `mug.py`-এ `CLR_R` আর `CLR_A` 0.1 করে বাড়াও।

## বানানো

1. **Mug-এর মুখের উঁচু দাগটা সমান করো:** কাচের উপর 400 নম্বর শিরিষ কাগজ রেখে mug উপুড় করে হালকা ঘষো, যতক্ষণ দাগের পুরো গোলটা সমান ঘোলা না হয়।
2. **ঢাকনার খাঁজ সমান করো:** gasket template-এর নিচে শিরিষ কাগজ লাগিয়ে খাঁজে বসিয়ে ঘোরাও।
3. Mug-এর বাইরে, বিশেষ করে তলায়, পাতলা epoxy মাখাও। ছোট ছিদ্র বন্ধ হয়। প্যাঁচে আর মুখের দাগে লাগিও না।
4. Template বসিয়ে rubber কাটো। পেছনে rubber solution দিয়ে ঢাকনার খাঁজে বসাও, ভাঁজ যেন না থাকে।
5. Gland আর তার লাগাও। তার একটু ঢিলা রাখো, ঢাকনা পাক খেলে তারও পাক খায়।
6. **ঢাকনা লাগানো:** প্যাঁচে আর মুখের দাগে silicone grease মাখাও (grease ছাড়া প্রায় তিন গুণ জোর লাগে)। Gland-এর nut ঢিলা রাখো। **ঢাকনা সোজা ধরে আগে উল্টা দিকে ঘোরাও, টুপ করে একটু নামলে তারপর ডান দিকে ঘোরাও।** বাঁকা বসলে বা মাঝপথে আটকালে জোর কোরো না, খুলে আবার শুরু করো। **Rubber ছোঁয়ার পর আর মাত্র 5–10° ঘোরালেই হয়** (হাতে বেশ শক্ত লাগবে)। তারপর nut টাইট করো।
7. 10 মিনিট পর আরেকবার টাইট করো, rubber একটু বসে যায়। এবার ঢাকনা আর mug-এ marker দিয়ে সোজা একটা দাগ টানো। **প্রতিবার নামানোর আগে দেখো দুই দাগ মিলে আছে কিনা।** সরে গেলে ঢাকনা ঢিলা হয়েছে। বাড়তি নিরাপত্তার জন্য জোড়ায় tape পেঁচাও, আলাদা কোনো লক নেই।
8. **খালি অবস্থায় leak test:** ভেতরে শুকনো টিস্যু, বালতিতে 30 মিনিট, তারপর কাজের গভীরতায় 1 ঘণ্টা।
9. শুকনো থাকলে exciter লাগাও: বেড়ার ভেতরটা 120 নম্বর কাগজে ঘষে alcohol দিয়ে মোছো, পাতলা epoxy, ভার দিয়ে 24 ঘণ্টা। Exciter-এর পা আর শরীরের মাঝের ফাঁকে epoxy যেন না ঢোকে।
10. তার solder করো, silica gel দাও, বন্ধ করে আবার ছোট leak test।

Mug ভেজা হাতে পিছলালে tube-এর আরেকটা টুকরা পেঁচিয়ে ধরো।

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

```bash
python3 hardware/housing/sound_sim.py
```
