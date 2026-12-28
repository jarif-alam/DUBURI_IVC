CORE = ../firmware/DuburiModem/am_core.c
CFLAGS = -O2 -std=c99 -Wall -Wextra -Wdouble-promotion -Wfloat-conversion

all: test_core test_text test_music ../sim/libamcore.so ../sim/libamcore_notrack.so

test_core: test_core.c $(CORE) ../firmware/DuburiModem/am_core.h
	$(CC) $(CFLAGS) -o $@ test_core.c $(CORE) -lm

TEXT = ../firmware/DuburiModem/am_text.c

test_text: test_text.c $(TEXT) $(CORE) ../firmware/DuburiModem/am_text.h ../firmware/DuburiModem/am_core.h
	$(CC) $(CFLAGS) -o $@ test_text.c $(TEXT) $(CORE) -lm

test_music: test_music.c ../firmware/DuburiMusic/music_core.h
	$(CC) -O2 -std=gnu99 -Wall -Wextra -o $@ test_music.c -lm

../sim/libamcore.so: $(CORE) ../firmware/DuburiModem/am_core.h
	$(CC) $(CFLAGS) -DAM_SIM -shared -fPIC -o $@ $(CORE) -lm

../sim/libamcore_notrack.so: $(CORE) ../firmware/DuburiModem/am_core.h
	$(CC) $(CFLAGS) -DAM_SIM -DAM_TRACK_ENABLE=0 -shared -fPIC -o $@ $(CORE) -lm

clean:
	rm -f test_core test_text test_music ../sim/libamcore*.so
