// Автотесты логики прошивки умной кормушки (запуск на компьютере, без ESP32)
#include "mocks/Arduino.h"
unsigned long g_millis = 0;
int g_analog[64];
int g_digitalIn[64];
int g_digitalOut[64];
unsigned long g_pulseUs = 0;
int g_toneFreq = 0;
bool g_timeOk = false;
struct tm g_tm;
SerialMock Serial;
EspMock ESP;
#include "mocks/WiFi.h"
WiFiMock WiFi;
#include "mocks/Wire.h"
WireMock Wire;

#include "../firmware/smart_feeder/smart_feeder.ino"

#include <iostream>

int fails = 0;
void check(bool c, const char* name) {
  std::cout << (c ? "PASS " : "FAIL ") << name << "\n";
  if (!c) {
    fails++;
  }
}

void runFor(unsigned long ms) {
  unsigned long end = g_millis + ms;
  while (g_millis < end) {
    g_millis += 10;
    loop();
  }
}

int countPubs(const std::string& topicPart, const std::string& contains) {
  int n = 0;
  for (auto& p : mqtt.pubs) {
    if (p.topic.find(topicPart) != std::string::npos && p.payload.find(contains) != std::string::npos) {
      n++;
    }
  }
  return n;
}

void setClock(int h, int m, int s, int yday) {
  g_timeOk = true;
  g_tm = {};
  g_tm.tm_year = 2026 - 1900;
  g_tm.tm_hour = h;
  g_tm.tm_min = m;
  g_tm.tm_sec = s;
  g_tm.tm_yday = yday;
}

void pressButton() {
  g_digitalIn[PIN_BUTTON] = LOW;
  runFor(200);
  g_digitalIn[PIN_BUTTON] = HIGH;
  runFor(200);
}

