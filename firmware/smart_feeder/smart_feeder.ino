// =============================================================
//  Smart Pet Feeder — умная кормушка для домашнего питомца
//  Курс: Internet of Things (CSS-4009), Narxoz University
//
//  Цепочка IoT:
//  HC-SR04 (корм) + датчик воды (АЦП) + кнопка -> ESP32 (edge-логика)
//  -> Wi-Fi -> MQTT/TLS -> HiveMQ Cloud -> Node-RED (дашборд, CSV)
//  -> команды обратно на ESP32 -> сервопривод выдаёт порцию корма
//
//  Библиотеки (Arduino IDE -> Library Manager):
//    1) "MQTT" by Joel Gaehwiler (arduino-mqtt)  — MQTT с QoS 0/1
//    2) "ArduinoJson" by Benoit Blanchon (v7)      — сообщения JSON
//    3) "LiquidCrystal I2C" by Frank de Brabander  — дисплей 1602 I2C
//    4) "ESP32Servo" by Kevin Harrington           — сервопривод
//  Плата: ESP32 Dev Module (пакет esp32 by Espressif)
// =============================================================

#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <MQTT.h>
#include <ArduinoJson.h>
#include <Wire.h>
#include <LiquidCrystal_I2C.h>
#include <ESP32Servo.h>
#include <Preferences.h>
#include <time.h>
#include "secrets.h"

// ---------- Корневой сертификат (ISRG Root X1, им подписан HiveMQ Cloud) ----------
const char ROOT_CA[] = R"EOF(
-----BEGIN CERTIFICATE-----
MIIFazCCA1OgAwIBAgIRAIIQz7DSQONZRGPgu2OCiwAwDQYJKoZIhvcNAQELBQAw
TzELMAkGA1UEBhMCVVMxKTAnBgNVBAoTIEludGVybmV0IFNlY3VyaXR5IFJlc2Vh
cmNoIEdyb3VwMRUwEwYDVQQDEwxJU1JHIFJvb3QgWDEwHhcNMTUwNjA0MTEwNDM4
WhcNMzUwNjA0MTEwNDM4WjBPMQswCQYDVQQGEwJVUzEpMCcGA1UEChMgSW50ZXJu
ZXQgU2VjdXJpdHkgUmVzZWFyY2ggR3JvdXAxFTATBgNVBAMTDElTUkcgUm9vdCBY
MTCCAiIwDQYJKoZIhvcNAQEBBQADggIPADCCAgoCggIBAK3oJHP0FDfzm54rVygc
h77ct984kIxuPOZXoHj3dcKi/vVqbvYATyjb3miGbESTtrFj/RQSa78f0uoxmyF+
0TM8ukj13Xnfs7j/EvEhmkvBioZxaUpmZmyPfjxwv60pIgbz5MDmgK7iS4+3mX6U
A5/TR5d8mUgjU+g4rk8Kb4Mu0UlXjIB0ttov0DiNewNwIRt18jA8+o+u3dpjq+sW
T8KOEUt+zwvo/7V3LvSye0rgTBIlDHCNAymg4VMk7BPZ7hm/ELNKjD+Jo2FR3qyH
B5T0Y3HsLuJvW5iB4YlcNHlsdu87kGJ55tukmi8mxdAQ4Q7e2RCOFvu396j3x+UC
B5iPNgiV5+I3lg02dZ77DnKxHZu8A/lJBdiB3QW0KtZB6awBdpUKD9jf1b0SHzUv
KBds0pjBqAlkd25HN7rOrFleaJ1/ctaJxQZBKT5ZPt0m9STJEadao0xAH0ahmbWn
OlFuhjuefXKnEgV4We0+UXgVCwOPjdAvBbI+e0ocS3MFEvzG6uBQE3xDk3SzynTn
jh8BCNAw1FtxNrQHusEwMFxIt4I7mKZ9YIqioymCzLq9gwQbooMDQaHWBfEbwrbw
qHyGO0aoSCqI3Haadr8faqU9GY/rOPNk3sgrDQoo//fb4hVC1CLQJ13hef4Y53CI
rU7m2Ys6xt0nUW7/vGT1M0NPAgMBAAGjQjBAMA4GA1UdDwEB/wQEAwIBBjAPBgNV
HRMBAf8EBTADAQH/MB0GA1UdDgQWBBR5tFnme7bl5AFzgAiIyBpY9umbbjANBgkq
hkiG9w0BAQsFAAOCAgEAVR9YqbyyqFDQDLHYGmkgJykIrGF1XIpu+ILlaS/V9lZL
ubhzEFnTIZd+50xx+7LSYK05qAvqFyFWhfFQDlnrzuBZ6brJFe+GnY+EgPbk6ZGQ
3BebYhtF8GaV0nxvwuo77x/Py9auJ/GpsMiu/X1+mvoiBOv/2X/qkSsisRcOj/KK
NFtY2PwByVS5uCbMiogziUwthDyC3+6WVwW6LLv3xLfHTjuCvjHIInNzktHCgKQ5
ORAzI4JMPJ+GslWYHb4phowim57iaztXOoJwTdwJx4nLCgdNbOhdjsnvzqvHu7Ur
TkXWStAmzOVyyghqpZXjFaH3pO3JLF+l+/+sKAIuvtd7u+Nxe5AW0wdeRlN8NwdC
jNPElpzVmbUq4JUagEiuTDkHzsxHpFKVK7q4+63SM1N95R1NbdWhscdCb+ZAJzVc
oyi3B43njTOQ5yOf+1CceWxG1bQVs5ZufpsMljq4Ui0/1lvh+wjChP4kqKOJ2qxq
4RgqsahDYVvTH9w7jXbyLeiNdd8XM2w9U/t7y0Ff/9yi0GE44Za4rF2LN9d11TPA
mRGunUHBcnWEvgJBQl9nJEiU0Zsnvgc/ubhPgXRR4Xq37Z0j4r7g1SgEEzwxA57d
emyPxgcYxn/eR44/KJ4EBs+lVDR3veyJm+kXQ99b21/+jh5Xos1AnX5iItreGCc=
-----END CERTIFICATE-----
)EOF";

