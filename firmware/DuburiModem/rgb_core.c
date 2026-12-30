/* rgb_core.c - see rgb_core.h. pc/rgb_core.js is the same in JavaScript; pc/test/rgb_test.js compares the two. */
#include "rgb_core.h"
#include <math.h>
#include <string.h>

#define PI2 6.28318531f
const char RGB_PLACE[RGB_SLOTS + 1] = "1202120202021012021021020101201201201212121020202102";
const char RGB_ORDER[6][4] = {"RGB", "RBG", "GRB", "GBR", "BRG", "BGR"};
static const uint8_t WHO[6][3] = {{1, 2, 3}, {1, 3, 2}, {2, 1, 3}, {2, 3, 1}, {3, 1, 2}, {3, 2, 1}};

float rgb_tone_hz(int who, int place)
{
    static const float first[3] = {2825.0f, 5275.0f, 6825.0f};
    return first[place] + 150.0f * (float)who;
}

void rgb_rx_init(rgb_rx_t *r, float fs)
{
    memset(r, 0, sizeof *r);
    r->dc = -1.0f;
    r->edge = 0.01 * (double)fs;
    r->waiting = -1;
    rgb_rx_set_fs(r, fs);
    memset(r->share, 64, sizeof r->share);          /* no sound yet: everything as by chance, a quarter */
}

void rgb_rx_set_fs(rgb_rx_t *r, float fs)
{
    r->fs = fs;
    for (int k = 0; k < RGB_TONES; k++) {
        const float w = PI2 * rgb_tone_hz(k / 3, k % 3) / fs;
        r->cosw[k] = cosf(w);
        r->sinw[k] = sinf(w);
        r->coef[k] = 2.0f * r->cosw[k];
    }
}

static const uint8_t *share_at(const rgb_rx_t *r, int burst, int slot)      /* burst 0 ends now, 1 a period ago ... */
{
    const uint32_t ago = (uint32_t)(burst * RGB_PERIOD + (RGB_SLOTS - 1 - slot) * RGB_PER);
    return r->share[(r->step % RGB_KEEP + RGB_KEEP - ago) % RGB_KEEP];
}

/* What was heard in each part of the burst (averaged over the bursts added up): lets the PC learn. */
static void fill_cells(const rgb_rx_t *r, rgb_result_t *c)
{
    for (int p = 0; p < 4; p++)
        for (int place = 0; place < 3; place++) {
            int sum[4] = {0}, n = 0;
            for (int s = 13 * p; s < 13 * p + 13; s++) {
                if (RGB_PLACE[s] - '0' != place) continue;
                for (int k = 0; k < c->bursts; k++, n++)
                    for (int w = 0; w < 4; w++) sum[w] += share_at(r, k, s)[3 * w + place];
            }
            for (int w = 0; w < 4; w++) c->cell[p][w][place] = (uint8_t)((sum[w] + n / 2) / n);
        }
}

/* One result per burst. While a loud burst is still coming in, a few slots can already look like some message:
 * so wait, a second if the best one is very clear, else as long as a burst lasts, whether a better one follows. */
static void judge(rgb_rx_t *r, rgb_result_t *c)
{
    if (c->score >= RGB_GUESS && c->lead >= RGB_LEAD && (r->waiting < 0 || c->score > r->best.score)) {
        fill_cells(r, c);
        r->best = *c;
        r->best_at = r->step;
        r->waiting = 0;
    } else if (r->waiting >= 0 && ++r->waiting >= (r->best.clear > 0.45f ? 50 : RGB_HIST)) {
        r->waiting = -1;
        rgb_result_t *b = &r->best;
        const uint32_t dt = r->best_at - r->last_at;
        const int k = (int)((dt + RGB_PERIOD / 2) / RGB_PERIOD), off = (int)dt - k * RGB_PERIOD;
        const int same = r->have_last && (dt < RGB_HIST || (k < RGB_SUM && off >= -3 && off <= 3));
        b->sure = b->score >= RGB_SURE;
        b->again = same;
        if (same && b->score <= r->last.score) {
            /* weaker than before: an echo of the last one, unless this burst is good on its own */
            if (dt >= RGB_HIST && b->order == r->last.order) r->last_at = r->best_at;      /* still going on */
            if (b->bursts > 1 || dt < RGB_HIST || b->order != r->last.order) return;
            *b = r->last;
            b->again = 1;
        }
        r->out = r->last = *b;
        r->last_at = r->best_at;
        r->have_last = r->ready = 1;
    }
}

/* Every 20 ms: could a burst have ended right now? */
static void try_now(rgb_rx_t *r)
{
    int sum[10] = {0};                               /* START, then R, G, B as 1st, 2nd and 3rd letter */
    rgb_result_t c = {0};
    c.score = -99.0f;
    for (int k = 1; k <= RGB_SUM; k++) {
        for (int s = 0; s < RGB_SLOTS; s++) {
            const uint8_t *sh = share_at(r, k - 1, s);
            const int place = RGB_PLACE[s] - '0', p = s / 13;
            if (p == 0) sum[0] += sh[place];
            else for (int w = 1; w <= 3; w++) sum[3 * p - 3 + w] += sh[3 * w + place];
        }
        int one = -1, two = -1, which = 0;
        for (int m = 0; m < 6; m++) {
            const int v = sum[0] + sum[WHO[m][0]] + sum[3 + WHO[m][1]] + sum[6 + WHO[m][2]];
            if (v > one) { two = one; one = v; which = m; }
            else if (v > two) two = v;
        }
        /* by chance each slot gives 1/4 on average, with a variance of 0.0375 */
        const float n = (float)(k * RGB_SLOTS), sd = 255.0f * sqrtf(n * 0.0375f), score = ((float)one - 63.75f * n) / sd;
        if (score > c.score) {
            c.order = which;
            c.score = score;
            c.lead = (float)(one - two) / sd;
            c.clear = ((float)one / (255.0f * n) - 0.25f) / 0.75f;
            c.bursts = k;
        }
    }
    judge(r, &c);
}

