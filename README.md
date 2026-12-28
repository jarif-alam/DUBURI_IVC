# DUBURI IVC: শব্দ দিয়ে টেক্সট পাঠানো (বাতাসে ও পানির নিচে)

একটা PC-তে লেখা টাইপ করো। ESP32 সেটাকে 24টা সুরের শব্দে বদলে speaker বা exciter দিয়ে বাজায়।
অন্য পাশে mic শোনে, আরেকটা ESP32 শব্দ থেকে লেখা ফিরিয়ে আনে, আর দ্বিতীয় PC-র web page-এ লেখাটা দেখায়।
বাতাসে আর পানির নিচে, দুই জায়গাতেই চলে। Internet লাগে না।

```
PC 1 (sender.html) ─USB─ ESP32 ─ amplifier ─ speaker/exciter  ))) শব্দ )))  mic ─ amplifier ─ ESP32 ─USB─ PC 2 (receiver.html)
```

---

## কোথায় কী পাবে

| আমি চাই… | এখানে যাও |
|---|---|
| **Circuit বানাতে (ছবি দেখে)** | [`docs/wiring/`](docs/wiring/): সব breadboard ছবি, নিচে তালিকা আছে |
| **কোন তার কোন গর্তে, ধাপে ধাপে tick দিয়ে** | [`docs/connection_guide.html`](docs/connection_guide.html) (download করে browser-এ খোলো) |
| **প্রতিটা জিনিসের গর্তের তালিকা (লেখায়)** | [`docs/wiring/placement.md`](docs/wiring/placement.md) |
| **পানির নিচের exciter housing (CAD, 3D print)** | [`hardware/housing/`](hardware/housing/): STEP, STL, মাপ আর কারণ |
| **ESP32-এ code upload করতে** | [`firmware/DuburiModem/`](firmware/DuburiModem/), নিচে "Firmware" অংশ |
| **পাঠাতে / পেতে (PC-র page)** | [`pc/sender.html`](pc/sender.html), [`pc/receiver.html`](pc/receiver.html) |
| **ফোন দিয়ে শুনতে** | [`pc/phone_receiver.html`](pc/phone_receiver.html) |
| **পুরো বাংলা গাইড (কেনাকাটা, wiring, test, সমস্যা)** | [`docs/TEXT_MODEM_GUIDE.md`](docs/TEXT_MODEM_GUIDE.md) |
| **System কীভাবে কাজ করে (engineering document)** | [`docs/DUBURI_Technical_Design.pdf`](docs/DUBURI_Technical_Design.pdf) |
| **একটা অক্ষর কীভাবে সুর হয় (নতুনদের জন্য)** | [`docs/L_theke_tone_BN.pdf`](docs/L_theke_tone_BN.pdf) (বাংলা), [`docs/L_to_tones_EN.pdf`](docs/L_to_tones_EN.pdf) (English) |
| **Serial command-এর তালিকা** | [`docs/SERIAL_PROTOCOL.md`](docs/SERIAL_PROTOCOL.md) |

---

## তিনটা mode

দুই board **একই mode-এ** থাকতে হবে। Page-এর **Medium** বোতাম দিয়ে বা serial-এ `mode air` / `mode water` / `mode low` লিখে বদলানো যায়।

| Mode | সুর | এক packet (2 অক্ষর) | কখন |
|---|---|---|---|
| **AIR** | 3–8.75 kHz | 2.56 s | ঘরে, বাতাসে |
| **WATER** | 3–8.75 kHz | 1.28 s (সবচেয়ে দ্রুত) | পানিতে, যখন mic উঁচু সুর ভালো শোনে |
| **LOW** | 1.5–4.4 kHz | 2.56 s | পানিতে, যখন mic শুধু নিচু সুর শোনে (যেমন VB-SP06) |

কোন mode দেবে, জানতে receiver page-এর **Channel test** চালাও। Page নিজেই বলে দেয় (নিচে ছবি)।

---

## Circuit (wiring ছবি)

### পানির নিচের sender (ESP32 → XH-M542 → exciter), trimmer ছাড়া

![Underwater transmitter, no trimmer](docs/wiring/tx_water_notrim_wiring.png)

### Receiver: VB-SP06 mic + LM386

![Receiver, VB-SP06 + LM386](docs/wiring/rx_vbsp06_lm386_wiring.png)

