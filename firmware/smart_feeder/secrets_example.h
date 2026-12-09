// =============================================================
//  secrets.h — логины и пароли (НЕ выкладывать в открытый GitHub!)
//  Впишите свои значения перед загрузкой в ESP32.
// =============================================================
#pragma once

// ---------- Wi-Fi ----------
// ESP32 работает только на 2,4 ГГц. На защите удобно раздать интернет с телефона.
#define WIFI_SSID "YOUR_WIFI_NAME"
#define WIFI_PASS "YOUR_WIFI_PASSWORD"

// ---------- MQTT ----------
// 1 = защищённый режим: HiveMQ Cloud, TLS (порт 8883) + логин/пароль
// 0 = учебный режим: открытый брокер broker.hivemq.com (порт 1883, без шифрования)
#define USE_TLS 1

#if USE_TLS
#define MQTT_HOST "xxxxxxxxxxxxxxxx.s1.eu.hivemq.cloud"
#define MQTT_PORT 8883
#define MQTT_USER "feeder01"
#define MQTT_PASS "YOUR_MQTT_PASSWORD"
#else
#define MQTT_HOST "broker.hivemq.com"
#define MQTT_PORT 1883
#define MQTT_USER ""
#define MQTT_PASS ""
#endif

// Номер кормушки. Для второй кормушки поставьте "02" и т.д.
#define DEVICE_ID "01"
