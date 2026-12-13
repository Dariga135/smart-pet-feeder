# Smart Pet Feeder with Remote Control

Final project for the course **Internet of Things (CSS-4009)**, Narxoz University.
Student: **Dengelbayeva Dariga**, group CSS4009-ENG-6.

The feeder gives food **on a schedule, with a button and from a phone** (Telegram bot or Node-RED dashboard),
watches the **food and water levels**, never overfeeds the pet and sends alerts.

```
Sensors → Arduino Uno (edge logic) → USB → gateway.py on laptop → Wi-Fi → MQTT broker
        → Node-RED dashboard + CSV  and  Telegram bot → commands back → Arduino → servo (food gate)
```

![Architecture](diagrams/en_arch.png)

## Repository structure

| Folder | What is inside |
|---|---|
| `firmware/smart_feeder_uno/` | Arduino Uno firmware (`smart_feeder_uno.ino`) |
| `gateway/` | `gateway.py` – USB serial ↔ MQTT gateway (Python) |
| `telegram_bot/` | `feeder_bot.py` – Telegram bot, `test_bot.py` – tests, `.env.example` – settings template |
| `nodered/` | Node-RED flow `flows_smart_feeder.json` (dashboard, CSV, statistics) |
| `tinkercad/` | Code for the Tinkercad simulation |
| `diagrams/` | Architecture, circuit, flowchart, state diagram, data flow |
| `photos/` | Photo of the prototype, dashboard and gateway log |

## Hardware (all parts from the university IoT lab)

| Arduino pin | Connected to |
|---|---|
| D2 | Push button → GND (internal pull-up) |
| D4 | 220 Ω resistor → red LED → GND |
| D5 | Piezo buzzer |
| D6 | Water sensor “+” (power only during a measurement) |
| D9 | Servo SG90 signal (red 5 V, brown GND) |
| A0 | Water sensor signal S |
| A1 | Potentiometer middle pin (simulates the food level sensor) |
| D3, D7, D8, A2, D11, D12, D13 | 7-segment display segments a–g through resistors, common cathode → GND |

On our board pin D10 was faulty, so segment **d** is on **A2**.
The Tinkercad code still uses D10 for segment d, because in the simulation D10 works.

![Circuit schematic (Tinkercad)](diagrams/schematic_tinkercad.png)

Full schematic (2 sheets): `diagrams/schematic_tinkercad.pdf`.

## How to run

Start in this order:

1. **Firmware.** Open `firmware/smart_feeder_uno/smart_feeder_uno.ino` in the Arduino IDE, board *Arduino Uno*,
   upload. Then **close the Serial Monitor** (the gateway needs the COM port).
2. **Gateway.**
   ```
   cd gateway
   pip install -r requirements.txt
   python gateway.py          # or: python gateway.py COM3
   ```
   You should see that MQTT and the Arduino are connected and a `DATA` line every 10 s
   (log messages of the gateway and the bot are in Russian).
3. **Telegram bot.**
   ```
   cd telegram_bot
   pip install -r requirements.txt
   copy .env.example .env     # then put your BOT_TOKEN and ALLOWED_IDS into .env
   python feeder_bot.py
   ```
   Send `/myid` to the bot to get your Telegram ID for `ALLOWED_IDS`.
4. **Node-RED.** Install `node-red-dashboard` (Manage palette), import `nodered/flows_smart_feeder.json`,
   press *Deploy*, open http://localhost:1880/ui.

## MQTT topics

| Topic | QoS | Content |
|---|---|---|
| `narxoz/iot/feeder/01/data` | 0 | Telemetry every 10 s, e.g. `{"seq":1,"food":45,"water":0,"lowW":1,...}` |
| `narxoz/iot/feeder/01/event` | 1 | Feeding, rejected feeding, low food / water |
| `narxoz/iot/feeder/01/status` | 1, retained | `online` / `offline` (Last Will) |
| `narxoz/iot/feeder/01/cmd` | 1 | Commands: `{"feed":1}`, `{"portion":2}`, `{"schedule":["08:00","19:00"]}` |

## Security

- The bot obeys only Telegram IDs listed in `ALLOWED_IDS`.
- Secrets (`BOT_TOKEN`, MQTT password) are only in `.env`, which is in `.gitignore`.
- Feeding limits (60 s gap, 10 portions per day) are checked on the Arduino itself.
- The public test broker has no encryption. For real use set `USE_TLS=1` and use HiveMQ Cloud (port 8883).

![Dashboard](photos/dashboard.png)
![Prototype](photos/prototype.jpg)
