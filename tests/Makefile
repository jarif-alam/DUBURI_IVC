CFLAGS = -O2 -std=c99 -Wall -Wextra -Wdouble-promotion -Wfloat-conversion
CXXFLAGS = -O2 -std=gnu++17 -Wall -Wextra -Iesp32
RGB = ../firmware/DuburiModem/rgb_core
SENDER = ../firmware/DuburiSender/DuburiSender.ino esp32/Arduino.h

all: sender_on_pc rgb_tool

# firmware/DuburiSender, running on this PC (esp32/Arduino.h pretends to be the ESP32)
sender_on_pc: sender_on_pc.cpp $(SENDER)
	$(CXX) $(CXXFLAGS) -o $@ sender_on_pc.cpp -lpthread

# the receiver's rgb_core.c, fed from a file
rgb_tool: rgb_tool.c $(RGB).c $(RGB).h
	$(CC) $(CFLAGS) -o $@ rgb_tool.c $(RGB).c -lm

clean:
	rm -f sender_on_pc rgb_tool
