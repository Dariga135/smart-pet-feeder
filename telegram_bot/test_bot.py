"""
Автотесты Telegram-бота кормушки.
Запуск:  python test_bot.py
Нужен локальный брокер для интеграционной части: pip install amqtt
(без amqtt проверяются только функции и обработчики).
"""

import asyncio
import json
import threading
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import paho.mqtt.client as mqtt

import feeder_bot as fb

passed = 0
failed = 0


def check(cond, name):
    global passed
    global failed
    if cond:
        passed += 1
        print("  OK   " + name)
    else:
        failed += 1
        print("  FAIL " + name)


# ---------------------------------------------------------------
print("1. Разбор настроек и расписания")
check(fb.parse_allowed_ids("123, 456") == {123, 456}, "ALLOWED_IDS из строки")
check(fb.parse_allowed_ids("") == set(), "пустой ALLOWED_IDS")
check(fb.parse_allowed_ids("12;abc;34") == {12, 34}, "мусор в ALLOWED_IDS пропускается")
check(fb.parse_schedule(["8:00", "19:30"]) == ["08:00", "19:30"], "расписание 8:00 19:30")
check(fb.parse_schedule(["19:00,08:00"]) == ["08:00", "19:00"], "через запятую, сортировка")
check(fb.parse_schedule(["25:00"]) is None, "час 25 отклонён")
check(fb.parse_schedule(["08:61"]) is None, "минута 61 отклонена")
check(fb.parse_schedule(["1:00", "2:00", "3:00", "4:00", "5:00"]) is None, "больше 4 времён отклонено")
check(fb.parse_schedule(["утром"]) is None, "текст вместо времени отклонён")
check(fb.parse_schedule([]) is None, "пустое расписание отклонено")

# ---------------------------------------------------------------
print("2. Тексты статуса и оповещений")
data = {"food": 62, "water": 15, "lowF": 0, "lowW": 1, "err": 0, "today": 2,
        "last": "13:00", "next": "19:00", "sched": "08:00,13:00,19:00", "portion": 1}
s = fb.format_status(data, True, 5)
check("62%" in s and "15%" in s, "статус: уровни корма и воды")
check("мало" in s and "в сети" in s, "статус: предупреждение о воде и онлайн")
check("устарели" not in s, "свежие данные не помечены устаревшими")
check("устарели" in fb.format_status(data, True, 300), "старые данные помечены")
check("не было" in fb.format_status(None, None, None), "статус без данных")
check(fb.level_bar(62).startswith("██████░░░░"), "полоска уровня 62%")

feed = {"type": "feed", "value": 2, "reason": "remote", "before": 62, "after": 50, "today": 3}
check("через бота (Дарига)" in fb.event_to_text(feed, "Дарига"), "кормление через бота с именем")
check("с телефона" in fb.event_to_text(feed), "кормление с дашборда без имени")
check("62% → 50%" in fb.event_to_text(feed), "кормление: корм до/после")
check("минута" in fb.event_to_text({"type": "feed_rejected", "reason": "too_soon"}), "отказ: слишком часто")
check("лимит" in fb.event_to_text({"type": "feed_rejected", "reason": "daily_limit"}), "отказ: дневной лимит")
check("Мало корма" in fb.event_to_text({"type": "low_food", "value": 1}), "мало корма")
check("досыпан" in fb.event_to_text({"type": "low_food", "value": 0}), "корм досыпан")
check("Мало воды" in fb.event_to_text({"type": "low_water", "value": 1}), "мало воды")
check("08:00,19:00" in fb.event_to_text({"type": "schedule", "reason": "08:00,19:00"}), "новое расписание")
check(fb.event_to_text({"type": "unknown"}) is None, "неизвестное событие молча пропускается")

# ---------------------------------------------------------------
print("3. Кто нажал «Покормить»")
st = fb.FeederState()
st.remember_requester("Аня")
check(st.pop_requester() == "Аня", "имя запомнено")
check(st.pop_requester() is None, "имя выдаётся один раз")
st.remember_requester("Аня")
st.last_request_time -= fb.WHO_WINDOW_SEC + 1
check(st.pop_requester() is None, "старое нажатие не приписывается")


# ---------------------------------------------------------------
print("4. Обработчики Telegram (без сети)")


def fake_update(uid, text=None, cb=None):
    msg = SimpleNamespace(text=text, reply_text=AsyncMock())
    query = None
    if cb is not None:
        query = SimpleNamespace(data=cb, answer=AsyncMock(), edit_message_text=AsyncMock())
    user = SimpleNamespace(id=uid, first_name="Дарига")
    return SimpleNamespace(effective_user=user, message=msg, effective_message=msg,
                           callback_query=query)


bridge_mock = MagicMock()
bridge_mock.publish_cmd.return_value = True
state = fb.FeederState()
state.set_data(data)
ctx = SimpleNamespace(bot_data={"allowed_ids": {111}, "state": state, "bridge": bridge_mock}, args=[])


