# Honda Civic 2003 DX gauge cluster on an Arduino Nano (for BeamNG)

Drives a real 7th-gen Civic (2003 DX, Nippon Seiki) instrument cluster from an Arduino Nano, so it can
act as a sim-racing dash for BeamNG.drive. The Nano takes simple text commands over USB serial
(115200 baud) and turns them into the signals the cluster expects: pulse trains for the speedo and tach,
and Honda's single-wire multiplex bus for the coolant gauge and warning lamps.

![Connector pin map](docs/gauge_connector_dx_marked.png)

## Status

| Function | How it's driven | Status |
|---|---|---|
| Speedometer | VSS pulse train on A12 (D9, Timer1 OC1A) | **Working**, calibrated: 0.72063 Hz per km/h |
| Tachometer | ECM "NEP" pulse train on A13 (D10, Timer1 OC1B), needs a 12 V pull-up | Works on the bench; **disabled in firmware** while D10 drives the comm line |
| Coolant gauge | Comm line (A2): ECU packet byte 3 | **Working**: 0x50 = C, 0xAF = H |
| Charging (battery) lamp | Comm line: ECU packet byte 2, bit 4 (0x10) | **Working** |
| Seatbelt reminder | Comm line: body-module status packet `00 40 06 00` sent in slot 3 | **Working** |
| Fuel gauge / low-fuel lamp | Fuel sender resistance on A3 | Not yet (the low-fuel lamp follows the gauge) |
| Brake lamp | Rewired to a spare pin on this cluster | Handled outside the bus |
| Door, trunk, maintenance, washer, beeper, 1/2/D | Cluster CPU, so most likely comm-line bits | Being mapped (`tools/bit_walk.py`) |
| N / R / P indicators | Hardwired: ground B3 / B11 (B4) / B5 to light | Needs one transistor per pin |
| BeamNG bridge (OutGauge → serial) | PC script | Not started |

## Hardware

- Arduino Nano clone, ATmega328P, **old bootloader** (FQBN `arduino:avr:nano:cpu=atmega328old`).
- 12 V bench supply (≥ 1 A) for the cluster. The Nano's GND must be tied to the cluster ground.
- Two N-channel MOSFETs or NPN transistors, used as switches to ground:
  - **D9 → speedo (A12).** The cluster pulls A12 up itself.
  - **D10 → comm line (A2)** for now. Add a 12 V pull-up (1k–4.7k) on the drain if the line doesn't
    idle high. The firmware inverts the signal for the switch (pin HIGH = bus LOW).
  - **Tach (A13)** needs its own switch **plus a 12 V pull-up** (confirmed on the bench). It shares D10
    with the comm line at the moment; see "Next steps".

Pin tables for both cluster suppliers (Nippon Seiki and Visteon), the output stage and power wiring are
in [WIRING.md](WIRING.md).

### Cluster pins used (Nippon Seiki / DX)

| Pin | Wire | Function |
|---|---|---|
| A17 | YEL | IG1, +12 V |
| A18, B10 | WHT/RED | +B (memory), +12 V |
| A16, B18 | BLK | Ground (shared with Nano GND) |
| A12 | BLU/WHT | Speedo / VSS pulse in |
| A13 | BLU | Tach pulse in (needs 12 V pull-up) |
| A2 | WHT/GRN | Multiplex comm line (coolant, lamps) |
| A3 | YEL/BLK | Fuel sender (later) |
| B3 / B11 (B4) / B5 | | N / R / P indicators: ground to light |

## Firmware

[honda_cluster/honda_cluster.ino](honda_cluster/honda_cluster.ino). Build and flash with arduino-cli:

```sh
arduino-cli compile --fqbn arduino:avr:nano:cpu=atmega328old honda_cluster
arduino-cli upload  -p COM4 --fqbn arduino:avr:nano:cpu=atmega328old honda_cluster
```

At power-up it starts the comm bus (coolant at C, lamps off) and a demo sweep: speedo 0 → 240 → 0 km/h
every 5 s and coolant C → H → C every 10 s. Any gauge command stops the sweep; `W` starts it again.

### Serial commands (115200 baud, newline-terminated)

Several tokens can go on one line, for example `S112.4 R4350 G48 B0 L0`.

| Command | Meaning |
|---|---|
| `S<kmh>` / `M<mph>` | Speed |
| `R<rpm>` | Engine rpm (tach; inactive while the comm line uses D10) |
| `G<0-100>` | Coolant gauge position in % (0 = C, 100 = H) |
| `B<0\|1>` | Battery / charging lamp |
| `L<0\|1>` | Seatbelt lamp |
| `Z` | Zero all gauges |
| `W` | Restart the demo sweep; `W<hz>` does a raw speedo frequency sweep |
| `F<hz>` / `T<hz>` | Raw speedo / tach frequency (for calibration) |
| `CS<kmh>` / `CM<mph>` / `CR<rpm>` | Calibrate: "the needle reads this at the current frequency" |
| `K<v>` / `P<v>` | Set speedo Hz per km/h / tach pulses per rev directly |
| `O<ms>` | Watchdog: zero the gauges if no command arrives for `<ms>` (0 = off) |
| `E` | Save calibration to EEPROM |
| `D` | Measure the actual frequency on D9 / D10 |
| `?` | Status |

