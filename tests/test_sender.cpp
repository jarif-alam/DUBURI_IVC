/* test_sender.cpp - runs the real code of firmware/DuburiSender on the PC.
 *   ./test_sender                         self tests
 *   ./test_sender decode water < dac.bin  what the receiving board (am_core.c) makes of a DAC recording
 *   ./test_sender sound 1000 < dac.bin    level, noise and clicks of a recording of one steady tone
 * Recordings come from tests/sender_on_pc.cpp. */
#include "../firmware/DuburiSender/DuburiSender.ino"
extern "C" {
#include "../firmware/DuburiModem/am_text.h"
}
#include <string>
#include <vector>
typedef std::vector<uint8_t> Codes;                  /* DAC values as the chip puts them out: 768 000 per second */
static const double PI2 = 6.283185307179586, DAC_HZ = 2.0 * OS * RATE;
static const float FULL = MAX_PEAK_V / 3.3f * 255;    /* loudest swing in DAC steps */
static int fails = 0;
#define CHECK(c, ...) do { const bool ok_ = (c); printf(ok_ ? "PASS " : "FAIL "); printf(__VA_ARGS__); printf("\n"); fails += !ok_; } while (0)

/* What the chip does with the driver's buffer: neighbours swapped (or not, if this ever changes). */
static void chip(const uint16_t *out, Codes &d, bool swapped = true) {
  const uint8_t *b = (const uint8_t *)out;
  for (int i = 0; i < 2 * OS * BLOCK; i++) d.push_back(b[swapped ? i ^ 1 : i]);
}
/* RMS (DAC steps) of what lies between lo and hi Hz, from sample `at` on, 32 ms long */
static double band(const Codes &d, size_t at, double lo, double hi) {
  const int n = (int)(DAC_HZ / 31.25);
  double p = 0, mean = 0;
  for (int i = 0; i < n; i++) mean += d[at + i];
  mean /= n;
  std::vector<double> x(n);
  for (int i = 0; i < n; i++) x[i] = (d[at + i] - mean) * (0.5 - 0.5 * cos(PI2 * i / n));
  for (int k = (int)(lo / 31.25); k <= (int)(hi / 31.25); k++) {
    double s1 = 0, s2 = 0;
    const double w = 2 * cos(PI2 * k / n);
    for (int i = 0; i < n; i++) { const double s = x[i] + w * s1 - s2; s2 = s1; s1 = s; }
    p += 2 * (s1 * s1 + s2 * s2 - w * s1 * s2) / ((double)n * n) / 0.375;
  }
  return sqrt(p);
}
/* Low-pass to 48 kHz: about what an ear, a microphone or the receiver's ADC gets */
static std::vector<float> hear(const Codes &d) {
  std::vector<float> y;
  for (size_t i = 0; i + 48 <= d.size(); i += 16) {
    float s = 0;
    for (int k = 0; k < 48; k++) s += d[i + k] * (float)(0.5 - 0.5 * cos(PI2 * (k + 0.5) / 48));
    y.push_back(s / 24.0f);
  }
  return y;
}
static double noise() { static uint32_t r = 1; double s = 0; for (int i = 0; i < 12; i++) { r = r * 1664525u + 1013904223u; s += r / 4294967296.0; } return s - 6; }

static int decode(const Codes &d, int mode, double level, double hiss, const char *want) {
  static am_rx_t rx;
  static am_text_rx_t text;
  am_rx_init(&rx, 48000);
  am_rx_set_mode(&rx, mode);
  am_text_rx_init(&text);
  int good = 0;
  uint32_t n = 0;
  float dc = 0;
  std::vector<float> y = hear(d);
  y.insert(y.end(), 48000, y.empty() ? 0 : y.back());
  for (float v : y) {
    dc += 0.005f * (v - dc);                         /* the amplifier's input lets no DC through */
    const double a = 1650 + level * (v - dc) / FULL + hiss * noise();
    const uint16_t x = (uint16_t)min(4095.0, max(0.0, a));
    am_rx_process(&rx, &x, 1);
    am_rx_result_t r;
    n++;
    while (am_rx_pop(&rx, &r)) {
      am_text_msg_t out[2];
      if (!am_is_text(&r.pkt)) { if (!want) printf("RX src=%d dst=%d cmd=%d arg=%d q=%.1fdB\n", r.pkt.src, r.pkt.dst, r.pkt.cmd, r.pkt.arg, (double)r.q_db); continue; }
      const int k = am_text_rx_feed(&text, &r.pkt, r.q_db, n / 48, out);
      for (int i = 0; i < k; i++) {
        char line[400];
        am_text_format_msg(&out[i], line, sizeof line);
        if (!want) puts(line);
        else good += out[i].ok && !strcmp(strstr(line, " text=") + 6, want);
      }
    }
  }
  if (!want) { am_stats_t s; am_rx_get_stats(&rx, &s); printf("STATS preambles=%u ok=%u crc_fail=%u last_q=%.1fdB\n", s.preambles, s.packets_ok, s.crc_fail, (double)s.last_q_db); }
  return good;
}

