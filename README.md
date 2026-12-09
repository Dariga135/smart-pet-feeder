# Smart Pet Feeder — умная кормушка для питомца (ESP32 + MQTT)

Финальный проект по курсу «Интернет вещей» (CSS-4009), Narxoz University. Автор: Денгельбаева Дарига.

Кормушка выдаёт корм **по расписанию, кнопкой и с телефона**, следит за уровнем корма (HC-SR04)
и воды (датчик воды, АЦП), не даёт перекормить питомца и присылает оповещения.

```
HC-SR04 + датчик воды + кнопка → ESP32 (edge) → Wi-Fi → MQTT/TLS → HiveMQ Cloud
  → Node-RED (дашборд, CSV, статистика) → команды обратно → ESP32 → сервопривод-заслонка
```

## Структура

| Папка | Что внутри |
|---|---|
| `firmware/smart_feeder/` | Прошивка ESP32 (`smart_feeder.ino`, `secrets_example.h`) |
| `nodered/` | Поток Node-RED `flows_smart_feeder.json` (+ генератор `build_flow.py`) |
| `tests/` | Автотесты логики прошивки на компьютере (g++), 53 проверки |
| `diagrams/` | Архитектура, принципиальная и монтажная схемы, блок-схема, поток данных |

## Подключение

| ESP32 | Куда |
|---|---|
| GPIO19 | TRIG датчика HC-SR04 |
| GPIO18 | ECHO датчика HC-SR04 **через делитель**: ECHO → 1 кОм → GPIO18 → 2 кОм (2 × 1 кОм) → GND |
| GPIO34 | S датчика воды (аналог) |
| GPIO25 | «+» датчика воды (питание только во время замера) |
| GPIO27 | кнопка → GND (подтяжка внутри ESP32) |
| GPIO13 | сигнал сервопривода SG90 |
| GPIO23 | пьезопищалка → GND |
| GPIO4 | резистор 220 Ом → длинная ножка светодиода, короткая → GND |
| GPIO21 / GPIO22 | SDA / SCL дисплея LCD 1602 I²C |
| VIN (5 В) | VCC HC-SR04, сервопривода, LCD; конденсатор 470 мкФ между +5 В и GND |
| GND | общая земля |

**Питание:** сервопривод при движении берёт до 250 мА (в упоре больше). Вместе с ESP32 это больше,
чем 500 мА от USB ноутбука, поэтому питайте кормушку от **блока питания 5 В 2 А**.

Монтажная схема: `diagrams/fig_wiring.png`.

## 1. Прошивка

1. Arduino IDE → *Boards Manager* → **esp32 by Espressif**, плата **ESP32 Dev Module**.
2. *Library Manager*:
   - **MQTT** by Joel Gaehwiler;
   - **ArduinoJson** by Benoit Blanchon (v7);
   - **LiquidCrystal I2C** by Frank de Brabander;
   - **ESP32Servo** by Kevin Harrington.
3. Скопировать `secrets_example.h` в `secrets.h`, вписать Wi-Fi (только 2,4 ГГц!) и брокер.
   Для первой проверки можно `USE_TLS 0` (открытый `broker.hivemq.com`), для защиты — `USE_TLS 1` и HiveMQ Cloud.
4. Калибровка в начале скетча:
   - `BIN_EMPTY_CM` — расстояние от датчика до дна пустого контейнера;
   - `BIN_FULL_CM` — до корма в полном;
   - `WATER_DRY` / `WATER_FULL` — значения АЦП (поле `wraw` в Serial Monitor) для сухого и полного датчика воды;
   - `SERVO_OPEN` и `PORTION_MS` — угол заслонки и время одной порции.
5. Загрузить, открыть Serial Monitor (115200): `MQTT connected`, строки `DATA {...}` раз в 10 с.

Расписание по умолчанию `08:00, 13:00, 19:00` (время Алматы, UTC+5, по NTP). Меняется с дашборда и
сохраняется во flash — после перезагрузки не теряется.

## 2. Брокер HiveMQ Cloud (бесплатно)

1. hivemq.com → *HiveMQ Cloud* → создать бесплатный кластер.
2. *Access Management*: логины `feeder01` (для ESP32) и `nodered` (для дашборда).
3. Адрес кластера вписать в `secrets.h` и в узел брокера в Node-RED (порт 8883, TLS).

## 3. Node-RED

```bash
npm install -g node-red
node-red
```

1. http://localhost:1880 → *Manage palette* → установить **node-red-dashboard**.
2. *Import* → `nodered/flows_smart_feeder.json`.
3. Узел брокера *HiveMQ Cloud* → адрес, вкладка *Security* → логин/пароль `nodered`. *Deploy*.
4. Дашборд: http://localhost:1880/ui
5. История: `feeder_data.csv`, `feeder_events.csv` (в папке, откуда запущен Node-RED).

## MQTT

| Топик | Кто публикует | QoS | Содержимое |
|---|---|---|---|
| `narxoz/iot/feeder/01/data` | ESP32 | 0 | каждые 10 с: корм %, вода %, порций сегодня, след. кормление |
| `narxoz/iot/feeder/01/event` | ESP32 | 1 | feed, feed_rejected, low_food, low_water, sensor_fault, schedule… |
| `narxoz/iot/feeder/01/status` | ESP32 / Last Will | 1, retained | online / offline |
| `narxoz/iot/feeder/01/cmd` | Node-RED | 1 | `{"feed":1..3}`, `{"portion":1..3}`, `{"schedule":["08:00","19:00"]}` |

## Автотесты

```bash
cd tests
g++ -std=c++17 -Imocks -I. -include mocks/Arduino.h -x c++ test.cpp -o test && ./test
```

Ожидаемый результат: `ALL TESTS PASSED`.

## Безопасность

`secrets.h` с паролями не выкладывать (он в `.gitignore`). Лимиты кормления (не чаще раза в минуту,
не больше 10 порций в сутки) проверяет сама ESP32, поэтому даже через взломанный дашборд питомца не перекормить.
