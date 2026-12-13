"""
Шлюз USB -> MQTT для умной кормушки на Arduino Uno.

У Arduino Uno нет Wi-Fi, поэтому ноутбук работает как шлюз (gateway):
  Arduino --USB (Serial 115200)--> gateway.py --Wi-Fi--> MQTT-брокер --> Node-RED и Telegram-бот
  команды идут обратно: бот/дашборд --> брокер --> gateway.py --> Arduino

Что делает шлюз:
  * строки "D {json}" от Arduino публикует в .../data  (QoS 0)
  * строки "E {json}" публикует в .../event (QoS 1); если интернета нет — копит в буфере
  * статус кормушки в .../status (retained): online / offline, Last Will = offline
  * команды из .../cmd передаёт в Arduino строкой "C {json}"
  * раз в 30 с отправляет Arduino время ноутбука: "T ЧЧ:ММ:СС ДЕНЬ_ГОДА СЕТЬ"

Запуск:
  pip install pyserial paho-mqtt
  python gateway.py              (порт Arduino найдётся сам)
  python gateway.py COM3         (Windows, если порт надо указать)
  python3 gateway.py /dev/cu.usbmodem141011   (Mac)

Перед запуском закройте Serial Monitor в Arduino IDE — порт может быть занят только одной программой.
"""

import collections
import json
import os
import re
import ssl
import subprocess
import sys
import threading
import time

import paho.mqtt.client as mqtt
import serial
import serial.tools.list_ports

# ---------------- Настройки (можно поменять через переменные окружения) ----------------
MQTT_HOST = os.getenv("MQTT_HOST", "broker.hivemq.com")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_USER = os.getenv("MQTT_USER", "")
MQTT_PASS = os.getenv("MQTT_PASS", "")
USE_TLS = os.getenv("USE_TLS", "0") == "1"
DEVICE_ID = os.getenv("DEVICE_ID", "01")
BAUD = 115200

TOPIC_BASE = f"narxoz/iot/feeder/{DEVICE_ID}"
TOPIC_DATA = TOPIC_BASE + "/data"
TOPIC_EVENT = TOPIC_BASE + "/event"
TOPIC_STATUS = TOPIC_BASE + "/status"
TOPIC_CMD = TOPIC_BASE + "/cmd"

TIME_SYNC_SEC = 30          # как часто отправлять время в Arduino
ARDUINO_SILENT_SEC = 35     # нет строк от Arduino дольше -> кормушка "offline"
RSSI_PERIOD_SEC = 30        # как часто узнавать уровень Wi-Fi ноутбука
EVENT_BUFFER_MAX = 50       # сколько событий хранить, пока нет интернета
MAX_CMD_LEN = 90            # у Arduino буфер строки 96 байт


def log(text):
    print(time.strftime("%H:%M:%S"), text, flush=True)


# ---------------- Поиск порта Arduino ----------------
def find_arduino_port():
    ports = list(serial.tools.list_ports.comports())
    for p in ports:
        text = f"{p.device} {p.description} {p.manufacturer}".lower()
        known_vid = p.vid in (0x2341, 0x2A03, 0x1A86, 0x0403, 0x10C4)
        if known_vid or "arduino" in text or "usbmodem" in text or "usbserial" in text or "ch340" in text:
            return p.device
    if len(ports) == 1:
        return ports[0].device
    return None


# ---------------- Уровень Wi-Fi ноутбука (для поля rssi на дашборде) ----------------
def read_wifi_rssi():
    try:
        if sys.platform.startswith("win"):
            out = subprocess.run(["netsh", "wlan", "show", "interfaces"], capture_output=True,
                                 text=True, timeout=5, errors="ignore").stdout
            m = re.search(r"(\d+)\s*%", out)
            if m:
                percent = int(m.group(1))
                return int(percent / 2 - 100)   # примерный перевод процентов в дБм
        elif sys.platform == "darwin":
            out = subprocess.run(["system_profiler", "SPAirPortDataType"], capture_output=True,
                                 text=True, timeout=10, errors="ignore").stdout
            m = re.search(r"Signal / Noise:\s*(-\d+)\s*dBm", out)
            if m:
                return int(m.group(1))
    except Exception:
        return None
    return None


