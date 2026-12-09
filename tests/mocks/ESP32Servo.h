#pragma once
struct Servo {
  int angle = -1;
  int writes = 0;
  void setPeriodHertz(int) {}
  int attach(int, int, int) { return 1; }
  void write(int a) { angle = a; writes++; }
};
