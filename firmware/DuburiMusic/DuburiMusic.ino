/*
 * DuburiMusic - play songs from a PC through the USB cable of the ESP32.
 *
 *   PC (pc/music.html) --USB--> ESP32 D25 --> XH-M542 IN+ --> exciter
 *                               ESP32 GND --> XH-M542 IN-
 *
 * No resistors, no capacitors, no breadboard. Picture: docs/wiring/tx_esp_only_wiring.png
 *
 * Loudness is set with the VOL knob on the amplifier.
 *
 * Board : "ESP32 Dev Module" (Arduino-ESP32 core 3.x). It must be a classic ESP32:
 *         S2 has its DAC on other pins, S3 / C3 have none.
 * To send text again, upload firmware/DuburiModem once more.
 */
#include "driver/dac_continuous.h"
#include "music_core.h"

#if !defined(CONFIG_IDF_TARGET_ESP32)
#error "Choose Tools > Board > ESP32 Dev Module: this sketch needs the DAC on D25"
#endif

/* Loudest swing on D25, in volts either side of the rest level. Chosen so that the VOL knob may
 * stand anywhere, maximum included: the TPA3116D2 amplifies at most 63 times (36 dB), which
 * gives 9.5 V, still below the point where a 12 V amplifier clips (about 11 V). Clipping is
 * what crackles and what burns the exciter, so do not raise this. If it crackles before the knob
 * reaches maximum, the board has an extra preamplifier: halve this number and upload again. */
#define MAX_PEAK_V   0.15f

#define BAUD         921600
#define SLOTS        32                    /* buffer: 32 x 16 ms = half a second */
#define PIN_LED      2                     /* blue LED: on while a song plays    */

static int16_t g_ring[SLOTS][MUS_BLOCK];
static volatile uint32_t g_wr = 0, g_rd = 0;   /* blocks received / played        */
static volatile bool g_flush = false;
static dac_continuous_handle_t g_dac;

static void audioTask(void *) {
  static uint8_t out[MUS_OS * MUS_BLOCK];
  static mus_out_t o;
  mus_out_init(&o, MAX_PEAK_V);
  for (;;) {
    if (g_flush) { g_rd = g_wr; g_flush = false; }
    const bool have = g_wr != g_rd;
    mus_render(&o, have ? g_ring[g_rd % SLOTS] : NULL, MUS_BLOCK, out);
    if (have) { g_rd = g_rd + 1; Serial.write('+'); }
    digitalWrite(PIN_LED, have);
    dac_continuous_write(g_dac, out, sizeof out, NULL, -1);   /* waits for the DAC */
  }
}

void setup() {
  pinMode(PIN_LED, OUTPUT);
  Serial.setRxBufferSize(8192);
  Serial.begin(BAUD);

  dac_continuous_config_t c = {};
  c.chan_mask = DAC_CHANNEL_MASK_CH0;          /* channel 0 = GPIO25 = D25 */
  c.desc_num = 24;                             /* 24 x 1024 codes = 48 ms; a block fills exactly 8 */
  c.buf_size = 2048;
  c.freq_hz = MUS_OS * MUS_RATE;
  c.clk_src = DAC_DIGI_CLK_SRC_DEFAULT;
  c.chan_mode = DAC_CHANNEL_MODE_SIMUL;
  ESP_ERROR_CHECK(dac_continuous_new_channels(&c, &g_dac));
  ESP_ERROR_CHECK(dac_continuous_enable(g_dac));
  xTaskCreatePinnedToCore(audioTask, "audio", 4096, NULL, 10, NULL, 0);
}

void loop() {
  static mus_parser_t p;
  static uint8_t buf[512];
  const int avail = Serial.available();
  if (avail <= 0) { delay(1); return; }
  const int n = Serial.read(buf, avail > (int)sizeof buf ? sizeof buf : (size_t)avail);
  for (int i = 0; i < n; i++) {
    const bool room = g_wr - g_rd < SLOTS;
    const int ev = mus_feed(&p, buf[i], room ? (uint8_t *)g_ring[g_wr % SLOTS] : NULL);
    if (ev == MUS_AUDIO && room) g_wr = g_wr + 1;
    else if (ev == MUS_BAD) Serial.write('!');
    else if (ev == MUS_STOP) {
      g_flush = true;
      while (g_flush) delay(1);
      Serial.printf("\nDUBURI-MUSIC v=1 rate=%d block=%d slots=%d\n", MUS_RATE, MUS_BLOCK, SLOTS);
    }
  }
}
