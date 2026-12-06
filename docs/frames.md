# Frames and read registers

## Frame layout

All 16 bit values are **big endian**.

```
request   DD  A5|5A  register  length  data…  checksum(2)  77
response  DD  register  status  length  data…  checksum(2)  77
```

| Byte | Request | Response | Mark |
| --- | --- | --- | --- |
| 0 | `DD` start | `DD` start | ✅ |
| 1 | `A5` read, `5A` write | register | ✅ |
| 2 | register | status, `00` = ok, `80` = error | ✅ / 🔶 `80` |
| 3 | data length | data length | ✅ |
| 4 … | data | data | ✅ |
| n−3, n−2 | checksum, high byte first | checksum | ✅ |
| n−1 | `77` end | `77` end | ✅ |

### Checksum ✅

`0x10000 − sum(bytes)`, 16 bit, high byte first.

- Request: sum over register, length and data (bytes 2 … n−4).
- Response: sum over status, length and data (bytes 2 … n−4).

In both cases it is the sum from byte 2 up to the end of the data.

```python
def checksum(body):                       # body = frame[2:-3]
    return ((0x10000 - sum(body)) & 0xFFFF).to_bytes(2, "big")
```

The three read requests (✅, sent like this for years):

```
DD A5 03 00 FF FD 77     basic info
DD A5 04 00 FF FC 77     cell voltages
DD A5 05 00 FF FB 77     hardware version
```

## Register 0x03: basic info

Offsets inside the data (after the length byte).

| Offset | Size | Field | Scale | Mark |
| ---: | --- | --- | --- | --- |
| 0 | u16 | Pack voltage | / 100 V | ✅ |
| 2 | **s16** | Current, positive = charging | / 100 A | ✅ |
| 4 | u16 | Remaining capacity | / 100 Ah | ✅ |
| 6 | u16 | Nominal (full charge) capacity | / 100 Ah | ✅ |
| 8 | u16 | Cycle count | | ✅ |
| 10 | u16 | Manufacture date, packed | see below | ✅ |
| 12 | u16 | Balancing, cells 1–16 (bit 0 = cell 1) | bitmask | ✅ |
| 14 | u16 | Balancing, cells 17–32 | bitmask | ✅ |
| 16 | u16 | Protection status | bitmask, see below | ✅ |
| 18 | u8 | Software version, BCD (`0x10` = 1.0) | | ✅ |
| 19 | u8 | State of charge | % | ✅ |
| 20 | u8 | MOSFET status: bit 0 charge, bit 1 discharge (1 = on) | bitmask | ✅ |
| 21 | u8 | Number of cells | | ✅ |
| 22 | u8 | Number of NTC probes (N) | | ✅ |
| 23 | N × u16 | Temperatures | (raw − 2731) / 10 °C | ✅ |
| 23 + 2N | … | Extra fields on newer firmware | | ❓ |

**Date:** `year = 2000 + (v >> 9)`, `month = (v >> 5) & 0x0F`,
`day = v & 0x1F`. `0x2078` → 2016-03-24. Some packs report 0 or nonsense;
treat invalid dates as unknown.

**Temperatures** are in 0.1 K: `0x0B76` = 2934 → (2934 − 2731) / 10 = 20.3 °C.

### Protection status (offset 16)

| Bit | Meaning | Mark |
| ---: | --- | --- |
| 0 | Cell overvoltage | ✅ |
| 1 | Cell undervoltage | ✅ |
| 2 | Pack overvoltage | ✅ |
| 3 | Pack undervoltage | ✅ |
| 4 | Charge overtemperature | ✅ |
| 5 | Charge undertemperature | ✅ |
| 6 | Discharge overtemperature | ✅ |
| 7 | Discharge undertemperature | ✅ |
| 8 | Charge overcurrent | ✅ |
| 9 | Discharge overcurrent | ✅ |
| 10 | Short circuit | ✅ |
| 11 | Front-end IC error | ✅ |
| 12 | MOSFET switched off by software (register `E1`) | ✅ |
| 13–15 | unknown | ❓ |

✅ means the bits were read and shown for years. Not every one has been
triggered on purpose, though.

### Example

From the manufacturer's protocol description:

```
DD 03 00 1B 17 00 00 00 02 D0 03 E8 00 00 20 78 00 00 00 00 00 00 10 48 03 0F 02 0B 76 0B 82 FB FF 77
```

| Bytes | Field | Value |
| --- | --- | --- |
| `17 00` | Pack voltage | 58.88 V |
| `00 00` | Current | 0.00 A |
| `02 D0` | Remaining capacity | 7.20 Ah |
| `03 E8` | Nominal capacity | 10.00 Ah |
| `00 00` | Cycles | 0 |
| `20 78` | Manufacture date | 2016-03-24 |
| `00 00 00 00` | Balancing | none |
| `00 00` | Protection | none |
| `10` | Software version | 1.0 |
| `48` | State of charge | 72 % |
| `03` | MOSFET | charge and discharge on |
| `0F` | Cells | 15 |
| `02` | NTC probes | 2 |
| `0B 76`, `0B 82` | Temperatures | 20.3 °C, 21.5 °C |
| `FB FF` | Checksum | |

## Register 0x04: cell voltages ✅

One u16 per cell, in mV, cell 1 first. The length byte is 2 × the number of
cells.

```
DD 04 00 1E  0F 66  0F 63  0F 63 …  0F 3D  F9 F9 77      15 cells, 3.942 V, 3.939 V, …
```

## Register 0x05: hardware version ✅

ASCII text: the model or name of the BMS, for example
`SP04S034-L4S-100A-B-U`. No terminator. Some packs pad with spaces or `00`.

```
DD 05 00 0A  30 31 32 33 34 35 36 37 38 39  FD E9 77      "0123456789"
```

## Pitfalls

- **Signed current.** Offset 2 is signed. Read unsigned, a 1 A discharge
  shows up as 654 A.
- **MOSFET bits.** Mask each bit (`& 1`, `>> 1 & 1`). The old
  vantelligence_connector used `>> 1` without a mask for discharge. That only
  works as long as the upper bits stay 0.
- **Variable length.** The 0x03 payload grows with the number of NTC probes
  and, on newer firmware, with extra fields. Use the length byte; never assume
  27 bytes.
- **Echo** on RS485 adapters, see [connection.md](connection.md).
- **Smoothing belongs in the consumer.** The connector ran a Kalman filter
  over voltage and current before publishing. That hides real steps, such as
  a load being switched on. Publish raw values and let the display smooth.
- **Read 0x03 before 0x04.** You need the cell count from 0x03 to check the
  length of 0x04.
