"""
Telegram-бот для умной кормушки (Smart Pet Feeder).

Бот подключается к тому же MQTT-брокеру, что ESP32 и Node-RED:
  - слушает топики data / event / status и присылает оповещения в Telegram;
  - по кнопкам публикует команды в топик cmd (те же, что шлёт дашборд).

Запуск:
  pip install -r requirements.txt
  скопировать .env.example в .env и вписать токен, брокер и свой Telegram ID
  python feeder_bot.py
"""

import asyncio
import json
import logging
import os
import re
import ssl
import threading
import time

import paho.mqtt.client as mqtt
from dotenv import load_dotenv
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s", level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("feeder_bot")

# ---------------------------------------------------------------
#  Тексты кнопок главного меню
# ---------------------------------------------------------------
BTN_FEED = "🍽 Покормить"
BTN_STATUS = "📊 Статус"
BTN_SCHEDULE = "⏰ Расписание"
BTN_PORTION = "🥄 Порция"

MAIN_MENU = ReplyKeyboardMarkup(
    [[BTN_FEED, BTN_STATUS], [BTN_SCHEDULE, BTN_PORTION]],
    resize_keyboard=True,
)

MAX_SLOTS = 4                 # как MAX_SLOTS в прошивке
ALERT_COOLDOWN_SEC = int(os.getenv("ALERT_COOLDOWN_SEC", "300"))  # одна и та же тревога не чаще раза в 5 мин
DATA_STALE_SEC = int(os.getenv("DATA_STALE_SEC", "90"))  # данные раз в 10 с; в медленном Wokwi реже, поэтому запас
WHO_WINDOW_SEC = 30           # сколько секунд помним, кто нажал «Покормить»

SOURCE_TEXT = {
    "schedule": "по расписанию",
    "button": "кнопкой на кормушке",
    "remote": "с телефона",
}

REJECT_TEXT = {
    "too_soon": "слишком часто — между кормлениями должна пройти минута",
    "daily_limit": "на сегодня лимит 10 порций уже выбран",
    "busy": "кормушка сейчас уже кормит",
    "bad_portions": "неверное число порций",
}


# ---------------------------------------------------------------
#  Чистые функции (их проверяют автотесты в test_bot.py)
# ---------------------------------------------------------------
def parse_allowed_ids(text):
    """'123, 456' -> {123, 456}"""
    ids = set()
    for part in text.replace(";", ",").split(","):
        part = part.strip()
        if part.lstrip("-").isdigit():
            ids.add(int(part))
    return ids


def parse_schedule(args):
    """['08:00', '19:00'] -> ['08:00', '19:00'] или None, если формат неверный."""
    times = []
    for word in args:
        for part in word.replace(",", " ").split():
            times.append(part)
    if len(times) == 0 or len(times) > MAX_SLOTS:
        return None
    result = []
    for t in times:
        m = re.fullmatch(r"(\d{1,2}):(\d{2})", t)
        if m is None:
            return None
        h = int(m.group(1))
        mi = int(m.group(2))
        if h > 23 or mi > 59:
            return None
        result.append(f"{h:02d}:{mi:02d}")
    result = sorted(set(result))
    return result


def level_bar(pct):
    """62 -> '██████░░░░ 62%'"""
    if pct is None or pct < 0:
        return "нет данных"
    filled = round(pct / 10)
    filled = max(0, min(10, filled))
    return "█" * filled + "░" * (10 - filled) + f" {pct}%"


