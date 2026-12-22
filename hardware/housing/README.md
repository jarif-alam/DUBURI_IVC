# Exciter housing (PETG 3D print)

পানির নিচের sender-এর exciter রাখার বাক্স। শুধু সামনের acrylic জানালা কাঁপে, বাকি body স্থির থাকে।

**এখনো print করে পানিতে পরীক্ষা করা হয়নি।** মাপ, জোড়া আর শক্তি হিসাব করে দেখা হয়েছে (`housing.py`)। Exciter ভরার আগে অবশ্যই leak test করো।

## দুইটা version

| Version | কী | অবস্থা |
|---|---|---|
| [`acrylic/`](acrylic/) | PETG body + acrylic জানালা (নিচের পুরো গাইড এটার জন্য) | তৈরি |
| [`petg/`](petg/) | **সব PETG:** mug (সামনের মুখ 5 mm, এটাই কাঁপে) + lid, একটা O-ring, 120 mm rod | **খসড়া**, গাইড এখনো লেখা হয়নি |

![Full PETG, draft](petg/img/cut.png)

## Acrylic version

![Section](acrylic/img/section.png)

| বন্ধ অবস্থা | কেটে দেখানো | খুলে দেখানো |
|---|---|---|
| ![Closed](acrylic/img/closed.png) | ![Cut](acrylic/img/cut.png) | ![Exploded](acrylic/img/exploded.png) |

## কোন file কী কাজে

| File | কাজ |
|---|---|
| [`acrylic/step/00_assembly.step`](acrylic/step/00_assembly.step) | পুরো জিনিস একসাথে, CAD-এ খোলার জন্য (Fusion 360, SolidWorks, FreeCAD, Onshape) |
| [`acrylic/step/01_body.step`](acrylic/step/01_body.step), [`02_front_ring.step`](acrylic/step/02_front_ring.step), [`03_lid.step`](acrylic/step/03_lid.step) | আলাদা part, বদলাতে চাইলে |
| [`acrylic/stl/`](acrylic/stl/) | Print করার 3টা file, ঠিক দিকে শোয়ানো আছে |
| [`acrylic/dxf/window_acrylic_4mm_laser.dxf`](acrylic/dxf/window_acrylic_4mm_laser.dxf) | জানালা laser cut করার জন্য |
| [`acrylic/dxf/gasket_rubber_1mm.dxf`](acrylic/dxf/gasket_rubber_1mm.dxf) | Rubber gasket কাটার মাপ |
| [`housing.py`](housing.py) | সব মাপ এক জায়গায়। বদলে চালালে নতুন file হয় |

## কেন এই design

| সিদ্ধান্ত | কারণ |
|---|---|
| **শুধু জানালা কাঁপে** | পুরো body কাঁপলে সামনে-পেছনের চাপ কাটাকাটি করে, শব্দ কমে |
| **ভেতরে 74 mm** | 50 mm exciter-ও ঢোকে, পাশে 12 mm ফাঁক থাকে। এর চেয়ে বড় জানালা বেশি পানি ঠেলতে গিয়ে কম নড়ে |
| **জানালার নিচে rubber gasket আর O-ring** | জানালা নরম জিনিসে বসে, তাই কাঁপন body-তে কম যায় |
| **জানালা epoxy দিয়ে না, চেপে ধরা** | PETG-তে epoxy ভালো ধরে না। খোলা যায় বলে 3, 4, 5, 6 mm জানালা বদলে পরীক্ষাও করা যায় |
| **প্যাঁচের ঢাকনা না, O-ring** | Print করা প্যাঁচে সূক্ষ্ম ফাঁক থাকে, পানি ঢোকে |
| **বাইরে 6টা M4 rod** | 3D print স্তরে স্তরে টানলে ছেঁড়ে, চাপলে শক্ত থাকে। Rod body-কে সবসময় চেপে রাখে। Rod-এর গর্ত সিলের বাইরে, তাই ওখান দিয়ে পানি ঢোকে না |
| **8 mm মোটা দেয়াল** | পানি চুঁইয়ে ঢোকা কঠিন, O-ring-এর খাঁজের জায়গা হয়, আর ওজন বাড়ায় tube প্রায় ভাসে না |
| **সামনের মুখ 45° ঢালু** | বুদবুদ আটকে থাকে না (বুদবুদ শব্দ আটকায়), support ছাড়া print হয় |
| **ছয়কোনা** | টেবিলে গড়ায় না |
| **Rod পেছনে ~25 mm বেশি** | ROV frame বা ভার ওখানেই nut দিয়ে লাগানো যায় |

