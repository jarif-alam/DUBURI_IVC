/* sender_on_pc.cpp - the whole sketch firmware/DuburiSender running on a PC, see tests/esp32/Arduino.h.
 *   DAC=out.bin MODE=0 ./sender_on_pc         type commands, e.g. "msg Hello"
 *   ./test_sender decode water < out.bin      what a receiver would hear */
#include "../firmware/DuburiSender/DuburiSender.ino"
int main() {
  setup();
  for (;;) loop();
}