def format_status(data, online, data_age_sec):
    """Текст ответа на «Статус»."""
    if online is None:
        state = "❔ неизвестно"
    elif online:
        state = "🟢 в сети"
    else:
        state = "🔴 не в сети"
    if data is None:
        return f"Кормушка: {state}\nДанных от кормушки ещё не было."

    lines = [f"Кормушка: {state}"]
    food_line = "🥣 Корм:  " + level_bar(data.get("food"))
    if data.get("lowF"):
        food_line += "  ⚠️ мало"
    if data.get("err"):
        food_line += "  ⚠️ датчик не отвечает"
    lines.append(food_line)
    water_line = "💧 Вода:  " + level_bar(data.get("water"))
    if data.get("lowW"):
        water_line += "  ⚠️ мало"
    lines.append(water_line)
    lines.append("")
    lines.append(f"Сегодня порций: {data.get('today', 0)} из 10")
    lines.append(f"Последнее кормление: {data.get('last', '-')}")
    lines.append(f"Следующее: {data.get('next', '-')}")
    lines.append(f"Расписание: {data.get('sched', '-')}")
    lines.append(f"Порция по умолчанию: {data.get('portion', 1)}")
    if data_age_sec is not None and data_age_sec > DATA_STALE_SEC:
        lines.append("")
        if data_age_sec < 60:
            lines.append(f"⏳ Данные устарели: последние пришли {int(data_age_sec)} с назад.")
        else:
            minutes = int(data_age_sec // 60)
            lines.append(f"⏳ Данные устарели: последние пришли {minutes} мин назад.")
    return "\n".join(lines)


def event_to_text(event, who=None):
    """Событие из топика event -> текст оповещения (или None, если сообщать не нужно)."""
    etype = event.get("type")
    value = event.get("value")
    reason = event.get("reason", "")

    if etype == "feed":
        source = SOURCE_TEXT.get(reason, reason)
        if reason == "remote" and who:
            source = f"через бота ({who})"
        text = f"✅ Питомец накормлен {source}: {value} порц."
        if "before" in event and "after" in event:
            text += f"\nКорм: {event['before']}% → {event['after']}%"
        if "today" in event:
            text += f"\nСегодня порций: {event['today']}"
        return text
    if etype == "feed_rejected":
        why = REJECT_TEXT.get(reason, reason)
        return f"⛔ Кормушка отказалась кормить: {why}."
    if etype == "feed_empty":
        return "⚠️ Заслонка открылась, но корм не высыпался. Проверьте, не застрял ли корм."
    if etype == "low_food":
        if value == 1:
            return "⚠️ Мало корма (меньше 20%). Пора досыпать!"
        return "👍 Корм досыпан."
    if etype == "low_water":
        if value == 1:
            return "⚠️ Мало воды (меньше 20%). Пора долить!"
        return "👍 Вода долита."
    if etype == "sensor_fault":
        if value == 1:
            return "⚠️ Датчик уровня корма (HC-SR04) не отвечает."
        return "👍 Датчик уровня корма снова работает."
    if etype == "schedule":
        return f"⏰ Новое расписание сохранено: {reason}"
    if etype == "portion":
        return f"🥄 Порция по умолчанию теперь: {value}"
    if etype == "cmd_rejected":
        return "⛔ Кормушка не приняла команду (неверный формат)."
    return None


# ---------------------------------------------------------------
#  Состояние кормушки (обновляется из MQTT)
# ---------------------------------------------------------------
class FeederState:
    def __init__(self):
        self.lock = threading.Lock()
        self.data = None
        self.data_time = None
        self.online = None
        self.last_requester = None
        self.last_request_time = 0.0

    def set_data(self, data):
        with self.lock:
            self.data = data
            self.data_time = time.time()

    def snapshot(self):
        with self.lock:
            age = None
            if self.data_time is not None:
                age = time.time() - self.data_time
            return self.data, self.online, age

    def remember_requester(self, name):
        with self.lock:
            self.last_requester = name
            self.last_request_time = time.time()

    def pop_requester(self):
        """Кто нажал «Покормить» в последние WHO_WINDOW_SEC секунд (один раз)."""
        with self.lock:
            name = None
            if time.time() - self.last_request_time <= WHO_WINDOW_SEC:
                name = self.last_requester
            self.last_requester = None
            return name


# ---------------------------------------------------------------
#  Мост MQTT <-> Telegram
# ---------------------------------------------------------------
class FeederBridge:
    def __init__(self, cfg, state, notify):
        """notify(text) — потокобезопасная отправка текста всем разрешённым пользователям."""
        self.cfg = cfg
        self.state = state
        self.notify = notify
        base = f"narxoz/iot/feeder/{cfg['device_id']}"
        self.topic_data = base + "/data"
        self.topic_event = base + "/event"
        self.topic_status = base + "/status"
        self.topic_cmd = base + "/cmd"

        client_id = f"tgbot-{cfg['device_id']}-{os.getpid()}"
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id)
        if cfg["mqtt_user"]:
            self.client.username_pw_set(cfg["mqtt_user"], cfg["mqtt_pass"])
        if cfg["use_tls"]:
            self.client.tls_set(cert_reqs=ssl.CERT_REQUIRED)
        self.client.reconnect_delay_set(min_delay=1, max_delay=30)
        self.client.on_connect = self.on_connect
        self.client.on_disconnect = self.on_disconnect
        self.client.on_message = self.on_message

    def start(self):
        self.client.connect_async(self.cfg["mqtt_host"], self.cfg["mqtt_port"], keepalive=30)
        self.client.loop_start()

    def stop(self):
        self.client.loop_stop()
        self.client.disconnect()

    def on_connect(self, client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            log.error("MQTT: не удалось подключиться: %s", reason_code)
            return
        log.info("MQTT: подключено к %s", self.cfg["mqtt_host"])
        client.subscribe(self.topic_data, qos=0)
        client.subscribe(self.topic_event, qos=1)
        client.subscribe(self.topic_status, qos=1)

    def on_disconnect(self, client, userdata, flags, reason_code, properties):
        log.warning("MQTT: соединение потеряно (%s), переподключаюсь...", reason_code)

    def on_message(self, client, userdata, msg):
        payload = msg.payload.decode("utf-8", errors="replace").strip()
        if msg.topic == self.topic_status:
            self.handle_status(payload, msg.retain)
            return
        try:
            doc = json.loads(payload)
        except json.JSONDecodeError:
            log.warning("MQTT: не JSON в %s: %s", msg.topic, payload)
            return
        if msg.topic == self.topic_data:
            self.state.set_data(doc)
        elif msg.topic == self.topic_event:
            self.handle_event(doc)

    def handle_status(self, payload, retained):
        online = payload == "online"
        with self.state.lock:
            previous = self.state.online
            self.state.online = online
        # статус не поменялся — не спамим
        if previous == online:
            return
        # retained-сообщение при старте бота — это не новость, молчим
        if previous is None and retained:
            return
        if online:
            self.notify("🟢 Кормушка снова в сети.")
        else:
            self.notify("🔴 Кормушка отключилась от сети. Расписание и кнопка продолжают работать.")

    def alert_muted(self, event):
        """Тревоги корма/воды: не больше одного сообщения за ALERT_COOLDOWN_SEC на каждый тип."""
        etype = event.get("type")
        if etype not in ("low_food", "low_water"):
            return False
        if not hasattr(self, "_alert_sent"):
            self._alert_sent = {}
        now = time.monotonic()
        last = self._alert_sent.get(etype)
        if last is not None and now - last < ALERT_COOLDOWN_SEC:
            log.info("Тревога %s заглушена (повтор раньше %s с)", etype, ALERT_COOLDOWN_SEC)
            return True
        self._alert_sent[etype] = now
        return False

    def handle_event(self, event):
        if self.alert_muted(event):
            return
        who = None
        if event.get("type") == "feed" and event.get("reason") == "remote":
            who = self.state.pop_requester()
        text = event_to_text(event, who)
        if text:
            self.notify(text)

    def publish_cmd(self, cmd):
        """Отправить команду кормушке. Возвращает True, если сообщение ушло брокеру."""
        if not self.client.is_connected():
            return False
        info = self.client.publish(self.topic_cmd, json.dumps(cmd), qos=1)
        return info.rc == mqtt.MQTT_ERR_SUCCESS


# ---------------------------------------------------------------
#  Обработчики Telegram
# ---------------------------------------------------------------
def is_allowed(update, context):
    user = update.effective_user
    return user is not None and user.id in context.bot_data["allowed_ids"]


async def deny(update):
    uid = update.effective_user.id
    text = (
        "Нет доступа к этой кормушке.\n"
        f"Ваш Telegram ID: {uid}\n"
        "Попросите владельца добавить его в ALLOWED_IDS."
    )
    if update.callback_query:
        await update.callback_query.answer("Нет доступа", show_alert=True)
    else:
        await update.effective_message.reply_text(text)


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update, context):
        await deny(update)
        return
    text = (
        "Привет! Я бот умной кормушки 🐾\n\n"
        "🍽 Покормить — выдать порцию прямо сейчас\n"
        "📊 Статус — сколько корма и воды, когда следующее кормление\n"
        "⏰ Расписание — посмотреть или поменять\n"
        "🥄 Порция — сколько порций за одно кормление\n\n"
        "Оповещения о кормлениях, нехватке корма и воды придут сами."
    )
    await update.message.reply_text(text, reply_markup=MAIN_MENU)


