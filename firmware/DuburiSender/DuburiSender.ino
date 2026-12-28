/*
 * DuburiSender - one ESP32, two jobs:
 *   1. IVC sender: text from the PC goes out as modem tones (same packets, tones and serial
 *      commands as firmware/DuburiModem; the receiving board keeps DuburiModem).
 *   2. Music: the sound of a YouTube tab, or songs from the PC, over the USB cable.
 * Both leave D25 as the same small, smooth signal, so the whole circuit is
 *
 *   PC (pc/sender.html) --USB--> ESP32 D25 --> XH-M542 IN+ --> exciter
 *                                ESP32 GND --> XH-M542 IN-
 *
 * No resistors, no capacitors, no breadboard. Picture: docs/wiring/tx_esp_only_wiring.png
 * Loudness is set with the VOL knob on the amplifier, which may stand anywhere.
 *
 * Board: "ESP32 Dev Module" (Arduino-ESP32 core 3.x). It must be a classic ESP32: S2 has its DAC
 * on other pins, S3 / C3 have none. No extra libraries.
 *
 * It only sends. The modem's receiver and this smooth output need the same part of the chip (I2S0).
 *
 * Commands (Serial Monitor: 921600 baud, "Newline"), all described in docs/SERIAL_PROTOCOL.md:
 *   msg <text> | msghex D R H | ! | mode air|water|low | info | on|off|toggle|ping [id] |
 *   send C A [id] | sweep | tone F MS | probe | music | stats | help
 */
#include <Arduino.h>
#include <Preferences.h>
#include <atomic>
#include "driver/dac_continuous.h"
#include "esp_timer.h"

#if !defined(CONFIG_IDF_TARGET_ESP32)
#error "Choose Tools > Board > ESP32 Dev Module: this sketch needs the DAC on D25"
#endif
#if !defined(ESP_ARDUINO_VERSION_MAJOR) || ESP_ARDUINO_VERSION_MAJOR < 3
#error "Install Arduino-ESP32 core 3.x (Tools > Board > Boards Manager > esp32 by Espressif)"
#endif

/* ======================== Settings ====================================== */
#define NODE_ID       1        /* this board, 1..14; the receiver has another number       */
#define PEER_ID       2        /* the receiver                                             */
#define DEFAULT_MODE  1        /* 0 water, 1 air, 2 low; the page's choice is remembered   */
#define TEXT_GAP_MS   400      /* pause between packets: lets the echo die down            */

/* Loudest swing on D25, in volts either side of the rest level. Chosen so that the VOL knob may
 * stand anywhere, maximum included: the TPA3116D2 amplifies at most 63 times (36 dB), which
 * gives 9.5 V, still below the point where a 12 V amplifier clips (about 11 V). Clipping is
 * what crackles and what burns the exciter, so do not raise this. If it crackles before the knob
 * reaches maximum, the board has an extra preamplifier: halve this number and upload again. */
#define MAX_PEAK_V    0.15f

#define PIN_DAC       25       /* D25. The DAC cannot move to another pin (only to D26)    */
#define PIN_LED       2        /* blue LED: on while something plays                       */
#define PIN_BUTTON    0        /* BOOT button: switches the LED on the receiver            */
#define BAUD          921600

/* ======================== Types (must stay above the first function) ==== */
struct Mode {                  /* same numbers as in DuburiModem */
  const char *name;
  int slot_ms;                 /* one tone                                   */
  float f0, df;                /* tone k = f0 + df * k, k = 0..23            */
  float duty, burst_s;         /* heat guard: average on-time, longest burst */
};
static const Mode MODES[3] = {
  {"water", 20, 3000, 250, 0.50f, 6},
  {"air", 40, 3000, 250, 0.75f, 10},
  {"low", 40, 1500, 125, 0.50f, 8},
};

struct Packet { uint8_t dst, src, seq, flags, cmd, arg; };
struct Note { float hz; uint32_t n; };           /* hz = 0: silence; n = length in 1/32000 s */

static const int SLOTS_PER_PACKET = 64, TEXT_MAX = 64;
static const int FLAG_TEXT = 2, FLAG_FIRST = 8, FLAG_LAST = 1;
static const int RATE = 32000;            /* music samples per second                       */
static const int BLOCK = 512;             /* samples per block: 16 ms                       */
static const int RING = 32;               /* blocks waiting to be played: half a second     */
static const int OS = 12;                 /* DAC values per sample: 384 000 per second      */
static const int TAPS = 12;               /* half the length of the filter in render()      */
static const int RAMP = RATE / 200;       /* tones start and end softly, in 5 ms            */
static const int WAKE = RATE / 2;         /* D25 rises from 0 V to its rest level in 0.5 s  */
static const int LINGER = RATE;           /* and sinks back after 1 s without sound         */

