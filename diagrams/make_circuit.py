"""Принципиальная схема умной кормушки (net labels). python make_circuit.py [slide]"""
import sys
import schemdraw
import schemdraw.elements as elm

SLIDE = "slide" in sys.argv
F = 1.35 if SLIDE else 1.0
OUT = "slide_circuit.png" if SLIDE else "fig_circuit.png"

schemdraw.config(font="DejaVu Sans", fontsize=int(14 * F))

RED = "#d62728"
GREEN = "#2ca02c"
BLUE = "#1f77b4"
PURP = "#9467bd"
BROWN = "#8c564b"
ORANGE = "#ff7f0e"
TEAL = "#17becf"
PINK = "#e377c2"


def net(d, start, direction, length, name, color="black"):
    line = elm.Line().at(start).color(color)
    line = line.left(length) if direction == "left" else line.right(length)
    d += line
    d += elm.Dot(open=True).color(color).label(name, loc="left" if direction == "left" else "right",
                                               fontsize=int(13 * F), color=color)


def module(d, pins, at, title, width=2.6):
    ic = elm.Ic(pins=[elm.IcPin(name=n, side="left", anchorname=a) for n, a in reversed(pins)],
                pinspacing=0.9, edgepadH=0.4, leadlen=0.4, w=width, lsize=int(13 * F)).label(title, "top", fontsize=int(13 * F))
    d += ic.at(at).theta(0)
    return ic


def title(d, xy, text):
    if not SLIDE:
        d += elm.Label().at(xy).label(text, fontsize=int(14 * F))