Lines starting with `#` are low-level comm-line tools (raw frames, baud, sniffing, and direct packet
edits: `#H` ECU packet, `#U` body poll, `#V` status packet, `#M` slot 3 on/off). They are listed at the
top of the sketch.

## The comm line (A2): what we found

The DX cluster has no coolant-sensor wire. Coolant and most warning lamps arrive over a single-wire,
12 V, K-line-style bus shared by the body module (MICU), the engine computer and the gauge. It matches
the **"SEFMJ"** bus that the rusEFI project captured on a 2004 Civic Si
([rusEFI wiki](https://github.com/rusefi/rusefi/wiki/E24-SEFMJ-white-civic-si)).

- **Physical layer:** UART at 9600 baud, 8N1, idle high (12 V), active low.
- **Checksum:** CRC-8, polynomial 0x1D reflected (0xB8), init 0xFF, xor-out 0xFF, appended to every
  packet. For example `01 00 00` → `8C`, `02 00 00 50 00 00` → `95`.
- **Cycle** (measured from the captures, about 25 ms):

  ```
  body poll  01 00 00 CRC
    ~2.0 ms idle
  ECU        02 00 <b2> <TT> 00 00 CRC
    ~4.7 ms idle
  status     00 40 06 00 CRC          (body-module status: seatbelt, likely door/trunk/beeper)
    ~1.9 ms idle, repeat
  ```

- **`TT` (ECU byte 3)** is the coolant value. On this cluster 0x50 puts the needle at C and 0xAF at H.
  The gauge is heavily damped.
- **`b2` bit 4 (0x10)** is the charging lamp. The real car sends it with the key on and the engine off.
- **Sending the status packet** lights the seatbelt reminder. Leaving that slot idle turns it off.
- **Timing matters.** With the packets sent back to back and no idle gaps, the coolant gauge still moved,
  but the battery lamp ignored bit 4 and flickered whenever the bus had gaps. Copying the car's
  three-slot timing made the lamps respond exactly.
- When the bus stops, the cluster flashes the battery lamp (it has lost contact).

The header bytes also show up with 0x40 or 0x80 added in the captures (`41`, `42`, `82`), and the
status packet takes other values (`00 40 08 00`, `00 40 0E 00`, `00 40 86 00` with the A/C on,
`00 D0 06 00`). Those bits still need mapping.

## PC tools ([tools/](tools))

All need Python 3 and `pyserial`. They open the Nano without resetting it.

| Script | Use |
|---|---|
| `bus_console.py` | Interactive: type a value (`08`, `b00011000`, `t 70`, `g 50`, `v 00 40 06 00` …) and it goes on the bus straight away |
| `bit_walk.py [sts\|ecu\|bcm\|bus\|all]` | Flips each packet bit in turn and prints which one is active, to find lamps (Space pause, B back, N next) |
| `phase_test.py` | Labelled phases separating "value", "change of value" and "bus gap" effects on a lamp |
| `comm_test.py p30\|sefmj` | Early protocol experiments (P30 OBD1 replay; PC-timed SEFMJ emulation) |

`docs/make_connector_markup.py` regenerates the marked-up pin image.

## Next steps

1. Finish mapping the comm-line bits: door, trunk, maintenance, washer, beeper and the 1/2/D indicators.
2. Move the comm line to another pin (for example D8 bit-banged, or the hardware UART with a separate
   USB link), so the tach gets D10 and its hardware timer back.
3. Drive N/R/P (B3, B11, B5) with three transistors.
4. Fuel gauge: a digital potentiometer or switched resistor ladder on A3.
5. BeamNG bridge: read OutGauge UDP (speed, rpm, coolant temperature, lamps, gear) and send the serial
   commands above at 30–60 Hz, with the `O` watchdog on.

## References

- Honda service manual, 2003 Civic DX (lemon-manuals.la): instrument cluster circuit diagrams and the
  gauge assembly connector end view.
- rusEFI: [E24 SEFMJ white Civic Si](https://github.com/rusefi/rusefi/wiki/E24-SEFMJ-white-civic-si),
  bus captures that made the comm-line protocol possible.
- Honda VSS rate: 4 pulses per revolution, 1026 rpm at 60 mph (4104 pulses per mile). This cluster
  reads true at 0.72063 Hz per km/h, slightly higher than that figure.
