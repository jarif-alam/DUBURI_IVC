/* rgb_tool.c - firmware/DuburiModem/rgb_core.c on this PC.
 *   ./rgb_tool 48000 < samples      16-bit ADC counts -> one line per result, as the ESP32 prints it
 *   ./rgb_tool noise 3600 1         that many seconds of nothing but noise: how many false results? (3rd: seed) */
#include "../firmware/DuburiModem/rgb_core.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static rgb_rx_t rx;
static void show(double t)
{
    rgb_result_t r;
    if (!rgb_rx_pop(&rx, &r)) return;
    printf("RGB order=%s sure=%d score=%.1f lead=%.1f clear=%.2f bursts=%d again=%d t=%.2f cells=", RGB_ORDER[r.order], r.sure, (double)r.score, (double)r.lead, (double)r.clear, r.bursts, r.again, t);
    for (int i = 0; i < 48; i++) printf(i ? ",%d" : "%d", r.cell[i / 12][i / 3 % 4][i % 3]);
    printf("\n");
}
static double rnd(void) { return (rand() + 0.5) / ((double)RAND_MAX + 1.0); }
int main(int argc, char **argv)
{
    static uint16_t x[256];
    if (argc > 3 && !strcmp(argv[1], "noise")) {
        const float fs = 16000.0f;
        const long n = (long)(atof(argv[2]) * 16000.0 / 256.0);
        srand((unsigned)atoi(argv[3]));
        rgb_rx_init(&rx, fs);
        for (long i = 0; i < n; i++) {
            for (int k = 0; k < 256; k += 2) {
                const double a = sqrt(-2.0 * log(rnd())) * 200.0, b = 6.283185307 * rnd();
                x[k] = (uint16_t)(2048.0 + a * cos(b));
                x[k + 1] = (uint16_t)(2048.0 + a * sin(b));
            }
            rgb_rx_process(&rx, x, 256);
            show((double)i * 256.0 / 16000.0);
        }
        return 0;
    }
    const float fs = argc > 1 ? (float)atof(argv[1]) : 50600.0f;
    double n = 0;
    size_t got;
    rgb_rx_init(&rx, fs);
    while ((got = fread(x, 2, 256, stdin)) > 0) { rgb_rx_process(&rx, x, (int)got); n += (double)got; show(n / (double)fs); }
    fprintf(stderr, "%zu bytes of memory\n", sizeof rx);
    return 0;
}
