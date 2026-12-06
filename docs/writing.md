# Writing

> ⚠️ **Nothing on this page has been used here.** It comes from the
> manufacturer's protocol description and from other projects (🔶). A wrong
> write can disable protections or switch off the battery. Try it on a bench
> pack first, never while the battery powers something important.

Write frames use `5A` instead of `A5`; the checksum is the same.

## MOSFET control (register `E1`) 🔶

Switches charging and discharging off by software. This works without
factory mode.

```
DD 5A E1 02 00 <mode> <checksum> 77
```

| Mode | Charge | Discharge | Frame |
| ---: | --- | --- | --- |
| 0 | on | on | `DD 5A E1 02 00 00 FF 1D 77` |
| 1 | **off** | on | `DD 5A E1 02 00 01 FF 1C 77` |
| 2 | on | **off** | `DD 5A E1 02 00 02 FF 1B 77` |
| 3 | **off** | **off** | `DD 5A E1 02 00 03 FF 1A 77` |

The BMS answers with register `E1`, status `00` and no data when it accepts
the command (by the formula the checksum is then `00 00`: `DD E1 00 00 00 00 77`). 🔶 While a MOSFET is switched off this way, protection bit 12
is set in register `03`, and the MOSFET bits at offset 20 show it as off.

Use cases in a van: cut charging when the pack is cold, or switch off the load
side remotely. Remember that discharge off means **everything** on the battery
goes dark, including whatever sends the "on" command, if it runs from the same
battery.

## Factory mode and parameters 🔶

The configuration (protection thresholds, capacities, balance settings) lives
in EEPROM registers `0x10` and up. They can only be read and written in
factory mode:

```
DD 5A 00 02 56 78 FF 30 77     enter factory mode
DD A5 <reg> 00 <checksum> 77   read a parameter
DD 5A <reg> 02 <hi> <lo> <checksum> 77   write a parameter
DD 5A 01 02 28 28 FF AD 77     leave factory mode and save
DD 5A 01 02 00 00 FF FD 77     leave factory mode without saving
```

Some packs only accept factory mode after a normal `03` and `04` read. 🔶

Commonly documented registers:

| Register | Parameter | Unit |
| --- | --- | --- |
| `10` | Design capacity | 10 mAh |
| `11` | Cycle (full charge) capacity | 10 mAh |
| `12` | Cell full voltage | mV |
| `13` | Cell empty voltage | mV |
| `20` | Cell overvoltage protection | mV |
| `21` | Cell overvoltage release | mV |
| `22` | Cell undervoltage protection | mV |
| `23` | Cell undervoltage release | mV |

This list is incomplete and differs between firmware versions. Read a register
and compare it with what JBD Tools or the Xiaoxiang app shows before writing
anything.

## Not planned here

ha-jbd-bms is read only on purpose. A switch for register `E1` would be the
first write to add. Parameter writes belong in the manufacturer's tools.
