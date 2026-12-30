# DUBURI IVC: পানির নিচে R, G, B পাঠানো (শব্দ দিয়ে)

একটা PC-তে R, G, B-র order বাছো (যেমন **G B R**)। ESP32 সেটা exciter দিয়ে সুর হিসেবে বাজায়। অন্য পাশে mic শোনে, আর order-টা দেখায়। বাতাসে আর পানিতে একইভাবে চলে, internet লাগে না।

```
PC (sender_RGB.html) ─USB─ ESP32 ─ amplifier ─ exciter  ))) শব্দ )))  mic ─ ESP32 ─USB─ PC (receiver_RGB.html)
                                                                       mic ─ সরাসরি PC (ESP32 ছাড়াও চলে)
```

## কোথায় কী

| আমি চাই… | এখানে যাও |
|---|---|
| **পাঠাতে** | [`pc/sender_RGB.html`](pc/sender_RGB.html) |
| **পেতে** | [`pc/receiver_RGB.html`](pc/receiver_RGB.html) |
| **VS Code বা bot-এর computer-এ পেতে (Python)** | [`pc/rgb_receiver.py`](pc/rgb_receiver.py) |
| **Sender ESP32-এর code** | [`firmware/DuburiSender/`](firmware/DuburiSender/) |
| **Receiver ESP32-এর code** | [`firmware/DuburiModem/`](firmware/DuburiModem/) |
| **Sender-এর তার লাগাতে** | [`docs/wiring_sender.png`](docs/wiring_sender.png) |
| **Receiver-এর তার লাগাতে** | [`docs/wiring_receiver.png`](docs/wiring_receiver.png) |
| **Exciter-এর mug (CAD, 3D print)** | [`hardware/housing/`](hardware/housing/) |
| **USB দিয়ে কী যায়, আর এই frequency কেন (paper)** | [`docs/SERIAL_PROTOCOL.md`](docs/SERIAL_PROTOCOL.md) |

## শুরু করা

**1. ESP32-এ code upload (একবার)**

- Arduino IDE → Boards Manager → **esp32 by Espressif Systems 3.x** install করো। Board: **ESP32 Dev Module**।
- Sender board: `firmware/DuburiSender/DuburiSender.ino`
- Receiver board: `firmware/DuburiModem/DuburiModem.ino` (পুরো folder লাগবে)। Mic সরাসরি PC-তে লাগালে এটা লাগবে না।
- Upload-এর পর Serial Monitor বন্ধ করো, নাহলে page port খুলতে পারবে না।

**2. পাঠানো:** Chrome বা Edge-এ `sender_RGB.html` → **Connect board** → order বাছো → **Send**। বাজা শেষ না হওয়া পর্যন্ত page খোলা রাখো।

**3. পাওয়া:** `receiver_RGB.html` → **Connect board**, অথবা mic PC-তে থাকলে **Use this computer's microphone**। **Live** bar লাফালে শব্দ আসছে।

**VS Code-এ:**

```bash
pip install numpy sounddevice pyserial
```

```bash
python pc/rgb_receiver.py
```

ESP32 receiver দিয়ে: `python pc/rgb_receiver.py --serial COM5`

## কীভাবে কাজ করে

12টা সুর, ৪ ভাগে। প্রতি অক্ষরের ৩টা সুর তিন আলাদা জায়গায়, তাই একটা আটকে গেলেও বাকি দুটো থেকে ধরা যায়।

| | নিচু | মাঝারি | উঁচু |
|---|---|---|---|
| START | 2825 Hz | 5275 Hz | 6825 Hz |
| **R** | 2975 | 5425 | 6975 |
| **G** | 3125 | 5575 | 7125 |
| **B** | 3275 | 5725 | 7275 |

START আর প্রতিটা অক্ষর ২ সেকেন্ড করে, একবারে ৮ সেকেন্ড। এরপর exciter সমান সময় বিশ্রাম নেয়। Receiver ৪ বার পর্যন্ত শোনা শব্দ **যোগ করে**, তাই দূরের দুর্বল শব্দও ধরা যায়।

Page-এ **✓ Right** বা আসল order চাপলে সেটা log-এ জমে, আর ৫টা উত্তরের পর থেকে page সেখান থেকে শেখে। Python version-এ শেখা নেই।

## সাবধান

- 12 V শুধু amplifier-এ (আর receiver-এর mic circuit-এ)। ESP32 চলে USB থেকে। Amp-এর OUT-এর কোনো তার GND-এ লাগাবে না।
- **VOL শূন্য থেকে** আস্তে আস্তে বাড়াও। শব্দ ফাটলে সাথে সাথে কমাও, ফাটা শব্দেই exciter পোড়ে।
- Signal-এর জোর `DuburiSender.ino`-র `MAX_PEAK_V` (0.30 V)। 0.40-এর বেশি দিও না।
- পানিতে নামানোর আগে mug-এর leak test করো।
- Bot-এ mic thruster থেকে যত দূরে পারো বসাও, আর পাঠানোর সময় bot থামাও বা আস্তে চালাও।

## Developer-দের জন্য

```bash
make -C tests && node pc/test/rgb_test.js     # আসল sender code + দুই page + ESP32-এর receiver code
```

```bash
python3 pc/sync_common.py                     # pc/rgb_core.js বদলালে দুই page-এ বসায়
```

`firmware/DuburiModem/rgb_core.c`, `pc/rgb_core.js` আর `pc/rgb_receiver.py` একই পদ্ধতি তিন ভাষায়। একটা বদলালে তিনটাই বদলাতে হবে।

আগের text modem (AIR / WATER / LOW), HIGH page, simulation আর পুরোনো গাইড git history-তে আছে, commit [`060b89b`](../../tree/060b89bff3e7316474faf7e8816621cb2e4c7af3)।
