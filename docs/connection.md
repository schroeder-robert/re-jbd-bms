# Connection

JBD BMS (Jiabaida, sold as Xiaoxiang, Overkill Solar and inside many LiFePO4
batteries) speak the same frame protocol on every interface. Only the
physical layer differs.

The ✅ marks below are about the protocol and serial settings. The wiring
details are 🔶 because it is not recorded which interface the long-running
setup used.

## UART (TTL)

The 4 pin "UART / BT" connector that normally holds the Bluetooth module.

| Signal | Adapter | Mark |
| --- | --- | --- |
| BMS TX | adapter RX | 🔶 |
| BMS RX | adapter TX | 🔶 |
| GND | GND | 🔶 |
| VCC (for the BT module) | leave open | 🔶 |

- **3.3 V TTL** levels. 🔶
- The pin order differs between boards; check the silkscreen or measure
  (GND to the B− side, TX idles high). 🔶
- Remove the Bluetooth module, or the BMS answers both. The protocol has no
  arbitration. 🔶

## RS485

Boards with an RS485 port: A to A, B to B, GND optional. 🔶

- Many USB-RS485 adapters **echo** every byte they send. The request then
  arrives in front of the response. Skip frames whose second byte is `A5`/`5A`
  (requests) instead of treating them as errors. 🔶
- Half duplex: wait for the answer before sending the next request. 🔶
- Some newer boards with RS485 put an address byte after `DD` (`DD 01 A5 …`).
  That variant is not covered here. ❓

## Serial settings

| Setting | Value | Mark |
| --- | --- | --- |
| Baud rate | 9600 | ✅ |
| Format | 8N1, no flow control | ✅ |
| Mode | request / response, the BMS never sends on its own | ✅ |
| Poll interval | 1–2 s works; nothing faster needed | ✅ |
| Response time | well below 1 s; use a 1 s timeout | 🔶 |

## Bluetooth (BLE)

Same frames, carried over GATT. 🔶 (not used here)

| UUID | Use |
| --- | --- |
| `0000ff00-…` | Service |
| `0000ff01-…` | Notify: responses, split into chunks of up to 20 bytes |
| `0000ff02-…` | Write without response: requests |

Reassemble the notifications until the length byte says the frame is complete
and the last byte is `77`. For Home Assistant over BLE see
[bms_ble](https://github.com/patman15/BMS_BLE-HA).

## First test

```bash
python3 tools/jbd.py poll /dev/ttyUSB0       # needs pyserial
```

or by hand:

```bash
python3 -c "import serial;s=serial.Serial('/dev/ttyUSB0',9600,timeout=1);s.write(bytes.fromhex('DDA50300FFFD77'));print(s.read(64).hex(' '))"
```

A good answer starts with `dd 03 00`. No answer at all: swap TX/RX, check the
BMS is awake (connect a load or charger briefly), check that no BT module is
still plugged in.
