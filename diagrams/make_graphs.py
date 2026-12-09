import subprocess
import os
import sys

OUT = os.path.dirname(os.path.abspath(__file__))
SCALE = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0
PREFIX = "slide_" if SCALE > 1 else "fig_"
FONT = 'fontname="DejaVu Sans"'


def fs(n):
    return int(n * SCALE)


def render(name, dot):
    path = os.path.join(OUT, name + ".dot")
    with open(path, "w", encoding="utf-8") as f:
        f.write(dot)
    subprocess.run(["dot", "-Tpng", "-Gdpi=200", path, "-o", os.path.join(OUT, PREFIX + name + ".png")], check=True)
    os.remove(path)


# 1. Поток данных
render("dataflow", f"""
digraph G {{
  rankdir=LR; nodesep=0.45; ranksep=0.45;
  node [shape=box, style="rounded,filled", fillcolor="#ffffff", {FONT}, fontsize={fs(11)}];
  edge [{FONT}, fontsize={fs(9)}];
  us [label="HC-SR04\\n(уровень корма)", fillcolor="#fdeeee"];
  ws [label="Датчик воды\\n(аналог)", fillcolor="#fdeeee"];
  btn [label="Кнопка", fillcolor="#fdeeee"];
  esp [label="ESP32\\nedge-логика,\\nрасписание", fillcolor="#eefaf0"];
  servo [label="Сервопривод\\n(заслонка)", fillcolor="#fdeeee"];
  ap  [label="Точка\\nдоступа Wi-Fi", fillcolor="#fff6e5"];
  br  [label="Брокер MQTT\\nHiveMQ Cloud\\n:8883 TLS", fillcolor="#eefaf0"];
  nr  [label="Node-RED\\n(подписчик)", fillcolor="#eefaf0"];
  db  [label="Дашборд\\n(браузер)", fillcolor="#eaf3ff"];
  csv [label="CSV\\nистория", shape=cylinder, fillcolor="#f5f5f5"];
  ntp [label="NTP-сервер\\n(точное время)", fillcolor="#f5f5f5"];

  us -> esp [label="GPIO18/19\\nимпульс"];
  ws -> esp [label="GPIO34\\nАЦП"];
  btn -> esp [label="GPIO27"];
  esp -> servo [label="GPIO13\\nШИМ"];
  esp -> ap [label="Wi-Fi\\nJSON"];
  ap -> br [label="TCP/TLS\\ndata QoS0\\nevent QoS1"];
  ntp -> ap [style=dotted, label="UDP 123"];
  br -> nr [label="subscribe"];
  nr -> db [label="WebSocket"];
  nr -> csv;
  db -> nr [style=dashed, color="#1f77b4", label="кнопка /\\nрасписание"];
  nr -> br [style=dashed, color="#1f77b4", label="cmd QoS1"];
  br -> esp [style=dashed, color="#1f77b4", label="cmd"];
}}
""")

# 2. Блок-схема основной программы
render("flowchart", f"""
digraph G {{
  rankdir=TB; nodesep=0.3; ranksep=0.28;
  node [{FONT}, fontsize={fs(11)}, style=filled, fillcolor="#ffffff"];
  edge [{FONT}, fontsize={fs(10)}];
  start [label="setup(): пины, АЦП 12 бит, серво закрыто,\\nLCD, расписание из памяти (NVS),\\nWi-Fi, NTP, MQTT + TLS", shape=box, style="rounded,filled", fillcolor="#eaf3ff"];
  net [label="Связь есть?", shape=diamond];
  rec [label="Переподключение\\n(Wi-Fi 10 с / MQTT 5 с),\\nLast Will, подписка cmd,\\nдосылка буфера", shape=box];
  cmd [label="Команды из MQTT\\n(feed / portion / schedule)\\nс проверкой", shape=box];
  btn [label="Кнопка нажата?\\n(антидребезг 50 мс)", shape=diamond];
  sch [label="Наступило время\\nпо расписанию?", shape=diamond];
  req [label="Запрос кормления", shape=box, fillcolor="#fff6e5"];
  chk [label="Прошло ≥ 60 с\\nИ сегодня ≤ 10 порций?", shape=diamond];
  rej [label="Отклонить:\\nсобытие feed_rejected", shape=box, fillcolor="#fdeeee"];
  feed [label="Автомат кормления:\\nсигнал 1,5 с → заслонка открыта\\n0,7 с × порции → закрыть →\\nждать 1,5 с → замер → событие feed", shape=box, fillcolor="#eefaf0"];
  sens [label="Замеры: HC-SR04 раз в 0,5 с (медиана 5),\\nвода раз в 2 с (питание только на замер)", shape=box];
  alarm [label="Корм / вода < 20%?\\n(норма снова > 30%)", shape=diamond];
  al [label="Событие low_food / low_water,\\nсветодиод ВКЛ", shape=box, fillcolor="#fdeeee"];
  pub [label="Раз в 10 с: телеметрия JSON, QoS 0\\nРаз в 0,5 с: обновить LCD", shape=box];

  start -> net;
  net -> rec [label="нет"];
  net -> cmd [label="да"];
  rec -> cmd;
  cmd -> btn;
  btn -> req [label="да"];
  btn -> sch [label="нет"];
  sch -> req [label="да"];
  sch -> sens [label="нет"];
  req -> chk;
  chk -> feed [label="да"];
  chk -> rej [label="нет"];
  feed -> sens;
  rej -> sens;
  sens -> alarm;
  alarm -> al [label="да"];
  alarm -> pub [label="нет"];
  al -> pub;
  pub -> net [label="следующий loop()", style=dashed, constraint=false];
}}
""")

# 3. Диаграмма состояний кормления
render("states", f"""
digraph G {{
  rankdir=LR; nodesep=0.6; ranksep=0.9;
  node [{FONT}, fontsize={fs(12)}, shape=box, style="rounded,filled"];
  edge [{FONT}, fontsize={fs(10)}];
  init [shape=point, width=0.15];
  IDLE [label="ОЖИДАНИЕ\\nзаслонка закрыта", fillcolor="#f5f5f5"];
  BEEP [label="СИГНАЛ\\nпищалка зовёт\\nпитомца 1,5 с", fillcolor="#fff3b0"];
  OPEN [label="ВЫДАЧА\\nзаслонка 90°\\n0,7 с × порции", fillcolor="#d9f2d9"];
  SETTLE [label="ПРОВЕРКА\\nзаслонка 0°, ждём 1,5 с,\\nзамер уровня", fillcolor="#eaf3ff"];
  init -> IDLE [label="старт"];
  IDLE -> BEEP [label="кнопка / расписание / cmd feed\\n(прошло ≥ 60 с, лимит не превышен)"];
  IDLE -> IDLE [label="иначе: feed_rejected"];
  BEEP -> OPEN [label="1,5 с"];
  OPEN -> SETTLE [label="время порции"];
  SETTLE -> IDLE [label="событие feed\\n(до / после, %)"];
}}
""")
print("ok")
