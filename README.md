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
| **ESP32-এ code upload করতে** | Sender: [`firmware/DuburiSender/`](firmware/DuburiSender/), receiver: [`firmware/DuburiModem/`](firmware/DuburiModem/), নিচে "Firmware" অংশ |
| **পাঠাতে / পেতে (PC-র page)** | [`pc/sender.html`](pc/sender.html), [`pc/receiver.html`](pc/receiver.html) |
| **শুধু 10 kHz-এর উপরের সুরে** | [`pc/sender_HIGH.html`](pc/sender_HIGH.html), [`pc/receiver_HIGH.html`](pc/receiver_HIGH.html) |
| **সবচেয়ে দূরে: শুধু R, G, B, যেকোনো order-এ** | [`pc/sender_RGB.html`](pc/sender_RGB.html), [`pc/receiver_RGB.html`](pc/receiver_RGB.html) |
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

**শুধু উঁচু সুর:** `sender_HIGH.html` আর `receiver_HIGH.html` (বেগুনি রঙের page) সব সুর 10 kHz-এর উপরে রাখে: AIR আর WATER 10.25–14.3 kHz, **HIGH 15 kHz-এর উপরে** (সবচেয়ে দুর্বল)। Sender board-এ একই `DuburiSender` থাকে, নতুন কিছু upload লাগে না। Receiver-এ mic লাগে **computer-এ** (mic socket বা USB sound card): ESP32 receiver এই সুর শোনে না। দুই দিকেই HIGH page খুলতে হবে।

**সবচেয়ে দূরে (RGB):** `sender_RGB.html` আর `receiver_RGB.html` শুধু R, G, B এই তিন অক্ষর যেকোনো order-এ পাঠায়। 12টা সুর: START, R, G, B প্রত্যেকের ৩টা করে (2.8–3.3, 5.3–5.7 আর 6.8–7.3 kHz-এ)। ৩টার যেকোনো একটা শুনলেই চলে, প্রতিটা অক্ষর 2 s, আর receiver কয়েকবারের শব্দ যোগ করে। Simulation-এ LOW-এর চেয়ে প্রায় 15–18 dB দুর্বল শব্দেও পড়তে পারে ([`sim/rgb_sim.py`](sim/rgb_sim.py))। Sender-এ একই `DuburiSender`; receiver-এ `DuburiModem` 2.3, অথবা mic সরাসরি computer-এ। VS Code বা bot-এর computer-এ চালাতে [`pc/rgb_receiver.py`](pc/rgb_receiver.py) (Python)।

কোন mode দেবে, জানতে সাধারণ receiver page-এর **Channel test** চালাও। Page নিজেই বলে দেয় (নিচে ছবি)।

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
| [`tx_esp_only_wiring.png`](docs/wiring/tx_esp_only_wiring.png) | **Sender + গান, সবচেয়ে সহজ:** PC → USB → ESP32 → amp, বাড়তি কোনো part ছাড়া | পানি / বাতাস |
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

দুটো firmware আছে:

| Firmware | কোন board-এ | Circuit |
|---|---|---|
| [`DuburiSender`](firmware/DuburiSender/DuburiSender.ino) | sender: লেখা পাঠায় **আর** YouTube / গান বাজায় | [শুধু ESP32 + amp](docs/wiring/tx_esp_only_wiring.png) |
| [`DuburiModem`](firmware/DuburiModem/DuburiModem.ino) | receiver। Sender হিসেবেও চলে, তবে শুধু filter-ওয়ালা circuit-এ | বাকি সব circuit |

দুটোর সুর আর packet হুবহু এক, তাই একটা আরেকটার কথা বোঝে।

**Upload করা:**

1. Arduino IDE 2.x → File → Preferences → Boards Manager URL:
   `https://espressif.github.io/arduino-esp32/package_esp32_index.json`
   → Boards Manager-এ "esp32 by Espressif Systems" **3.x** install করো।
2. `.ino` ফাইলটা খোলো। Board: **ESP32 Dev Module**।
3. `DuburiSender` যেমন আছে তেমনই upload করো (`NODE_ID 1`)। `DuburiModem` হলে [`config.h`](firmware/DuburiModem/config.h)-এ:
   - Sender board: `NODE_ID 1`, `PEER_ID 2`
   - Receiver board: `NODE_ID 2`, `PEER_ID 1`
