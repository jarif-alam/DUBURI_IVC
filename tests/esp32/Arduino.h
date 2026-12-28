/* A pretend ESP32, just enough to run firmware/DuburiSender on a PC (tests/test_sender.cpp,
 * tests/sender_on_pc.cpp). The USB cable is stdin / stdout. What the DAC would put out goes to the
 * file $DAC, one byte per value, after swapping neighbouring values as the real chip does
 * (ESP-IDF guide, I2S, "16-bit mono modes, the real data on the line is swapped"). */
#pragma once
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <poll.h>
#include <sys/ioctl.h>
#include <thread>
#include <unistd.h>
#define CONFIG_IDF_TARGET_ESP32 1
#define ESP_ARDUINO_VERSION_MAJOR 3
using std::max;
using std::min;
enum { LOW, HIGH, INPUT, OUTPUT, INPUT_PULLUP };

inline int64_t esp_timer_get_time() {
  static const auto t0 = std::chrono::steady_clock::now();
  return std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now() - t0).count();
}
inline uint32_t millis() { return (uint32_t)(esp_timer_get_time() / 1000); }
inline void delayMicroseconds(uint32_t us) { std::this_thread::sleep_for(std::chrono::microseconds(us)); }
inline void pinMode(int, int) {}
inline void digitalWrite(int, int) {}
inline int digitalRead(int) { return HIGH; }

struct HardwareSerial {
  void setRxBufferSize(int) {}
  void setTxBufferSize(int) {}
  void begin(int) {}
  void setRxFIFOFull(int) {}
  int available() {
    pollfd f = {0, POLLIN, 0};
    int n = 0;
    if (poll(&f, 1, 0) > 0) {
      ioctl(0, FIONREAD, &n);
      if (n == 0) { fflush(stdout); usleep(100000); _exit(0); }          /* the cable was pulled out */
    } else usleep(100);
    return n;
  }
  size_t read(uint8_t *b, size_t n) { const ssize_t r = ::read(0, b, n); return r > 0 ? (size_t)r : 0; }
  void write(int c) { putchar(c); fflush(stdout); }
  void printf(const char *f, ...) __attribute__((format(printf, 2, 3))) { va_list a; va_start(a, f); vprintf(f, a); va_end(a); fflush(stdout); }
  void print(const char *s) { fputs(s, stdout); fflush(stdout); }
  void println(const char *s = "") { puts(s); fflush(stdout); }
};
static HardwareSerial Serial __attribute__((unused));

struct Preferences {
  void begin(const char *, bool) {}
  int getUChar(const char *, int def) { const char *m = getenv("MODE"); return m ? atoi(m) : def; }
  void putUChar(const char *, int) {}
};

inline void xTaskCreatePinnedToCore(void (*f)(void *), const char *, int, void *arg, int, void *, int) { std::thread(f, arg).detach(); }

struct dac_continuous_config_t { int chan_mask, desc_num, buf_size, freq_hz, offset, clk_src, chan_mode; };
struct PretendDac { FILE *f; double rate, room, written; int64_t t0; };
typedef PretendDac *dac_continuous_handle_t;
enum { DAC_CHANNEL_MASK_CH0 = 1, DAC_DIGI_CLK_SRC_DEFAULT = 0, DAC_CHANNEL_MODE_SIMUL = 0 };
#define ESP_ERROR_CHECK(x) (void)(x)
inline int dac_continuous_new_channels(const dac_continuous_config_t *c, dac_continuous_handle_t *h) {
  const char *name = getenv("DAC");
  const char *clock = getenv("CLOCK");                                   /* 1.002: the board's clock runs 0.2 % fast */
  *h = new PretendDac{name ? fopen(name, "wb") : NULL, c->freq_hz * (clock ? atof(clock) : 1.0), c->desc_num * c->buf_size / 2.0, 0, 0};
  return 0;
}
inline int dac_continuous_enable(dac_continuous_handle_t h) { h->t0 = esp_timer_get_time(); return 0; }
inline int dac_continuous_write(dac_continuous_handle_t h, uint8_t *b, size_t n, size_t *, int) {
  for (;;) {                                                             /* wait for room, as the driver does */
    const double played = (double)(esp_timer_get_time() - h->t0) * 1e-6 * h->rate;
    if (played > h->written) h->written = played;
    if (h->written + (double)n - played <= h->room) break;
    usleep(500);
  }
  h->written += (double)n;
  for (size_t i = 0; h->f && i < n; i++) putc(b[i ^ 1], h->f);
  if (h->f) fflush(h->f);
  return 0;
}