/* One block of music as the page sends it */
static std::vector<uint8_t> frame(uint8_t seq, const int16_t *s) {
  std::vector<uint8_t> f = {0xFF, 0xB2, seq};
  for (int i = 0; i < BLOCK; i++) { f.push_back((uint8_t)(s[i] & 255)); f.push_back((uint8_t)((s[i] >> 8) & 255)); }
  unsigned a = 0, b = 0;
  for (size_t i = 2; i < f.size(); i++) { a = (a + f[i]) % 255; b = (b + a) % 255; }
  f.push_back((uint8_t)a);
  f.push_back((uint8_t)b);
  return f;
}
struct Got { int lines, blocks, bad; std::string text; };
static Got feed(Reader &r, const std::vector<uint8_t> &in, uint8_t *block) {
  Got g = {0, 0, 0, ""};
  for (uint8_t c : in) {
    const int e = readByte(r, c, block);
    if (e == EV_LINE) { g.lines++; g.text += std::string(r.line) + "|"; }
    g.blocks += e == EV_BLOCK;
    g.bad += e == EV_BAD;
  }
  return g;
}

static void testPackets() {
  int bad = 0;
  for (int t = 0; t < 200000; t++) {
    const uint32_t r = (uint32_t)rand() ^ (uint32_t)rand() << 16;
    const am_packet_t p = {(uint8_t)(r & 15), NODE_ID, (uint8_t)(r >> 4 & 15), (uint8_t)(r >> 8 & 15), (uint8_t)(r >> 12), (uint8_t)(r >> 20)};
    uint8_t x[64], y[64];
    am_tx_build(&p, x);
    buildTones({p.dst, p.src, p.seq, p.flags, p.cmd, p.arg}, y);
    bad += memcmp(x, y, 64) != 0;
  }
  CHECK(!bad, "200 000 random packets: the same 64 tones as am_core.c");
  bad = 0;
  for (int len = 1; len <= TEXT_MAX; len++) {
    uint8_t m[TEXT_MAX];
    for (int i = 0; i < len; i++) m[i] = (uint8_t)(1 + rand() % 255);
    for (int i = 0; i < am_text_npackets(len); i++) {
      am_packet_t a;
      am_text_packet(m, len, i, 7, NODE_ID, 9, &a);
      const Packet b = textPacket(m, len, i, 7, 9);
      bad += a.dst != b.dst || a.src != b.src || a.seq != b.seq || a.flags != b.flags || a.cmd != b.cmd || a.arg != b.arg;
    }
  }
  CHECK(!bad, "messages of 1..64 bytes: the same packets as am_text.c");
  bad = 0;
  for (int m = 0; m < 3; m++) {
    const am_mode_info_t *i = am_mode_info(m);
    bad += strcmp(i->name, MODES[m].name) || fabs(i->t_slot * 1000 - MODES[m].slot_ms) > 1e-3 || i->f0 != MODES[m].f0 || i->df != MODES[m].df;
  }
  CHECK(!bad, "WATER, AIR and LOW have the same tones and timing as am_core.c");
}

static void testReader() {
  static uint8_t block[2 * BLOCK];
  static int16_t s[BLOCK];
  for (int i = 0; i < BLOCK; i++) s[i] = (int16_t)(rand() % 65536 - 32768);
  const std::vector<uint8_t> f = frame(7, s);
  auto text = [](const char *t) { return std::vector<uint8_t>(t, t + strlen(t)); };
  auto join = [](std::initializer_list<std::vector<uint8_t>> l) { std::vector<uint8_t> v; for (auto &x : l) v.insert(v.end(), x.begin(), x.end()); return v; };
  Reader r = {};
  Got g = feed(r, join({text("info\r\n"), f, text("msg আমি ডুবুরি! ÿ😀\n"), f, f, text("mode wa"), f, text("ter\n")}), block);
  CHECK(g.text == "info|msg আমি ডুবুরি! ÿ😀|mode water|" && g.blocks == 4 && !g.bad && !memcmp(block, s, sizeof block), "commands (Bangla too) and music share the cable without disturbing each other");
  int bad = 0, wrong = 0;
  for (int t = 0; t < 3000; t++) {
    std::vector<uint8_t> h = f;
    h[(size_t)(2 + rand() % (int)(f.size() - 2))] ^= (uint8_t)(1 << rand() % 8);
    g = feed(r, h, block);
    bad += g.bad;
    wrong += g.blocks + g.lines;
  }
  CHECK(bad == 3000 && !wrong, "3000 blocks with one wrong bit: every one refused");
  int blocks = 0, lines = 0, whole = 0;
  r = {};
  for (int t = 0; t < 3000; t++) {
    std::vector<uint8_t> h = f;
    if (t % 3 == 0) { const int at = rand() % (int)h.size(), n = 1 + rand() % 200; h.erase(h.begin() + at, h.begin() + min(at + n, (int)h.size())); } else whole++;
    g = feed(r, h, block);
    blocks += g.blocks;
    lines += g.lines;
  }
  CHECK(!lines && blocks > whole / 2 - 5, "lost bytes never turn music into a command (%d lines), and the next whole block is read again (%d of %d)", lines, blocks, whole);
  feed(r, std::vector<uint8_t>(f.begin(), f.begin() + 500), block);
  readerPause(r);
  g = feed(r, text("info\n"), block);
  CHECK(g.text == "info|", "after a pause in the middle of a block a command is understood again");
}