// ---------- Пины ----------
const int PIN_TRIG = 19;        // HC-SR04 TRIG (выход)
const int PIN_ECHO = 18;        // HC-SR04 ECHO через делитель 1 кОм / 2 кОм (5 В -> 3,3 В)
const int PIN_WATER = 34;       // датчик воды, ADC1_CH6 (ADC2 занят Wi-Fi)
const int PIN_WATER_PWR = 25;   // питание датчика воды только во время замера
const int PIN_BUTTON = 27;      // кнопка "Покормить", INPUT_PULLUP (нажата = LOW)
const int PIN_SERVO = 13;       // сервопривод SG90, ШИМ 50 Гц
const int PIN_LED = 4;          // красный светодиод "внимание"
const int PIN_BUZZER = 23;      // пьезопищалка — зовёт питомца
// I2C дисплей: SDA = GPIO21, SCL = GPIO22

// ---------- Калибровка ----------
const float BIN_EMPTY_CM = 15.0;   // расстояние от датчика до дна пустого контейнера
const float BIN_FULL_CM = 3.0;     // расстояние до корма в полном контейнере
const int WATER_DRY = 200;         // АЦП, когда датчик сухой
const int WATER_FULL = 2000;       // АЦП, когда датчик в воде по метку "полно"

// ---------- Настройки логики ----------
const int LOW_ON_PCT = 20;          // ниже 20% — "мало"
const int LOW_OFF_PCT = 30;         // выше 30% — снова "норма" (гистерезис)
const int SERVO_CLOSED = 0;
const int SERVO_OPEN = 90;
const unsigned long PORTION_MS = 700;        // заслонка открыта 0,7 с на одну порцию
const unsigned long BEEP_MS = 1500;          // сигнал перед кормлением
const unsigned long SETTLE_MS = 1500;        // ждём, пока корм осыплется, потом меряем
const unsigned long MIN_FEED_GAP_MS = 60000; // не чаще 1 раза в минуту (защита от перекорма)
const int MAX_PORTIONS_DAY = 10;             // не больше 10 порций в сутки
const int DEFAULT_PORTIONS = 1;
const int MAX_SLOTS = 4;                     // до 4 кормлений по расписанию