async def cmd_myid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(f"Ваш Telegram ID: {update.effective_user.id}")


async def cmd_feed(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update, context):
        await deny(update)
        return
    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("1 порция", callback_data="feed:1"),
            InlineKeyboardButton("2 порции", callback_data="feed:2"),
            InlineKeyboardButton("3 порции", callback_data="feed:3"),
        ]
    ])
    await update.message.reply_text("Сколько порций выдать?", reply_markup=keyboard)


async def cmd_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update, context):
        await deny(update)
        return
    state = context.bot_data["state"]
    data, online, age = state.snapshot()
    await update.message.reply_text(format_status(data, online, age))


async def cmd_schedule(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update, context):
        await deny(update)
        return
    bridge = context.bot_data["bridge"]
    args = context.args or []
    if len(args) == 0:
        data, online, age = context.bot_data["state"].snapshot()
        current = "-"
        if data is not None:
            current = data.get("sched", "-")
        await update.message.reply_text(
            f"Сейчас: {current}\n\n"
            "Чтобы поменять, напишите до 4 времён через пробел, например:\n"
            "/schedule 08:00 13:00 19:00"
        )
        return
    times = parse_schedule(args)
    if times is None:
        await update.message.reply_text("Неверный формат. Пример: /schedule 08:00 19:00 (не больше 4 времён)")
        return
    if bridge.publish_cmd({"schedule": times}):
        await update.message.reply_text("Отправила кормушке: " + ", ".join(times) + ". Жду подтверждения…")
    else:
        await update.message.reply_text("❌ Нет связи с брокером MQTT, команда не отправлена.")