### সব circuit-এর তালিকা

| ছবি | কী | কোথায় |
|---|---|---|
| [`tx_water_notrim_wiring.png`](docs/wiring/tx_water_notrim_wiring.png) | **Sender, পানির নিচে, trimmer ছাড়া** (XH-M542 12 V + exciter tube) | পানি |
| [`tx_esp_only_wiring.png`](docs/wiring/tx_esp_only_wiring.png) | গান বাজানো: PC → USB → ESP32 → amp, বাড়তি কোনো part ছাড়া | পানি / বাতাস |
| [`tx_music_wiring.png`](docs/wiring/tx_music_wiring.png) | গান বাজানো: phone-এর 3.5 mm plug থেকে | পানি / বাতাস |
| [`tx_water_wiring.png`](docs/wiring/tx_water_wiring.png) | Sender, পানির নিচে, RV1 trimmer সহ | পানি |
| [`tx_wiring.png`](docs/wiring/tx_wiring.png) | Sender, বাতাসে (PAM8403 5 V + speaker) | বাতাস |
| [`rx_vbsp06_lm386_wiring.png`](docs/wiring/rx_vbsp06_lm386_wiring.png) | **Receiver: VB-SP06 mic + 22 nF + LM386** (12 V buck) | পানি / বাতাস |
| [`rx_vbsp06_wiring.png`](docs/wiring/rx_vbsp06_wiring.png) | Receiver: শুধু VB-SP06 mic (LM386 ছাড়া) | বাতাস, কাছে |
| [`rx_water_wiring.png`](docs/wiring/rx_water_wiring.png) | Receiver: piezo hydrophone + LM358 preamp | পানি |
| [`rx_water_max9814_wiring.png`](docs/wiring/rx_water_max9814_wiring.png) | Receiver: piezo hydrophone + MAX9814 | পানি |
| [`rx_wiring.png`](docs/wiring/rx_wiring.png) | Receiver: MAX9814 mic module | বাতাস |
| [`system_overview.png`](docs/wiring/system_overview.png) | পুরো system একনজরে | — |

সব ছবি একসাথে দেখতে: [`docs/wiring/README.md`](docs/wiring/README.md)।

**সব circuit-এর জন্য সাধারণ নিয়ম:**
- ESP32 চলে PC-র USB থেকে। Amplifier আর mic চলে নিজের adapter বা battery থেকে। শুধু **GND সবার মধ্যে জোড়া**।
- 12 V কখনো ESP32 বা breadboard-এর rail-এ যাবে না।
- XH-M542 বা PAM8403-এর speaker output-এর কোনো তার GND-এ লাগাবে না।
- Volume শূন্য থেকে শুরু করো। Receiver-এ SNR 15–20 dB হলে আর বাড়াবে না।

---

## Firmware (ESP32)

**দুই board-এ একই firmware যায়।** শুধু `config.h`-এ `NODE_ID` আলাদা।

1. Arduino IDE 2.x → File → Preferences → Boards Manager URL:
   `https://espressif.github.io/arduino-esp32/package_esp32_index.json`
   → Boards Manager-এ "esp32 by Espressif Systems" **3.x** install করো।
2. [`firmware/DuburiModem/DuburiModem.ino`](firmware/DuburiModem/DuburiModem.ino) খোলো। Board: **ESP32 Dev Module**।
3. [`config.h`](firmware/DuburiModem/config.h):
   - Sender board: `NODE_ID 1`, `PEER_ID 2`
   - Receiver board: `NODE_ID 2`, `PEER_ID 1`
4. Upload করো। তারপর **Serial Monitor বন্ধ করো**, নাহলে web page port খুলতে পারবে না।

| Pin | কাজ |
|---|---|
| **D25** | সুর বের হয় (sender) → RC filter → amplifier |
| **D34** | শব্দ ঢোকে (receiver), ADC |
| **GND** | সবার সাথে common ground |

### গান বাজানোর firmware

[`firmware/DuburiMusic/`](firmware/DuburiMusic/) ESP32-কে USB speaker বানায়। একইভাবে upload করো, তারপর Chrome বা Edge-এ [`pc/music.html`](pc/music.html) খুলে গান বাছো, বা **Play a tab's sound** দিয়ে YouTube-এর tab-এর শব্দ বাজাও।
D25-এর signal ইচ্ছা করে ছোট (0.25 V) রাখা, যাতে exciter না পোড়ে। লেখা পাঠাতে হলে আবার `DuburiModem` upload করতে হবে।

