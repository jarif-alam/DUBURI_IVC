# Wiring ছবি: সব circuit এক জায়গায়

প্রতিটা ছবিতে আছে: কোন জিনিস breadboard-এর কোন গর্তে, কোন তার কোথায়, power কীভাবে, আর সাবধানতা।
লেখায় গর্তের তালিকা: [`placement.md`](placement.md)। ধাপে ধাপে tick দেওয়ার checklist: [`../connection_guide.html`](../connection_guide.html)।

ছবিগুলো [`wiring.py`](wiring.py) দিয়ে বানানো। Script প্রতিটা সংযোগ আসল circuit-এর সাথে মিলিয়ে check করে, তাই ছবি আর circuit সবসময় এক।

---

## Sender (PC 1)

### পানির নিচে, trimmer ছাড়া (সবচেয়ে কম জিনিস)
ESP32 D25 → R1 4.7 kΩ + C1 3.3 nF (filter) → C2 1 µF (DC আটকায়) → XH-M542 (12 V, VOL knob = volume) → দুটো 18 AWG তার → [PETG mug](../../hardware/housing/README.md)-এর ভেতরের exciter।

![Sender, underwater, no trimmer](tx_water_notrim_wiring.png)

### পানির নিচে, RV1 trimmer সহ
উপরেরটাই, সাথে 10 kΩ trimmer দিয়ে আলাদা volume।

![Sender, underwater](tx_water_wiring.png)

### লেখা পাঠানো আর গান, শুধু ESP32 (resistor, capacitor, breadboard কিছুই না)
PC → USB cable → ESP32 D25 → XH-M542 → exciter। Firmware [`DuburiSender`](../../firmware/DuburiSender/DuburiSender.ino), page [`sender.html`](../../pc/sender.html)।
এই circuit-এ sender হিসেবে `DuburiModem` চালাবে না: ওটার signal 5.5 গুণ বড়, exciter পুড়তে পারে।

![Sender and music, ESP32 only](tx_esp_only_wiring.png)

### গান বাজাতে, phone থেকে (ESP32 ছাড়া)
Phone-এর 3.5 mm plug → দুটো 4.7 kΩ (left আর right মেলায়) → C2 1 µF → XH-M542 → exciter। Sender-এর board-এ শুধু একটা resistor যোগ হয়।

![Music from a phone](tx_music_wiring.png)

Plug-ওয়ালা তার না থাকলে পুরনো earphone কেটে নাও। কোন দিক রাখবে, কোন তার কোথায়:

![Cutting an earphone](earphone_cut.png)

### বাতাসে
ESP32 D25 → filter + RV1 → PAM8403 (5 V) → 4 Ω speaker।

![Sender, air](tx_wiring.png)

---

## Receiver (PC 2)

### VB-SP06 mic + LM386
VB-SP06 (12 V) → 22 nF (hum কাটে) → LM386 (x200, 12 V) → 1 µF / 22 kΩ / 15 kΩ / 10 kΩ / 3.3 nF → ESP32 D34।
12 V আসে battery থেকে LM2596 buck দিয়ে।

![Receiver, VB-SP06 + LM386](rx_vbsp06_lm386_wiring.png)

### শুধু VB-SP06 mic (LM386 ছাড়া)
বাতাসে কাছাকাছি দূরত্বে যথেষ্ট।

![Receiver, VB-SP06](rx_vbsp06_wiring.png)

### Piezo hydrophone + LM358 preamp

![Receiver, piezo + LM358](rx_water_wiring.png)

### Piezo hydrophone + MAX9814

![Receiver, piezo + MAX9814](rx_water_max9814_wiring.png)

### MAX9814 mic module (বাতাসে)

![Receiver, air](rx_wiring.png)

---

## পুরো system

![System overview](system_overview.png)
