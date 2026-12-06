# Open questions

Captures that answer any of these are very welcome: raw bytes together with
the BMS model (register `05`) and what the app showed at that moment.

## Reading

- **Own captures.** The examples in [frames.md](frames.md) come from the
  manufacturer's description. A few real frames from a pack in use, with
  current flowing and balancing active, would make good test data.
- **Extra fields after the temperatures** in register `03` on newer firmware.
  Other projects mention humidity, an alarm word, full charge capacity in
  10 mAh and a balance current. Which firmware sends what?
- **Protection bits 13–15.**
- **Status `80`:** when exactly does the BMS answer with an error status?
- **Sleep.** After how long without load does the BMS stop answering on UART,
  and what wakes it (a request, a load, a charger)?
- **RS485 address variant** (`DD <addr> A5 …`): which boards use it, and is the
  checksum then calculated differently?

## Writing

None of [writing.md](writing.md) has been tested here.

- Does `E1` stay set after a restart of the BMS?
- Do all firmware versions accept `E1` without factory mode?
- Register map of the parameters for current firmware.