const unsigned long DEBOUNCE_MS = 50;
const unsigned long FOOD_PERIOD_MS = 500;    // один замер HC-SR04 раз в 0,5 с
const unsigned long WATER_PERIOD_MS = 2000;  // замер воды раз в 2 с
const unsigned long SCHEDULE_PERIOD_MS = 1000;
const unsigned long DATA_PERIOD_MS = 10000;  // телеметрия раз в 10 с
const unsigned long LCD_PERIOD_MS = 500;
const unsigned long WIFI_RETRY_MS = 10000;
const unsigned long MQTT_RETRY_MS = 5000;
const unsigned long DAY_MS = 86400000UL;

const unsigned long ECHO_TIMEOUT_US = 30000; // нет эха 30 мс -> ошибка (больше 5 м)
const int FAULT_LIMIT = 5;                   // 5 ошибок подряд -> датчик неисправен
const int MEDIAN_SIZE = 5;
const int BUF_SIZE = 20;
const int EVENT_LEN = 200;

enum FeedState {
  FEED_IDLE,
  FEED_BEEP,
  FEED_OPEN,
  FEED_SETTLE
};

struct Slot {
  int hour;
  int minute;
};

// ---------- MQTT-топики ----------
char topicData[64];
char topicEvent[64];
char topicCmd[64];
char topicStatus[64];

// ---------- Объекты ----------
#if USE_TLS
WiFiClientSecure net;
#else
WiFiClient net;
#endif
MQTTClient mqtt(1024);
LiquidCrystal_I2C lcd(0x27, 16, 2);   // если экран пустой, попробуйте адрес 0x3F
Servo gate;
Preferences prefs;

// ---------- Состояние: датчики ----------
float distSamples[MEDIAN_SIZE];
int distCount = 0;
int distIndex = 0;
float foodDistCm = 0;
int foodPct = 0;
int foodFaultCount = 0;
bool foodSensorFault = false;
int waterRaw = 0;
int waterPct = 0;
bool lowFood = false;
bool lowWater = false;

// ---------- Состояние: кормление ----------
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

// ---------- Состояние: расписание и время ----------
Slot slots[MAX_SLOTS];
int slotCount = 0;
int slotDoneDay[MAX_SLOTS];
int currentYday = -1;
unsigned long dayStartMs = 0;
bool timeSynced = false;

// ---------- Кнопка ----------
int buttonStable = HIGH;
int buttonLastRaw = HIGH;
unsigned long buttonChangeMs = 0;

// ---------- Счётчики ----------
unsigned long seq = 0;
unsigned long droppedEvents = 0;

// ---------- Команды из MQTT (применяются в loop) ----------
int pendingFeed = 0;
int pendingPortion = 0;
bool pendingScheduleSet = false;
Slot pendingSlots[MAX_SLOTS];
int pendingSlotCount = 0;
bool pendingReject = false;

// ---------- Кольцевой буфер событий ----------
char eventBuf[BUF_SIZE][EVENT_LEN];
int bufHead = 0;
int bufCount = 0;

// ---------- Таймеры ----------
unsigned long lastFoodMs = 0;
unsigned long lastWaterMs = 0;
unsigned long lastScheduleMs = 0;
unsigned long lastDataMs = 0;
unsigned long lastLcdMs = 0;
unsigned long lastWifiTryMs = 0;
unsigned long lastMqttTryMs = 0;
bool mqttTried = false;