## হিসাব (`python3 housing.py`)

| | ফল |
|---|---|
| 5 m গভীরে জানালার stress | 3–5 MPa (acrylic ভাঙে ~70-এ) |
| Ring আর lid বাঁকার stress | ~8 MPa (PETG ~45) |
| O-ring চাপা পড়ে | 25% |
| ওজন (exciter ~150 g ধরে) | ~650 g, পানি সরায় ~645 g, অর্থাৎ **প্রায় ভাসেও না ডোবেও না** |

Exciter-এর ওজন আর উচ্চতা (38 mm পর্যন্ত ধরা আছে) listing থেকে জানা যায়নি। হাতে পেলে মেপে `EXC_BODY_H` মিলিয়ে নাও।

## কী কিনবে

| জিনিস | পরিমাণ |
|---|---|
| PETG filament | ~400 g |
| Acrylic গোল disc 90 × 4 mm | 2–3টা |
| O-ring **75 × 3 mm** (ভেতরের ব্যাস 75, মোটা 3) | 2টা + বাড়তি। না পেলে 3 mm rubber cord 245 mm কেটে super glue দিয়ে জোড়া দাও |
| Rubber sheet 1 mm (গাড়ির পুরনো tube চলবে) | 90 mm গোল |
| M4 stainless threaded rod, 130 mm | 6টা (1 m rod থেকে 7টা হয়) |
| M4 nut 12টা, washer 12টা | |
| PG7 cable gland | 1টা |
| 2-part epoxy, silicone grease, silica gel | |

## Print setting (PETG)

- Layer 0.2 mm, nozzle 0.4 mm, **infill 100%**, wall 6 বা বেশি (body-তে পুরোটাই wall হলে সবচেয়ে ভালো)
- Top surface pattern: **Concentric** (O-ring-এর খাঁজের তলা মসৃণ হয়)
- **Support লাগবে না।** STL যেভাবে আছে সেভাবেই রাখো
- Fan কম (30–50%), nozzle temperature filament-এর উপরের দিকে, যাতে স্তরগুলো ভালো জোড়া লাগে
- Filament শুকনো রাখো। ভেজা PETG-তে ছোট ছিদ্র হয়
- Bed লাগবে অন্তত 125 × 125 mm

**আগে front ring print করো** (সবচেয়ে ছোট)। Acrylic disc বসে কিনা দেখো, তারপর বাকিগুলো।

## জোড়া লাগানো

1. O-ring-এর দুই খাঁজের তলা 400 নম্বর শিরিষ কাগজে মসৃণ করো। বাইরের গায়ে পাতলা epoxy মাখালে ছোট ছিদ্র বন্ধ হয়।
2. O-ring-এ silicone grease মাখিয়ে খাঁজে বসাও।
3. Front ring উল্টে রাখো → gasket → জানালা → body (খাঁজওয়ালা দিক জানালার দিকে) → lid → rod আর nut।
4. Nut আড়াআড়ি ক্রমে অল্প অল্প করে টাইট করো। জানালা দিয়ে O-ring চ্যাপ্টা হওয়া দেখা যায়। জানালা body ছুঁলেই থামো, **বেশি টাইট করলে acrylic ফাটে**।
5. Gland-এ তার লাগিয়ে **খালি অবস্থায় leak test:** ভেতরে শুকনো টিস্যু, বালতিতে 30 মিনিট, তারপর কাজের গভীরতায় 1 ঘণ্টা।
6. টিস্যু শুকনো থাকলে খোলো। Exciter-এর পা জানালার মাঝখানে পাতলা epoxy দিয়ে লাগাও, ভার দিয়ে 24 ঘণ্টা।
7. তার solder করো, silica gel দাও, আবার বন্ধ করে ছোট একটা leak test করো।

পরদিন আর প্রতিবার নামানোর আগে nut দেখে নাও, PETG চাপে আস্তে আস্তে একটু বসে।

**গরম:** বাক্স ছোট আর বন্ধ, তাই পুরো volume-এ একটানা অনেকক্ষণ পাঠিও না। PETG ~75 °C-এ নরম হয়।

## মাপ বদলানো

```bash
pip install cadquery trimesh matplotlib
```

```bash
python3 hardware/housing/housing.py
```

```bash
python3 hardware/housing/render.py
```
