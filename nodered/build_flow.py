"""Генератор потока Node-RED для проекта Smart Pet Feeder.
Запуск: python build_flow.py  ->  flows_smart_feeder.json
"""
import json
import sys

LOCAL_TEST = "--local" in sys.argv

TAB = "tab_feeder"
BROKER = "broker_hivemq"
TLS = "tls_hivemq"
UI_TAB = "ui_tab_feeder"
G_LVL = "ui_grp_levels"
G_FEED = "ui_grp_feed"
G_STAT = "ui_grp_stats"
G_LOG = "ui_grp_log"
BASE = "narxoz/iot/feeder"

nodes = []


def add(node):
    node.setdefault("z", TAB)
    nodes.append(node)
    return node["id"]


nodes.append({"id": TAB, "type": "tab", "label": "Smart Pet Feeder", "disabled": False,
              "info": "Умная кормушка: MQTT -> дашборд, CSV, статистика, команды"})

if LOCAL_TEST:
    nodes.append({"id": BROKER, "type": "mqtt-broker", "name": "Local test broker", "broker": "127.0.0.1", "port": "1883",
                  "clientid": "", "autoConnect": True, "usetls": False, "protocolVersion": "4", "keepalive": "60",
                  "cleansession": True, "autoUnsubscribe": True})
else:
    nodes.append({"id": TLS, "type": "tls-config", "name": "HiveMQ Cloud TLS", "cert": "", "key": "", "ca": "",
                  "certname": "", "keyname": "", "caname": "", "servername": "", "verifyservercert": True, "alpnprotocol": ""})
    nodes.append({"id": BROKER, "type": "mqtt-broker", "name": "HiveMQ Cloud", "broker": "xxxxxxxxxxxxxxxx.s1.eu.hivemq.cloud",
                  "port": "8883", "tls": TLS, "clientid": "", "autoConnect": True, "usetls": True, "protocolVersion": "4",
                  "keepalive": "60", "cleansession": True, "autoUnsubscribe": True,
                  "birthTopic": "", "closeTopic": "", "willTopic": ""})

nodes.append({"id": UI_TAB, "type": "ui_tab", "name": "Умная кормушка", "icon": "pets", "disabled": False, "hidden": False})
for gid, name, order in [(G_LVL, "Корм и вода", 1), (G_FEED, "Кормление", 2), (G_STAT, "Статистика", 3), (G_LOG, "Журнал событий", 4)]:
    nodes.append({"id": gid, "type": "ui_group", "name": name, "tab": UI_TAB, "order": order, "disp": True,
                  "width": "6", "collapse": False, "className": ""})


def ui_text(nid, group, order, label, x, y):
    return add({"id": nid, "type": "ui_text", "group": group, "order": order, "width": 0, "height": 0, "name": label,
                "label": label, "format": "{{msg.payload}}", "layout": "row-spread", "className": "",
                "style": False, "font": "", "fontSize": 16, "color": "#000000", "x": x, "y": y, "wires": []})


def func(nid, name, code, outputs, wires, x, y):
    return add({"id": nid, "type": "function", "name": name, "func": code, "outputs": outputs, "timeout": 0,
                "noerr": 0, "initialize": "", "finalize": "", "libs": [], "x": x, "y": y, "wires": wires})


def gauge(nid, order, title, x, y, colors):
    return add({"id": nid, "type": "ui_gauge", "name": title, "group": G_LVL, "order": order, "width": 3, "height": 3,
                "gtype": "donut", "title": title, "label": "%", "format": "{{value}}", "min": 0, "max": "100",
                "colors": colors, "seg1": "20", "seg2": "30", "diff": False, "className": "", "x": x, "y": y, "wires": []})


# =========================================================
# 1. Телеметрия
# =========================================================
add({"id": "in_data", "type": "mqtt in", "name": "data (QoS 0)", "topic": BASE + "/+/data", "qos": "0",
     "datatype": "json", "broker": BROKER, "nl": False, "rap": True, "rh": 0, "inputs": 0, "x": 130, "y": 80,
     "wires": [["fn_parse", "trg_watchdog"]]})