// =============================================================
//  Вспомогательные функции
// =============================================================

void buildTopics() {
  snprintf(topicData, sizeof(topicData), "narxoz/iot/feeder/%s/data", DEVICE_ID);
  snprintf(topicEvent, sizeof(topicEvent), "narxoz/iot/feeder/%s/event", DEVICE_ID);
  snprintf(topicCmd, sizeof(topicCmd), "narxoz/iot/feeder/%s/cmd", DEVICE_ID);
  snprintf(topicStatus, sizeof(topicStatus), "narxoz/iot/feeder/%s/status", DEVICE_ID);
}

bool networkReady() {
  if (WiFi.status() != WL_CONNECTED) {
    return false;
  }
  return mqtt.connected();
}

int clampPct(long value) {
  if (value < 0) {
    return 0;
  }
  if (value > 100) {
    return 100;
  }
  return (int)value;
}

// "08:30" -> Slot. Возвращает false, если формат неверный.
bool parseTime(const char* text, Slot &out) {
  if (text == nullptr) {
    return false;
  }
  if (strlen(text) != 5) {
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
  out.hour = h;
  out.minute = m;
  return true;
}

// "08:00,13:00,19:00" -> массив слотов
int parseScheduleCsv(const char* csv, Slot out[]) {
  int count = 0;
  char part[8];
  int len = 0;
  for (const char* p = csv; ; p++) {
    if (*p == ',' || *p == '\0') {
      part[len] = '\0';
      Slot s;
      if (len == 5 && parseTime(part, s) && count < MAX_SLOTS) {
        out[count] = s;
        count++;
      }
      len = 0;
      if (*p == '\0') {
        break;
      }
    } else if (len < 5) {
      part[len] = *p;
      len++;
    } else {
      len = 7;   // слишком длинная часть — будет отброшена
    }
  }
  return count;
}

void scheduleToCsv(char* out, size_t size) {
  out[0] = '\0';
  for (int i = 0; i < slotCount; i++) {
    char part[8];
    snprintf(part, sizeof(part), "%s%02d:%02d", i == 0 ? "" : ",", slots[i].hour, slots[i].minute);
    strncat(out, part, size - strlen(out) - 1);
  }
}

// ---------- События: отправить сразу или положить в буфер ----------
void pushToBuffer(const char* json) {
  if (bufCount == BUF_SIZE) {
    bufHead = (bufHead + 1) % BUF_SIZE;
    bufCount--;
    droppedEvents++;
  }
  int tail = (bufHead + bufCount) % BUF_SIZE;
  strncpy(eventBuf[tail], json, EVENT_LEN - 1);
  eventBuf[tail][EVENT_LEN - 1] = '\0';
  bufCount++;
}

void flushBuffer() {
  while (bufCount > 0 && networkReady()) {
    bool ok = mqtt.publish(topicEvent, eventBuf[bufHead], false, 1);
    if (!ok) {
      break;
    }
    bufHead = (bufHead + 1) % BUF_SIZE;
    bufCount--;
  }
}

void publishEvent(JsonDocument &doc) {
  doc["dev"] = DEVICE_ID;
  doc["up"] = millis() / 1000;
  char json[EVENT_LEN];
  serializeJson(doc, json, sizeof(json));
  Serial.print("EVENT ");
  Serial.println(json);

  bool sent = false;
  if (networkReady()) {
    flushBuffer();
    sent = mqtt.publish(topicEvent, json, false, 1);
  }
  if (!sent) {
    pushToBuffer(json);
  }
}

void sendSimpleEvent(const char* type, int value, const char* reason) {
  JsonDocument doc;
  doc["type"] = type;
  doc["value"] = value;
  doc["reason"] = reason;
  publishEvent(doc);
}

// ---------- Датчик корма HC-SR04 ----------
float medianDistance() {
  float sorted[MEDIAN_SIZE];
  for (int i = 0; i < distCount; i++) {
    sorted[i] = distSamples[i];
  }
  for (int i = 0; i < distCount; i++) {
    for (int j = i + 1; j < distCount; j++) {
      if (sorted[j] < sorted[i]) {
        float t = sorted[i];
        sorted[i] = sorted[j];
        sorted[j] = t;
      }
    }
  }
  return sorted[distCount / 2];
}

void readFood() {
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);
  unsigned long echoUs = pulseIn(PIN_ECHO, HIGH, ECHO_TIMEOUT_US);

  if (echoUs == 0) {
    foodFaultCount++;
    if (foodFaultCount >= FAULT_LIMIT && !foodSensorFault) {
      foodSensorFault = true;
      sendSimpleEvent("sensor_fault", 1, "hc_sr04_no_echo");
    }
    return;
  }

  foodFaultCount = 0;
  if (foodSensorFault) {
    foodSensorFault = false;
    sendSimpleEvent("sensor_fault", 0, "recovered");
  }

  // скорость звука 343 м/с: d[см] = t[мкс] / 58,3 (туда и обратно)
  float cm = echoUs / 58.3;
  distSamples[distIndex] = cm;
  distIndex = (distIndex + 1) % MEDIAN_SIZE;
  if (distCount < MEDIAN_SIZE) {
    distCount++;
  }
  foodDistCm = medianDistance();
  long pct = (long)((BIN_EMPTY_CM - foodDistCm) * 100.0 / (BIN_EMPTY_CM - BIN_FULL_CM));
  foodPct = clampPct(pct);
}