/* What arrives from the PC: lines of text, and blocks of music in between.
 * A block: FF B2 seq, 512 samples (16 bit, little endian), F1 F2 = Fletcher-16 of seq and samples.
 * FF never occurs in UTF-8 text, so the two cannot be confused. */
enum { EV_NONE, EV_LINE, EV_BLOCK, EV_BAD };   /* EV_BAD: a damaged block was thrown away */
enum { IN_TEXT, IN_SYNC, IN_SEQ, IN_DATA, IN_SUM1, IN_SUM2, IN_RUBBISH };
struct Reader {
  uint8_t st, sum1, seq;       /* seq counts the blocks, so that lost ones are noticed */
  uint16_t a, b;
  int n;                       /* bytes of the block so far */
  int len;                     /* bytes of the line so far  */
  char line[320];
};

/* Everything that turns music and tones into DAC values. */
struct Sound {
  float z[2 * TAPS + BLOCK];   /* music in DAC steps, after the end of the block before */
  float last, gain;            /* latest music sample; 0 = faded out, 1 = full */
  float peak;                  /* DAC steps for the loudest sound   */
  float wake, rest;            /* 0 = asleep, D25 at 0 V; 1 = at REST */
  const Note *note;            /* tones being played, or NULL        */
  int notes;                   /* how many are left, this one included */
  uint32_t left;               /* samples left of this one           */
  bool stop;                   /* fade out and forget the rest       */
  float env;                   /* loudness of the tone, 0..1         */
  uint32_t ph, dph;            /* its phase, and the step per DAC value */
  float e1, e2;                /* rounding errors still to be made good */
  uint32_t rnd;
  int flat;                    /* samples since anything but silence */
};

/* DAC value while nothing sounds between two sounds. The DAC lets through value/255 of every
 * ripple on the ESP32's 3.3 V, so the sound rides low: 40 instead of the middle (128) lets in
 * 10 dB less of the USB's noise. When nothing plays at all, the value is 0: silence. */
static const float REST = 40.0f;

/* ======================== Text -> packets -> tones ====================== */
/* The sending half of am_core.c / am_text.c. tests/test_sender.cpp compares the two. */
static uint16_t crc16(const uint8_t *d, int n) {
  uint16_t crc = 0xFFFF;
  for (int i = 0; i < n; i++) {
    crc ^= (uint16_t)(d[i] << 8);
    for (int b = 0; b < 8; b++) crc = (uint16_t)(crc & 0x8000 ? (crc << 1) ^ 0x1021 : crc << 1);
  }
  return crc;
}

static void buildTones(const Packet &p, uint8_t tones[SLOTS_PER_PACKET]) {
  static const uint8_t start[10] = {0, 14, 6, 22, 9, 17, 4, 21, 5, 11};
  uint8_t f[6] = {(uint8_t)(p.dst << 4 | (p.src & 15)), (uint8_t)(p.seq << 4 | (p.flags & 15)), p.cmd, p.arg};
  const uint16_t crc = crc16(f, 4);
  f[4] = (uint8_t)(crc >> 8);
  f[5] = (uint8_t)crc;
  /* 48 bits + 6 zeros -> error-correcting code -> 108 bits, spread over the packet */
  uint8_t bits[108];
  unsigned reg = 0;
  for (int c = 0; c < 108; c++) {
    if (!(c & 1)) reg = (reg >> 1) | (c < 96 ? (unsigned)(f[c >> 4] >> (7 - (c >> 1 & 7)) & 1) << 6 : 0u);
    bits[2 * (37 * c % 54) + (c >= 54)] = (uint8_t)__builtin_parity(reg & (c & 1 ? 0x5B : 0x79));
  }
  memcpy(tones, start, sizeof start);
  for (int k = 0; k < 54; k++) tones[10 + k] = (uint8_t)(k % 6 + 6 * (bits[2 * k] << 1 | bits[2 * k + 1]));
}

/* Packet i of a message: two bytes of it. */
static Packet textPacket(const uint8_t *msg, int len, int i, uint8_t dst, uint8_t seq0) {
  Packet p = {dst, NODE_ID, (uint8_t)((seq0 + i) & 15), FLAG_TEXT, msg[2 * i], 0};
  if (i == 0) p.flags |= FLAG_FIRST;
  if (2 * i + 2 >= len) p.flags |= FLAG_LAST;
  if (2 * i + 1 < len) p.arg = msg[2 * i + 1];
  return p;
}