---

## Web page

Chrome বা Edge-এ file খোলো → **Connect board** → ESP32-এর port বেছে নাও। Board ছাড়া দেখতে চাইলে **Demo** চালু করো।

| Sender (PC 1) | Receiver (PC 2) |
|---|---|
| ![Sender page](docs/screenshots/sender_page.png) | ![Receiver page](docs/screenshots/receiver_page.png) |

| Channel test (receiver page) | ফোন receiver |
|---|---|
| ![Channel test](docs/screenshots/channel_test_example.png) | <img src="docs/screenshots/phone_receiver_page.png" alt="Phone receiver" width="260"> |

- **Board ছাড়া:** sender-এ "Use this computer's speaker", receiver-এ "Use this computer's microphone"। ল্যাপটপের নিজের speaker/mic দিয়েই চলে (AIR/WATER)।
- **ফোন:** `phone_receiver.html` https link থেকে খুলতে হয় (mic permission-এর জন্য)। গাইডের অধ্যায় 6.2।

---

## Folder-এর মানচিত্র

```
duburi_ivc/
├── firmware/DuburiModem/     ESP32 code (config.h শুধু এটাই বদলাও)
├── hardware/housing/         exciter housing: STEP, STL, DXF, CAD script
├── pc/                       sender.html, receiver.html, phone_receiver.html
│   └── test/                 page-এর automatic test
├── docs/
│   ├── wiring/               সব breadboard ছবি (.png), placement.md, ছবি বানানোর script
│   ├── screenshots/          page-এর ছবি
│   ├── connection_guide.html ধাপে ধাপে wiring checklist
│   ├── TEXT_MODEM_GUIDE.md   পুরো বাংলা গাইড
│   ├── SERIAL_PROTOCOL.md    serial command
│   ├── DUBURI_Technical_Design.pdf   engineering document
│   ├── L_theke_tone_BN.pdf / L_to_tones_EN.pdf   "একটা অক্ষর কীভাবে সুর হয়"
│   └── DUBURI_IVC_Guide.pdf  প্রথম দিকের (অক্টোবর) গাইড, পুরনো hardware; ইতিহাসের জন্য রাখা
├── sim/                      computer-এ virtual pool / ঘর simulation আর তার ফল
└── tests/                    modem code-এর unit test (C)
```

---

## Developer-দের জন্য: test আর আবার বানানো

```bash
make -C tests && ./tests/test_core && ./tests/test_text   # modem unit test (+ sim/libamcore.so)
node pc/test/ui_test.js                                    # web page test (Playwright + Chromium)
node pc/test/audio_test.js                                 # ল্যাপটপ speaker/mic mode
node pc/test/phone_test.js                                 # ফোন receiver
python3 pc/test/make_vectors.py && node pc/test/amcore_test.js   # JavaScript modem == C modem
python3 sim/run_sim.py                                     # virtual pool (~5 min)
python3 sim/air_sim.py                                     # virtual ঘর (AIR)
python3 sim/low_band_sim.py                                # LOW বনাম WATER, দুর্বল mic
python3 docs/wiring/wiring.py                              # wiring ছবি + connection check + placement.md
python3 docs/wiring/build_connection_guide.py              # docs/connection_guide.html
node docs/explainer/build_explainer.js                     # "L" explainer PDF
python3 pc/sync_common.py                                  # sender.html-এর common অংশ বাকি page-এ কপি
```

Python package: `numpy scipy matplotlib schemdraw`।

## অবস্থা

- Firmware 2.1 (AIR / WATER / LOW, channel test, দুই copy মিলিয়ে decode)। সব unit আর page test pass করে।
- Simulation-এ দুর্বল mic-এ LOW mode WATER-এর চেয়ে 15–25 dB বেশি margin দেয় ([`sim/results/low_band_stress.txt`](sim/results/low_band_stress.txt))।
- **আসল pool-এ এখনো পুরো পরীক্ষা হয়নি।** প্রথমে Channel test চালাও, তারপর mode বেছে নাও।
