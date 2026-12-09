#pragma once
#include "Arduino.h"
#define WL_CONNECTED 3
#define WL_DISCONNECTED 6
#define WIFI_STA 1
struct WiFiMock {
  int st = WL_CONNECTED;
  int reconnects = 0;
  int status() { return st; }
  void mode(int) {}
  void setAutoReconnect(bool) {}
  void begin(const char*, const char*) {}
  void reconnect() { reconnects++; }
  int RSSI() { return -61; }
};
extern WiFiMock WiFi;
struct Client {};
struct WiFiClient : Client {};