// ---------- Датчик воды ----------
void readWater() {
  // Датчик включаем только на время замера: меньше электролиза и коррозии дорожек
  digitalWrite(PIN_WATER_PWR, HIGH);
  delay(10);
  waterRaw = analogRead(PIN_WATER);
  digitalWrite(PIN_WATER_PWR, LOW);
  long pct = (long)(waterRaw - WATER_DRY) * 100 / (WATER_FULL - WATER_DRY);
  waterPct = clampPct(pct);
}

// ---------- Пороги "мало корма / воды" с гистерезисом ----------
void updateAlarms() {
  if (!lowFood && !foodSensorFault && distCount > 0 && foodPct < LOW_ON_PCT) {
    lowFood = true;
    sendSimpleEvent("low_food", 1, "below_20");
  } else if (lowFood && foodPct > LOW_OFF_PCT) {
    lowFood = false;
    sendSimpleEvent("low_food", 0, "refilled");
  }

  if (!lowWater && waterPct < LOW_ON_PCT) {
    lowWater = true;
    sendSimpleEvent("low_water", 1, "below_20");
  } else if (lowWater && waterPct > LOW_OFF_PCT) {
    lowWater = false;
    sendSimpleEvent("low_water", 0, "refilled");
  }

  bool attention = lowFood || lowWater || foodSensorFault;
  digitalWrite(PIN_LED, attention ? HIGH : LOW);
}

// ---------- Кормление (неблокирующий автомат состояний) ----------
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
    JsonDocument doc;
    doc["type"] = "feed_rejected";
    doc["value"] = portions;
    doc["reason"] = reason;
    doc["source"] = source;
    publishEvent(doc);
    return false;
  }

  feedSource = source;
  feedPortions = portions;
  foodBefore = foodPct;
  fedOnce = true;
  lastFeedMs = now;
  feedState = FEED_BEEP;
  feedStateMs = now;
  Serial.print("FEED start, source=");
  Serial.println(source);
  return true;
}