/* ======================== Reading what the PC sends ===================== */
/* Feed one byte. The samples of a block go to `block` (2 * BLOCK bytes, or NULL: thrown away). */
static int readByte(Reader &r, uint8_t c, uint8_t *block) {
  switch (r.st) {
    case IN_TEXT:
      if (c == 0xFF) r.st = IN_SYNC;
      else if (c == '\n') {
        if (r.len > 0 && r.line[r.len - 1] == '\r') r.len--;
        r.line[r.len] = 0;
        r.len = 0;
        return EV_LINE;
      } else if ((c < 32 && c != '\t' && c != '\r') || c >= 0xF8) r.st = IN_RUBBISH;
      else if (r.len < (int)sizeof r.line - 1) r.line[r.len++] = (char)c;
      return EV_NONE;
    case IN_SYNC:
      r.st = c == 0xB2 ? IN_SEQ : c == 0xFF ? IN_SYNC : IN_RUBBISH;
      r.a = r.b = 0;
      r.n = 0;
      return EV_NONE;
    case IN_SEQ:
    case IN_DATA:
      r.a = (uint16_t)((r.a + c) % 255);
      r.b = (uint16_t)((r.b + r.a) % 255);
      if (r.st == IN_SEQ) { r.seq = c; r.st = IN_DATA; }
      else {
        if (block) block[r.n] = c;
        if (++r.n == 2 * BLOCK) r.st = IN_SUM1;
      }
      return EV_NONE;
    case IN_SUM1:
      r.sum1 = c;
      r.st = IN_SUM2;
      return EV_NONE;
    case IN_SUM2:
      if (r.sum1 == r.a && c == r.b) { r.st = IN_TEXT; return EV_BLOCK; }
      r.st = IN_RUBBISH;       /* bytes were lost: what follows may be the middle of a block */
      return EV_BAD;
    default:                   /* wait for the next block, or for a pause (readerPause) */
      r.len = 0;
      if (c == 0xFF) r.st = IN_SYNC;
      return EV_NONE;
  }
}

/* The line has been quiet for a while: what comes next is a new beginning. */
static void readerPause(Reader &r) {
  if (r.st != IN_TEXT) { r.st = IN_TEXT; r.len = 0; }
}

/* ======================== Sound -> DAC values =========================== */
static float g_sine[1025];

static void soundInit(Sound &s, float peak_volts) {
  memset(&s, 0, sizeof s);
  s.peak = peak_volts / 3.3f * 255.0f;
  s.rnd = 1;
  for (int i = 0; i <= 1024; i++) g_sine[i] = sinf((float)i * (6.2831853f / 1024.0f));
}

static void nextNote(Sound &s, const Note *note, int notes) {
  s.note = notes > 0 ? note : NULL;
  s.notes = notes;
  if (!s.note) { s.env = 0.0f; return; }
  s.left = note->n;
  if (note->hz > 0.0f) s.dph = (uint32_t)(note->hz * (4294967296.0f / (OS * RATE)));
}

/* One DAC value. The DAC has only 256 steps and the sound uses 23 of them, so plain rounding would
 * hiss. Here every rounding error is made good by the values after it, which moves the hiss far
 * above anything audible (noise shaping), and a little chance keeps quiet passages smooth.
 * Each value goes out twice: the ESP32 swaps neighbouring 16-bit samples on their way to the DAC,
 * which would spoil exactly this. Swapping two equal ones does nothing. */
static inline void put(Sound &s, float v, uint16_t *out) {
  const float w = v + 2.0f * s.e1 - s.e2;
  s.rnd ^= s.rnd << 13;
  s.rnd ^= s.rnd >> 17;
  s.rnd ^= s.rnd << 5;
  int q = (int)(w + (float)(s.rnd >> 8) * (1.0f / 16777216.0f));
  if (q < 0) q = 0;
  if (q > 255) q = 255;
  s.e2 = s.e1;
  s.e1 = w - (float)q;
  if (s.e1 > 2.0f) s.e1 = 2.0f;
  if (s.e1 < -2.0f) s.e1 = -2.0f;
  *out = (uint16_t)(q * 257);
}

/* One block: 16 ms. `in` = music or NULL; it is faded towards `gain` (0 or 1) on the way.
 * awake = false lets D25 sink to 0 V. */
