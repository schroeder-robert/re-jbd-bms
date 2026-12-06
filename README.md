# re-jbd-bms

Reverse engineering notes on the serial protocol of **JBD smart BMS**
(Jiabaida, also sold as Xiaoxiang, Overkill Solar and inside many LiFePO4
batteries), as used over UART, RS485 and Bluetooth.

JBD has published a protocol description, but it is short, partly machine
translated and silent on many details. This repository puts that description
together with what years of polling a BMS in a camper showed. Corrections and
new findings are very welcome: open an issue or a pull request, ideally with a
capture of the bytes and the BMS model.

## Contents

| Document | What it covers |
| --- | --- |
| [docs/connection.md](docs/connection.md) | UART, RS485 and BLE, serial settings, first test |
| [docs/frames.md](docs/frames.md) | Frame layout, checksum, registers 03/04/05 with all fields, pitfalls |
| [docs/writing.md](docs/writing.md) | MOSFET control (E1), factory mode and parameters (untested here) |
| [docs/open-questions.md](docs/open-questions.md) | What is not understood yet |
| [tools/jbd.py](tools/jbd.py) | Build requests and write frames, decode captures, poll a port |

## Confidence

| Mark | Meaning |
| --- | --- |
| ✅ | Used in a working implementation against a real BMS |
| 🔶 | From the manufacturer's description or other projects, not verified here |
| ❓ | Unknown or a guess |

## Quick reference

9600 baud, 8N1, request / response, 16 bit values big endian.

```
▶  DD A5 03 00 FF FD 77                       read register 03
◀  DD 03 00 <len> <data …> <checksum 2> 77    status 00 = ok
checksum = 0x10000 − sum(bytes from index 2 to the end of the data)
```

| Register | Content |
| --- | --- |
| `03` | Pack voltage, current, capacities, cycles, date, balancing, protections, SOC, MOSFETs, cell and NTC count, temperatures |
| `04` | Cell voltages in mV |
| `05` | Hardware version / model as ASCII |
| `E1` | Write: switch the charge / discharge MOSFET (🔶) |

```bash
python3 tools/jbd.py decode "DD 03 00 1B 17 00 00 00 02 D0 03 E8 00 00 20 78 00 00 00 00 00 00 10 48 03 0F 02 0B 76 0B 82 FB FF 77"
python3 tools/jbd.py poll /dev/ttyUSB0     # needs pyserial
```

## Implementations

- [ha-jbd-bms](https://github.com/schroeder-robert/ha-jbd-bms): Home Assistant
  integration (Python, UART/RS485), see `custom_components/jbd_bms/protocol.py`.
- [vantelligence_connector](https://github.com/schroeder-robert/vantelligence_connector):
  the former MQTT add-on (JavaScript), `src/modules/JBD_BMS.js`.
- For Bluetooth in Home Assistant: [bms_ble](https://github.com/patman15/BMS_BLE-HA).

## Disclaimer

Use at your own risk. A BMS protects a battery that can deliver very high
currents. Read-only access is harmless; writes can switch off the battery or
weaken its protection. JBD is a trademark of its owner; this project is not
affiliated with or endorsed by JBD.