void updateFeeding(unsigned long now) {
  if (feedState == FEED_BEEP) {
    // прерывистый сигнал: 250 мс звук / 250 мс тишина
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
      struct tm t;
      if (timeSynced && getLocalTime(&t, 0)) {
        snprintf(lastFeedText, sizeof(lastFeedText), "%02d:%02d", t.tm_hour, t.tm_min);
      } else {
        snprintf(lastFeedText, sizeof(lastFeedText), "+%lum", (now / 60000) % 1000);
      }
      JsonDocument doc;
      doc["type"] = "feed";
      doc["value"] = feedPortions;
      doc["reason"] = feedSource;
      doc["before"] = foodBefore;
      doc["after"] = foodPct;
      doc["today"] = portionsToday;
      publishEvent(doc);
      if (foodPct >= foodBefore && !foodSensorFault && distCount > 0 && foodBefore < LOW_ON_PCT) {
        // уровень не упал, а корма и так мало — скорее всего контейнер пуст
        sendSimpleEvent("feed_empty", 1, "no_food_dropped");
      }
      feedState = FEED_IDLE;
    }
  }
}

// ---------- Кнопка с антидребезгом ----------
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

// ---------- Расписание ----------
void resetDayIfNeeded(unsigned long now) {
  struct tm t;
  if (timeSynced && getLocalTime(&t, 0)) {
    if (currentYday != t.tm_yday) {
      if (currentYday != -1) {
        portionsToday = 0;
      }
      currentYday = t.tm_yday;
    }
    return;
  }
  // без точного времени сбрасываем счётчик раз в 24 часа работы
  if (now - dayStartMs >= DAY_MS) {
    dayStartMs = now;
    portionsToday = 0;
  }
}

void checkSchedule() {
  struct tm t;
  if (!getLocalTime(&t, 0)) {
    timeSynced = false;
    return;
  }
  if (t.tm_year < (2024 - 1900)) {
    timeSynced = false;
    return;
  }
  timeSynced = true;
  for (int i = 0; i < slotCount; i++) {
    bool due = t.tm_hour == slots[i].hour && t.tm_min == slots[i].minute;
    if (due && slotDoneDay[i] != t.tm_yday) {
      slotDoneDay[i] = t.tm_yday;   // отмечаем, даже если кормление отклонено
      requestFeed("schedule", defaultPortions);
    }
  }
}

void nextFeedText(char* out, size_t size) {
  struct tm t;
  if (slotCount == 0 || !timeSynced || !getLocalTime(&t, 0)) {
    snprintf(out, size, "--:--");
    return;
  }
  int nowMin = t.tm_hour * 60 + t.tm_min;
  int best = -1;
  int bestDiff = 24 * 60 + 1;
  for (int i = 0; i < slotCount; i++) {
    int slotMin = slots[i].hour * 60 + slots[i].minute;
    int diff = slotMin - nowMin;
    if (diff <= 0) {
      diff += 24 * 60;
    }
    if (diff < bestDiff) {
      bestDiff = diff;
      best = i;
    }
  }
  snprintf(out, size, "%02d:%02d", slots[best].hour, slots[best].minute);
}

void saveSettings() {
  char csv[32];
  scheduleToCsv(csv, sizeof(csv));
  prefs.putString("sched", csv);
  prefs.putInt("portion", defaultPortions);
}

void loadSettings() {
  String saved = prefs.getString("sched", "08:00,13:00,19:00");
  slotCount = parseScheduleCsv(saved.c_str(), slots);
  defaultPortions = prefs.getInt("portion", DEFAULT_PORTIONS);
  if (defaultPortions < 1 || defaultPortions > 3) {
    defaultPortions = DEFAULT_PORTIONS;
  }
  for (int i = 0; i < MAX_SLOTS; i++) {
    slotDoneDay[i] = -1;
  }
}