async def cmd_portion(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update, context):
        await deny(update)
        return
    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("1", callback_data="portion:1"),
            InlineKeyboardButton("2", callback_data="portion:2"),
            InlineKeyboardButton("3", callback_data="portion:3"),
        ]
    ])
    await update.message.reply_text(
        "Сколько порций выдавать по расписанию и кнопке на кормушке?",
        reply_markup=keyboard,
    )


async def on_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if not is_allowed(update, context):
        await deny(update)
        return
    bridge = context.bot_data["bridge"]
    state = context.bot_data["state"]
    kind, _, value = query.data.partition(":")
    if not value.isdigit():
        await query.answer()
        return
    n = int(value)
    if n < 1 or n > 3:
        await query.answer()
        return

    if kind == "feed":
        state.remember_requester(update.effective_user.first_name)
        ok = bridge.publish_cmd({"feed": n})
        text = f"Команда «покормить, {n} порц.» отправлена. Жду ответа кормушки…"
    elif kind == "portion":
        ok = bridge.publish_cmd({"portion": n})
        text = f"Порция {n} отправлена кормушке. Жду подтверждения…"
    else:
        await query.answer()
        return

    if not ok:
        text = "❌ Нет связи с брокером MQTT, команда не отправлена."
    await query.answer()
    await query.edit_message_text(text)


async def on_menu_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    if text == BTN_FEED:
        await cmd_feed(update, context)
    elif text == BTN_STATUS:
        await cmd_status(update, context)
    elif text == BTN_SCHEDULE:
        context.args = []
        await cmd_schedule(update, context)
    elif text == BTN_PORTION:
        await cmd_portion(update, context)


# ---------------------------------------------------------------
#  Запуск
# ---------------------------------------------------------------
def load_config():
    load_dotenv()
    cfg = {
        "bot_token": os.getenv("BOT_TOKEN", ""),
        "allowed_ids": parse_allowed_ids(os.getenv("ALLOWED_IDS", "")),
        "mqtt_host": os.getenv("MQTT_HOST", "broker.hivemq.com"),
        "mqtt_port": int(os.getenv("MQTT_PORT", "8883")),
        "mqtt_user": os.getenv("MQTT_USER", ""),
        "mqtt_pass": os.getenv("MQTT_PASS", ""),
        "use_tls": os.getenv("USE_TLS", "1") == "1",
        "device_id": os.getenv("DEVICE_ID", "01"),
    }
    if not cfg["bot_token"]:
        raise SystemExit("Не задан BOT_TOKEN в файле .env")
    if not cfg["allowed_ids"]:
        log.warning("ALLOWED_IDS пуст: бот никого не пустит. Узнайте свой ID командой /myid.")
    return cfg


def main():
    cfg = load_config()
    state = FeederState()
    app = Application.builder().token(cfg["bot_token"]).build()
    loop_holder = {}

    async def send_all(text):
        for uid in cfg["allowed_ids"]:
            try:
                await app.bot.send_message(chat_id=uid, text=text)
            except Exception as e:
                log.warning("Не удалось отправить %s: %s", uid, e)

    def notify(text):
        """Вызывается из потока MQTT: передаём отправку в цикл asyncio бота."""
        loop = loop_holder.get("loop")
        if loop is None:
            return
        asyncio.run_coroutine_threadsafe(send_all(text), loop)

    bridge = FeederBridge(cfg, state, notify)

    async def on_startup(application):
        loop_holder["loop"] = asyncio.get_running_loop()
        bridge.start()

    async def on_shutdown(application):
        bridge.stop()

    app.post_init = on_startup
    app.post_shutdown = on_shutdown
    app.bot_data["allowed_ids"] = cfg["allowed_ids"]
    app.bot_data["state"] = state
    app.bot_data["bridge"] = bridge

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("myid", cmd_myid))
    app.add_handler(CommandHandler("feed", cmd_feed))
    app.add_handler(CommandHandler("status", cmd_status))
    app.add_handler(CommandHandler("schedule", cmd_schedule))
    app.add_handler(CommandHandler("portion", cmd_portion))
    app.add_handler(CallbackQueryHandler(on_button))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_menu_text))

    log.info("Бот запущен. Остановить: Ctrl+C")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