async def handler_tests():
    u = fake_update(999, text="📊 Статус")
    await fb.on_menu_text(u, ctx)
    reply = u.message.reply_text.call_args[0][0]
    check("Нет доступа" in reply and "999" in reply, "чужой пользователь не пускается, видит свой ID")

    u = fake_update(111, text="📊 Статус")
    await fb.on_menu_text(u, ctx)
    check("62%" in u.message.reply_text.call_args[0][0], "владелец получает статус")

    u = fake_update(111, cb="feed:2")
    await fb.on_button(u, ctx)
    check(bridge_mock.publish_cmd.call_args[0][0] == {"feed": 2}, "кнопка «2 порции» шлёт {\"feed\":2}")

    bridge_mock.publish_cmd.reset_mock()
    u = fake_update(999, cb="feed:1")
    await fb.on_button(u, ctx)
    check(not bridge_mock.publish_cmd.called, "чужой не может покормить")

    u = fake_update(111, cb="feed:9")
    await fb.on_button(u, ctx)
    check(not bridge_mock.publish_cmd.called, "подделанная кнопка feed:9 отклонена")

    ctx.args = ["07:30", "18:00"]
    u = fake_update(111, text="/schedule")
    await fb.cmd_schedule(u, ctx)
    check(bridge_mock.publish_cmd.call_args[0][0] == {"schedule": ["07:30", "18:00"]}, "/schedule шлёт расписание")

    bridge_mock.publish_cmd.reset_mock()
    ctx.args = ["99:99"]
    u = fake_update(111, text="/schedule")
    await fb.cmd_schedule(u, ctx)
    check(not bridge_mock.publish_cmd.called, "неверное расписание не отправляется")

    bridge_mock.publish_cmd.return_value = False
    u = fake_update(111, cb="portion:3")
    await fb.on_button(u, ctx)
    check("Нет связи" in u.callback_query.edit_message_text.call_args[0][0], "нет брокера — честное сообщение")


asyncio.run(handler_tests())


# ---------------------------------------------------------------
print("5. Интеграция с MQTT-брокером (эмуляция ESP32)")


def run_integration():
    try:
        from amqtt.broker import Broker
    except ImportError:
        print("  SKIP amqtt не установлен")
        return

    port = 18830
    broker_cfg = {
        "listeners": {"default": {"type": "tcp", "bind": f"127.0.0.1:{port}"}},
        "plugins": {"amqtt.plugins.authentication.AnonymousAuthPlugin": {"allow_anonymous": True}},
    }
    loop = asyncio.new_event_loop()
    holder = {}
    ready = threading.Event()

    def broker_thread():
        asyncio.set_event_loop(loop)
        holder["broker"] = Broker(broker_cfg, loop=loop)
        loop.run_until_complete(holder["broker"].start())
        ready.set()
        loop.run_forever()

    threading.Thread(target=broker_thread, daemon=True).start()
    ready.wait(10)

    # «ESP32»: публикует retained online, слушает cmd
    got_cmd = []
    esp = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="fake-esp32")
    esp.on_message = lambda c, u, m: got_cmd.append(json.loads(m.payload))
    esp.connect("127.0.0.1", port)
    esp.loop_start()
    esp.subscribe("narxoz/iot/feeder/01/cmd", qos=1)
    esp.publish("narxoz/iot/feeder/01/status", "online", qos=1, retain=True)
    time.sleep(0.5)

    notes = []
    cfg = {"mqtt_host": "127.0.0.1", "mqtt_port": port, "mqtt_user": "", "mqtt_pass": "",
           "use_tls": False, "device_id": "01"}
    st2 = fb.FeederState()
    bridge = fb.FeederBridge(cfg, st2, notes.append)
    bridge.start()
    deadline = time.time() + 5
    while not bridge.client.is_connected() and time.time() < deadline:
        time.sleep(0.1)
    time.sleep(0.8)

    check(st2.online is True, "бот узнал статус online из retained-сообщения")
    check(len(notes) == 0, "retained online при старте не шлёт оповещение")

    esp.publish("narxoz/iot/feeder/01/data", json.dumps(data), qos=0)
    time.sleep(0.5)
    d, online, age = st2.snapshot()
    check(d is not None and d["food"] == 62, "телеметрия дошла до бота")

    st2.remember_requester("Дарига")
    check(bridge.publish_cmd({"feed": 1}), "бот опубликовал команду")
    time.sleep(0.5)
    check(got_cmd == [{"feed": 1}], "«ESP32» получила {\"feed\":1}")

    esp.publish("narxoz/iot/feeder/01/event", json.dumps(feed), qos=1)
    time.sleep(0.5)
    check(any("через бота (Дарига)" in n for n in notes), "оповещение о кормлении с именем")

    esp.publish("narxoz/iot/feeder/01/event", json.dumps({"type": "low_food", "value": 1}), qos=1)
    time.sleep(0.5)
    check(any("Мало корма" in n for n in notes), "оповещение «мало корма»")

    esp.publish("narxoz/iot/feeder/01/status", "offline", qos=1, retain=True)
    time.sleep(0.5)
    check(any("отключилась" in n for n in notes), "оповещение об отключении (Last Will)")

    count = len(notes)
    esp.publish("narxoz/iot/feeder/01/status", "offline", qos=1, retain=True)
    time.sleep(0.5)
    check(len(notes) == count, "повторный offline не спамит")

    esp.publish("narxoz/iot/feeder/01/data", "не json", qos=0)
    time.sleep(0.3)
    check(st2.snapshot()[0]["food"] == 62, "битое сообщение не ломает бота")

    bridge.stop()
    esp.loop_stop()
    esp.disconnect()
    asyncio.run_coroutine_threadsafe(holder["broker"].shutdown(), loop).result(10)
    loop.call_soon_threadsafe(loop.stop)


run_integration()

print()
print(f"Пройдено: {passed}, ошибок: {failed}")
if failed == 0:
    print("ALL TESTS PASSED")
else:
    raise SystemExit(1)