// ---------- Команды из MQTT ----------
// В callback только разбираем JSON. Публиковать отсюда нельзя (правило библиотеки).
void onMqttMessage(String &topic, String &payload) {
  Serial.print("CMD ");
  Serial.print(topic.c_str());
  Serial.print(" ");
  Serial.println(payload.c_str());

  JsonDocument doc;
  DeserializationError err = deserializeJson(doc, payload.c_str());
  if (err) {
    pendingReject = true;
    return;
  }

  bool known = false;
  if (doc["feed"].is<int>()) {
    known = true;
    int p = doc["feed"];
    if (p >= 1 && p <= 3) {
      pendingFeed = p;
    } else {
      pendingReject = true;
    }
  }
  if (doc["portion"].is<int>()) {
    known = true;
    int p = doc["portion"];
    if (p >= 1 && p <= 3) {
      pendingPortion = p;
    } else {
      pendingReject = true;
    }
  }
  if (doc["schedule"].is<JsonArray>()) {
    known = true;
    JsonArray arr = doc["schedule"].as<JsonArray>();
    if (arr.size() > (size_t)MAX_SLOTS) {
      pendingReject = true;
    } else {
      int count = 0;
      bool ok = true;
      for (JsonVariant v : arr) {
        Slot s;
        if (!parseTime(v.as<const char*>(), s)) {
          ok = false;
          break;
        }
        pendingSlots[count] = s;
        count++;
      }
      if (ok) {
        pendingSlotCount = count;
        pendingScheduleSet = true;
      } else {
        pendingReject = true;
      }
    }
  }
  if (!known) {
    pendingReject = true;
  }
}

void applyCommands() {
  if (pendingPortion > 0) {
    defaultPortions = pendingPortion;
    pendingPortion = 0;
    saveSettings();
    sendSimpleEvent("portion", defaultPortions, "dashboard");
  }
  if (pendingScheduleSet) {
    pendingScheduleSet = false;
    slotCount = pendingSlotCount;
    for (int i = 0; i < slotCount; i++) {
      slots[i] = pendingSlots[i];
      slotDoneDay[i] = -1;
    }
    saveSettings();
    char csv[32];
    scheduleToCsv(csv, sizeof(csv));
    JsonDocument doc;
    doc["type"] = "schedule";
    doc["value"] = slotCount;
    doc["reason"] = csv;
    publishEvent(doc);
  }
  if (pendingFeed > 0) {
    int p = pendingFeed;
    pendingFeed = 0;
    requestFeed("remote", p);
  }
  if (pendingReject) {
    pendingReject = false;
    sendSimpleEvent("cmd_rejected", 0, "invalid_command");
  }
}

// ---------- Сеть ----------
void connectMqtt() {
  char clientId[40];
  unsigned long chip = (unsigned long)(ESP.getEfuseMac() & 0xFFFFFF);
  snprintf(clientId, sizeof(clientId), "feeder-%s-%06lX", DEVICE_ID, chip);

  // Last Will: если ESP32 пропадёт без предупреждения, брокер сам опубликует "offline"
  mqtt.setWill(topicStatus, "offline", true, 1);

  bool ok = false;
  if (strlen(MQTT_USER) > 0) {
    ok = mqtt.connect(clientId, MQTT_USER, MQTT_PASS);
  } else {
    ok = mqtt.connect(clientId);
  }
  if (!ok) {
    Serial.print("MQTT connect failed, error=");
    Serial.println((int)mqtt.lastError());
    return;
  }
  Serial.println("MQTT connected");
  mqtt.publish(topicStatus, "online", true, 1);
  mqtt.subscribe(topicCmd, 1);
  flushBuffer();
}

void maintainNetwork(unsigned long now) {
  if (WiFi.status() != WL_CONNECTED) {
    if (now - lastWifiTryMs >= WIFI_RETRY_MS) {
      lastWifiTryMs = now;
      Serial.println("Wi-Fi lost, reconnecting...");
      WiFi.reconnect();
    }
    return;
  }
  if (!mqtt.connected()) {
    if (!mqttTried || now - lastMqttTryMs >= MQTT_RETRY_MS) {
      mqttTried = true;
      lastMqttTryMs = now;
      connectMqtt();
    }
    return;
  }
  mqtt.loop();
}

