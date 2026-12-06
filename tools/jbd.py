#!/usr/bin/env python3
"""Build requests and decode JBD BMS frames (no dependencies).

Examples:
    jbd.py request 03                        # DD A5 03 00 FF FD 77
    jbd.py write E1 "00 02"                  # write frame (checksum added)
    jbd.py mosfet both-on|charge-off|discharge-off|both-off
    jbd.py decode "DD 03 00 1B ..."          # one response or a whole capture
    jbd.py dump "DD 03 00 1B ..."            # every 16 bit word of the payload
    jbd.py poll /dev/ttyUSB0                 # read 03, 04, 05 once (needs pyserial)
    jbd.py selftest
"""

from __future__ import annotations

import argparse
import datetime
import sys

START = 0xDD
END = 0x77
READ = 0xA5
WRITE = 0x5A

REGISTERS = {
    0x03: "basic info",
    0x04: "cell voltages",
    0x05: "hardware version",
    0xE1: "MOSFET control",
}

PROTECTIONS = [
    "cell overvoltage",
    "cell undervoltage",
    "pack overvoltage",
    "pack undervoltage",
    "charge overtemperature",
    "charge undertemperature",
    "discharge overtemperature",
    "discharge undertemperature",
    "charge overcurrent",
    "discharge overcurrent",
    "short circuit",
    "front-end IC error",
    "MOSFET locked by software",
]

MOSFET_MODES = {"both-on": 0, "charge-off": 1, "discharge-off": 2, "both-off": 3}


def parse_hex(text: str) -> bytes:
    return bytes.fromhex(text.replace(",", " ").replace("0x", " ").replace(":", " "))


def checksum(data: bytes) -> bytes:
    """0x10000 minus the byte sum, high byte first."""
    value = (0x10000 - sum(data)) & 0xFFFF
    return value.to_bytes(2, "big")


def frame(mode: int, register: int, data: bytes = b"") -> bytes:
    """Host frame: DD, A5/5A, register, length, data, checksum, 77."""
    body = bytes((register, len(data))) + data
    return bytes((START, mode)) + body + checksum(body) + bytes((END,))


def split(stream: bytes) -> tuple[list[bytes], int]:
    """Find complete, checksum-valid frames (responses and requests)."""
    frames: list[bytes] = []
    skipped = 0
    i = 0
    while i < len(stream):
        if stream[i] != START or i + 4 > len(stream):
            skipped += 1
            i += 1
            continue
        total = 4 + stream[i + 3] + 3
        candidate = stream[i : i + total]
        if (
            len(candidate) == total
            and candidate[-1] == END
            and candidate[-3:-1] == checksum(candidate[2:-3])
        ):
            frames.append(candidate)
            i += total
        else:
            skipped += 1
            i += 1
    return frames, skipped


def u16(d: bytes, o: int) -> int:
    return int.from_bytes(d[o : o + 2], "big")


def i16(d: bytes, o: int) -> int:
    return int.from_bytes(d[o : o + 2], "big", signed=True)