with schemdraw.Drawing(file=OUT, dpi=200, show=False) as d:
    d.config(unit=2.0)
    left = [("GND", "GNDL"), ("GPIO13 (ШИМ)", "G13"), ("GPIO27", "G27"), ("GPIO25", "G25"), ("GPIO34 / ADC1", "G34"), ("VIN (5 В)", "VIN")]
    right = [("GND", "GNDR"), ("GPIO4", "G4"), ("GPIO18", "G18"), ("GPIO19", "G19"), ("GPIO21 / SDA", "SDA"),
             ("GPIO22 / SCL", "SCL"), ("GPIO23", "G23")]
    pins = [elm.IcPin(name=n, side="left", anchorname=a) for n, a in left]
    pins += [elm.IcPin(name=n, side="right", anchorname=a) for n, a in right]
    esp = elm.Ic(pins=pins, pinspacing=0.9, edgepadH=0.5, leadlen=0.4, w=6.5, lsize=int(14 * F)).label("ESP32 DevKit V1", "top", fontsize=int(15 * F))
    d += esp.at((0, 0))

    net(d, esp.VIN, "left", 1.2, "+5V", RED)
    net(d, esp.G34, "left", 1.2, "W_SIG", TEAL)
    net(d, esp.G25, "left", 1.2, "W_PWR", ORANGE)
    net(d, esp.G27, "left", 1.2, "BTN", BLUE)
    net(d, esp.G13, "left", 1.2, "SERVO", "#b8860b")
    d += elm.Line().at(esp.GNDL).left(1.2)
    d += elm.Ground()
    net(d, esp.G23, "right", 1.2, "BUZZ", PINK)
    net(d, esp.SCL, "right", 1.2, "SCL", BROWN)
    net(d, esp.SDA, "right", 1.2, "SDA", PURP)
    net(d, esp.G19, "right", 1.2, "TRIG", GREEN)
    net(d, esp.G18, "right", 1.2, "ECHO_3V3", GREEN)
    net(d, esp.G4, "right", 1.2, "LED_CTRL")
    d += elm.Line().at(esp.GNDR).right(1.2)
    d += elm.Ground()

    # ---------- ряд 1 ----------
    y1 = -4.2
    # (а) HC-SR04 + делитель 1 кОм / 2 кОм
    title(d, (-6.0, y1 + 1.2), "(а) Датчик корма HC-SR04 + делитель")
    us = module(d, [("VCC", "VCC"), ("TRIG", "TRIG"), ("ECHO", "ECHO"), ("GND", "GND")], (-3.0, y1 - 3.6), "HC-SR04")
    net(d, us.VCC, "left", 1.0, "+5V", RED)
    net(d, us.TRIG, "left", 1.0, "TRIG", GREEN)
    d += elm.Line().at(us.ECHO).left(0.4)
    d += elm.Resistor().left(2.2).label("R3 1 кОм", loc="top", fontsize=int(12 * F))
    d += elm.Dot()
    node = d.here
    d += elm.Line().left(0.8).color(GREEN)
    d += elm.Dot(open=True).color(GREEN).label("ECHO_3V3", loc="left", fontsize=int(13 * F), color=GREEN)
    d += elm.Resistor().at(node).down(2.2).label("R4 2 кОм\n(2 × 1 кОм)", loc="top", ofst=0.25, fontsize=int(12 * F))
    d += elm.Ground()
    d += elm.Line().at(us.GND).left(0.5)
    d += elm.Ground()

    # (б) датчик уровня воды
    title(d, (3.2, y1 + 1.2), "(б) Датчик уровня воды")
    ws = module(d, [("+", "P"), ("S", "S"), ("−", "M")], (5.5, y1 - 2.6), "Датчик воды", 2.4)
    net(d, ws.P, "left", 1.0, "W_PWR", ORANGE)
    net(d, ws.S, "left", 1.0, "W_SIG", TEAL)
    d += elm.Line().at(ws.M).left(0.6)
    d += elm.Ground()

    # (в) сервопривод + конденсатор
    title(d, (11.2, y1 + 1.2), "(в) Сервопривод SG90")
    sv = module(d, [("SIG", "SIG"), ("VCC", "VCC"), ("GND", "GND")], (13.5, y1 - 2.6), "SG90", 2.2)
    net(d, sv.SIG, "left", 1.0, "SERVO", "#b8860b")
    net(d, sv.VCC, "left", 1.0, "+5V", RED)
    d += elm.Line().at(sv.GND).left(0.6)
    d += elm.Ground()
    d += elm.Dot(open=True).at((15.6, y1 - 4.4)).color(RED).label("+5V", loc="top", color=RED, fontsize=int(13 * F))
    d += elm.Capacitor(polar=True).down(1.4).label("C1 470 мкФ", loc="top", ofst=0.25, fontsize=int(12 * F))
    d += elm.Ground()

    # ---------- ряд 2 ----------
    y2 = -13.2
    # (г) светодиод
    title(d, (-6.5, y2 + 1.2), "(г) Светодиод")
    d += elm.Dot(open=True).at((-6.5, y2)).label("LED_CTRL", loc="top", fontsize=int(13 * F))
    d += elm.Resistor().down(2.2).label("R1 220 Ом", loc="bottom", ofst=0.25, fontsize=int(12 * F))
    d += elm.LED().down(2.0).label("LED", loc="bottom", ofst=0.25, fontsize=int(12 * F))
    d += elm.Ground()

    # (д) кнопка
    title(d, (-1.5, y2 + 1.2), "(д) Кнопка")
    d += elm.Dot(open=True).at((-1.5, y2)).color(BLUE).label("BTN", loc="top", color=BLUE, fontsize=int(13 * F))
    d += elm.Button().down(2.2).label("S1", loc="bottom", ofst=0.25, fontsize=int(12 * F))
    d += elm.Ground()
    if not SLIDE:
        d += elm.Label().at((-1.5, y2 - 4.3)).label("подтяжка к 3,3 В внутри\nESP32 (INPUT_PULLUP)", fontsize=11)

    # (е) пищалка
    title(d, (3.5, y2 + 1.2), "(е) Пищалка")
    d += elm.Dot(open=True).at((3.5, y2)).color(PINK).label("BUZZ", loc="top", color=PINK, fontsize=int(13 * F))
    d += elm.Crystal().down(2.2).label("BZ1 (пьезо)", loc="bottom", ofst=0.25, fontsize=int(12 * F))
    d += elm.Ground()

    # (ж) дисплей
    title(d, (10.5, y2 + 1.2), "(ж) Дисплей I²C")
    lcd = module(d, [("VCC", "VCC"), ("SDA", "SDA"), ("SCL", "SCL"), ("GND", "GND")], (13.0, y2 - 3.1), "LCD 1602 (0x27)", 2.6)
    net(d, lcd.VCC, "left", 1.0, "+5V", RED)
    net(d, lcd.SDA, "left", 1.0, "SDA", PURP)
    net(d, lcd.SCL, "left", 1.0, "SCL", BROWN)
    d += elm.Line().at(lcd.GND).left(0.6)
    d += elm.Ground()

    if not SLIDE:
        d += elm.Label().at((4, y2 - 6.4)).label("Цепи с одинаковыми именами соединены. Все GND — общая земля.", fontsize=12)
print("ok", OUT)