void publishData() {
  // Телеметрию не буферизуем: важно только последнее значение
  if (!networkReady()) {
    return;
  }
  seq++;
  char next[8];
  nextFeedText(next, sizeof(next));
  char csv[32];
  scheduleToCsv(csv, sizeof(csv));

  JsonDocument doc;
  doc["dev"] = DEVICE_ID;
  doc["seq"] = seq;
  doc["food"] = foodPct;
  doc["dist"] = round(foodDistCm * 10) / 10.0;
  doc["water"] = waterPct;
  doc["wraw"] = waterRaw;
  doc["lowF"] = lowFood ? 1 : 0;
  doc["lowW"] = lowWater ? 1 : 0;
  doc["err"] = foodSensorFault ? 1 : 0;
  doc["today"] = portionsToday;
  doc["last"] = lastFeedText;
  doc["next"] = next;
  doc["sched"] = csv;
  doc["portion"] = defaultPortions;
  doc["time"] = timeSynced ? 1 : 0;
  doc["rssi"] = WiFi.RSSI();
  doc["up"] = millis() / 1000;
  doc["drop"] = droppedEvents;

  char json[384];
  serializeJson(doc, json, sizeof(json));
  mqtt.publish(topicData, json, false, 0);
  Serial.print("DATA ");
  Serial.println(json);
}

// ---------- Дисплей ----------
void printLine(int row, const char* text) {
  char line[17];
  snprintf(line, sizeof(line), "%-16s", text);
  lcd.setCursor(0, row);
  lcd.print(line);
}

void updateLcd() {
  char top[17];
  char bottom[17];

  if (foodSensorFault) {
    snprintf(top, sizeof(top), "Food ERR Wat%3d%%", waterPct);
  } else {
    snprintf(top, sizeof(top), "Food%3d%% Wat%3d%%", foodPct, waterPct);
  }

  const char* net = networkReady() ? "W+" : "W-";
  if (feedState != FEED_IDLE) {
    snprintf(bottom, sizeof(bottom), "FEEDING x%d   %s", feedPortions, net);
  } else {
    char next[8];
    nextFeedText(next, sizeof(next));
    snprintf(bottom, sizeof(bottom), "Nxt %s %2d %s", next, portionsToday, net);
  }

  printLine(0, top);
  printLine(1, bottom);
}

// =============================================================
//  setup и loop
// =============================================================
void setup() {
  Serial.begin(115200);

  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);
  pinMode(PIN_WATER_PWR, OUTPUT);
  pinMode(PIN_BUTTON, INPUT_PULLUP);
  pinMode(PIN_LED, OUTPUT);
  digitalWrite(PIN_TRIG, LOW);
  digitalWrite(PIN_WATER_PWR, LOW);
  digitalWrite(PIN_LED, LOW);
  analogReadResolution(12);   // АЦП 12 бит: 0..4095

  gate.setPeriodHertz(50);
  gate.attach(PIN_SERVO, 500, 2400);
  gate.write(SERVO_CLOSED);

  Wire.begin(21, 22);
  lcd.init();
  lcd.backlight();
  printLine(0, "Smart Feeder");
  printLine(1, "Starting...");

  prefs.begin("feeder", false);
  loadSettings();
  buildTopics();

  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_SSID, WIFI_PASS);

  // Время по NTP (Алматы, UTC+5). После синхронизации часы ESP32 идут сами, даже без интернета.
  configTzTime("<+05>-5", "pool.ntp.org", "time.google.com");

#if USE_TLS
  net.setCACert(ROOT_CA);
#endif
  mqtt.begin(MQTT_HOST, MQTT_PORT, net);
  mqtt.onMessage(onMqttMessage);
  mqtt.setKeepAlive(15);
  mqtt.setTimeout(2000);
}

void loop() {
  unsigned long now = millis();

  maintainNetwork(now);
  applyCommands();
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
    publishData();
  }
  if (now - lastLcdMs >= LCD_PERIOD_MS) {
    lastLcdMs = now;
    updateLcd();
  }
}
