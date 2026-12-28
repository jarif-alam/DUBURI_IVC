/* test_music.c - runs firmware/DuburiMusic/music_core.h on the PC.
 *   ./test_music               self tests
 *   ./test_music < frames.bin  decode what the web page sent, samples to stdout (used by pc/test/music_test.js) */
#include "../firmware/DuburiMusic/music_core.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
static int fails = 0;
#define CHECK(c, ...) do { int ok_ = (c); printf(ok_ ? "PASS " : "FAIL "); printf(__VA_ARGS__); printf("\n"); fails += !ok_; } while (0)
static const double PI = 3.14159265358979;

static int frame(uint8_t *f, char type, uint8_t seq, const int16_t *s) {
    int n = 0; unsigned a = 0, b = 0; const int len = type == 'A' ? MUS_BYTES : 0;
    f[n++] = 0xD5; f[n++] = 0xB2; f[n++] = (uint8_t)type; f[n++] = seq;
    for (int i = 0; i < len; i++) { uint16_t v = (uint16_t)s[i / 2]; f[n++] = (uint8_t)(i & 1 ? v >> 8 : v & 255); }
    for (int i = 2; i < n; i++) { a = (a + f[i]) % 255; b = (b + a) % 255; }
    f[n++] = (uint8_t)a; f[n++] = (uint8_t)b; return n;
}
/* power of the DAC output in lo..hi Hz, as RMS in DAC codes (plain DFT with a Hann window) */
static double band(const uint8_t *d, int n, double lo, double hi) {
    const double fs = MUS_OS * MUS_RATE; double p = 0;
    for (int k = (int)(lo * n / fs); k <= (int)(hi * n / fs); k++) {
        double c = 0, s = 0;
        for (int i = 0; i < n; i++) {
            const double w = 0.5 - 0.5 * cos(2 * PI * i / n), x = (d[i] - 128.0) * w; c += x * cos(2 * PI * k * (double)i / n); s += x * sin(2 * PI * k * (double)i / n);
        }
        p += 2 * (c * c + s * s) / ((double)n * n) / 0.375;
    }
    return sqrt(p);
}
int main(void) {
    static uint8_t f[MUS_BYTES + 6], pay[MUS_BYTES]; static int16_t s[MUS_BLOCK];
    mus_parser_t p = {0};
    if (!isatty(0)) {
        int c, bad = 0, stops = 0, audio = 0; if ((c = getchar()) != EOF) {
            do { const int e = mus_feed(&p, (uint8_t)c, pay); if (e == MUS_AUDIO) { audio++; fwrite(pay, 1, MUS_BYTES, stdout); } bad += e == MUS_BAD; stops += e == MUS_STOP; } while ((c = getchar()) != EOF);
            fprintf(stderr, "audio %d bad %d stop %d\n", audio, bad, stops); return 0;
        }
    }
    for (int i = 0; i < MUS_BLOCK; i++) s[i] = (int16_t)(rand() % 65536 - 32768);
    int n = frame(f, 'A', 7, s), ev = 0, got = 0;
    for (int i = 0; i < 40; i++) mus_feed(&p, (uint8_t)rand(), pay);          /* rubbish first, like a boot message */
    p.st = 0;
    for (int i = 0; i < n; i++) if ((ev = mus_feed(&p, f[i], pay))) got = ev;
    CHECK(got == MUS_AUDIO && !memcmp(pay, f + 4, MUS_BYTES), "an audio block arrives unchanged after rubbish");
    int bad = 0, wrong = 0;
    for (int t = 0; t < 2000; t++) {
        uint8_t g[sizeof f]; memcpy(g, f, sizeof f); const int at = 4 + rand() % MUS_BYTES; g[at] ^= (uint8_t)(1 << (rand() % 8));
        for (int i = 0; i < n; i++) { ev = mus_feed(&p, g[i], pay); bad += ev == MUS_BAD; wrong += ev == MUS_AUDIO; }
    }
    CHECK(bad == 2000 && !wrong, "2000 blocks with one flipped bit: all refused (%d)", bad);
    int ok = 0; for (int t = 0; t < 20; t++) for (int i = t == 3 ? 100 : 0; i < n; i++) ok += mus_feed(&p, f[i], pay) == MUS_AUDIO;
    CHECK(ok >= 18, "a block cut short costs at most one more block (%d of 19 whole ones read)", ok);
    memset(&p, 0, sizeof p); n = frame(f, 'S', 1, s); got = 0; for (int i = 0; i < n; i++) if ((ev = mus_feed(&p, f[i], NULL))) got = ev;
    CHECK(got == MUS_STOP, "stop / hello frame");

    /* sound quality at the protected level */
    enum { B = 16, N = 4096 }; static uint8_t d[MUS_OS * MUS_BLOCK]; static uint8_t all[MUS_OS * MUS_BLOCK * (B + 40)];
    mus_out_t o; mus_out_init(&o, 0.25f); int up = 1, prev = 0;
    for (int b = 0; b < 40; b++) { mus_render(&o, NULL, MUS_BLOCK, d); for (int i = 0; i < MUS_OS * MUS_BLOCK; i++) { if (abs(d[i] - prev) > 3) up = 0; prev = d[i]; } }
    CHECK(up && d[0] == 128 && !memcmp(d, d + 1, sizeof d - 1), "power-on: rises gently to the middle, then dead silent");
    int lo = 255, hi = 0;
    for (int b = 0; b < B; b++) {
        for (int i = 0; i < MUS_BLOCK; i++) s[i] = (int16_t)(32767 * sin(2 * PI * 1000.0 * (b * MUS_BLOCK + i) / MUS_RATE));
        mus_render(&o, s, MUS_BLOCK, all + b * MUS_OS * MUS_BLOCK);
    }
    for (int i = 4096; i < B * MUS_OS * MUS_BLOCK; i++) { if (all[i] < lo) lo = all[i]; if (all[i] > hi) hi = all[i]; }
    const double sig = band(all + 8192, N, 800, 1200), nse = band(all + 8192, N, 1300, 14000), snr = 20 * log10(sig / nse), v = sig * 3.3 / 255 * sqrt(2);
    CHECK(fabs(v - 0.25) < 0.01, "loudest tone on D25 is %.3f V peak, as set", v);
    CHECK(lo > 128 - 24 && hi < 128 + 24, "DAC never leaves %d..%d", lo, hi);
    CHECK(snr > 45, "hiss from the 8-bit DAC: %.0f dB below the loudest tone (plain rounding: about 33)", snr);
    printf(fails ? "%d FAILED\n" : "all passed\n", fails); return fails != 0;
}
