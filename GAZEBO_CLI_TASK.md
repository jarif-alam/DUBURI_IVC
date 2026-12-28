# Task for Claude Code: run the DUBURI IVC underwater test in Gazebo, with full visualization

You are given this file by the owner of the project. Do everything below yourself, step by step, and only
ask when a step needs a password or a decision. Answer in Bangla, short and direct.

## What this is
An acoustic text modem: an ESP32 (`firmware/DuburiSender`) plays text as tones through an XH-M542 amplifier and a
4 ohm exciter in a PETG mug, under water. A cheap waterproof CCTV microphone and a second ESP32
(`firmware/DuburiModem`) turn the sound back into text. Target: 30 m.

`sim/gazebo/` tests exactly this code in Gazebo Harmonic:

| File | Job |
|---|---|
| `make_world.py` | the world: 50 x 25 x 3 m pool, an ROV that carries the mug, the CCTV mic on a stand, cameras, the live window |
| `mission.py` | drives the ROV with its thrusters; it stops at 3, 5, 10, 15, 20, 30, 40 m and sends a message, then turns the mug away, then sends while driving |
| `sound.py` | compiles and runs the real `DuburiSender` sketch, carries its sound through mug, water, pool echoes and microphone along the path driven in Gazebo, and decodes it with the real receiver code |
| `video.py` | puts camera pictures, the sound the mic hears and the received text into one video |
| `run.sh` | all of it with one command |

Do not rewrite these and do not replace the firmware by a model of it. If something fails, find the cause and make
the smallest fix.

## Steps
1. If this folder is not the repository yet: `git clone https://github.com/jarifalamclaude-max/duburi_ivc && cd duburi_ivc`.
   If it is, `git pull`.
2. Find out the system (`uname -sm`, `cat /etc/os-release`).

   **Ubuntu 24.04** (also in WSL2):
   ```bash
   cd sim/gazebo && ./run.sh setup && ./run.sh live
   ```

   **Mac, Windows without WSL, or another Linux:** use Docker (on a Mac: Docker Desktop, or `brew install colima docker && colima start --cpu 4 --memory 8`).
   Gazebo then runs in Ubuntu and the owner watches it in the browser:
   ```bash
   docker run -it --rm -p 6080:6080 -v "$PWD":/work -w /work/sim/gazebo ubuntu:24.04 bash -c "./run.sh setup && ./run.sh live"
   ```
3. While it runs, tell the owner where to watch: the Gazebo window, or **http://localhost:6080/vnc.html → Connect**.
   Open that address for them if you can. The window shows the pool, the view behind the ROV and the view beside the mic.
4. When it is done, open `sim/gazebo/out/duburi_gazebo.mp4` (with sound) and `sim/gazebo/out/range.png` for the owner.
5. Report, from `out/results.txt`: at which distances the text arrived with the CCTV mic in LOW and in WATER mode, the
   SNR at 30 m, and what happened with the mug turned away and while driving.

It takes about 2 GB of downloads once, then 5 to 10 minutes per run. A graphics card is not needed.

## Useful variations
```bash
STOPS="5 30" ./run.sh live          # only these distances, much quicker
RTF=1 ./run.sh live                 # drive at real speed
AMP_GAIN=10 ./run.sh                # another amplifier gain (default 20: 0.30 V on D25 becomes 6 V, 4.5 W)
VIDEO_MODE=WATER ./run.sh           # the video for WATER mode instead of LOW
```
In `sound.py`: `QUIET` and `THRUSTER` are the noise levels, `housing_loss()` and `microphone()` are the CCTV mic.
In `make_world.py`: `L, W, D` is the pool, `MIC` the place of the microphone.

## How you know it worked
* `mission done` appears, and 9 messages were sent.
* With the numbers as they are, every message arrives with every microphone, SNR at 30 m about 25 to 30 dB in LOW mode.
  If the text arrives nowhere, something is broken: look at `out/gazebo.log` and run `make -C tests && ./tests/test_sender`.
* The video is about 75 s long and has sound.

## If something goes wrong
| Sign | Do this |
|---|---|
| `Gazebo is missing` | `./run.sh setup` |
| No `gz` packages for this Ubuntu | use the Docker way |
| The window stays empty | wait 20 s; or `WAIT=30 ./run.sh live` |
| Very slow | `./run.sh` without `live`, or `STOPS="5 30"` |
| `stuck:` in the output | Gazebo runs too fast for this computer: `RTF=2 ./run.sh` |
| Port 6080 is in use | stop the other program, or map another port: `-p 6081:6080` |

## Be honest about it
Say clearly that this is a calculation. The driving is Gazebo physics; the sound is worked out by `sound.py`, because
Gazebo itself has no sound waves. Not measured yet: how strong the exciter really is, what the amplifier multiplies by, and
how well this CCTV mic hears under water. Only a test in a real pool answers that.