/* plays `blocks` blocks of f(sample number) and returns what the chip puts out */
template <class F> static Codes play16(Sound &s, int blocks, F f, bool swapped = true) {
  Codes d;
  static uint16_t out[OS * BLOCK];
  static int16_t in[BLOCK];
  for (int b = 0; b < blocks; b++) {
    for (int i = 0; i < BLOCK; i++) in[i] = (int16_t)lrint(f(b * BLOCK + i));
    render(s, in, 1, true, out);
    chip(out, d, swapped);
  }
  return d;
}
static Codes silence(Sound &s, int blocks, bool awake) {
  Codes d;
  static uint16_t out[OS * BLOCK];
  for (int b = 0; b < blocks; b++) { render(s, NULL, 1, awake, out); chip(out, d); }
  return d;
}
static bool steady(const Codes &d, size_t from, int value) { for (size_t i = from; i < d.size(); i++) if (d[i] != value) return false; return true; }

static void testSound() {
  static Sound s;
  soundInit(s, MAX_PEAK_V);
  CHECK(steady(silence(s, 60, false), 0, 0), "nothing to play: D25 stays at exactly 0 V");
  Codes d;
  std::vector<float> y;
  float step;
  for (int up = 1; up >= 0; up--) {
    d = silence(s, 34, up);
    y = hear(d);
    step = 0;
    for (size_t i = 1; i < y.size(); i++) step = max(step, fabsf(y[i] - y[i - 1]));
    double hiss = 0;
    for (int b = 0; b < 32; b++) hiss = max(hiss, band(d, (size_t)b * 2 * OS * BLOCK, 1300, 14000));
    CHECK(steady(d, d.size() - 1000, up ? 40 : 0) && step < 0.2f && 20 * log10(s.peak / sqrt(2) / hiss) > 50,
          "%s: hiss at least %.0f dB below full sound, no jump, then dead silent", up ? "waking up" : "falling asleep", 20 * log10(s.peak / sqrt(2) / hiss));
  }
  silence(s, 34, true);

  const double lev[] = {1, 0.16, 0.03, 0.01}, least[] = {66, 50, 36, 26};
  for (int k = 0; k < 4; k++) {
    auto tone = [&](int i) { return 32767 * lev[k] * sin(PI2 * 1000 * i / RATE); };
    d = play16(s, 6, tone);
    const Sound copy = s;
    const Codes u = play16(s, 3, tone, false);
    s = copy;
    const Codes w = play16(s, 3, tone, true);
    const size_t at = 3 * 2 * OS * BLOCK;
    const double sig = band(d, at, 850, 1150), hiss = band(d, at, 1300, 14000), volt = sig * sqrt(2) * 3.3 / 255;
    int lo = 255, hi = 0;
    for (size_t i = at; i < d.size(); i++) { lo = min(lo, (int)d[i]); hi = max(hi, (int)d[i]); }
    CHECK(fabs(volt / (MAX_PEAK_V * lev[k]) - 1) < 0.03 && 20 * log10(sig / hiss) > least[k] && u == w,
          "music at %g %%: %.4f V, codes %d..%d, hiss %.0f dB below it, swapping changes nothing", 100 * lev[k], volt, lo, hi, 20 * log10(sig / hiss));
  }
  d = play16(s, 6, [](int i) { return 26000 * sin(PI2 * 11000 * i / RATE); });
  const size_t at = 3 * 2 * OS * BLOCK;
  const double top = band(d, at, 10900, 11100), mirror = band(d, at, 20900, 21100);
  CHECK(20 * log10(top / mirror) > 50, "an 11 kHz tone brings no false tone at 21 kHz (%.0f dB below)", 20 * log10(top / mirror));
  play16(s, 3, [](int) { return 32000; });
  d = silence(s, 20, true);
  y = hear(d);
  step = 0;
  for (size_t i = 1; i < y.size(); i++) step = max(step, fabsf(y[i] - y[i - 1]));
  CHECK(step < 0.013f * FULL && steady(d, d.size() - 100000, 40), "the music runs out at full swing: dies away softly (biggest step %.2f of %.1f), then dead silent", (double)step, (double)FULL);
}

