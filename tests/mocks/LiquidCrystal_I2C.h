#pragma once
#include <string>
#include <cstring>
struct LiquidCrystal_I2C {
  std::string rows[2];
  int row = 0;
  LiquidCrystal_I2C(int, int, int) {}
  void init() {}
  void backlight() {}
  void setCursor(int, int r) { row = r; }
  void print(const char* s) { rows[row] = s; }
};