static void render(Sound &s, const int16_t *in, float gain, bool awake, uint16_t *out) {
  /* a filter that finds the point half way between two samples */
  static const float mid[TAPS] = {0.634724f, -0.205088f, 0.115556f, -0.075001f, 0.051188f, -0.035385f,
                                  0.024251f, -0.016213f, 0.010407f, -0.006282f, 0.003450f, -0.001606f};
  memcpy(s.z, s.z + BLOCK, 2 * TAPS * sizeof(float));
  const float dg = (gain - s.gain) / BLOCK, unit = s.peak / 32768.0f;
  for (int i = 0; i < BLOCK; i++) {
    if (in) { s.gain += dg; s.last = (float)in[i] * unit * s.gain; }
    else if ((s.last *= 0.99f) < 0.01f && s.last > -0.01f) s.last = 0.0f;   /* ran out: die away softly */
    s.z[2 * TAPS + i] = s.last;
  }
  s.gain = in ? gain : 0.0f;

  for (int i = 0; i < BLOCK; i++, out += OS) {
    const float rest = s.rest, env = s.env;
    if (awake ? s.wake < 1.0f : s.wake > 0.0f) {
      s.wake += awake ? 1.0f / WAKE : -1.0f / WAKE;
      s.wake = s.wake > 1.0f ? 1.0f : s.wake < 0.0f ? 0.0f : s.wake;
      s.rest = s.wake >= 1.0f ? REST : REST * (0.5f - 0.5f * cosf(3.1415927f * s.wake));
      s.flat = 0;
    }
    if (s.note && s.left == 0) nextNote(s, s.note + 1, s.notes - 1);
    if (s.note) {
      const bool next = s.notes > 1 && s.note[1].hz > 0.0f;      /* the next tone follows without a gap */
      const bool on = s.note->hz > 0.0f && !s.stop && (s.left > (uint32_t)RAMP || next);
      const float want = (on ? 1.0f : 0.0f) - env, most = 1.0f / RAMP;
      s.env += want > most ? most : want < -most ? -most : want;
      s.left--;
      s.flat = 0;
      if (s.stop && s.env <= 0.0f) nextNote(s, NULL, 0);
    }
    const float *h = s.z + i + 1;                /* the 24 samples around this moment */
    if (h[2 * TAPS - 1] != 0.0f) s.flat = 0;
    if (++s.flat > 2 * TAPS) {                   /* nothing to play: one steady value, dead silent */
      s.e1 = s.e2 = 0.0f;
      for (int k = 0; k < OS; k++) out[k] = (uint16_t)((int)(s.rest + 0.5f) * 257);
      continue;
    }
    float m = 0.0f;
    for (int k = 0; k < TAPS; k++) m += mid[k] * (h[TAPS - 1 - k] + h[TAPS + k]);
    const float drest = (s.rest - rest) * (1.0f / OS), denv = (s.env - env) * s.peak * (1.0f / OS);
    float v = rest + h[TAPS - 1], dv = drest + (m - h[TAPS - 1]) * (2.0f / OS), loud = env * s.peak;
    const bool tone = env > 0.0f || s.env > 0.0f;
    for (int k = 0; k < OS; k++) {
      if (k == OS / 2) { v = rest + drest * (OS / 2) + m; dv = drest + (h[TAPS] - m) * (2.0f / OS); }
      float y = v;
      if (tone) {
        const uint32_t at = s.ph >> 22;
        y += loud * (g_sine[at] + (g_sine[at + 1] - g_sine[at]) * (float)(s.ph & 0x3FFFFF) * (1.0f / 4194304.0f));
        s.ph += s.dph;
        loud += denv;
      }
      put(s, y, out + k);
      v += dv;
    }
  }
}

/* ======================== The task that feeds the DAC =================== */
static int16_t g_ring[RING][BLOCK];
static std::atomic<uint32_t> g_wr(0), g_rd(0);   /* blocks received / taken                */
static std::atomic<uint32_t> g_played(0), g_dry(0);
static std::atomic<bool> g_flush(false);         /* the PC wants the waiting music gone    */
static std::atomic<bool> g_wake(false);          /* music is about to come, get D25 ready   */
static std::atomic<bool> g_hold(false);          /* a message has the exciter, music waits */
static std::atomic<bool> g_up(false);            /* awake and free: a tone would sound now */
static std::atomic<const Note *> g_job(NULL);    /* tones to play; NULL again when done    */
static std::atomic<int> g_job_n(0);
static std::atomic<bool> g_job_stop(false);
static std::atomic<float> g_cpu(0.0f);           /* share of one core, percent             */
static dac_continuous_handle_t g_dac;
static Sound g_snd;

