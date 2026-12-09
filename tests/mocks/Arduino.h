#pragma once
#include <cstdio>
#include <cstring>
#include <cstdint>
#include <string>
#include <vector>

#define HIGH 1
#define LOW 0
#define INPUT 0
#define OUTPUT 1
#define INPUT_PULLUP 2
#include <cmath>
#include <ctime>

extern unsigned long g_millis;
extern int g_analog[64];
extern int g_digitalIn[64];
extern int g_digitalOut[64];

inline unsigned long millis() { return g_millis; }
inline int analogRead(int pin) { return g_analog[pin]; }
inline int digitalRead(int pin) { return g_digitalIn[pin]; }
inline void digitalWrite(int pin, int v) { g_digitalOut[pin] = v; }
inline void pinMode(int, int) {}
inline void analogReadResolution(int) {}
extern unsigned long g_pulseUs;
extern int g_toneFreq;
inline void delay(unsigned long ms) { g_millis += ms; }
inline void delayMicroseconds(unsigned int) {}
inline unsigned long pulseIn(int, int, unsigned long) { return g_pulseUs; }
inline void tone(int, unsigned int f) { g_toneFreq = (int)f; }
inline void noTone(int) { g_toneFreq = 0; }
extern bool g_timeOk;
extern struct tm g_tm;
inline void configTzTime(const char*, const char*, const char*) {}
inline bool getLocalTime(struct tm* t, unsigned long) {
  if (!g_timeOk) {
    return false;
  }
  *t = g_tm;
  return true;
}

class String {
public:
  std::string s;
  String() {}
  String(const char* c) : s(c) {}
  const char* c_str() const { return s.c_str(); }
};

struct SerialMock {
  bool quiet = true;
  void begin(int) {}
  template <typename T> void print(T) {}
  template <typename T> void println(T) {}
  void println() {}
};
extern SerialMock Serial;

struct EspMock {
  uint64_t getEfuseMac() { return 0xA1B2C3D4E5F6ULL; }
};
extern EspMock ESP;
