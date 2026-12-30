/*
 * rgb_core.h - long range: only the letters R, G and B, in any order (six messages), very slowly.
 *
 * 12 tones, three for each of START, R, G and B: a low, a middle and a high one. The four neighbours in
 * one place are 150 Hz apart, so water, mug and microphone treat them alike and the comparison is fair.
 * If one place is blocked or noisy, the other two still tell the letter.
 *
 *            low    middle  high          One burst: START, 1st, 2nd, 3rd letter, 13 slots of 160 ms each
 *   START   2825    5275    6825 Hz       = 8.32 s. In every slot one of the three tones of that letter,
 *   R       2975    5425    6975          in the order RGB_PLACE, which looks like nothing else when it is
 *   G       3125    5575    7125          shifted in time: that is how the receiver finds the beginning.
 *   B       3275    5725    7275          Bursts repeat every 16.64 s; up to RGB_SUM of them are added up.
 *
 * All tones lie half way between multiples of 50 Hz, where pumps and mains hum. No heap, no Arduino.
 */
#ifndef RGB_CORE_H
#define RGB_CORE_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

#define RGB_TONES   12
#define RGB_SLOTS   52
#define RGB_SLOT_S  0.160f
#define RGB_SUM     4             /* so many bursts are added up when one is too weak         */
#define RGB_WIN     15            /* a slot is listened to for 15 pieces of 10 ms             */
#define RGB_STEP_S  0.020f        /* the receiver tries a new beginning this often            */
#define RGB_PER     8             /* steps per slot                                           */
#define RGB_HIST    416           /* steps in one burst                                       */
#define RGB_PERIOD  832           /* steps from one burst to the next                         */
#define RGB_KEEP    (RGB_HIST + (RGB_SUM - 1) * RGB_PERIOD)

extern const char RGB_PLACE[RGB_SLOTS + 1];         /* '0' low, '1' middle, '2' high          */
extern const char RGB_ORDER[6][4];                  /* "RGB", "RBG", ...                      */
float rgb_tone_hz(int who, int place);              /* who: 0 START, 1 R, 2 G, 3 B            */

typedef struct {
    int order;                    /* index into RGB_ORDER                                     */
    float score;                  /* above chance, in standard deviations                     */
    float lead;                   /* the same, ahead of the next best order                   */
    float clear;                  /* 0..1: share of the sound that fits, 1 = no noise at all  */
    int bursts;                   /* so many bursts were added up                             */
    int again;                    /* 1: the same transmission as the last result, heard better */
    int sure;                     /* 0: only a guess, the score is below RGB_SURE             */
    uint8_t cell[4][4][3];        /* [part of the burst][START R G B][place]: share of the sound, 0..255. For learning */
} rgb_result_t;
#define RGB_SURE  6.5f            /* noise alone gets there about once a day                  */
#define RGB_GUESS 5.5f            /* and here every two or three hours                        */
#define RGB_LEAD  1.5f

typedef struct {
    float fs, dc;
    double edge;                  /* where the current piece of 10 ms ends                    */
    uint32_t n, piece, step;      /* samples, pieces, steps so far                            */
    uint32_t begin;               /* first sample of the current piece                        */
    float coef[RGB_TONES], cosw[RGB_TONES], sinw[RGB_TONES];
    float s1[RGB_TONES], s2[RGB_TONES];
    float re[RGB_WIN][RGB_TONES], im[RGB_WIN][RGB_TONES];
    float median[RGB_TONES];      /* usual energy of each tone: the noise                     */
    float level[RGB_TONES];       /* latest energy / noise                                    */
    uint8_t share[RGB_KEEP][RGB_TONES];   /* of the energy of four neighbours, 0..255: the last 58 s */
    rgb_result_t best, last;
    int waiting;                  /* steps since `best`, -1 = none                            */
    uint32_t best_at, last_at;
    int have_last, ready;         /* ready: `out` is new                                      */
    rgb_result_t out;
} rgb_rx_t;

void rgb_rx_init(rgb_rx_t *r, float fs);
void rgb_rx_set_fs(rgb_rx_t *r, float fs);                      /* a better measured sample rate: keeps what was heard */
void rgb_rx_process(rgb_rx_t *r, const uint16_t *x, int n);     /* ADC counts */
int rgb_rx_pop(rgb_rx_t *r, rgb_result_t *out);                 /* 1 = there was a result */
void rgb_rx_levels(const rgb_rx_t *r, float db[RGB_TONES]);     /* START low, middle, high, R low, ... : dB above the noise */

#ifdef __cplusplus
}
#endif
#endif