static void audioTask(void *) {
  static uint16_t out[OS * BLOCK];
  int quiet = LINGER;                            /* asleep until there is something to play */
  bool started = false;
  for (;;) {
    const int64_t t0 = esp_timer_get_time();
    const bool have = g_wr != g_rd, mute = g_hold || g_flush, up = g_snd.wake >= 1.0f;
    if (g_job && !started && up && g_snd.gain <= 0.0f) { nextNote(g_snd, g_job, g_job_n); started = true; }
    g_snd.stop = g_job_stop;
    const bool music = have && up && (!mute || g_snd.gain > 0.0f);   /* muted: one more block, fading out */
    if (!have && !mute && g_snd.gain > 0.0f) g_dry++;
    const bool sound = music || g_snd.note;
    quiet = g_wake.exchange(false) || sound ? 0 : quiet < LINGER ? quiet + BLOCK : quiet;
    render(g_snd, music ? g_ring[g_rd % RING] : NULL, mute ? 0.0f : 1.0f,
           sound || g_hold || g_job || (have && !g_flush) || quiet < LINGER, out);
    if (music) { g_rd++; g_played++; }
    if (g_flush && g_snd.gain <= 0.0f) { g_rd = g_wr.load(); g_flush = false; }
    if (started && !g_snd.note) { started = false; g_job = NULL; }
    g_up = g_snd.wake >= 1.0f && g_snd.gain <= 0.0f;
    digitalWrite(PIN_LED, sound);
    g_cpu = g_cpu + 0.02f * ((float)(esp_timer_get_time() - t0) * (100.0f * RATE / BLOCK / 1e6f) - g_cpu);
    dac_continuous_write(g_dac, (uint8_t *)out, sizeof out, NULL, -1);   /* waits until there is room */
  }
}

/* ======================== Sending ======================================= */
enum { CMD_LED_ON = 1, CMD_LED_OFF, CMD_LED_TOGGLE, CMD_PING };
static Preferences g_prefs;
static int g_mode = DEFAULT_MODE;
static uint8_t g_seq = 0, g_text_seq = 0;
static bool g_abort = false;                     /* '!' was received */
static uint32_t g_bad = 0;                       /* blocks lost on the cable */

struct Speaker {                                 /* while one of these exists, music waits */
  Speaker() { g_abort = false; g_hold = true; }
  ~Speaker() { g_hold = false; }
};

static void service();                           /* USB cable and button, see below */

static float packetS() { return (float)(SLOTS_PER_PACKET * MODES[g_mode].slot_ms) / 1000.0f; }
static float toneHz(int k) { return MODES[g_mode].f0 + MODES[g_mode].df * (float)k; }

static void waitMs(uint32_t ms) {
  const uint32_t t0 = millis();
  while (millis() - t0 < ms && !g_abort) service();
}

/* Heat bucket (seconds): sound fills it at (1 - duty) per second, silence empties it at duty per
 * second. On average the exciter plays at most `duty` of the time; a short burst goes out at once. */
static float g_heat = 0;
static int64_t g_heat_t = 0;
static void heatCool() {
  const int64_t now = esp_timer_get_time();
  g_heat -= (float)(now - g_heat_t) * 1e-6f * MODES[g_mode].duty;
  if (g_heat < 0) g_heat = 0;
  g_heat_t = now;
}
/* A receiver that heard the start of a packet listens until that packet should be over, even if '!'
 * cut it short. A new packet before this time would not be noticed. */
static uint32_t g_free_at = 0;

/* Waits until the exciter may play for `seconds` and D25 is awake. false = '!' came. */
static bool ready(float seconds) {
  const Mode &m = MODES[g_mode];
  heatCool();
  const float need = g_heat + (seconds - m.burst_s) * (1.0f - m.duty);
  if (need > 0) {
    const uint32_t ms = (uint32_t)(need / m.duty * 1000.0f) + 1;
    Serial.printf("HEAT-GUARD wait %lu ms\n", (unsigned long)ms);
    waitMs(ms);
  }
  while ((!g_up || (int32_t)(g_free_at - millis()) > 0) && !g_abort) service();
  return !g_abort;
}

/* Plays tones and returns when they are over. false = stopped by '!'. */
static bool play(const Note *note, int notes) {
  heatCool();
  for (int i = 0; i < notes; i++) g_heat += (float)note[i].n / RATE;   /* less duty * time, at the end */
  g_job_n = notes;
  g_job_stop = false;
  g_job = note;
  while (g_job) { service(); g_job_stop = g_abort; }
  heatCool();
  return !g_abort;
}

static bool playPacket(const uint8_t tones[SLOTS_PER_PACKET]) {
  static Note note[SLOTS_PER_PACKET];
  for (int i = 0; i < SLOTS_PER_PACKET; i++) note[i] = {toneHz(tones[i]), (uint32_t)(MODES[g_mode].slot_ms * (RATE / 1000))};
  g_free_at = millis() + (uint32_t)(SLOTS_PER_PACKET * MODES[g_mode].slot_ms) + TEXT_GAP_MS;
  return play(note, SLOTS_PER_PACKET);
}