int main() {
  g_digitalIn[PIN_BUTTON] = HIGH;   // INPUT_PULLUP: не нажата = HIGH
  g_pulseUs = 437;                  // 437 мкс / 58,3 = 7,5 см -> 62%
  g_analog[PIN_WATER] = 1100;       // (1100-200)/(2000-200) = 50%
  setup();
  runFor(3000);

  check(mqtt.isConnected, "MQTT connected");
  check(mqtt.willTopic == "narxoz/iot/feeder/01/status" && mqtt.willPayload == "offline", "Last Will = offline");
  check(countPubs("/status", "online") == 1, "status online published");
  check(mqtt.subs.size() == 1 && mqtt.subs[0] == "narxoz/iot/feeder/01/cmd", "subscribed to cmd");
  check(net.ca != nullptr, "TLS CA set");
  check(slotCount == 3 && slots[1].hour == 13, "default schedule 08:00,13:00,19:00");
  check(gate.angle == SERVO_CLOSED, "gate closed at start");

  // 1. Уровни
  check(foodDistCm > 7.4 && foodDistCm < 7.6, "HC-SR04: 437 us -> 7.5 cm");
  check(foodPct == 62, "food level 62%");
  check(waterPct == 50, "water level 50%");
  check(g_digitalOut[PIN_WATER_PWR] == LOW, "water sensor powered off between readings");
  check(!lowFood && !lowWater && g_digitalOut[PIN_LED] == LOW, "no alarms, LED off");

  // 2. Кнопка -> кормление
  g_digitalIn[PIN_BUTTON] = LOW;
  runFor(100);
  check(feedState == FEED_BEEP && g_toneFreq > 0, "button -> beep starts");
  g_digitalIn[PIN_BUTTON] = HIGH;
  runFor(1700);
  check(feedState == FEED_OPEN && gate.angle == SERVO_OPEN, "after beep -> gate open");
  runFor(700);
  check(gate.angle == SERVO_CLOSED && feedState == FEED_SETTLE, "1 portion: gate closes after 0.7 s");
  g_pulseUs = 525;   // 9 см -> 50%: корм высыпался
  runFor(2000);
  check(feedState == FEED_IDLE && portionsToday == 1, "feed finished, today = 1");
  check(countPubs("/event", "\"type\":\"feed\"") == 1 && countPubs("/event", "\"reason\":\"button\"") == 1, "feed event from button");
  check(countPubs("/event", "\"before\":62") == 1, "event has food level before");

  // 3. Защита от перекорма
  pressButton();
  check(countPubs("/event", "too_soon") == 1 && feedState == FEED_IDLE, "second feed within 60 s rejected");

  // 4. Удалённое кормление 2 порциями
  runFor(60000);
  mqtt.inject("narxoz/iot/feeder/01/cmd", "{\"feed\":2}");
  runFor(1600);
  check(gate.angle == SERVO_OPEN, "remote feed: gate open");
  runFor(1000);
  check(gate.angle == SERVO_OPEN, "2 portions: still open after 1.0 s");
  runFor(500);
  check(gate.angle == SERVO_CLOSED, "2 portions: closed after 1.4 s");
  runFor(2000);
  check(portionsToday == 3 && countPubs("/event", "\"reason\":\"remote\"") == 1, "remote feed counted (today = 3)");

  // 5. Неверные команды
  mqtt.inject("narxoz/iot/feeder/01/cmd", "{\"feed\":5}");
  runFor(100);
  mqtt.inject("narxoz/iot/feeder/01/cmd", "hello");
  runFor(100);
  mqtt.inject("narxoz/iot/feeder/01/cmd", "{\"schedule\":[\"25:00\"]}");
  runFor(100);
  mqtt.inject("narxoz/iot/feeder/01/cmd", "{\"open\":true}");
  runFor(100);
  check(countPubs("/event", "cmd_rejected") == 4, "4 invalid commands rejected");
  check(slotCount == 3 && portionsToday == 3, "state unchanged after invalid commands");

  // 6. Новое расписание и порция
  mqtt.inject("narxoz/iot/feeder/01/cmd", "{\"schedule\":[\"07:30\",\"20:00\"],\"portion\":2}");
  runFor(200);
  check(slotCount == 2 && slots[0].hour == 7 && slots[0].minute == 30, "schedule set to 07:30,20:00");
  check(prefs.s["sched"] == "07:30,20:00" && prefs.i["portion"] == 2, "schedule and portion saved to flash (NVS)");
  check(defaultPortions == 2, "default portion = 2");

  // 7. Кормление по расписанию (время по NTP)
  runFor(61000);
  setClock(19, 59, 50, 100);
  runFor(3000);
  check(timeSynced, "time synced");
  char nxt[8];
  nextFeedText(nxt, sizeof(nxt));
  check(std::string(nxt) == "20:00", "next feeding = 20:00");
  int before = countPubs("/event", "\"reason\":\"schedule\"");
  setClock(20, 0, 5, 100);
  runFor(6000);
  check(countPubs("/event", "\"reason\":\"schedule\"") == before + 1, "scheduled feeding at 20:00");
  runFor(30000);
  check(countPubs("/event", "\"reason\":\"schedule\"") == before + 1, "only once per slot per day");

  // 8. Новый день -> счётчик обнулён
  int today = portionsToday;
  setClock(0, 1, 0, 101);
  runFor(2000);
  check(today > 0 && portionsToday == 0, "new day -> portions reset");

  // 9. Дневной лимит
  runFor(61000);
  portionsToday = 9;
  mqtt.inject("narxoz/iot/feeder/01/cmd", "{\"feed\":2}");
  runFor(200);
  check(countPubs("/event", "daily_limit") == 1, "daily limit 10 portions");

  // 10. Мало корма и воды (гистерезис)
  g_pulseUs = 816;   // 14 см -> 8%
  runFor(4000);
  check(lowFood && countPubs("/event", "\"type\":\"low_food\",\"value\":1") == 1, "low food alarm");
  check(g_digitalOut[PIN_LED] == HIGH, "LED on when food is low");
  g_pulseUs = 700;   // 12 см -> 25%: между 20 и 30 — состояние не меняется
  runFor(4000);
  check(lowFood, "hysteresis: 25% keeps low_food");
  g_pulseUs = 437;   // 62%
  runFor(4000);
  check(!lowFood && countPubs("/event", "refilled") == 1, "refilled -> low_food cleared");
  g_analog[PIN_WATER] = 300;
  runFor(4000);
  check(lowWater && countPubs("/event", "\"type\":\"low_water\",\"value\":1") == 1, "low water alarm");
  g_analog[PIN_WATER] = 1500;
  runFor(4000);
  check(!lowWater && g_digitalOut[PIN_LED] == LOW, "water refilled -> LED off");

  // 11. Неисправность HC-SR04
  g_pulseUs = 0;
  runFor(4000);
  check(foodSensorFault && countPubs("/event", "hc_sr04_no_echo") == 1, "no echo x5 -> sensor_fault");
  check(lcd.rows[0].rfind("Food ERR", 0) == 0, "LCD shows Food ERR");
  g_pulseUs = 437;
  runFor(1000);
  check(!foodSensorFault, "sensor recovered");

  // 12. Обрыв связи: кормление работает, события в буфере
  runFor(61000);
  portionsToday = 0;
  mqtt.isConnected = false;
  mqtt.brokerUp = false;
  size_t pubsBefore = mqtt.pubs.size();
  pressButton();
  runFor(5000);
  check(portionsToday == 2, "offline: button feeding still works");
  check(bufCount >= 1 && mqtt.pubs.size() == pubsBefore, "offline: events buffered, nothing published");
  mqtt.brokerUp = true;
  runFor(6000);
  check(mqtt.isConnected && bufCount == 0, "reconnected, buffer flushed");

  // 13. Без времени расписание не работает, но кнопка работает
  g_timeOk = false;
  runFor(2000);
  check(!timeSynced, "no NTP -> timeSynced false");
  nextFeedText(nxt, sizeof(nxt));
  check(std::string(nxt) == "--:--", "no NTP -> next shown as --:--");

  // 14. Телеметрия
  size_t d1 = countPubs("/data", "\"dev\":\"01\"");
  runFor(30000);
  size_t d2 = countPubs("/data", "\"dev\":\"01\"");
  check(d2 - d1 == 3, "telemetry every 10 s");
  bool qosOk = true;
  for (auto& p : mqtt.pubs) {
    if (p.topic.find("/data") != std::string::npos && p.qos != 0) {
      qosOk = false;
    }
    if (p.topic.find("/event") != std::string::npos && p.qos != 1) {
      qosOk = false;
    }
  }
  check(qosOk, "data QoS 0, events QoS 1");

  // 15. Разбор расписания из CSV
  Slot tmp[MAX_SLOTS];
  check(parseScheduleCsv("08:00,13:00,19:00", tmp) == 3, "CSV parse 3 slots");
  check(parseScheduleCsv("08:00,99:00,ab:cd,123456789", tmp) == 1, "CSV parse skips bad entries");

  std::cout << "LCD0: [" << lcd.rows[0] << "]\nLCD1: [" << lcd.rows[1] << "]\n";
  for (auto it = mqtt.pubs.rbegin(); it != mqtt.pubs.rend(); ++it) {
    if (it->topic.find("/data") != std::string::npos) {
      std::cout << "DATA example: " << it->payload << "\n";
      break;
    }
  }
  for (auto it = mqtt.pubs.rbegin(); it != mqtt.pubs.rend(); ++it) {
    if (it->payload.find("\"type\":\"feed\"") != std::string::npos) {
      std::cout << "EVENT example: " << it->payload << "\n";
      break;
    }
  }
  std::cout << (fails == 0 ? "ALL TESTS PASSED" : "SOME TESTS FAILED") << "\n";
  return fails;
}