4. Upload করো। তারপর **Serial Monitor বন্ধ করো**, নাহলে web page port খুলতে পারবে না।

| Pin | কাজ |
|---|---|
| **D25** | সুর বের হয় (sender) → RC filter → amplifier |
| **D34** | শব্দ ঢোকে (receiver), ADC |
| **GND** | সবার সাথে common ground |

### DuburiSender: লেখা আর গান একসাথে

- Chrome বা Edge-এ [`pc/sender.html`](pc/sender.html) → **Connect board**। লেখা পাঠাও, অথবা **Play a tab's sound** দিয়ে YouTube-এর tab, বা **Choose songs** দিয়ে PC-র গান বাজাও।
- গান চলার মাঝে লেখা পাঠালে গান থামে, লেখা যায়, তারপর গান আবার চলে।
- শব্দ বাড়ানো-কমানো শুধু amplifier-এর VOL knob দিয়ে। শূন্য থেকে আস্তে আস্তে বাড়াও, শব্দ ফাটতে শুরু করলে একটু কমাও, এর উপরে আর না: ফাটা শব্দেই exciter পোড়ে। D25-এর signal 0.30 V (`MAX_PEAK_V`), 0.40-এর বেশি দিও না।
- কিছু না বাজলে D25 ঠিক 0 V-এ থাকে, তাই চুপ।
- এই board শোনে না, শুধু পাঠায়। Receiver board-এ `DuburiModem` থাকবে, আর দুটোতে একই mode বাছতে হবে।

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
├── firmware/DuburiSender/    sender + গান (এক ফাইল)
├── firmware/DuburiModem/     receiver / পুরো modem (config.h শুধু এটাই বদলাও)
├── hardware/housing/         exciter housing: STEP, STL, DXF, CAD script
├── pc/                       sender.html, receiver.html, sender_HIGH.html, receiver_HIGH.html,
│                             sender_RGB.html, receiver_RGB.html, phone_receiver.html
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
├── GAZEBO_CLI_TASK.md        Claude Code-কে দিলে নিজেই Gazebo test চালায়
├── sim/                      computer-এ virtual pool / ঘর simulation আর তার ফল
│   └── gazebo/               Gazebo-তে পুল, কোণায় speaker, bot-এ CCTV mic: ./run.sh setup, তারপর ./run.sh live
└── tests/                    modem code-এর unit test (C)
```

---

## Developer-দের জন্য: test আর আবার বানানো

```bash
make -C tests && ./tests/test_core && ./tests/test_text   # modem unit test (+ sim/libamcore.so)
./tests/test_sender                                        # DuburiSender: সুর, noise, receiver পড়তে পারে কিনা
node pc/test/ui_test.js                                    # web page test (Playwright + Chromium)
node pc/test/sender_test.js                                # আসল page + আসল DuburiSender (PC-তে চলে) + receiver
xvfb-run -a node pc/test/tab_test.js                       # YouTube-এর মতো আরেকটা tab-এর শব্দ
node pc/test/high_test.js                                  # sender_HIGH + DuburiSender + receiver_HIGH
node pc/test/rgb_test.js                                   # sender_RGB + DuburiSender + receiver_RGB, ESP32-এর rgb_core.c, শেখা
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
python3 pc/make_high.py                                    # তারপর এটা: sender_HIGH.html, receiver_HIGH.html আবার বানায়
```

Python package: `numpy scipy matplotlib schemdraw`।

## অবস্থা

- DuburiModem 2.3 (AIR / WATER / LOW, channel test, দুই copy মিলিয়ে decode), DuburiSender 3.0 (লেখা + গান)। সব unit আর page test pass করে।
- DuburiSender আসল ESP32 আর exciter-এ এখনো যাচাই বাকি; test হয়েছে PC-তে, আসল code আর receiver-এর আসল decoder দিয়ে।
- Simulation-এ দুর্বল mic-এ LOW mode WATER-এর চেয়ে 15–25 dB বেশি margin দেয় ([`sim/results/low_band_stress.txt`](sim/results/low_band_stress.txt))।
- **আসল pool-এ এখনো পুরো পরীক্ষা হয়নি।** প্রথমে Channel test চালাও, তারপর mode বেছে নাও।