static bool playTone(float hz, int ms) {
  static Note note;
  note = {hz, (uint32_t)(max(ms, 12) * (RATE / 1000))};
  return play(&note, 1);
}

static void sendText(uint8_t dst, const uint8_t *msg, int len, int repeats) {
  const Speaker mine;
  const int n = (len + 1) / 2;
  const uint8_t seq0 = g_text_seq;
  const uint32_t t0 = millis();
  Serial.printf("TXMSG dst=%d len=%d n=%d rep=%d\n", dst, len, n, repeats);
  for (int i = 0; i < n; i++) {
    const Packet p = textPacket(msg, len, i, dst, seq0);
    uint8_t tones[SLOTS_PER_PACKET];
    buildTones(p, tones);
    for (int k = 1; k <= repeats; k++) {
      if (ready(packetS())) {
        Serial.printf("TXPKT i=%d n=%d try=%d seq=%d flags=%X data=%02X", i + 1, n, k, p.seq, p.flags, p.cmd);
        if (!((p.flags & FLAG_LAST) && p.arg == 0)) Serial.printf("%02X", p.arg);
        Serial.print(" tones=");
        for (int s = 0; s < SLOTS_PER_PACKET; s++) Serial.printf(s ? ",%d" : "%d", tones[s]);
        Serial.println();
        g_text_seq = (uint8_t)((p.seq + 1) & 15);     /* this number is used up, even if '!' comes now */
        playPacket(tones);
      }
      if (i < n - 1 || k < repeats) waitMs(TEXT_GAP_MS);
      if (g_abort) { Serial.printf("TXABORT i=%d n=%d\n", i + 1, n); return; }
    }
  }
  Serial.printf("TXDONE n=%d ms=%lu\n", n, (unsigned long)(millis() - t0));
}

/* LED commands and your own (10..255). Sent twice, because no answer can come back to this board. */
static void sendCommand(int dst, int cmd, int arg) {
  const Speaker mine;
  g_seq = (uint8_t)((g_seq + 1) & 15);
  const Packet p = {(uint8_t)(dst & 15), NODE_ID, g_seq, 0, (uint8_t)cmd, (uint8_t)arg};
  uint8_t tones[SLOTS_PER_PACKET];
  buildTones(p, tones);
  for (int k = 1; k <= 2 && ready(packetS()); k++) {
    Serial.printf("TX to=%d seq=%d cmd=%d arg=%d (copy %d/2)\n", p.dst, p.seq, p.cmd, p.arg, k);
    if (playPacket(tones) && k < 2) waitMs(TEXT_GAP_MS);
  }
  Serial.println(g_abort ? "STOPPED" : "SENT twice (this board has no receiver, so it cannot hear an answer)");
}

static void sweep() {
  const Speaker mine;
  Serial.printf("SWEEP: mode %s, each tone 300 ms. Watch 'scope' on the other board.\n", MODES[g_mode].name);
  for (int k = 0; k < 24 && ready(0.3f); k++) {
    Serial.printf("SWEEP tone %d = %.0f Hz\n", k, toneHz(k));
    playTone(toneHz(k), 300);
    waitMs(150);
  }
}

/* Channel test: 19 tones, 500..9500 Hz. The receiver measures them ("spectrum on"). */
static void probe() {
  const Speaker mine;
  for (int k = 1; k <= 19 && ready(0.3f); k++) {
    Serial.printf("PROBE f=%d\n", 500 * k);
    playTone(500.0f * (float)k, 300);
    if (k < 19) waitMs(150);
  }
  Serial.println(g_abort ? "PROBEABORT" : "PROBEDONE n=19");
}

static void tone(int hz, int ms) {
  if (hz < 100 || hz > 20000 || ms < 1 || ms > 5000) { Serial.println("ERR usage: tone <100..20000 Hz> <1..5000 ms>"); return; }
  const Speaker mine;
  if (!ready((float)ms / 1000.0f)) return;
  Serial.printf("TONE %d Hz (real %d Hz) for %d ms\n", hz, hz, ms);
  playTone((float)hz, ms);
}

/* ======================== Commands ====================================== */
static void printInfo() {
  const Mode &m = MODES[g_mode];
  Serial.printf("INFO node=%d peer=%d fw=3.0 mode=%s text_max=%d slot_ms=%d pkt_ms=%d duty=%.2f burst_s=%.1f f0=%.0f df=%.0f rx=0 music=1\n",
                NODE_ID, PEER_ID, m.name, TEXT_MAX, m.slot_ms, SLOTS_PER_PACKET * m.slot_ms, m.duty, m.burst_s, m.f0, m.df);
}

