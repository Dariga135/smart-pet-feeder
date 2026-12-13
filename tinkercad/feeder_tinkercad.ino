// Smart Pet Feeder - Arduino Uno (Tinkercad, 7-segment)
// Serial Monitor: C {"feed":1} - feed, T 12:59:50 344 1 - set time
#define SEG_COMMON_ANODE 0
#include <Servo.h>
#include <EEPROM.h>
const int PIN_BUTTON = 2;
const int PIN_LED = 4;
const int PIN_BUZZER = 5;
const int PIN_WATER_PWR = 6;
const int PIN_SERVO = 9;
const int PIN_WATER = A0;
const int PIN_FOOD = A1;
const int FOOD_EMPTY_RAW = 20;
const int FOOD_FULL_RAW = 1000;
const int WATER_DRY = 50;
const int WATER_FULL = 500;
const int LOW_ON_PCT = 20;
const int LOW_OFF_PCT = 30;
const int SERVO_CLOSED = 0;
const int SERVO_OPEN = 90;
const unsigned long PORTION_MS = 700;
const unsigned long BEEP_MS = 1500;
const unsigned long SETTLE_MS = 1500;
const unsigned long MIN_FEED_GAP_MS = 60000;
const int ALARM_CONFIRM = 5;
const int MAX_PORTIONS_DAY = 10;
const int DEFAULT_PORTIONS = 1;
const int MAX_SLOTS = 4;
const unsigned long DEBOUNCE_MS = 50;
const unsigned long FOOD_PERIOD_MS = 500;
const unsigned long WATER_PERIOD_MS = 2000;
const unsigned long SCHEDULE_PERIOD_MS = 1000;
const unsigned long DATA_PERIOD_MS = 10000;
const unsigned long SEG_PERIOD_MS = 200;
const unsigned long LINK_TIMEOUT_MS = 90000;
const unsigned long DAY_MS = 86400000UL;
const int MEDIAN_SIZE = 5;
const int LINE_LEN = 96;
const int EE_MAGIC_ADDR = 0;
const byte EE_MAGIC = 0x5A;
const int EE_PORTION_ADDR = 1;
const int EE_COUNT_ADDR = 2;
const int EE_SLOTS_ADDR = 3;
enum FeedState {
  FEED_IDLE,
  FEED_BEEP,
  FEED_OPEN,
  FEED_SETTLE
};
struct Slot {
  int slotHour;
  int minute;
};
const int SEG_PINS[7] = {3, 7, 8, 10, 11, 12, 13};
const byte SEG_DIGITS[10] = {
  0b0111111,
  0b0000110,
  0b1011011,
  0b1001111,
  0b1100110,
  0b1101101,
  0b1111101,
  0b0000111,
  0b1111111,
  0b1101111
};
const byte SEG_F = 0b1110001;
const byte SEG_L = 0b0111000;
const byte SEG_E = 0b1111001;
const byte SEG_DASH = 0b1000000;
Servo gate;
int foodSamples[MEDIAN_SIZE];
int foodCount = 0;
int foodIndex = 0;
int foodRaw = 0;
int foodPct = 0;
bool foodSensorFault = false;
int waterRaw = 0;
int waterPct = 0;
bool lowFood = false;
bool lowWater = false;
int foodLowCnt = 0;
int foodOkCnt = 0;
int waterLowCnt = 0;
int waterOkCnt = 0;
FeedState feedState = FEED_IDLE;
unsigned long feedStateMs = 0;
unsigned long feedOpenMs = 0;
int feedPortions = 0;
const char* feedSource = "";
int foodBefore = 0;
bool fedOnce = false;
unsigned long lastFeedMs = 0;
int portionsToday = 0;
int defaultPortions = DEFAULT_PORTIONS;
char lastFeedText[8] = "-";
Slot slots[MAX_SLOTS];
int slotCount = 0;
int slotDoneDay[MAX_SLOTS];
bool timeSynced = false;
long syncSecOfDay = 0;
unsigned long syncMs = 0;
int syncYday = 0;
int currentYday = -1;
unsigned long dayStartMs = 0;
bool netOnline = false;
unsigned long lastLinkMs = 0;
bool linkSeen = false;
char lineBuf[LINE_LEN];
int lineLen = 0;
bool lineOverflow = false;
unsigned long lastCharMs = 0;
int buttonStable = HIGH;
int buttonLastRaw = HIGH;
unsigned long buttonChangeMs = 0;
unsigned long seq = 0;
unsigned long lastFoodMs = 0;
unsigned long lastWaterMs = 0;
unsigned long lastScheduleMs = 0;
unsigned long lastDataMs = 0;
unsigned long lastSegMs = 0;
int shownCode = -1;
int clampPct(long value) {
  if (value < 0) {
    return 0;
  }
  if (value > 100) {
    return 100;
  }
  return (int)value;
}
bool linkUp() {
  if (!linkSeen) {
    return false;
  }
  if (millis() - lastLinkMs > LINK_TIMEOUT_MS) {
    return false;
  }
  return netOnline;
}
bool parseTime(const char* text, int len, struct Slot* out) {
  if (len != 5) {
    return false;
  }
  if (text[2] != ':') {
    return false;
  }
  for (int i = 0; i < 5; i++) {
    if (i == 2) {
      continue;
    }
    if (text[i] < '0' || text[i] > '9') {
      return false;
    }
  }
  int h = (text[0] - '0') * 10 + (text[1] - '0');
  int m = (text[3] - '0') * 10 + (text[4] - '0');
  if (h > 23 || m > 59) {
    return false;
  }
  out->slotHour = h;
  out->minute = m;
  return true;
}
void printSchedule() {
  for (int i = 0; i < slotCount; i++) {
    if (i > 0) {
      Serial.print(',');
    }
    if (slots[i].slotHour < 10) {
      Serial.print('0');
    }
    Serial.print(slots[i].slotHour);
    Serial.print(':');
    if (slots[i].minute < 10) {
      Serial.print('0');
    }
    Serial.print(slots[i].minute);
  }
}
void eventStart(const char* type, int value, const char* reason) {
  Serial.print(F("E {\"type\":\""));
  Serial.print(type);
  Serial.print(F("\",\"value\":"));
  Serial.print(value);
  Serial.print(F(",\"reason\":\""));
  Serial.print(reason);
  Serial.print('"');
}
void eventEnd() {
  Serial.print(F(",\"up\":"));
  Serial.print(millis() / 1000);
  Serial.println('}');
}
void sendSimpleEvent(const char* type, int value, const char* reason) {
  eventStart(type, value, reason);
  eventEnd();
}
long secOfDayNow() {
  unsigned long passed = (millis() - syncMs) / 1000;
  return (syncSecOfDay + (long)(passed % 86400UL)) % 86400L;
}
int ydayNow() {
  unsigned long passed = (millis() - syncMs) / 1000;
  long days = (syncSecOfDay + (long)passed) / 86400L;
  return (syncYday + (int)days) % 366;
}
int medianFood() {
  int sorted[MEDIAN_SIZE];
  for (int i = 0; i < foodCount; i++) {
    sorted[i] = foodSamples[i];
  }
  for (int i = 0; i < foodCount; i++) {
    for (int j = i + 1; j < foodCount; j++) {
      if (sorted[j] < sorted[i]) {
        int t = sorted[i];
        sorted[i] = sorted[j];
        sorted[j] = t;
      }
    }
  }
  return sorted[foodCount / 2];
}
void readFood() {
  foodRaw = analogRead(PIN_FOOD);
  long pct = (long)(foodRaw - FOOD_EMPTY_RAW) * 100 / (FOOD_FULL_RAW - FOOD_EMPTY_RAW);
  foodSamples[foodIndex] = clampPct(pct);
  foodIndex = (foodIndex + 1) % MEDIAN_SIZE;
  if (foodCount < MEDIAN_SIZE) {
    foodCount++;
  }
  foodPct = medianFood();
}
void readWater() {
  digitalWrite(PIN_WATER_PWR, HIGH);
  delay(10);
  long sum = 0;
  for (int i = 0; i < 8; i++) {
    sum += analogRead(PIN_WATER);
  }
  waterRaw = (int)(sum / 8);
  digitalWrite(PIN_WATER_PWR, LOW);
  long pct = (long)(waterRaw - WATER_DRY) * 100 / (WATER_FULL - WATER_DRY);
  waterPct = clampPct(pct);
}
void updateAlarms() {
  if (foodPct < LOW_ON_PCT) {
    foodLowCnt++;
  } else {
    foodLowCnt = 0;
  }
  if (foodPct > LOW_OFF_PCT) {
    foodOkCnt++;
  } else {
    foodOkCnt = 0;
  }
  if (waterPct < LOW_ON_PCT) {
    waterLowCnt++;
  } else {
    waterLowCnt = 0;
  }
  if (waterPct > LOW_OFF_PCT) {
    waterOkCnt++;
  } else {
    waterOkCnt = 0;
  }
  if (!lowFood && !foodSensorFault && foodCount > 0 && foodLowCnt >= ALARM_CONFIRM) {
    lowFood = true;
    sendSimpleEvent("low_food", 1, "below_20");
  } else if (lowFood && foodOkCnt >= ALARM_CONFIRM) {
    lowFood = false;
    sendSimpleEvent("low_food", 0, "refilled");
  }
  if (!lowWater && waterLowCnt >= ALARM_CONFIRM) {
    lowWater = true;
    sendSimpleEvent("low_water", 1, "below_20");
  } else if (lowWater && waterOkCnt >= ALARM_CONFIRM) {
    lowWater = false;
    sendSimpleEvent("low_water", 0, "refilled");
  }
  bool attention = lowFood || lowWater || foodSensorFault;
  if (attention) {
    digitalWrite(PIN_LED, HIGH);
  } else {
    digitalWrite(PIN_LED, LOW);
  }
}
bool requestFeed(const char* source, int portions) {
  unsigned long now = millis();
  const char* reason = nullptr;
  if (portions < 1 || portions > 3) {
    reason = "bad_portions";
  } else if (feedState != FEED_IDLE) {
    reason = "busy";
  } else if (fedOnce && now - lastFeedMs < MIN_FEED_GAP_MS) {
    reason = "too_soon";
  } else if (portionsToday + portions > MAX_PORTIONS_DAY) {
    reason = "daily_limit";
  }
  if (reason != nullptr) {
    eventStart("feed_rejected", portions, reason);
    Serial.print(F(",\"source\":\""));
    Serial.print(source);
    Serial.print('"');
    eventEnd();
    return false;
  }
  feedSource = source;
  feedPortions = portions;
  foodBefore = foodPct;
  fedOnce = true;
  lastFeedMs = now;
  feedState = FEED_BEEP;
  feedStateMs = now;
  Serial.print(F("-- FEED start, source="));
  Serial.println(source);
  return true;
}
void updateFeeding(unsigned long now) {
  if (feedState == FEED_BEEP) {
    bool on = ((now - feedStateMs) / 250) % 2 == 0;
    if (on) {
      tone(PIN_BUZZER, 2000);
    } else {
      noTone(PIN_BUZZER);
    }
    if (now - feedStateMs >= BEEP_MS) {
      noTone(PIN_BUZZER);
      gate.write(SERVO_OPEN);
      feedOpenMs = PORTION_MS * feedPortions;
      feedState = FEED_OPEN;
      feedStateMs = now;
    }
  } else if (feedState == FEED_OPEN) {
    if (now - feedStateMs >= feedOpenMs) {
      gate.write(SERVO_CLOSED);
      feedState = FEED_SETTLE;
      feedStateMs = now;
    }
  } else if (feedState == FEED_SETTLE) {
    if (now - feedStateMs >= SETTLE_MS) {
      portionsToday += feedPortions;
      if (timeSynced) {
        long s = secOfDayNow();
        snprintf(lastFeedText, sizeof(lastFeedText), "%02d:%02d", (int)(s / 3600), (int)((s / 60) % 60));
      } else {
        snprintf(lastFeedText, sizeof(lastFeedText), "+%lum", (now / 60000) % 1000);
      }
      eventStart("feed", feedPortions, feedSource);
      Serial.print(F(",\"before\":"));
      Serial.print(foodBefore);
      Serial.print(F(",\"after\":"));
      Serial.print(foodPct);
      Serial.print(F(",\"today\":"));
      Serial.print(portionsToday);
      eventEnd();
      if (foodPct >= foodBefore && foodPct < LOW_ON_PCT && !foodSensorFault && foodCount > 0 && foodBefore < LOW_ON_PCT) {
        sendSimpleEvent("feed_empty", 1, "no_food_dropped");
      }
      feedState = FEED_IDLE;
    }
  }
}
void updateButton(unsigned long now) {
  int raw = digitalRead(PIN_BUTTON);
  if (raw != buttonLastRaw) {
    buttonLastRaw = raw;
    buttonChangeMs = now;
  }
  if (now - buttonChangeMs >= DEBOUNCE_MS && raw != buttonStable) {
    buttonStable = raw;
    if (buttonStable == LOW) {
      requestFeed("button", defaultPortions);
    }
  }
}
void resetDayIfNeeded(unsigned long now) {
  if (timeSynced) {
    int yday = ydayNow();
    if (currentYday != yday) {
      if (currentYday != -1) {
        portionsToday = 0;
      }
      currentYday = yday;
    }
    return;
  }
  if (now - dayStartMs >= DAY_MS) {
    dayStartMs = now;
    portionsToday = 0;
  }
}
void checkSchedule() {
  if (!timeSynced) {
    return;
  }
  long s = secOfDayNow();
  int hour = (int)(s / 3600);
  int minute = (int)((s / 60) % 60);
  int yday = ydayNow();
  for (int i = 0; i < slotCount; i++) {
    bool due = hour == slots[i].slotHour && minute == slots[i].minute;
    if (due && slotDoneDay[i] != yday) {
      slotDoneDay[i] = yday;
      requestFeed("schedule", defaultPortions);
    }
  }
}
void nextFeedText(char* out, size_t size) {
  if (slotCount == 0 || !timeSynced) {
    snprintf(out, size, "--:--");
    return;
  }
  int nowMin = (int)(secOfDayNow() / 60);
  int best = 0;
  int bestDiff = 24 * 60 + 1;
  for (int i = 0; i < slotCount; i++) {
    int slotMin = slots[i].slotHour * 60 + slots[i].minute;
    int diff = slotMin - nowMin;
    if (diff <= 0) {
      diff += 24 * 60;
    }
    if (diff < bestDiff) {
      bestDiff = diff;
      best = i;
    }
  }
  snprintf(out, size, "%02d:%02d", slots[best].slotHour, slots[best].minute);
}
void eepromUpdate(int address, byte value) {
  if (EEPROM.read(address) != value) {
    EEPROM.write(address, value);
  }
}
void saveSettings() {
  eepromUpdate(EE_MAGIC_ADDR, EE_MAGIC);
  eepromUpdate(EE_PORTION_ADDR, (byte)defaultPortions);
  eepromUpdate(EE_COUNT_ADDR, (byte)slotCount);
  for (int i = 0; i < slotCount; i++) {
    eepromUpdate(EE_SLOTS_ADDR + i * 2, (byte)slots[i].slotHour);
    eepromUpdate(EE_SLOTS_ADDR + i * 2 + 1, (byte)slots[i].minute);
  }
}
void loadSettings() {
  bool ok = EEPROM.read(EE_MAGIC_ADDR) == EE_MAGIC;
  int count = EEPROM.read(EE_COUNT_ADDR);
  if (count > MAX_SLOTS) {
    ok = false;
  }
  if (ok) {
    slotCount = count;
    for (int i = 0; i < slotCount; i++) {
      slots[i].slotHour = EEPROM.read(EE_SLOTS_ADDR + i * 2);
      slots[i].minute = EEPROM.read(EE_SLOTS_ADDR + i * 2 + 1);
      if (slots[i].slotHour > 23 || slots[i].minute > 59) {
        ok = false;
      }
    }
    defaultPortions = EEPROM.read(EE_PORTION_ADDR);
  }
  if (!ok) {
    slotCount = 3;
    slots[0].slotHour = 8;
    slots[0].minute = 0;
    slots[1].slotHour = 13;
    slots[1].minute = 0;
    slots[2].slotHour = 19;
    slots[2].minute = 0;
    defaultPortions = DEFAULT_PORTIONS;
    saveSettings();
  }
  if (defaultPortions < 1 || defaultPortions > 3) {
    defaultPortions = DEFAULT_PORTIONS;
  }
  for (int i = 0; i < MAX_SLOTS; i++) {
    slotDoneDay[i] = -1;
  }
}
const char* findKey(const char* json, const char* key) {
  char pattern[16];
  snprintf(pattern, sizeof(pattern), "\"%s\"", key);
  const char* p = strstr(json, pattern);
  if (p == nullptr) {
    return nullptr;
  }
  p += strlen(pattern);
  while (*p == ' ') {
    p++;
  }
  if (*p != ':') {
    return nullptr;
  }
  p++;
  while (*p == ' ') {
    p++;
  }
  return p;
}
int readSmallInt(const char* p) {
  if (p == nullptr) {
    return -1;
  }
  if (*p < '0' || *p > '9') {
    return -1;
  }
  int value = 0;
  int digits = 0;
  while (*p >= '0' && *p <= '9') {
    value = value * 10 + (*p - '0');
    digits++;
    p++;
    if (digits > 3) {
      return -1;
    }
  }
  if (value < 1 || value > 3) {
    return -1;
  }
  return value;
}
int readSchedule(const char* p, struct Slot* out) {
  if (p == nullptr || *p != '[') {
    return -1;
  }
  p++;
  int count = 0;
  while (true) {
    while (*p == ' ' || *p == ',') {
      p++;
    }
    if (*p == ']') {
      return count;
    }
    if (*p != '"') {
      return -1;
    }
    p++;
    const char* start = p;
    while (*p != '"' && *p != '\0') {
      p++;
    }
    if (*p != '"') {
      return -1;
    }
    if (count >= MAX_SLOTS) {
      return -1;
    }
    Slot s;
    if (!parseTime(start, (int)(p - start), &s)) {
      return -1;
    }
    out[count] = s;
    count++;
    p++;
  }
}
void handleCommand(const char* json) {
  bool known = false;
  bool reject = false;
  const char* p = findKey(json, "portion");
  if (p != nullptr) {
    known = true;
    int value = readSmallInt(p);
    if (value > 0) {
      defaultPortions = value;
      saveSettings();
      sendSimpleEvent("portion", defaultPortions, "dashboard");
    } else {
      reject = true;
    }
  }
  p = findKey(json, "schedule");
  if (p != nullptr) {
    known = true;
    Slot newSlots[MAX_SLOTS];
    int count = readSchedule(p, newSlots);
    if (count >= 0) {
      slotCount = count;
      for (int i = 0; i < slotCount; i++) {
        slots[i] = newSlots[i];
        slotDoneDay[i] = -1;
      }
      saveSettings();
      Serial.print(F("E {\"type\":\"schedule\",\"value\":"));
      Serial.print(slotCount);
      Serial.print(F(",\"reason\":\""));
      printSchedule();
      Serial.print('"');
      eventEnd();
    } else {
      reject = true;
    }
  }
  p = findKey(json, "feed");
  if (p != nullptr) {
    known = true;
    int value = readSmallInt(p);
    if (value > 0) {
      requestFeed("remote", value);
    } else {
      reject = true;
    }
  }
  if (!known || reject) {
    sendSimpleEvent("cmd_rejected", 0, "invalid_command");
  }
}
void handleTime(const char* text) {
  int h = 0;
  int m = 0;
  int s = 0;
  int yday = 0;
  int net = 0;
  int n = sscanf(text, "%d:%d:%d %d %d", &h, &m, &s, &yday, &net);
  if (n < 4) {
    return;
  }
  if (h < 0 || h > 23 || m < 0 || m > 59 || s < 0 || s > 59) {
    return;
  }
  syncSecOfDay = (long)h * 3600L + (long)m * 60L + s;
  syncMs = millis();
  syncYday = yday;
  timeSynced = true;
  netOnline = (n == 5 && net == 1);
}
void handleLine(char* line) {
  lastLinkMs = millis();
  linkSeen = true;
  if (line[0] == 'T' && line[1] == ' ') {
    handleTime(line + 2);
  } else if (line[0] == 'C' && line[1] == ' ') {
    handleCommand(line + 2);
  }
}
void finishLine() {
  if (!lineOverflow && lineLen > 0) {
    lineBuf[lineLen] = '\0';
    handleLine(lineBuf);
  }
  if (lineOverflow) {
    sendSimpleEvent("cmd_rejected", 0, "too_long");
  }
  lineLen = 0;
  lineOverflow = false;
}
void readSerial() {
  if (lineLen > 0 && Serial.available() == 0 && millis() - lastCharMs > 100) {
    finishLine();
  }
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    lastCharMs = millis();
    if (c == '\r') {
      continue;
    }
    if (c == '\n') {
      finishLine();
      continue;
    }
    if (lineLen < LINE_LEN - 1) {
      lineBuf[lineLen] = c;
      lineLen++;
    } else {
      lineOverflow = true;
    }
  }
}
void sendData() {
  seq++;
  char next[8];
  nextFeedText(next, sizeof(next));
  Serial.print(F("D {\"seq\":"));
  Serial.print(seq);
  Serial.print(F(",\"food\":"));
  Serial.print(foodPct);
  Serial.print(F(",\"fraw\":"));
  Serial.print(foodRaw);
  Serial.print(F(",\"water\":"));
  Serial.print(waterPct);
  Serial.print(F(",\"wraw\":"));
  Serial.print(waterRaw);
  Serial.print(F(",\"lowF\":"));
  Serial.print(lowFood ? 1 : 0);
  Serial.print(F(",\"lowW\":"));
  Serial.print(lowWater ? 1 : 0);
  Serial.print(F(",\"err\":"));
  Serial.print(foodSensorFault ? 1 : 0);
  Serial.print(F(",\"today\":"));
  Serial.print(portionsToday);
  Serial.print(F(",\"last\":\""));
  Serial.print(lastFeedText);
  Serial.print(F("\",\"next\":\""));
  Serial.print(next);
  Serial.print(F("\",\"sched\":\""));
  printSchedule();
  Serial.print(F("\",\"portion\":"));
  Serial.print(defaultPortions);
  Serial.print(F(",\"time\":"));
  Serial.print(timeSynced ? 1 : 0);
  Serial.print(F(",\"up\":"));
  Serial.print(millis() / 1000);
  Serial.println('}');
}
void segShow(byte mask) {
  if (mask == shownCode) {
    return;
  }
  shownCode = mask;
  for (int i = 0; i < 7; i++) {
    bool on = (mask >> i) & 1;
#if SEG_COMMON_ANODE
    on = !on;
#endif
    if (on) {
      digitalWrite(SEG_PINS[i], HIGH);
    } else {
      digitalWrite(SEG_PINS[i], LOW);
    }
  }
}
void updateSegment() {
  if (feedState != FEED_IDLE) {
    segShow(SEG_F);
  } else if (foodSensorFault) {
    segShow(SEG_E);
  } else if (lowFood) {
    segShow(SEG_L);
  } else {
    int level = foodPct / 10;
    if (level > 9) {
      level = 9;
    }
    segShow(SEG_DIGITS[level]);
  }
}
void setup() {
  Serial.begin(115200);
  pinMode(PIN_WATER_PWR, OUTPUT);
  pinMode(PIN_BUTTON, INPUT_PULLUP);
  pinMode(PIN_LED, OUTPUT);
  pinMode(PIN_BUZZER, OUTPUT);
  digitalWrite(PIN_WATER_PWR, LOW);
  digitalWrite(PIN_LED, LOW);
  gate.attach(PIN_SERVO);
  gate.write(SERVO_CLOSED);
  for (int i = 0; i < 7; i++) {
    pinMode(SEG_PINS[i], OUTPUT);
  }
  segShow(SEG_DASH);
  loadSettings();
  Serial.println(F("-- Smart Feeder (Arduino Uno) ready"));
}
void loop() {
  unsigned long now = millis();
  readSerial();
  updateButton(now);
  updateFeeding(now);
  if (now - lastFoodMs >= FOOD_PERIOD_MS) {
    lastFoodMs = now;
    readFood();
  }
  if (now - lastWaterMs >= WATER_PERIOD_MS) {
    lastWaterMs = now;
    readWater();
    updateAlarms();
  }
  if (now - lastScheduleMs >= SCHEDULE_PERIOD_MS) {
    lastScheduleMs = now;
    checkSchedule();
    resetDayIfNeeded(now);
  }
  if (now - lastDataMs >= DATA_PERIOD_MS) {
    lastDataMs = now;
    sendData();
  }
  if (now - lastSegMs >= SEG_PERIOD_MS) {
    lastSegMs = now;
    updateSegment();
  }
}
