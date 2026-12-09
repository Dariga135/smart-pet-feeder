import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

plt.rcParams["font.family"] = "DejaVu Sans"
fig, ax = plt.subplots(figsize=(14, 8.6))
ax.set_xlim(0, 13)
ax.set_ylim(0, 8.6)
ax.axis("off")

layers = [
    (6.55, "4. Уровень приложений (Application)", "#eaf3ff", "#1f77b4",
     [("Node-RED Dashboard\nуровни корма и воды,\nкнопки, расписание", 2.2),
      ("Оповещения\n(мало корма / воды,\noffline, ошибка датчика)", 6.5),
      ("LCD 1602 + пищалка\nна кормушке", 10.8)]),
    (4.45, "3. Уровень обработки (Processing)", "#eefaf0", "#2ca02c",
     [("EDGE — ESP32\nрасписание, порции,\nзащита от перекорма", 2.2),
      ("FOG — Node-RED (ноутбук)\nжурнал, статистика,\nконтроль потерь, CSV", 10.8),
      ("CLOUD — HiveMQ Cloud\nброкер MQTT, retained,\nLast Will, TLS + логин", 6.5)]),
    (2.35, "2. Сетевой уровень (Network)", "#fff6e5", "#ff7f0e",
     [("Wi-Fi 802.11 b/g/n, 2,4 ГГц\nтопология «звезда»", 3.3),
      ("MQTT 3.1.1 → TLS → TCP → IP\npublish / subscribe", 9.7)]),
    (0.25, "1. Уровень восприятия (Perception)", "#fdeeee", "#d62728",
     [("HC-SR04 — уровень корма\nцифровой импульс (GPIO18/19)\nДатчик воды → АЦП (GPIO34)", 2.2),
      ("Кнопка «Покормить»\nцифровой вход (GPIO27)", 6.5),
      ("Сервопривод-заслонка\nШИМ (GPIO13)", 10.8)]),
]

for y, title, fill, edge, boxes in layers:
    ax.add_patch(FancyBboxPatch((0.15, y), 12.7, 1.85, boxstyle="round,pad=0.02,rounding_size=0.12",
                                fc=fill, ec=edge, lw=2))
    ax.text(0.35, y + 1.6, title, fontsize=12.5, fontweight="bold", color=edge, va="center")
    for text, cx in boxes:
        w = 3.7 if len(boxes) == 3 else 5.2
        ax.add_patch(FancyBboxPatch((cx - w / 2, y + 0.2), w, 1.15, boxstyle="round,pad=0.02,rounding_size=0.1",
                                    fc="white", ec="#555555", lw=1.2))
        ax.text(cx, y + 0.775, text, ha="center", va="center", fontsize=10.5)


def arrow(x1, y1, x2, y2, color="#333333", style="-|>", ls="-", label=None, lx=0, ly=0):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle=style, color=color, lw=1.8, linestyle=ls, mutation_scale=16))
    if label:
        ax.text((x1 + x2) / 2 + lx, (y1 + y2) / 2 + ly, label, fontsize=9.5, color=color,
                ha="center", va="center", bbox=dict(fc="white", ec="none", pad=1))


# только стрелки внутри слоёв + общая вертикальная стрелка справа
arrow(5.95, 2.95, 7.05, 2.95, color="#ff7f0e")
arrow(4.05, 5.0, 4.65, 5.0, color="#2ca02c")
arrow(8.35, 5.0, 8.95, 5.0, color="#2ca02c")
ax.annotate("", xy=(13.35, 8.3), xytext=(13.35, 0.3),
            arrowprops=dict(arrowstyle="-|>", color="#333333", lw=2.5, mutation_scale=20))
ax.annotate("", xy=(13.75, 0.3), xytext=(13.75, 8.3),
            arrowprops=dict(arrowstyle="-|>", color="#1f77b4", lw=2.5, ls="--", mutation_scale=20))
ax.text(13.2, 4.3, "данные (QoS 0/1)", rotation=90, fontsize=10.5, va="center", ha="center")
ax.text(13.95, 4.3, "команды (QoS 1)", rotation=90, fontsize=10.5, va="center", ha="center", color="#1f77b4")
ax.set_xlim(0, 14.2)
plt.savefig("fig_architecture.png", dpi=200, bbox_inches="tight", facecolor="white")
print("ok")