static void printStats() {
  Serial.printf("STATS node=%d audio_cpu=%.0f%% played=%lu dry=%lu bad=%lu (dry: the music ran out; bad: blocks lost on the cable)\n",
                NODE_ID, g_cpu.load(), (unsigned long)g_played, (unsigned long)g_dry, (unsigned long)g_bad);
}

static void printHelp() {
  Serial.println("Commands: msg <text> ; msghex <dst> <rep> <hex> ; ! ; mode air|water|low ; info ; on|off|toggle|ping [id] ; "
                 "send <cmd> <arg> [id] ; sweep ; tone <Hz> <ms> ; probe ; music ; stats ; help");
}

/* "music" stops: the waiting blocks are thrown away. "music on" also wakes D25 (half a second), so
 * that the first block sounds at once. The answer tells the PC how many blocks it may send. After that, every byte FA (played) or FB (lost on the cable) means: send another. */
static uint32_t g_told = 0;                      /* blocks reported as played */
static int g_next_seq = -1;                      /* number the next block should have; -1: any */
static void musicStart(bool on) {
  g_flush = true;
  g_wake = on;
  while (g_flush || (on && !g_up)) delayMicroseconds(50);
  g_told = g_played;
  g_next_seq = -1;
  Serial.printf("MUSIC rate=%d block=%d slots=%d\n", RATE, BLOCK, RING);
}

static void startText(int dst, int repeats, const uint8_t *b, int len) {
  if (len < 1 || len > TEXT_MAX) Serial.printf("ERR message must be 1..%d bytes (got %d)\n", TEXT_MAX, len);
  else if (memchr(b, 0, (size_t)len)) Serial.println("ERR message may not contain byte 00");
  else if (dst < 1 || dst > 15) Serial.println("ERR destination must be 1..15 (15 = all)");
  else if (repeats < 1 || repeats > 3) Serial.println("ERR repeats must be 1..3");
  else sendText((uint8_t)dst, b, len, repeats);
}

/* "48656C" -> bytes. Returns how many, -1 if it is not hex or too long. */
static int hexBytes(const char *h, uint8_t *out) {
  const int n = (int)strlen(h);
  if (n % 2 || n > 2 * TEXT_MAX || strspn(h, "0123456789abcdefABCDEF") != (size_t)n) return -1;
  for (int i = 0; i < n; i += 2) {
    const char two[3] = {h[i], h[i + 1], 0};
    out[i / 2] = (uint8_t)strtoul(two, NULL, 16);
  }
  return n / 2;
}

static void handleLine(char *line) {
  if (!strncmp(line, "msg ", 4)) { startText(PEER_ID, 2, (const uint8_t *)line + 4, (int)strlen(line + 4)); return; }
  const char *w = strtok(line, " \t"), *a1 = strtok(NULL, " \t"), *a2 = strtok(NULL, " \t"), *a3 = strtok(NULL, " \t");
  if (!w) return;
  const int id = a1 ? atoi(a1) : PEER_ID;
  if (!strcmp(w, "msghex")) {
    static uint8_t b[TEXT_MAX];
    const int len = a3 ? hexBytes(a3, b) : -1;
    if (len < 0) Serial.printf("ERR usage: msghex <dst> <repeats> <hex, up to %d bytes>\n", TEXT_MAX);
    else startText(atoi(a1), atoi(a2), b, len);
  } else if (!strcmp(w, "mode")) {
    int m = -1;
    for (int k = 0; a1 && k < 3; k++) if (!strcmp(a1, MODES[k].name)) m = k;
    if (m < 0) Serial.printf("ERR usage: mode air|water|low (now %s)\n", MODES[g_mode].name);
    else { g_mode = m; g_prefs.putUChar("mode", (uint8_t)m); }
    printInfo();
  } else if (!strcmp(w, "!")) { /* nothing is being sent right now */ }
  else if (!strcmp(w, "info")) printInfo();
  else if (!strcmp(w, "music")) musicStart(a1 && !strcmp(a1, "on"));
  else if (!strcmp(w, "on")) sendCommand(id, CMD_LED_ON, 0);
  else if (!strcmp(w, "off")) sendCommand(id, CMD_LED_OFF, 0);
  else if (!strcmp(w, "toggle")) sendCommand(id, CMD_LED_TOGGLE, 0);
  else if (!strcmp(w, "ping")) sendCommand(id, CMD_PING, 0);
  else if (!strcmp(w, "send") && a2) sendCommand(a3 ? atoi(a3) : PEER_ID, atoi(a1), atoi(a2));
  else if (!strcmp(w, "sweep")) sweep();
  else if (!strcmp(w, "tone") && a2) tone(atoi(a1), atoi(a2));
  else if (!strcmp(w, "probe")) probe();
  else if (!strcmp(w, "scope") || !strcmp(w, "spectrum")) Serial.println("ERR this board only sends, it has no microphone input. Ask the receiving board.");
  else if (!strcmp(w, "stats")) printStats();
  else printHelp();
}

