/*
 * music_core.h - the parts of the music player that do not touch hardware
 * (plain C99, so tests/test_music.c runs exactly this code on a PC).
 *
 * 1. Frames from the web page (pc/music.html), over the USB cable:
 *      D5 B2 'A' seq  1024 bytes (512 samples, 16 bit, little endian, mono)  F1 F2
 *      D5 B2 'S' seq  F1 F2                     stop, empty the buffer, say hello
 *    F1 F2 = Fletcher-16 over everything after B2.
 *    Answers: '+' one block played (one more may be sent), '!' damaged block
 *    skipped (one more may be sent), and the hello line after 'S'.
 * 2. Samples -> DAC codes: 32 kHz is stretched to 512 kHz and the rounding
 *    error of the 8-bit DAC is pushed far above the music (noise shaping), because
 *    the level is kept low on purpose and plain 8-bit rounding would hiss.
 */
#ifndef MUSIC_CORE_H
#define MUSIC_CORE_H
#include <stdint.h>
#include <string.h>

#define MUS_RATE    32000
#define MUS_BLOCK   512                   /* samples per frame = 16 ms       */
#define MUS_BYTES   (2 * MUS_BLOCK)
#define MUS_OS      16                    /* DAC runs at MUS_OS * MUS_RATE   */
/* DAC code for silence. The DAC passes on code/255 of every ripple on the ESP32's 3.3 V, so
 * the music rides low: 40 instead of the middle (128) lets in 10 dB less of the USB's noise. */
#define MUS_MID     40.0f

/* ---- frame parser ------------------------------------------------------ */
enum { MUS_NONE = 0, MUS_AUDIO, MUS_STOP, MUS_BAD };

typedef struct {
    int      st, n, need;
    uint8_t  type;
    uint16_t a, b;
    uint8_t  chk[2];
} mus_parser_t;

static inline void mus_sum(mus_parser_t *p, uint8_t c) {
    p->a = (uint16_t)((p->a + c) % 255);
    p->b = (uint16_t)((p->b + p->a) % 255);
}

/* Feed one byte. Audio bytes go to payload[MUS_BYTES] (may be NULL: dropped). */
static inline int mus_feed(mus_parser_t *p, uint8_t c, uint8_t *payload) {
    switch (p->st) {
    case 0: if (c == 0xD5) p->st = 1; return MUS_NONE;
    case 1: p->st = c == 0xB2 ? 2 : c == 0xD5 ? 1 : 0; return MUS_NONE;
    case 2:
        if (c != 'A' && c != 'S') { p->st = c == 0xD5 ? 1 : 0; return MUS_NONE; }
        p->type = c; p->need = c == 'A' ? MUS_BYTES : 0; p->a = p->b = 0; p->n = 0;
        mus_sum(p, c); p->st = 3; return MUS_NONE;
    case 3: mus_sum(p, c); p->st = p->need ? 4 : 5; return MUS_NONE;
    case 4:
        if (payload) payload[p->n] = c;
        mus_sum(p, c);
        if (++p->n == p->need) p->st = 5;
        return MUS_NONE;
    case 5: p->chk[0] = c; p->st = 6; return MUS_NONE;
    default:
        p->chk[1] = c; p->st = 0;
        if (p->chk[0] != p->a || p->chk[1] != p->b) return p->type == 'A' ? MUS_BAD : MUS_NONE;
        return p->type == 'A' ? MUS_AUDIO : MUS_STOP;
    }
}

/* ---- samples to DAC codes ---------------------------------------------- */
typedef struct {
    float peak;                           /* DAC codes for a full-scale sample */
    float mid;                            /* rises from 0 at power-on: no thump */
    float x, e1, e2;
    uint32_t rnd;
} mus_out_t;

static inline void mus_out_init(mus_out_t *o, float peak_volts) {
    memset(o, 0, sizeof *o);
    o->peak = peak_volts / 3.3f * 255.0f;
    o->rnd = 1;
}

/* n samples (in = NULL: silence, the last sound dies away) -> MUS_OS * n codes */
static inline void mus_render(mus_out_t *o, const int16_t *in, int n, uint8_t *out) {
    for (int i = 0; i < n; i++) {
        const float t = in ? (float)in[i] / 32768.0f * o->peak : o->x * 0.97f;
        const float step = (t - o->x) / (float)MUS_OS;
        for (int k = 0; k < MUS_OS; k++) {
            o->x += step;
            if (o->mid < MUS_MID) o->mid += MUS_MID / (0.5f * MUS_OS * MUS_RATE);
            if (o->mid > MUS_MID) o->mid = MUS_MID;
            const float w = o->mid + o->x + 2.0f * o->e1 - o->e2;
            /* round up or down by chance: quiet passages stay smooth instead of turning to buzz */
            o->rnd ^= o->rnd << 13; o->rnd ^= o->rnd >> 17; o->rnd ^= o->rnd << 5;
            int q = (int)(w + (in ? (float)(o->rnd >> 8) * (1.0f / 16777216.0f) : 0.5f));
            if (q < 0) q = 0;
            if (q > 255) q = 255;
            o->e2 = o->e1;
            o->e1 = w - (float)q;
            if (o->e1 > 2.0f) o->e1 = 2.0f;
            if (o->e1 < -2.0f) o->e1 = -2.0f;
            *out++ = (uint8_t)q;
        }
        if (!in && o->x < 0.01f && o->x > -0.01f) {
            o->x = 0.0f;
            if (o->mid >= MUS_MID) o->e1 = o->e2 = 0.0f;       /* no idle whistle */
        }
    }
}
#endif /* MUSIC_CORE_H */
