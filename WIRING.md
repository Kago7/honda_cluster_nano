# 2003 Civic DX gauge cluster: wiring (stage 1: power, speedo, tach)

Source: Honda service manual (lemon-manuals.la): "Gauge Assembly Connector End View" ('03-'05 DX)
and gauge circuit diagrams G01412886 (2003-05 Nippon Seiki type) and G01412891 (2003-05 Visteon type).

Marked-up pin map: [docs/gauge_connector_dx_marked.png](docs/gauge_connector_dx_marked.png)
(original: `docs/gauge_connector_dx_original.png`; regenerate with `python docs/make_connector_markup.py docs/gauge_connector_dx_original.png docs/gauge_connector_dx_marked.png`).

## Which cluster do you have?

Two suppliers built 2003-05 Civic clusters, and their pinouts are **different**. Check yours before you
apply 12 V. Test continuity on the cluster's own pins, with nothing powered:

| Test | Nippon Seiki (the DX harness matches this one) | Visteon (HX/LX/EX harness) |
|---|---|---|
| Ground pins tied together | **A16 ↔ B18** | **A11 ↔ B11** |

The manual's end view shows the **harness plug** from the wire side. The socket on the cluster is
mirrored, so let the continuity test settle any doubt.

## Connector A (green, 22P) and B (light blue, 22P): pins we use

| Function | Nippon Seiki (DX) | Visteon | Wire | Connect to |
|---|---|---|---|---|
| IG1 (ignition power) | A17 | A15 | YEL | +12 V |
| +B (backup/memory power) | A18, B10 | A16 | WHT/RED | +12 V |
| Ground | A16, B18 | A11, B11 | BLK | GND (shared with the Arduino GND) |
| Speedo / VSS pulse in | **A12** | **A4** | BLU/WHT | NPN collector ← D9 |
| Tach pulse in (ECM "RPM OUT / NEP") | **A13** | **A3** | BLU | NPN/NMOS + **12 V pull-up** (confirmed) |
| Fuel gauge sender | A3 | B13 | YEL/BLK | (later) |
| Multiplex comm line (coolant, lamps) | A2 | A5 | WHT/GRN | NMOS drain ← D10 (SEFMJ bus, see README) |

Other DX pins for later stages: B12 GRN/YEL and B13 GRN/RED (turn signals), B20 YEL/RED (oil pressure),
B21 GRN/ORN (MIL), B14 PNK (SRS), B16 RED/BLK and B17 RED (circuits 11 and 12: brake and charge lamps),
B1 RED/BLU and B2 RED/YEL (headlight/illumination feeds), B22 BLU/ORN (immobilizer), A21 PNK/BLU (SRS).

## Output stage (one per signal)

In the car, the VSS and ECM outputs are open-collector: they pull a line to ground, and the receivers
pull it up. The manual's VSS check expects "5 V or more" on the line, which shows the pull-up sits on
the receiver side. So don't drive the cluster straight from a 5 V pin. Use an NPN transistor as a
switch to ground:

```
Nano D9  ──[1 kΩ]──┬── B  NPN (2N3904 / 2N2222 / BC547)
                   [10 kΩ]
Nano GND ──────────┴── E
                       C ──────── cluster A12 (speed)     same again: D10 → cluster A13 (tach)
```

The transistor inverts the signal. That doesn't matter, because the gauge only measures frequency.

**Check for a pull-up first.** Power the cluster (12 V on IG1 and +B, ground connected) with the
Arduino disconnected. Measure A12 and A13 to ground:
- **5 V to 12 V**: the cluster has an internal pull-up. The transistor alone is enough.
- **About 0 V or floating**: add a 4.7 kΩ pull-up from that pin to the Nano's 5 V.

## Power

Use a 12 V supply (anything from 12 to 14 V is fine) rated at least 1 A. Connect IG1 and both +B pins
to +12 V. Connect both ground pins to GND, and **tie the Nano's GND to the same ground.**

## Bring-up / calibration (Arduino Serial Monitor, 115200 baud, "Newline" line ending)

1. `W`: sweep test. Both needles should rise and fall.
2. Tach: `T100`, read the needle, then enter `CR<reading>` (for example `CR3000`). The default is 2
   pulses per rev, which is normal for a Honda 4-cylinder ECM, so it may already be correct.
3. Speedo: `F100`, read the needle, then enter `CM<mph reading>` or `CS<km/h reading>`. Check another
   point (for example `M30`, `M90`).
4. `E`: save the calibration to EEPROM.
5. Normal use: `S<kmh>` / `M<mph>` / `R<rpm>`, which can be combined on one line: `S96.5 R3200`.
   For the PC bridge, set `O1000` so the gauges drop to zero if the PC stops sending.