/* ======================== USB cable, button ============================= */
static char g_line[sizeof(Reader::line)];        /* a command that waits for loop() */
static bool g_line_ready = false;

/* Takes in what the PC sent and reports what was played. Runs all the time, also while tones play.
 * It never sleeps, on purpose: a processor that stops and starts makes the 3.3 V hum. */
static void service() {
  static Reader in;
  static uint8_t buf[256];
  static int at = 0, len = 0;
  static bool room = false;
  static uint32_t t_last = 0;
  while (!g_line_ready) {
    if (at == len) {
      const int n = Serial.available();
      if (n <= 0) { if (millis() - t_last > 200) readerPause(in); break; }
      len = (int)Serial.read(buf, (size_t)min(n, (int)sizeof buf));
      at = 0;
      t_last = millis();
      if (len <= 0) { len = 0; break; }
    }
    if (in.st == IN_TEXT) room = g_wr - g_rd < (uint32_t)RING;
    const uint8_t c = buf[at++];
    if (g_hold && c == '!' && in.st == IN_TEXT) g_abort = true;
    const int ev = readByte(in, c, room ? (uint8_t *)g_ring[g_wr % RING] : NULL);
    if (ev == EV_BLOCK) {
      if (g_next_seq < 0) g_next_seq = in.seq;                    /* the first one after musicStart() */
      for (; (uint8_t)g_next_seq != in.seq; g_next_seq++) { g_bad++; Serial.write(0xFB); }   /* lost: send another */
      g_next_seq = (uint8_t)(in.seq + 1);
      if (room) g_wr++;
    } else if (ev == EV_LINE) {
      if (!g_hold) { memcpy(g_line, in.line, sizeof g_line); g_line_ready = true; }
      else if (!strcmp(in.line, "info")) printInfo();       /* busy sending: only these, and '!' */
      else if (!strncmp(in.line, "music", 5)) musicStart(!strcmp(in.line, "music on"));
    }
  }
  for (; g_told != g_played; g_told++) Serial.write(0xFA);
}

void setup() {
  pinMode(PIN_DAC, OUTPUT);                      /* 0 V from the first moment: no hum, no thump */
  digitalWrite(PIN_DAC, LOW);
  pinMode(PIN_LED, OUTPUT);
  pinMode(PIN_BUTTON, INPUT_PULLUP);
  Serial.setRxBufferSize(8192);
  Serial.setTxBufferSize(2048);
  Serial.begin(BAUD);
  Serial.setRxFIFOFull(64);                      /* fetch early: at this speed the chip's buffer fills in 1.4 ms */

  g_prefs.begin("duburi", false);
  g_mode = g_prefs.getUChar("mode", DEFAULT_MODE);
  if (g_mode < 0 || g_mode > 2) g_mode = DEFAULT_MODE;
  g_heat_t = esp_timer_get_time();

  soundInit(g_snd, MAX_PEAK_V);
  dac_continuous_config_t c = {};
  c.chan_mask = DAC_CHANNEL_MASK_CH0;            /* channel 0 = GPIO25 = D25 */
  c.desc_num = 16;                               /* 16 x 1536 values = 32 ms; a block fills exactly 8 */
  c.buf_size = 3072;
  c.freq_hz = 2 * OS * RATE;                     /* twice: every value goes out two times */
  c.clk_src = DAC_DIGI_CLK_SRC_DEFAULT;
  c.chan_mode = DAC_CHANNEL_MODE_SIMUL;
  ESP_ERROR_CHECK(dac_continuous_new_channels(&c, &g_dac));
  ESP_ERROR_CHECK(dac_continuous_enable(g_dac));
  xTaskCreatePinnedToCore(audioTask, "audio", 4096, NULL, 10, NULL, 1);

  Serial.printf("\nDUBURI sender node %d ready. Mode %s, tones %.0f..%.0f Hz, packet %.2f s\n",
                NODE_ID, MODES[g_mode].name, toneHz(0), toneHz(23), packetS());
  printInfo();
  printHelp();
}

void loop() {
  static uint32_t t_button = 0;
  service();
  if (g_line_ready) {
    static char line[sizeof g_line];
    memcpy(line, g_line, sizeof line);
    g_line_ready = false;                        /* from here on service() may take the next one */
    handleLine(line);
  }
  if (digitalRead(PIN_BUTTON) == LOW && millis() - t_button > 500) {
    t_button = millis();
    sendCommand(PEER_ID, CMD_LED_TOGGLE, 0);
  }
}