static Codes playNotes(const Note *n, int count, int stop_after) {
  static Sound s;
  static uint16_t out[OS * BLOCK];
  soundInit(s, MAX_PEAK_V);
  Codes d = silence(s, 34, true);
  nextNote(s, n, count);
  for (int b = 0; s.note; b++) { s.stop = b >= stop_after; render(s, NULL, 0, true, out); chip(out, d); }
  const Codes tail = silence(s, 3, true);
  d.insert(d.end(), tail.begin(), tail.end());
  return d;
}

static void testTones() {
  const char *text[3] = {"Hello DUBURI 123", "আমি জলে", "low"};
  for (int m = 0; m < 3; m++) {
    std::vector<Note> n;
    const int len = (int)strlen(text[m]);
    for (int i = 0; i < (len + 1) / 2; i++) {
      uint8_t t[64];
      buildTones(textPacket((const uint8_t *)text[m], len, i, PEER_ID, 3), t);
      for (uint8_t k : t) n.push_back({MODES[m].f0 + MODES[m].df * k, (uint32_t)(MODES[m].slot_ms * RATE / 1000)});
      n.push_back({0, TEXT_GAP_MS * RATE / 1000});
    }
    const Codes d = playNotes(n.data(), (int)n.size(), 1 << 30);
    const double seconds = (d.size() - 37.0 * 2 * OS * BLOCK) / DAC_HZ, want = ((len + 1) / 2) * (0.064 * MODES[m].slot_ms + 0.4);
    const int clean = decode(d, m, 300, 5, text[m]), weak = decode(d, m, 60, 60, text[m]);
    CHECK(clean == 1 && weak == 1 && fabs(seconds - want) < 0.02, "%s: the receiver reads \"%s\", clean and with noise as loud as the tones; %.2f s", MODES[m].name, text[m], seconds);
  }
  const Note one[] = {{5000, 16000}};
  Codes d = playNotes(one, 1, 1 << 30);
  const size_t at = 45 * 2 * OS * BLOCK;
  const double v = band(d, at, 4850, 5150) * sqrt(2) * 3.3 / 255, rest = band(d, at, 5300, 20000) * sqrt(2) * 3.3 / 255;
  CHECK(fabs(v / MAX_PEAK_V - 1) < 0.01 && rest < v / 1000, "a 5 kHz tone: %.4f V, everything else %.0f dB below it", v, 20 * log10(v / rest));
  d = playNotes(one, 1, 5);
  std::vector<float> y = hear(d);
  float step = 0;
  for (size_t i = 1; i < y.size(); i++) step = max(step, fabsf(y[i] - y[i - 1]));
  CHECK(step < FULL * 0.66f && d.size() < (size_t)(34 + 8 + 3) * 2 * OS * BLOCK, "'!' ends a tone within one block, without a click");
}

int main(int argc, char **argv) {
  if (argc == 3) {
    Codes d;
    for (int c; (c = getchar()) != EOF;) d.push_back((uint8_t)c);
    if (!strcmp(argv[1], "decode")) { for (int m = 0; m < 3; m++) if (!strcmp(argv[2], MODES[m].name)) decode(d, m, 300, 5, NULL); return 0; }
    const double hz = atof(argv[2]);
    const std::vector<float> y = hear(d);
    double sig = 0, hiss = 0, step = 0, peak = 0;
    size_t from = 0, to = 0;
    for (size_t i = 0; i < y.size(); i++) if (fabsf(y[i] - REST) > 3) { if (!from) from = i; to = i; }
    from += 4800; to -= 4800;                                 /* without the first and last 0.1 s */
    for (size_t i = from + 1; i < to; i++) { step = max(step, (double)fabsf(y[i] - y[i - 1])); peak = max(peak, (double)fabsf(y[i] - REST)); }
    int n = 0;
    for (size_t i = from * 16; i + 24576 < to * 16; i += (to - from) * 16 / 8, n++) { sig += band(d, i, hz - 160, hz + 160); hiss += band(d, i, hz + 400, 14000); }
    printf("seconds=%.2f volt=%.4f hiss_db=%.1f step=%.4f\n", (to - from) / 48000.0, sig / n * sqrt(2) * 3.3 / 255, 20 * log10(hiss / sig), step / peak);
    return 0;
  }
  testPackets();
  testReader();
  testSound();
  testTones();
  printf(fails ? "%d FAILED\n" : "all passed\n", fails);
  return fails != 0;
}