/* 10 ms are complete. Twice in 20 ms: the energy of every tone over the last 150 ms. */
static void piece_done(rgb_rx_t *r)
{
    const uint32_t end = r->n - 1, p = r->piece % RGB_WIN;
    for (int k = 0; k < RGB_TONES; k++) {
        /* turn every piece to the same clock, so that they add up like one long listening */
        const double turns = (double)rgb_tone_hz(k / 3, k % 3) / (double)r->fs * (double)end;
        const float a = PI2 * (float)(turns - floor(turns)), c = cosf(a), s = sinf(a);
        const float x = r->s1[k] - r->s2[k] * r->cosw[k], y = r->s2[k] * r->sinw[k];
        r->re[p][k] = x * c + y * s;
        r->im[p][k] = y * c - x * s;
        r->s1[k] = r->s2[k] = 0.0f;
    }
    r->piece++;
    if (r->piece & 1 || r->piece < RGB_WIN) return;

    static const float win[RGB_WIN] = {0.0381f, 0.1464f, 0.3087f, 0.5f, 0.6913f, 0.8536f, 0.9619f, 1.0f,
                                       0.9619f, 0.8536f, 0.6913f, 0.5f, 0.3087f, 0.1464f, 0.0381f};
    float z[RGB_TONES];
    for (int k = 0; k < RGB_TONES; k++) {
        float x = 0.0f, y = 0.0f;
        for (int i = 0; i < RGB_WIN; i++) {
            const uint32_t q = (r->piece + (uint32_t)i) % RGB_WIN;      /* oldest first */
            x += win[i] * r->re[q][k];
            y += win[i] * r->im[q][k];
        }
        const float e = x * x + y * y + 1e-6f;
        /* the median creeps after the energy: louder or softer noise is learned, single tones are not */
        const float creep = r->step < 250 ? 1.05f : 1.01f;
        if (r->step == 0) r->median[k] = e;
        else r->median[k] = e > r->median[k] ? r->median[k] * creep : r->median[k] / creep;
        z[k] = r->level[k] = e / r->median[k];
    }
    uint8_t *sh = r->share[r->step % RGB_KEEP];
    for (int place = 0; place < 3; place++) {
        const float all = z[place] + z[3 + place] + z[6 + place] + z[9 + place];
        for (int w = 0; w < 4; w++) sh[3 * w + place] = (uint8_t)(255.0f * z[3 * w + place] / all + 0.5f);
    }
    try_now(r);
    r->step++;
}

void rgb_rx_process(rgb_rx_t *r, const uint16_t *x, int n)
{
    float v[64];
    while (n > 0) {
        /* as many samples as fit into the current piece of 10 ms, at most 64 */
        int m = (int)((uint32_t)r->edge - r->n);
        if (m > n) m = n;
        if (m > 64) m = 64;
        for (int i = 0; i < m; i++) {
            if (r->dc < 0.0f) r->dc = (float)x[i];
            r->dc += ((float)x[i] - r->dc) * (1.0f / 1024.0f);
            v[i] = (float)x[i] - r->dc;
        }
        for (int k = 0; k < RGB_TONES; k += 2) {             /* two at a time suits the ESP32 */
            const float ca = r->coef[k], cb = r->coef[k + 1];
            float a1 = r->s1[k], a2 = r->s2[k], b1 = r->s1[k + 1], b2 = r->s2[k + 1];
            int i = 0;
            for (; i + 1 < m; i += 2) {
                a2 = v[i] + ca * a1 - a2;
                b2 = v[i] + cb * b1 - b2;
                a1 = v[i + 1] + ca * a2 - a1;
                b1 = v[i + 1] + cb * b2 - b1;
            }
            if (i < m) {
                const float a0 = v[i] + ca * a1 - a2, b0 = v[i] + cb * b1 - b2;
                a2 = a1; a1 = a0;
                b2 = b1; b1 = b0;
            }
            r->s1[k] = a1; r->s2[k] = a2; r->s1[k + 1] = b1; r->s2[k + 1] = b2;
        }
        x += m;
        n -= m;
        r->n += (uint32_t)m;
        if (r->n >= (uint32_t)r->edge) {
            piece_done(r);
            r->edge += 0.01 * (double)r->fs;
            if (r->edge > 4.0e9) {                           /* after a day: start counting again */
                const uint32_t back = r->n;
                r->n = 0;
                r->edge -= (double)back;
                for (int i = 0; i < RGB_WIN; i++) memset(r->re[i], 0, sizeof r->re[i]), memset(r->im[i], 0, sizeof r->im[i]);
            }
        }
    }
}

int rgb_rx_pop(rgb_rx_t *r, rgb_result_t *out)
{
    if (!r->ready) return 0;
    *out = r->out;
    r->ready = 0;
    return 1;
}

void rgb_rx_levels(const rgb_rx_t *r, float db[RGB_TONES])
{
    for (int k = 0; k < RGB_TONES; k++) db[k] = 10.0f * log10f(0.6931f * r->level[k] + 1e-3f);
}
