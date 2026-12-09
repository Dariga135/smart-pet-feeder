#pragma once
#include "WiFi.h"
struct WiFiClientSecure : Client {
  const char* ca = nullptr;
  void setCACert(const char* c) { ca = c; }
};
