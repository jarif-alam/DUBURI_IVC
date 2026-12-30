CORE = ../firmware/DuburiModem/am_core.c
CFLAGS = -O2 -std=c99 -Wall -Wextra -Wdouble-promotion -Wfloat-conversion

all: test_core test_text test_sender sender_on_pc rgb_tool ../sim/libamcore.so ../sim/libamcore_notrack.so

test_core: test_core.c $(CORE) ../firmware/DuburiModem/am_core.h
	$(CC) $(CFLAGS) -o $@ test_core.c $(CORE) -lm

TEXT = ../firmware/DuburiModem/am_text.c

test_text: test_text.c $(TEXT) $(CORE) ../firmware/DuburiModem/am_text.h ../firmware/DuburiModem/am_core.h
	$(CC) $(CFLAGS) -o $@ test_text.c $(TEXT) $(CORE) -lm

# firmware/DuburiSender, running on this PC (esp32/Arduino.h pretends to be the ESP32)
SENDER = ../firmware/DuburiSender/DuburiSender.ino esp32/Arduino.h
CXXFLAGS = -O2 -std=gnu++17 -Wall -Wextra -Iesp32

test_sender: test_sender.cpp $(SENDER) $(TEXT) $(CORE)
	$(CC) $(CFLAGS) -c -o am_core.o $(CORE)
	$(CC) $(CFLAGS) -c -o am_text.o $(TEXT)
	$(CXX) $(CXXFLAGS) -Wno-unused-function -o $@ test_sender.cpp am_core.o am_text.o -lpthread
	rm -f am_core.o am_text.o

sender_on_pc: sender_on_pc.cpp $(SENDER)
	$(CXX) $(CXXFLAGS) -o $@ sender_on_pc.cpp -lpthread

rgb_tool: rgb_tool.c ../firmware/DuburiModem/rgb_core.c ../firmware/DuburiModem/rgb_core.h
	$(CC) $(CFLAGS) -o $@ rgb_tool.c ../firmware/DuburiModem/rgb_core.c -lm

../sim/libamcore.so: $(CORE) ../firmware/DuburiModem/am_core.h
	$(CC) $(CFLAGS) -DAM_SIM -shared -fPIC -o $@ $(CORE) -lm

../sim/libamcore_notrack.so: $(CORE) ../firmware/DuburiModem/am_core.h
	$(CC) $(CFLAGS) -DAM_SIM -DAM_TRACK_ENABLE=0 -shared -fPIC -o $@ $(CORE) -lm

clean:
	rm -f test_core test_text test_sender sender_on_pc rgb_tool ../sim/libamcore*.so
