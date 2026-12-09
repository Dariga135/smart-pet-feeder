"""Монтажная схема умной кормушки (вид сверху, макетная плата)."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle, Circle, Polygon

plt.rcParams["font.family"] = "DejaVu Sans"
fig, ax = plt.subplots(figsize=(17, 12))
ax.set_xlim(-0.6, 17.2)
ax.set_ylim(-1.2, 11.6)
ax.set_aspect("equal")
ax.axis("off")

C5V = "#d62728"
CGND = "#1f3b99"
CSIG = {"water_s": "#17becf", "water_p": "#ff7f0e", "btn": "#1f77b4", "servo": "#b8860b", "buzz": "#e377c2",
        "scl": "#8c564b", "sda": "#9467bd", "trig": "#2ca02c", "echo": "#2ca02c", "led": "#555555"}

# ---------- шины питания: левая и правая вертикальные + нижние ----------
L_GND, L_5V = 0.7, 0.3
R_GND, R_5V = 15.6, 16.0
B_GND, B_5V = 0.7, 0.3
TOP = 10.9
ax.add_patch(Rectangle((-0.1, -0.1), 16.5, 1.1, fc="#f4f1e8", ec="#c9c2ad", zorder=0))
ax.add_patch(Rectangle((-0.1, -0.1), 1.1, TOP + 0.2, fc="#f4f1e8", ec="#c9c2ad", zorder=0))
ax.add_patch(Rectangle((15.3, -0.1), 1.1, TOP + 0.2, fc="#f4f1e8", ec="#c9c2ad", zorder=0))
for pts, c in [([(L_GND, TOP), (L_GND, B_GND), (R_GND, B_GND), (R_GND, TOP)], CGND),
               ([(L_5V, TOP), (L_5V, B_5V), (R_5V, B_5V), (R_5V, TOP)], C5V)]:
    ax.plot([p[0] for p in pts], [p[1] for p in pts], color=c, lw=4, solid_joinstyle="round", zorder=1)
ax.text(0.5, TOP + 0.35, "GND  +5 В", ha="center", fontsize=10, fontweight="bold", color="#444444")
ax.text(15.8, TOP + 0.35, "GND  +5 В", ha="center", fontsize=10, fontweight="bold", color="#444444")
ax.text(8.0, -0.6, "Шины питания макетной платы: синяя — GND, красная — +5 В (от VIN)", ha="center", fontsize=10, color="#666666")


def wire(points, color, lw=3.0, dot_end=True):
    ax.plot([p[0] for p in points], [p[1] for p in points], color=color, lw=lw,
            solid_capstyle="round", solid_joinstyle="round", zorder=3)
    if dot_end:
        ax.add_patch(Circle(points[-1], 0.09, color=color, zorder=4))


def resistor(x1, y1, x2, y2, bands, label, lpos):
    ax.plot([x1, x2], [y1, y2], color="#888888", lw=2, zorder=2)
    mx = (x1 + x2) / 2
    my = (y1 + y2) / 2
    vertical = abs(x1 - x2) < 0.01
    if vertical:
        ax.add_patch(FancyBboxPatch((mx - 0.17, my - 0.4), 0.34, 0.8, boxstyle="round,pad=0.02,rounding_size=0.12",
                                    fc="#e8d3a8", ec="#a08a5c", zorder=5))
        for i, b in enumerate(bands):
            ax.add_patch(Rectangle((mx - 0.17, my + 0.25 - i * 0.17), 0.34, 0.08, color=b, zorder=6))
    else:
        ax.add_patch(FancyBboxPatch((mx - 0.4, my - 0.17), 0.8, 0.34, boxstyle="round,pad=0.02,rounding_size=0.12",
                                    fc="#e8d3a8", ec="#a08a5c", zorder=5))
        for i, b in enumerate(bands):
            ax.add_patch(Rectangle((mx - 0.28 + i * 0.17, my - 0.17), 0.08, 0.34, color=b, zorder=6))
    ax.text(lpos[0], lpos[1], label, fontsize=9.5, ha="center", va="center", zorder=6)


BR = "#6b3e1f"
RD = "#d62728"
BK = "black"
GD = "#d4af37"

# ---------- ESP32 DevKit V1 ----------
BX1, BX2, BY1, BY2 = 6.2, 8.8, 1.2, 10.7
ax.add_patch(FancyBboxPatch((BX1, BY1), BX2 - BX1, BY2 - BY1, boxstyle="round,pad=0.02,rounding_size=0.15",
                            fc="#1f2a36", ec="#0d1117", lw=2, zorder=2))
ax.add_patch(Rectangle((6.9, 9.6), 1.2, 0.9, fc="#c0c0c0", ec="#888888", zorder=3))
ax.text(7.5, 10.05, "ESP-WROOM-32", fontsize=7, ha="center", va="center", zorder=4)
ax.add_patch(Rectangle((7.15, 1.0), 0.7, 0.45, fc="#b0b0b0", ec="#666666", zorder=3))
ax.text(7.5, 1.6, "USB", fontsize=8, ha="center", color="white", zorder=4)
ax.text(7.5, 5.6, "ESP32\nDevKit V1", fontsize=12, ha="center", va="center", color="white", fontweight="bold", zorder=4)
left = ["EN", "VP", "VN", "D34", "D35", "D32", "D33", "D25", "D26", "D27", "D14", "D12", "D13", "GND", "VIN"]
right = ["D23", "D22", "TX0", "RX0", "D21", "D19", "D18", "D5", "TX2", "RX2", "D4", "D2", "D15", "GND", "3V3"]
P = {}
for i, n in enumerate(left):
    y = 10.0 - 0.6 * i
    P["L" + n] = (BX1, y)
    ax.add_patch(Circle((BX1 + 0.15, y), 0.08, color=GD, zorder=4))
    ax.text(BX1 + 0.32, y, n, fontsize=8, color="white", va="center", zorder=4)
for i, n in enumerate(right):
    y = 10.0 - 0.6 * i
    P["R" + n] = (BX2, y)
    ax.add_patch(Circle((BX2 - 0.15, y), 0.08, color=GD, zorder=4))
    ax.text(BX2 - 0.32, y, n, fontsize=8, color="white", va="center", ha="right", zorder=4)

wire([P["LVIN"], (5.6, 1.6), (5.6, B_5V)], C5V)
wire([P["LGND"], (5.1, 2.2), (5.1, B_GND)], CGND)
wire([P["RGND"], (9.9, 2.2), (9.9, B_GND)], CGND)

# ---------- (1) датчик уровня воды: D34 (сигнал), D25 (питание) ----------
ax.add_patch(FancyBboxPatch((1.5, 7.4), 1.5, 2.9, boxstyle="round,pad=0.02,rounding_size=0.08", fc="#c62828", ec="#7f1a1a", lw=1.5, zorder=4))
for k in range(5):
    xx = 1.7 + k * 0.25
    ax.plot([xx, xx], [8.4, 10.1], color="#e6c07b", lw=2.2, zorder=5)
ax.text(2.25, 7.75, "датчик\nводы", fontsize=8.5, color="white", ha="center", va="center", zorder=6)
ax.text(2.25, 10.55, "Датчик уровня воды", fontsize=10, ha="center")
for name, y in [("S", 8.2), ("+", 7.7)]:
    ax.add_patch(Circle((3.0, y), 0.07, color=GD, zorder=6))
    ax.text(3.12, y + 0.16, name, fontsize=8, zorder=6)
ax.add_patch(Circle((1.8, 7.4), 0.07, color=GD, zorder=6))
ax.text(1.95, 7.2, "−", fontsize=10, zorder=6)
wire([(3.0, 8.2), P["LD34"]], CSIG["water_s"])
wire([(3.0, 7.7), (4.5, 7.7), (4.5, 5.8), P["LD25"]], CSIG["water_p"])
wire([(1.8, 7.4), (1.8, 7.1), (L_GND, 7.1)], CGND)
ax.text(5.3, 8.35, "S → D34 (АЦП)", fontsize=9, color=CSIG["water_s"], ha="center")
ax.text(5.3, 5.95, "+ ← D25", fontsize=9, color=CSIG["water_p"], ha="center")

# ---------- (2) кнопка: D27 ----------
ax.add_patch(Rectangle((3.0, 4.35), 0.8, 0.5, fc="#333333", ec="black", zorder=5))
ax.add_patch(Circle((3.4, 4.6), 0.17, fc="#e53935", ec="#7f1a1a", zorder=6))
ax.text(3.4, 5.05, "Кнопка", fontsize=10, ha="center")
wire([(3.8, 4.6), P["LD27"]], CSIG["btn"])
wire([(3.0, 4.6), (L_GND, 4.6)], CGND)
ax.text(5.0, 4.75, "D27", fontsize=9, color=CSIG["btn"], ha="center")

# ---------- (3) сервопривод SG90: D13 ----------
ax.add_patch(FancyBboxPatch((1.6, 2.4), 1.6, 0.9, boxstyle="round,pad=0.02,rounding_size=0.06", fc="#1565c0", ec="#0d3c75", lw=1.5, zorder=4))
ax.add_patch(Circle((2.1, 3.3), 0.2, fc="white", ec="#888888", zorder=5))
ax.plot([2.1, 2.9], [3.3, 3.55], color="white", lw=5, solid_capstyle="round", zorder=6)
ax.text(2.4, 2.75, "SG90", fontsize=9, color="white", ha="center", zorder=6)
ax.text(2.4, 3.85, "Сервопривод (заслонка)", fontsize=10, ha="center")
for name, y, c in [("SIG", 3.0, "#ff9800"), ("+", 2.75, C5V), ("−", 2.5, "#6b3e1f")]:
    ax.add_patch(Circle((3.2, y), 0.06, color=c, zorder=6))
wire([(3.2, 3.0), (4.0, 3.0), (4.0, 2.8), P["LD13"]], CSIG["servo"])
wire([(3.2, 2.75), (3.5, 2.75), (3.5, 1.9), (L_5V, 1.9)], C5V)
wire([(3.2, 2.5), (3.35, 2.5), (3.35, 2.1), (L_GND, 2.1)], CGND)
ax.text(5.0, 3.15, "D13 (ШИМ)", fontsize=9, color=CSIG["servo"], ha="center")
# конденсатор 470 мкФ между шинами
ax.add_patch(Rectangle((0.32, 1.2), 0.36, 0.55, fc="#263238", ec="black", zorder=6))
ax.text(1.1, 1.45, "C1 470 мкФ", fontsize=8.5, va="center", zorder=6)

# ---------- (4) пищалка: D23 ----------
ax.add_patch(Circle((10.3, 10.0), 0.32, fc="#222222", ec="black", zorder=5))
ax.add_patch(Circle((10.3, 10.0), 0.08, fc="#777777", zorder=6))
ax.text(10.3, 10.55, "Пищалка", fontsize=10, ha="center")
wire([P["RD23"], (9.98, 10.0)], CSIG["buzz"], dot_end=False)
wire([(10.62, 10.0), (11.0, 10.0), (11.0, 10.3), (R_GND, 10.3)], CGND)

# ---------- (5) LCD 1602 I2C: D22 SCL, D21 SDA ----------
ax.add_patch(FancyBboxPatch((11.5, 7.6), 3.4, 2.2, boxstyle="round,pad=0.02,rounding_size=0.08", fc="#1565c0", ec="#0d3c75", lw=1.5, zorder=4))
ax.add_patch(Rectangle((11.95, 8.05), 2.8, 1.3, fc="#9ccc65", ec="#33691e", zorder=5))
ax.text(13.35, 8.95, "Food 62% Wat 50%", fontsize=8.5, family="DejaVu Sans Mono", ha="center", zorder=6)
ax.text(13.35, 8.45, "Nxt 19:00  1 W+", fontsize=8.5, family="DejaVu Sans Mono", ha="center", zorder=6)
ax.text(13.2, 9.95, "LCD 1602 + I²C", fontsize=10, ha="center")
for name, y in [("SCL", 9.4), ("SDA", 8.8), ("VCC", 8.2), ("GND", 7.9)]:
    ax.add_patch(Circle((11.5, y), 0.07, color=GD, zorder=6))
    ax.text(11.62, y, name, fontsize=7.5, color="white", va="center", zorder=6)
wire([P["RD22"], (11.5, 9.4)], CSIG["scl"])
wire([P["RD21"], (10.6, 7.6), (10.6, 8.8), (11.5, 8.8)], CSIG["sda"])
wire([(11.5, 8.2), (11.0, 8.2), (11.0, 7.3), (R_5V, 7.3)], C5V)
wire([(11.5, 7.9), (11.3, 7.9), (11.3, 7.45), (R_GND, 7.45)], CGND)
ax.text(10.0, 9.55, "SCL", fontsize=9, color=CSIG["scl"], ha="center")
ax.text(9.7, 7.75, "SDA", fontsize=9, color=CSIG["sda"], ha="center")

# ---------- (6) HC-SR04: D19 TRIG, D18 ECHO через делитель ----------
ax.add_patch(FancyBboxPatch((12.0, 4.0), 2.6, 2.0, boxstyle="round,pad=0.02,rounding_size=0.06", fc="#1e88e5", ec="#0d47a1", lw=1.5, zorder=4))
for cx in (12.75, 13.85):
    ax.add_patch(Circle((cx, 5.0), 0.45, fc="#cfd8dc", ec="#607d8b", lw=2, zorder=5))
    ax.add_patch(Circle((cx, 5.0), 0.25, fc="#90a4ae", zorder=6))
ax.text(13.3, 6.25, "HC-SR04 (над контейнером)", fontsize=10, ha="center")
for name, y in [("VCC", 5.6), ("TRIG", 5.2), ("ECHO", 4.8), ("GND", 4.4)]:
    ax.add_patch(Circle((12.0, y), 0.07, color=GD, zorder=6))
    ax.text(11.95, y + 0.13, name, fontsize=7, ha="right", zorder=6)
wire([P["RD19"], (10.9, 7.0), (10.9, 5.2), (12.0, 5.2)], CSIG["trig"])
wire([(12.0, 5.6), (11.8, 5.6), (11.8, 6.6), (14.9, 6.6), (14.9, 7.15), (R_5V, 7.15)], C5V)
wire([(12.0, 4.4), (11.85, 4.4), (11.85, 3.7), (R_GND, 3.7)], CGND)
# делитель: ECHO -> R3 1k -> узел -> D18 ; узел -> R4 2k -> GND
resistor(12.0, 4.8, 10.4, 4.8, [BR, BK, RD, GD], "R3 1 кОм", (11.2, 4.35))
ax.add_patch(Circle((10.4, 4.8), 0.1, color="black", zorder=7))
wire([(10.4, 4.8), (10.4, 6.4), P["RD18"]], CSIG["echo"])
resistor(10.4, 4.8, 10.4, 3.7, [BR, BK, RD, GD], "", (0, 0))
ax.text(9.55, 4.05, "R4 2 кОм\n(2 × 1 кОм)", fontsize=9, ha="center")
wire([(10.4, 3.7), (11.85, 3.7)], CGND)
ax.text(10.0, 7.15, "TRIG", fontsize=9, color=CSIG["trig"], ha="center")
ax.text(9.6, 6.55, "ECHO", fontsize=9, color=CSIG["echo"], ha="center")

# ---------- (7) светодиод: D4 ----------
wire([P["RD4"], (9.2, 4.0), (9.2, 2.7), (11.2, 2.7)], CSIG["led"], lw=2.5, dot_end=False)
resistor(11.2, 2.7, 12.6, 2.7, [RD, RD, BR, GD], "R1 220 Ом", (11.9, 3.1))
ax.plot([12.6, 13.0], [2.7, 2.7], color="#888888", lw=2, zorder=2)
ax.add_patch(Circle((13.3, 2.7), 0.3, fc="#ff4d4d", ec="#a00000", lw=1.5, zorder=5))
ax.text(13.3, 3.2, "LED", fontsize=10, ha="center")
ax.text(12.95, 2.25, "+", fontsize=10, ha="center", color="#a00000")
ax.text(13.65, 2.25, "–", fontsize=11, ha="center", color="#a00000")
wire([(13.6, 2.7), (R_GND, 2.7)], CGND)

ax.text(8.0, 11.35, "Монтажная схема: умная кормушка (ESP32)", ha="center", fontsize=14, fontweight="bold")
plt.savefig("fig_wiring.png", dpi=170, bbox_inches="tight", facecolor="white")
print("ok")
