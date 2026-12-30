# What goes over the USB cables

8N1, every line ends with `\n`. Lines a program does not know must be ignored.

## Sender: DuburiSender, 921600 baud

`pc/sender_RGB.html` works out the sound of the message and sends it as "music"; the board only plays it.
`info` answers one line that begins with `INFO` and ends with ` rx=0 music=1`.

| Direction | Bytes | Meaning |
|---|---|---|
| PC → board | `music` | Stop: throw away the waiting music. |
| PC → board | `music on` | The same, and get ready: the output rises from 0 V to its rest level (0.5 s). |
| board → PC | `MUSIC rate=32000 block=512 slots=32` | Answer to both: from now on the PC may send `slots` blocks. |
| PC → board | `FF B2 seq`, 1024 bytes, `F1 F2` | One block: 512 samples, 16 bit little endian, mono, 32 kHz (16 ms). `seq` counts up. `F1 F2` = Fletcher-16 of `seq` and the samples. |
| board → PC | single byte `FA` | One block was played: send one more. |
| board → PC | single byte `FB` | One block was lost on the way: send one more. |

`FF`, `FA` and `FB` never occur in UTF-8 text, so blocks and these bytes may come between (even inside) lines.

## Receiver: DuburiModem, 115200 baud

It listens for R, G, B all the time. `info` answers one line that begins with `INFO` and ends with ` rgb=1`.
How the method works: `firmware/DuburiModem/rgb_core.h`.

| Line | Meaning |
|---|---|
| `rgb on` / `rgb off` | Command: print `RGBBAR` every 0.25 s or stop. |
| `RGBBAR <12 numbers>` | dB above the noise: START low, middle, high, then R, G and B the same way. |
| `RGB order=GBR sure=1 score=9.1 lead=4.0 clear=0.33 bursts=2 again=1 cells=<48 numbers>` | A message. `sure=0`: only a guess. `clear`: 0..1. `bursts`: rounds added up. `again=1`: the same transmission as the line before, heard better. `cells`: share of the sound (0..255) for [START, 1st, 2nd, 3rd letter][START R G B][low, middle, high]. |

## Why these frequencies
* Fresh water swallows almost nothing at these distances: Francois and Garrison (1982) give about 0.002 dB per **km** at 3 kHz and 0.04 at 15 kHz. So in a pool the water does not choose the frequency; noise, speaker and microphone do.
* Cheap speakers and microphones in covers worked best at 1-4 kHz: Chen, Chan and Gollakota, *Underwater Messaging Using Mobile Devices*, SIGCOMM 2022 (slow FSK beacons at 1.5-4 kHz reached 100 m); below 3 kHz in Jurdak et al., *Software Acoustic Modems for Short Range Mote-based Underwater Sensor Networks*, OCEANS 2006.
* Two ROVs were loudest at 0.03-2.7 kHz and around 3.5-5 kHz (*A Minimal Metric for the Characterization of Acoustic Noise Emitted by Underwater Vehicles*, Sensors 2020, 20, 6644). The three places 2.8-3.3, 5.3-5.7 and 6.8-7.3 kHz avoid those bands.
* Shallow water stops low tones (Forrest, Miller and Zagar, *Sound propagation in shallow water*, Bioacoustics 4, 1993); at 1 m depth everything below about 1 kHz (*Acoustic communication in terrestrial and aquatic vertebrates*, J. Exp. Biol. 220, 2017).

Both firmwares also still know the commands of the earlier text modem (`help` lists them). RGB needs none of them.
