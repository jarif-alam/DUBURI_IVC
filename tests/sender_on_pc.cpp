/* sender_on_pc.cpp - the whole sketch firmware/DuburiSender running on a PC, see tests/esp32/Arduino.h.
 *   DAC=out.bin MODE=0 ./sender_on_pc         type commands, e.g. "info"
 * pc/test/board.js uses it. */
#include "../firmware/DuburiSender/DuburiSender.ino"
int main() {
  setup();
  for (;;) loop();
}