PARSE = r"""// Разбор телеметрии кормушки + контроль потерь по seq
const d = msg.payload;
if (typeof d !== 'object' || d.food === undefined) {
    node.warn('Неверный формат телеметрии');
    return null;
}
const last = context.get('lastSeq_' + d.dev);
let lost = context.get('lost_' + d.dev) || 0;
if (last !== undefined && d.seq > last + 1) {
    lost += d.seq - last - 1;
}
context.set('lastSeq_' + d.dev, d.seq);
context.set('lost_' + d.dev, lost);

const now = Date.now();
const prev = context.get('prevTime') || now;
context.set('prevTime', now);
const interval = ((now - prev) / 1000).toFixed(1);

let alarms = [];
if (d.err) {
    alarms.push('⚠ датчик корма');
}
if (d.lowF) {
    alarms.push('мало корма');
}
if (d.lowW) {
    alarms.push('мало воды');
}
const alarmText = alarms.length ? alarms.join(', ') : '✔ всё в порядке';

return [
    { topic: 'Корм, %', payload: d.err ? null : d.food },
    { topic: 'Вода, %', payload: d.water },
    { payload: d.err ? 0 : d.food },
    { payload: d.water },
    { payload: alarmText },
    { payload: d.last },
    { payload: d.time ? d.next : '--:-- (нет времени NTP)' },
    { payload: d.today + ' из 10' },
    { payload: d.sched || 'выключено' },
    { payload: d.portion },
    { payload: d.rssi + ' дБм' },
    { payload: lost + ' (seq ' + d.seq + ')' },
    { payload: interval + ' с' },
    { payload: [new Date().toISOString(), d.dev, d.seq, d.food, d.dist, d.water, d.wraw, d.lowF, d.lowW, d.err, d.today, d.time, d.rssi].join(',') }
];
"""
func("fn_parse", "Разбор телеметрии", PARSE, 14,
     [["ch_levels"], ["ch_levels"], ["g_food"], ["g_water"], ["t_alarm"], ["t_last"], ["t_next"], ["t_today"],
      ["t_sched"], ["sl_portion"], ["t_rssi"], ["t_lost"], ["t_interval"], ["file_data"]], 380, 80)

gauge("g_food", 1, "Корм", 700, 20, ["#d62728", "#f2a900", "#2ca02c"])
gauge("g_water", 2, "Вода", 700, 60, ["#d62728", "#f2a900", "#1f77b4"])
add({"id": "ch_levels", "type": "ui_chart", "name": "График уровней", "group": G_LVL, "order": 3, "width": 0, "height": 0,
     "label": "Уровень корма и воды, %", "chartType": "line", "legend": "true", "xformat": "HH:mm:ss",
     "interpolate": "linear", "nodata": "ждём данные...", "dot": False, "ymin": "0", "ymax": "100", "removeOlder": "1",
     "removeOlderPoints": "", "removeOlderUnit": "3600", "cutout": 0, "useOneColor": False, "useUTC": False,
     "colors": ["#f2a900", "#1f77b4", "#ff7f0e", "#2ca02c", "#98df8a", "#d62728", "#ff9896", "#9467bd", "#c5b0d5"],
     "outputs": 1, "useDifferentColor": False, "className": "", "x": 710, "y": 100, "wires": [[]]})
ui_text("t_alarm", G_LVL, 4, "Состояние", 690, 140)
ui_text("t_last", G_FEED, 1, "Последнее кормление", 700, 180)
ui_text("t_next", G_FEED, 2, "Следующее по расписанию", 700, 220)
ui_text("t_today", G_STAT, 1, "Порций сегодня", 690, 260)
ui_text("t_sched", G_FEED, 3, "Расписание", 690, 300)
ui_text("t_rssi", G_STAT, 4, "Сигнал Wi-Fi", 690, 340)
ui_text("t_lost", G_STAT, 5, "Потеряно пакетов", 690, 380)
ui_text("t_interval", G_STAT, 6, "Интервал данных", 690, 420)
add({"id": "file_data", "type": "file", "name": "Сохранить в CSV", "filename": "feeder_data.csv", "filenameType": "str",
     "appendNewline": True, "createDir": True, "overwriteFile": "false", "encoding": "utf8", "x": 710, "y": 460, "wires": [[]]})
add({"id": "trg_watchdog", "type": "trigger", "name": "Нет данных 30 с", "op1": "", "op2": "⚠ Нет данных от кормушки более 30 секунд",
     "op1type": "nul", "op2type": "str", "duration": "30", "extend": True, "overrideDelay": False, "units": "s",
     "reset": "", "bytopic": "all", "topic": "topic", "outputs": 1, "x": 380, "y": 160, "wires": [["toast"]]})

# =========================================================
# 2. События
# =========================================================
add({"id": "in_event", "type": "mqtt in", "name": "event (QoS 1)", "topic": BASE + "/+/event", "qos": "1",
     "datatype": "json", "broker": BROKER, "nl": False, "rap": True, "rh": 0, "inputs": 0, "x": 130, "y": 560,
     "wires": [["fn_events"]]})