def decode_basic(p: bytes) -> list[str]:
    if len(p) < 23:
        return [f"too short for basic info: {len(p)} bytes"]
    voltage, current = u16(p, 0) / 100, i16(p, 2) / 100
    raw_date = u16(p, 10)
    try:
        made = datetime.date(2000 + (raw_date >> 9), (raw_date >> 5) & 0x0F, raw_date & 0x1F).isoformat()
    except ValueError:
        made = "invalid"
    balance = u16(p, 12) | u16(p, 14) << 16
    protection = u16(p, 16)
    active = [name for bit, name in enumerate(PROTECTIONS) if protection >> bit & 1]
    unknown = protection & ~((1 << len(PROTECTIONS)) - 1)
    if unknown:
        active.append(f"unknown bits 0x{unknown:04X}")
    ntc = p[22]
    lines = [
        f"pack voltage        {voltage:.2f} V",
        f"current             {current:.2f} A (negative = discharging)",
        f"power               {voltage * current:.1f} W (calculated)",
        f"remaining capacity  {u16(p, 4) / 100:.2f} Ah",
        f"nominal capacity    {u16(p, 6) / 100:.2f} Ah",
        f"cycles              {u16(p, 8)}",
        f"manufacture date    {made} (raw 0x{raw_date:04X})",
        f"balancing cells     {[c + 1 for c in range(32) if balance >> c & 1] or 'none'}",
        f"protection          0x{protection:04X} {active or ['none']}",
        f"software version    {p[18] >> 4}.{p[18] & 0x0F} (raw 0x{p[18]:02X})",
        f"state of charge     {p[19]} %",
        f"MOSFET              charge {'on' if p[20] & 1 else 'off'}, discharge {'on' if p[20] & 2 else 'off'} (raw 0x{p[20]:02X})",
        f"cells               {p[21]}",
        f"NTC probes          {ntc}",
    ]
    for n in range(ntc):
        if 23 + 2 * n + 2 > len(p):
            lines.append(f"NTC {n + 1}               missing")
            continue
        lines.append(f"NTC {n + 1}               {(u16(p, 23 + 2 * n) - 2731) / 10:.1f} °C")
    extra = p[23 + 2 * ntc :]
    if extra:
        lines.append(f"extra bytes         {extra.hex(' ')}  (newer firmware, see docs)")
    return lines


def decode_cells(p: bytes) -> list[str]:
    cells = [u16(p, o) / 1000 for o in range(0, len(p) - 1, 2)]
    lines = [f"cell {n + 1:2d}            {v:.3f} V" for n, v in enumerate(cells)]
    if cells:
        lines.append(f"min / max / delta   {min(cells):.3f} / {max(cells):.3f} / {(max(cells) - min(cells)) * 1000:.0f} mV")
    return lines


def decode(f: bytes) -> list[str]:
    if f[1] in (READ, WRITE):
        kind = "read request" if f[1] == READ else "write request"
        reg = f[2]
        return [f"{kind} register 0x{reg:02X} ({REGISTERS.get(reg, 'unknown')}) data {f[4:-3].hex(' ') or '-'}"]
    reg, status, p = f[1], f[2], f[4:-3]
    lines = [f"response register 0x{reg:02X} ({REGISTERS.get(reg, 'unknown')}), status 0x{status:02X} {'ok' if status == 0 else 'ERROR'}, {len(p)} bytes"]
    if status:
        return lines
    if reg == 0x03:
        lines += decode_basic(p)
    elif reg == 0x04:
        lines += decode_cells(p)
    elif reg == 0x05:
        lines.append(f"hardware version    {p.decode('ascii', errors='replace')!r}")
    elif p:
        lines.append(f"payload             {p.hex(' ')}")
    return lines


def dump(f: bytes) -> list[str]:
    p = f[4:-3]
    lines = ["off  bytes   u16be   s16be   (offset within the payload)"]
    for o in range(0, len(p) - 1, 2):
        lines.append(f"{o:3d}  {p[o]:02X} {p[o + 1]:02X}  {u16(p, o):6d}  {i16(p, o):6d}")
    if len(p) % 2:
        lines.append(f"{len(p) - 1:3d}  {p[-1]:02X}")
    return lines


def show(data: bytes, use_dump: bool = False) -> None:
    frames, skipped = split(data)
    if not frames:
        print(f"no valid frame in {len(data)} bytes")
        return
    for f in frames:
        print(f.hex(" "))
        for line in (dump(f) if use_dump and f[1] not in (READ, WRITE) else decode(f)):
            print("  " + line)
        print()
    if skipped:
        print(f"{skipped} bytes outside valid frames")


def poll(port: str) -> None:
    try:
        import serial  # type: ignore[import-not-found]
    except ImportError:
        sys.exit("poll needs pyserial: pip install pyserial")
    with serial.Serial(port, 9600, timeout=1) as s:
        for reg in (0x03, 0x04, 0x05):
            s.reset_input_buffer()
            s.write(frame(READ, reg))
            show(s.read(256))