# ---------------- Сам шлюз ----------------
class Gateway:
    def __init__(self, port_name):
        self.port_name = port_name
        self.ser = None
        self.ser_lock = threading.Lock()
        self.last_line_time = 0.0
        self.status_sent = None
        self.mqtt_ok = False
        self.rssi = None
        self.event_buffer = collections.deque(maxlen=EVENT_BUFFER_MAX)
        self.buffer_lock = threading.Lock()
        self.running = True

        client_id = f"feeder-gw-{DEVICE_ID}-{os.getpid()}"
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id)
        if MQTT_USER:
            self.client.username_pw_set(MQTT_USER, MQTT_PASS)
        if USE_TLS:
            self.client.tls_set(cert_reqs=ssl.CERT_REQUIRED)
        # Last Will: если шлюз пропадёт (ноутбук выключили), брокер сам объявит кормушку offline
        self.client.will_set(TOPIC_STATUS, "offline", qos=1, retain=True)
        self.client.on_connect = self.on_connect
        self.client.on_disconnect = self.on_disconnect
        self.client.on_message = self.on_message
        self.client.reconnect_delay_set(min_delay=1, max_delay=10)

    # ----- MQTT -----
    def on_connect(self, client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            log(f"MQTT: ошибка подключения: {reason_code}")
            return
        self.mqtt_ok = True
        self.status_sent = None
        log(f"MQTT: подключён к {MQTT_HOST}:{MQTT_PORT}")
        client.subscribe(TOPIC_CMD, qos=1)
        self.flush_events()
        self.update_status()
        self.send_time()

    def on_disconnect(self, client, userdata, flags, reason_code, properties):
        self.mqtt_ok = False
        log(f"MQTT: связь потеряна ({reason_code}), переподключаюсь...")

    def on_message(self, client, userdata, msg):
        text = msg.payload.decode("utf-8", errors="replace").strip()
        log(f"CMD из MQTT: {text}")
        try:
            data = json.loads(text)
        except ValueError:
            data = None
        if not isinstance(data, dict):
            log("  команда не JSON-объект — передаю как есть, Arduino сама её отклонит")
            compact = text.replace("\n", " ")
        else:
            compact = json.dumps(data, separators=(",", ":"))
        if len(compact) > MAX_CMD_LEN:
            log("  команда слишком длинная — не передаю")
            return
        self.write_line("C " + compact)

    def publish_event(self, payload):
        if self.mqtt_ok:
            info = self.client.publish(TOPIC_EVENT, payload, qos=1)
            if info.rc == mqtt.MQTT_ERR_SUCCESS:
                return
        with self.buffer_lock:
            self.event_buffer.append(payload)
        log(f"  событие в буфере (нет связи), в буфере: {len(self.event_buffer)}")

    def flush_events(self):
        with self.buffer_lock:
            while self.event_buffer:
                payload = self.event_buffer[0]
                info = self.client.publish(TOPIC_EVENT, payload, qos=1)
                if info.rc != mqtt.MQTT_ERR_SUCCESS:
                    break
                self.event_buffer.popleft()
                log("  отправлено событие из буфера")

    def update_status(self):
        alive = self.ser is not None and time.time() - self.last_line_time < ARDUINO_SILENT_SEC
        status = "online" if alive else "offline"
        if not self.mqtt_ok:
            return
        if status == self.status_sent:
            return
        self.client.publish(TOPIC_STATUS, status, qos=1, retain=True)
        self.status_sent = status
        log(f"Статус кормушки: {status}")

    # ----- USB / Serial -----
    def open_serial(self):
        port = self.port_name or find_arduino_port()
        if port is None:
            return False
        try:
            ser = serial.Serial(port, BAUD, timeout=1)
        except serial.SerialException as e:
            log(f"Не могу открыть {port}: {e}")
            return False
        time.sleep(2)   # Arduino перезагружается при открытии порта
        ser.reset_input_buffer()
        with self.ser_lock:
            self.ser = ser
        self.last_line_time = time.time()
        log(f"USB: Arduino подключена ({port})")
        self.send_time()
        return True

    def close_serial(self):
        with self.ser_lock:
            if self.ser is not None:
                try:
                    self.ser.close()
                except Exception:
                    pass
            self.ser = None

    def write_line(self, line):
        with self.ser_lock:
            if self.ser is None:
                log("  Arduino не подключена — строка не отправлена")
                return
            try:
                self.ser.write((line + "\n").encode("utf-8"))
                self.ser.flush()
            except serial.SerialException:
                log("  ошибка записи в USB")
                return
        time.sleep(0.05)   # пауза, чтобы у Arduino не переполнился приёмный буфер (64 байта)

    def send_time(self):
        now = time.localtime()
        net = 1 if self.mqtt_ok else 0
        line = f"T {now.tm_hour:02d}:{now.tm_min:02d}:{now.tm_sec:02d} {now.tm_yday} {net}"
        self.write_line(line)

    def handle_line(self, line):
        self.last_line_time = time.time()
        if line.startswith("D "):
            try:
                data = json.loads(line[2:])
            except ValueError:
                log(f"  испорченная строка данных: {line[:60]}")
                return
            data["dev"] = DEVICE_ID
            data["rssi"] = self.rssi
            data.setdefault("dist", None)
            if self.mqtt_ok:
                self.client.publish(TOPIC_DATA, json.dumps(data), qos=0)
            log(f"DATA корм {data.get('food')}%  вода {data.get('water')}%  порций {data.get('today')}")
        elif line.startswith("E "):
            try:
                event = json.loads(line[2:])
            except ValueError:
                log(f"  испорченное событие: {line[:60]}")
                return
            event["dev"] = DEVICE_ID
            log(f"EVENT {event.get('type')} {event.get('value')} {event.get('reason')}")
            self.publish_event(json.dumps(event))
        elif line.startswith("#"):
            log(f"Arduino: {line[1:].strip()}")

    def serial_loop(self):
        while self.running:
            if self.ser is None:
                if not self.open_serial():
                    time.sleep(3)
                    continue
            try:
                raw = self.ser.readline()
            except (serial.SerialException, OSError):
                log("USB: Arduino отключена, жду переподключения...")
                self.close_serial()
                self.update_status()
                continue
            if not raw:
                continue
            line = raw.decode("utf-8", errors="ignore").strip()
            if line:
                self.handle_line(line)

    def housekeeping_loop(self):
        last_time_sync = 0.0
        last_rssi = 0.0
        while self.running:
            now = time.time()
            if now - last_rssi >= RSSI_PERIOD_SEC:
                last_rssi = now
                self.rssi = read_wifi_rssi()
            if now - last_time_sync >= TIME_SYNC_SEC:
                last_time_sync = now
                self.send_time()
            self.update_status()
            time.sleep(1)

    def run(self):
        log(f"Шлюз кормушки {DEVICE_ID}: брокер {MQTT_HOST}:{MQTT_PORT}, TLS={'да' if USE_TLS else 'нет'}")
        self.client.connect_async(MQTT_HOST, MQTT_PORT, keepalive=30)
        self.client.loop_start()
        threading.Thread(target=self.housekeeping_loop, daemon=True).start()
        try:
            self.serial_loop()
        except KeyboardInterrupt:
            log("Остановка шлюза...")
        finally:
            self.running = False
            if self.mqtt_ok:
                info = self.client.publish(TOPIC_STATUS, "offline", qos=1, retain=True)
                info.wait_for_publish(timeout=2)
            self.client.loop_stop()
            self.client.disconnect()
            self.close_serial()


if __name__ == "__main__":
    port_arg = sys.argv[1] if len(sys.argv) > 1 else None
    Gateway(port_arg).run()