EVENTS = r"""// События: статистика за день, журнал, оповещения
const e = msg.payload;
const now = new Date();
const today = now.toISOString().slice(0, 10);
if (flow.get('statDay') !== today) {
    flow.set('statDay', today);
    flow.set('feedCount', 0);
    flow.set('bySource', { schedule: 0, button: 0, remote: 0 });
}
let feedCount = flow.get('feedCount') || 0;
const bySource = flow.get('bySource') || { schedule: 0, button: 0, remote: 0 };
if (e.type === 'feed') {
    feedCount++;
    bySource[e.reason] = (bySource[e.reason] || 0) + 1;
}
flow.set('feedCount', feedCount);
flow.set('bySource', bySource);

const names = {
    feed: 'Кормление', feed_rejected: 'Отклонено', low_food: 'Мало корма', low_water: 'Мало воды',
    sensor_fault: 'Датчик корма', schedule: 'Расписание', portion: 'Порция', cmd_rejected: 'Команда отклонена',
    feed_empty: 'Корм не высыпался'
};
const sources = { schedule: 'по расписанию', button: 'кнопка', remote: 'с дашборда' };
let detail = e.reason;
if (e.type === 'feed') {
    detail = (sources[e.reason] || e.reason) + ', корм ' + e.before + '% → ' + e.after + '%';
}
if (e.type === 'feed_rejected') {
    const why = { too_soon: 'слишком часто', daily_limit: 'дневной лимит', busy: 'уже кормит', bad_portions: 'неверная порция' };
    detail = why[e.reason] || e.reason;
}
const log = flow.get('eventLog') || [];
log.unshift({ time: now.toLocaleTimeString('ru-RU'), type: names[e.type] || e.type, value: e.value, detail: detail });
while (log.length > 10) {
    log.pop();
}
flow.set('eventLog', log);

let alert = null;
if (e.type === 'low_food' && e.value === 1) {
    alert = { payload: '⚠ Мало корма! Пора досыпать.' };
}
if (e.type === 'low_water' && e.value === 1) {
    alert = { payload: '⚠ Мало воды в поилке!' };
}
if (e.type === 'sensor_fault' && e.value === 1) {
    alert = { payload: '⚠ Датчик уровня корма не отвечает' };
}
if (e.type === 'feed_rejected') {
    alert = { payload: 'Кормление отклонено: ' + detail };
}
if (e.type === 'feed_empty') {
    alert = { payload: '⚠ Корм не высыпался — контейнер пуст или заслонка застряла' };
}
if (e.type === 'cmd_rejected') {
    alert = { payload: '⚠ Кормушка отклонила неверную команду' };
}

const csv = [now.toISOString(), e.dev, e.type, e.value, e.reason, e.before === undefined ? '' : e.before, e.after === undefined ? '' : e.after].join(',');
const srcText = 'расписание ' + (bySource.schedule || 0) + ' · кнопка ' + (bySource.button || 0) + ' · дашборд ' + (bySource.remote || 0);
return [
    { payload: feedCount },
    { payload: srcText },
    { payload: log },
    alert,
    { payload: csv }
];
"""
func("fn_events", "Статистика и журнал", EVENTS, 5,
     [["t_feeds"], ["t_sources"], ["tpl_log"], ["toast"], ["file_events"]], 380, 560)
ui_text("t_feeds", G_STAT, 2, "Кормлений сегодня", 690, 520)
ui_text("t_sources", G_STAT, 3, "Источник", 690, 560)

LOG_TPL = """<table style="width:100%;font-size:13px">
  <tr><th align="left">Время</th><th align="left">Событие</th><th align="left">Знач.</th><th align="left">Подробно</th></tr>
  <tr ng-repeat="r in msg.payload">
    <td>{{r.time}}</td><td>{{r.type}}</td><td>{{r.value}}</td><td>{{r.detail}}</td>
  </tr>
</table>"""
add({"id": "tpl_log", "type": "ui_template", "group": G_LOG, "name": "Таблица событий", "order": 1, "width": 0, "height": 0,
     "format": LOG_TPL, "storeOutMessages": True, "fwdInMessages": True, "resendOnRefresh": True, "templateScope": "local",
     "className": "", "x": 700, "y": 600, "wires": [[]]})
add({"id": "file_events", "type": "file", "name": "События в CSV", "filename": "feeder_events.csv", "filenameType": "str",
     "appendNewline": True, "createDir": True, "overwriteFile": "false", "encoding": "utf8", "x": 700, "y": 640, "wires": [[]]})