def selftest() -> None:
    # Requests, as sent by JBD Tools.
    assert frame(READ, 0x03).hex(" ") == "dd a5 03 00 ff fd 77"
    assert frame(READ, 0x04).hex(" ") == "dd a5 04 00 ff fc 77"
    assert frame(READ, 0x05).hex(" ") == "dd a5 05 00 ff fb 77"
    # Write commands from the manufacturer's protocol description.
    assert frame(WRITE, 0x00, bytes((0x56, 0x78))).hex(" ") == "dd 5a 00 02 56 78 ff 30 77"
    assert frame(WRITE, 0x01, bytes((0x28, 0x28))).hex(" ") == "dd 5a 01 02 28 28 ff ad 77"
    assert frame(WRITE, 0xE1, bytes((0x00, 0x02))).hex(" ") == "dd 5a e1 02 00 02 ff 1b 77"

    # Example responses of the manufacturer's protocol description.
    basic = parse_hex("DD 03 00 1B 17 00 00 00 02 D0 03 E8 00 00 20 78 00 00 00 00 00 00 10 48 03 0F 02 0B 76 0B 82 FB FF 77")
    cells = parse_hex("DD 04 00 1E 0F 66 0F 63 0F 63 0F 64 0F 3E 0F 63 0F 37 0F 5B 0F 65 0F 3B 0F 63 0F 63 0F 3C 0F 66 0F 3D F9 F9 77")
    hw = parse_hex("DD 05 00 0A 30 31 32 33 34 35 36 37 38 39 FD E9 77")
    frames, skipped = split(b"\x00" + frame(READ, 0x03) + basic + cells + hw)
    assert len(frames) == 4 and skipped == 1, (frames, skipped)

    p = basic[4:-3]
    assert u16(p, 0) == 5888 and i16(p, 2) == 0  # 58.88 V, 0 A
    assert u16(p, 4) == 720 and u16(p, 6) == 1000  # 7.20 Ah of 10.00 Ah
    assert u16(p, 10) == 0x2078  # 2016-03-24
    assert p[18] == 0x10 and p[19] == 0x48 and p[20] == 0x03  # v1.0, 72 %, both on
    assert p[21] == 15 and p[22] == 2
    assert round((u16(p, 23) - 2731) / 10, 1) == 20.3
    assert any("2016-03-24" in line for line in decode_basic(p))

    c = cells[4:-3]
    assert len(c) == 30 and u16(c, 0) == 3942  # 15 cells, 3.942 V
    assert hw[4:-3] == b"0123456789"

    # Negative current: -12.34 A.
    assert i16((-1234).to_bytes(2, "big", signed=True), 0) == -1234

    # RS485 adapter echo: the request comes back before the response.
    frames, _ = split(frame(READ, 0x04) + cells)
    assert frames[0][1] == READ and frames[1] == cells

    print("selftest ok")


def main() -> None:
    ap = argparse.ArgumentParser(description="JBD BMS frames")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("request", help="read request for a register")
    r.add_argument("register", help="hex, e.g. 03")
    w = sub.add_parser("write", help="write frame for a register")
    w.add_argument("register")
    w.add_argument("data", nargs="?", default="")
    m = sub.add_parser("mosfet", help="MOSFET control frame (register E1)")
    m.add_argument("mode", choices=list(MOSFET_MODES))
    d = sub.add_parser("decode", help="decode frames in captured bytes")
    d.add_argument("hex")
    u = sub.add_parser("dump", help="every 16 bit word of response payloads")
    u.add_argument("hex")
    pp = sub.add_parser("poll", help="read 03, 04 and 05 from a port (pyserial)")
    pp.add_argument("port")
    sub.add_parser("selftest")
    a = ap.parse_args()

    if a.cmd == "request":
        print(frame(READ, int(a.register, 16)).hex(" "))
    elif a.cmd == "write":
        print(frame(WRITE, int(a.register, 16), parse_hex(a.data)).hex(" "))
    elif a.cmd == "mosfet":
        print(frame(WRITE, 0xE1, bytes((0x00, MOSFET_MODES[a.mode]))).hex(" "))
    elif a.cmd == "decode":
        show(parse_hex(a.hex))
    elif a.cmd == "dump":
        show(parse_hex(a.hex), use_dump=True)
    elif a.cmd == "poll":
        poll(a.port)
    else:
        selftest()


if __name__ == "__main__":
    main()
