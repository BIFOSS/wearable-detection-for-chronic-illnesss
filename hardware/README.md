# Hardware: schematics, parts and band design

## Prototype boards

| Build | Board | Use |
|---|---|---|
| **Recommended** | ESP32 DevKit V1 | 520 KB RAM (2,000-reading queue), Wi-Fi, 3 hardware serial ports. Sketch: [`../firmware/nammanaadi_esp32/`](../firmware/nammanaadi_esp32/nammanaadi_esp32.ino) |
| Alternative | Arduino Uno R3 | Original breadboard build. Sketch: [`../firmware/nammanaadi/`](../firmware/nammanaadi/nammanaadi.ino) |

**Simulation:** [BenchTwin](https://benchtwin.com) uses a lean 8-part ESP32 bench and its own sketch ([`../firmware/nammanaadi_sim/`](../firmware/nammanaadi_sim/nammanaadi_sim.ino)). Its parts are the GY-87, NEO-6M, DS18B20, button, buzzer, and two 10 kΩ knobs standing in for pulse and SpO2. Wiring: [guide §5](../docs/00-BENCHTWIN-BUILD-GUIDE.md#5-build-it-in-benchtwin-step-by-step). The SIM800L, battery, motor driver and OLED are on the real band only.

## Parts (≈ ₹2,500, Indian hobby-market prices, Nov 2026)

| Part | Job | ≈ ₹ |
|---|---|---|
| ESP32 DevKit V1 (or Arduino Uno R3) | Runs the firmware | 450 |
| GY-87 10-DOF (MPU-6050 + HMC5883L + BMP180) | Fall detection, steps, compass heading | 450 |
| NEO-6M GPS + antenna | Location and IST time | 350 |
| SIM800L GSM + antenna, 2G SIM (Airtel / Vi / BSNL) | SMS, calls, uploads | 300 |
| MAX30102 | Pulse and SpO2 (real build) | 200 |
| DS18B20 module | Skin temperature | 80 |
| 0.96" SSD1306 OLED | Readings on the band | 200 |
| Active buzzer, coin vibration motor, NPN + diode | Alarm and haptics | 70 |
| Push button | SOS / "I am OK" | 5 |
| 18650 cell + holder + TP4056 (with protection) + 1000 µF | Power for SIM800L | 230 |
| Breadboard + jumpers + resistors | Assembly | 160 |

## Wiring

### ESP32 DevKit V1
| ESP32 pin | Connects to |
|---|---|
| 21 / 22 | I2C SDA / SCL: GY-87, OLED, MAX30102 |
| 16 | GPS TX (Serial2 RX) |
| 17 | GPS RX (optional) |
| 26 | SIM800L TXD (Serial1 RX) |
| 27 | SIM800L RXD via 1 k / 2 k divider (Serial1 TX) |
| 4 | SOS button to GND |
| 15 | DS18B20 data (4.7 k pull-up) |
| 25 | Active buzzer |
| 33 | Vibration motor via NPN + 1 k |
| 2 | On-board LED |
| 34 / 35 | Pulse / SpO2 knobs (BenchTwin only) |
| 36 | Battery via 100 k / 100 k divider |

### Arduino Uno
| Uno pin | Connects to |
|---|---|
| A4 / A5 | I2C SDA / SCL |
| D8 | GPS TX (AltSoftSerial RX) |
| D6 | SIM800L TXD |
| D7 | SIM800L RXD via 10 k / 20 k divider |
| D2 | SOS button to GND |
| D3 | DS18B20 data |
| D4 | Buzzer |
| D5 | Vibration motor via NPN + 1 k |
| A0 / A1 | Pulse / SpO2 knobs (BenchTwin only) |
| A2 | Battery via 100 k / 100 k divider |

**Power:** SIM800L takes 3.4–4.4 V and 2 A bursts. Feed it from the 18650 with the 1000 µF capacitor close to its pins. Never connect it to 5 V. All grounds join.

Step-by-step BenchTwin wiring: [`../docs/00-BENCHTWIN-BUILD-GUIDE.md` §5](../docs/00-BENCHTWIN-BUILD-GUIDE.md#5-build-it-in-benchtwin-step-by-step).

## Schematic export (for the pitch deck)
In BenchTwin, open the project and use its exports: KiCad netlist and board, parts list, and the project report (PDF). Put the exported files in this folder as `schematic-esp32.pdf` and `parts-list.csv`.

## Final band design
- Screenless band concept: [`watch-design.svg`](watch-design.svg) and [`../docs/03-WATCH-DESIGN.md`](../docs/03-WATCH-DESIGN.md)
- Chips, models and costs: [`../docs/02-FINAL-PRODUCT.md`](../docs/02-FINAL-PRODUCT.md)
- eSIM vs SIM: [`../docs/04-SIM-ESIM.md`](../docs/04-SIM-ESIM.md)