# =========================================================
# 3. Статус (Last Will)
# =========================================================
add({"id": "in_status", "type": "mqtt in", "name": "status (retained, LWT)", "topic": BASE + "/+/status", "qos": "1",
     "datatype": "utf8", "broker": BROKER, "nl": False, "rap": True, "rh": 0, "inputs": 0, "x": 150, "y": 720,
     "wires": [["fn_status"]]})
STATUS = r"""const online = msg.payload === 'online';
const text = online ? '🟢 в сети' : '🔴 НЕ В СЕТИ';
const alert = online ? null : { payload: '⚠ Кормушка отключилась (сработал Last Will)' };
return [{ payload: text }, alert];
"""
func("fn_status", "Статус устройства", STATUS, 2, [["t_status"], ["toast"]], 380, 720)
ui_text("t_status", G_FEED, 4, "Кормушка", 690, 700)
add({"id": "toast", "type": "ui_toast", "position": "top right", "displayTime": "6", "highlight": "#d62728",
     "sendall": True, "outputs": 0, "ok": "OK", "cancel": "", "raw": False, "className": "", "topic": "Кормушка",
     "name": "Всплывающее оповещение", "x": 720, "y": 760, "wires": []})

# =========================================================
# 4. Команды: дашборд -> ESP32
# =========================================================
add({"id": "b_feed1", "type": "ui_button", "name": "Покормить 1", "group": G_FEED, "order": 5, "width": 3, "height": 1,
     "passthru": False, "label": "Покормить (1)", "tooltip": "", "color": "#ffffff", "bgcolor": "#2ca02c", "className": "",
     "icon": "", "payload": json.dumps({"feed": 1}), "payloadType": "json", "topic": "", "topicType": "str",
     "x": 130, "y": 820, "wires": [["out_cmd"]]})
add({"id": "b_feed2", "type": "ui_button", "name": "Покормить 2", "group": G_FEED, "order": 6, "width": 3, "height": 1,
     "passthru": False, "label": "Покормить (2)", "tooltip": "", "color": "#ffffff", "bgcolor": "#1f77b4", "className": "",
     "icon": "", "payload": json.dumps({"feed": 2}), "payloadType": "json", "topic": "", "topicType": "str",
     "x": 130, "y": 860, "wires": [["out_cmd"]]})
add({"id": "sl_portion", "type": "ui_slider", "name": "Порция по расписанию", "label": "Порций за раз",
     "tooltip": "", "group": G_FEED, "order": 7, "width": 0, "height": 0, "passthru": False, "outs": "end", "topic": "",
     "topicType": "str", "min": "1", "max": "3", "step": "1", "className": "", "x": 150, "y": 900, "wires": [["fn_portion"]]})
PORTION = r"""const p = Math.round(Number(msg.payload));
if (isNaN(p) || p < 1 || p > 3) {
    return null;
}
return { payload: { portion: p } };
"""
func("fn_portion", "В команду portion", PORTION, 1, [["out_cmd"]], 380, 900)
add({"id": "in_sched", "type": "ui_text_input", "name": "Новое расписание", "label": "Новое расписание (напр. 08:00, 13:00, 19:00)",
     "tooltip": "", "group": G_FEED, "order": 8, "width": 0, "height": 0, "passthru": False, "mode": "text", "delay": "0",
     "topic": "", "sendOnBlur": False, "className": "", "topicType": "str", "x": 140, "y": 940, "wires": [["fn_sched"]]})
SCHED = r"""// "08:00, 13:00" -> {"schedule":["08:00","13:00"]} с проверкой
const text = String(msg.payload || '').trim();
const parts = text === '' ? [] : text.split(/[ ,;]+/).filter(s => s.length > 0);
const ok = /^([01][0-9]|2[0-3]):[0-5][0-9]$/;
if (parts.length > 4 || !parts.every(p => ok.test(p))) {
    return [null, { payload: 'Неверный формат. Пример: 08:00, 13:00, 19:00 (до 4 времён)' }];
}
return [{ payload: { schedule: parts } }, null];
"""
func("fn_sched", "Проверка расписания", SCHED, 2, [["out_cmd"], ["toast"]], 380, 940)
add({"id": "out_cmd", "type": "mqtt out", "name": "cmd (QoS 1)", "topic": BASE + "/01/cmd", "qos": "1",
     "retain": "false", "respTopic": "", "contentType": "", "userProps": "", "correl": "", "expiry": "", "broker": BROKER,
     "x": 620, "y": 880, "wires": []})

out = "flows_local_test.json" if LOCAL_TEST else "flows_smart_feeder.json"
with open(out, "w", encoding="utf-8") as f:
    json.dump(nodes, f, ensure_ascii=False, indent=2)
print("written", out, len(nodes), "nodes")
