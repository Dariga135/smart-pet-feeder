#pragma once
#include "Arduino.h"
#include <map>
#include <string>
struct Preferences {
  std::map<std::string, std::string> s;
  std::map<std::string, int> i;
  bool begin(const char*, bool) { return true; }
  String getString(const char* k, const char* d) {
    if (s.count(k)) {
      return String(s[k].c_str());
    }
    return String(d);
  }
  size_t putString(const char* k, const char* v) { s[k] = v; return 1; }
  int getInt(const char* k, int d) {
    if (i.count(k)) {
      return i[k];
    }
    return d;
  }
  size_t putInt(const char* k, int v) { i[k] = v; return 4; }
};
