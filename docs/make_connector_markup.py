import sys
from PIL import Image, ImageDraw, ImageFont

SRC, OUT = sys.argv[1], sys.argv[2]
F = lambda n, b=False: ImageFont.truetype('C:/Windows/Fonts/' + ('arialbd.ttf' if b else 'arial.ttf'), n)
f11, f12, f13, f13b, f15b, f18b, f24b = F(11), F(12), F(13), F(13, True), F(15, True), F(18, True), F(24, True)

# ------------------------------------------------------------------ status palette
ST = {
    'PWR':  ((214, 39, 40),   'Power (+12 V)'),
    'GND':  ((60, 60, 60),    'Ground'),
    'OK':   ((44, 160, 44),   'Working (tested on bench)'),
    'NEXT': ((240, 160, 0),   'Wired, needs calibration'),
    'PLAN': ((52, 120, 210),  'Planned / to investigate'),
    'NA':   ((190, 190, 190), 'Not used on US DX'),
}

# ------------------------------------------------------------------ pin data (Nippon Seiki DX)
# (pin, wire, status, manual function, how it works / Nano hookup)
A = [
    (2,  'WHT/GRN', 'PLAN', 'Communication line (multiplex)',
     'Serial bus: ECM/PCM -> Multiplex Control Unit -> gauge (gauge has TXD/RXD drivers). The coolant temp gauge has NO wire of its '
     'own: its data arrives only on this line. Protocol unknown - to reverse-engineer. Without it the coolant needle stays down '
     'and the self-diagnostic shows "Error".'),
    (3,  'YEL/BLK', 'PLAN', 'Fuel gauge',
     'Fuel sender: a variable resistor in the tank, other end to ground (G551). The gauge reads the resistance. '
     'Nano: emulate the sender (digital pot or switched resistor) - TBD.'),
    (10, 'RED/WHT', 'NA',   'Gauges and indicators (Canada only)', 'Not on US cars.'),
    (12, 'BLU/WHT', 'OK',   'VSS (circuit E93) - speedometer',
     'Square pulses, VSS pulls the line to ground (0 -> 5 V+). Nano D9 (Timer1 OC1A) -> 1k -> NPN, collector to A12. '
     'Calibrated 0.72063 Hz per km/h (checked at 30/120/240). Honda spec: 4 pulses/rev, 4104 pulses/mile = 0.7083.'),
    (13, 'BLU',     'NEXT', 'Gauges and indicators - tachometer',
     'ECM "RPM OUT (NEP)" pulse, also feeds the test tachometer connector. Nano D10 (Timer1 OC1B) -> 1k -> NPN, '
     'collector to A13. Assumed 2 pulses/rev (4-cyl) - verify on the gauge.'),
    (16, 'BLK',     'GND',  'Ground (G501)', 'PSU negative. The Nano GND must be tied here too.'),
    (17, 'YEL',     'PWR',  'IG1 - Fuse 10 (7.5 A), hot in ON/START',
     '+12 V. Ignition feed: powers the gauge CPU and needles.'),
    (18, 'WHT/RED', 'PWR',  '+B - Fuse 9 (10 A), hot at all times',
     '+12 V. Constant battery feed: keeps odometer/trip memory.'),
    (20, 'WHT/BLU', 'NA',   'Headlights (Canada only)', 'Not on US cars.'),
    (21, 'PNK/BLU', 'PLAN', 'SRS', 'SRS indicator, controlled by the SRS unit. Drive method TBD.'),
]
B = [
    (1,  'RED/BLU', 'PLAN', 'Headlights', 'Lights-on signal from the headlight circuit - likely switches/dims gauge illumination. TBD.'),
    (2,  'RED/YEL', 'PLAN', 'Fuse 15 (under-hood) [USA]', 'Fused feed from the lights circuit - likely illumination. TBD.'),
    (3,  'BLK/RED', 'PLAN', 'A/T gear position indicator', 'Automatic: shift lever position input (P R N D ...). TBD.'),
    (4,  'GRN/BLK', 'PLAN', 'A/T - circuit M34', 'Gear position input. TBD.'),
    (5,  'BLU/BLK', 'PLAN', 'A/T - circuit M35', 'Gear position input. TBD.'),
    (10, 'WHT/RED', 'PWR',  '+B - Fuse 9 (10 A), hot at all times', '+12 V. Second +B pin: connect together with A18.'),
    (11, 'WHT',     'PLAN', 'A/T - circuit M34', 'Gear position input. TBD.'),
    (12, 'GRN/YEL', 'PLAN', 'Turn signal / hazard', 'Turn indicator. Which side, and polarity (likely +12 V from the flasher), to test. TBD.'),
    (13, 'GRN/RED', 'PLAN', 'Turn signal / hazard', 'The other turn indicator. TBD.'),
    (14, 'PNK',     'PLAN', 'SRS', 'SRS indicator, from the SRS unit. TBD.'),
    (16, 'RED/BLK', 'PLAN', 'Circuit 11', 'Function not named in the end view - check wiring diagram 2 of 2. TBD.'),
    (17, 'RED',     'PLAN', 'Circuit 12', 'Function not named in the end view - check wiring diagram 2 of 2. TBD.'),
    (18, 'BLK',     'GND',  'Ground (G501)', 'PSU negative / Nano GND.'),
    (20, 'YEL/RED', 'PLAN', 'Low oil pressure indicator', 'Oil pressure switch to ground (closed = low pressure = lamp on). Likely: NPN to ground.'),
    (21, 'GRN/ORN', 'PLAN', 'MIL circuit', 'ECM "MIL CNTRL" output. Likely the ECM grounds it to light the lamp: NPN to ground.'),
    (22, 'BLU/ORN', 'PLAN', 'Immobilizer system', 'Immobilizer indicator, from the immobilizer unit. TBD.'),
]
A_UNUSED = [1, 4, 5, 6, 7, 8, 9, 11, 14, 15, 19, 22]
B_UNUSED = [6, 7, 8, 9, 15, 19]

# ------------------------------------------------------------------ original-image geometry (measured)
A_ROWS = [261, 277, 293, 310, 326, 342, 358, 374, 391, 407, 424, 440, 456, 473, 489, 505, 522, 538, 555, 571, 587, 603]
B_ROWS = [261, 333, 392, 409, 425, 441, 457, 474, 490, 506, 523, 539, 555, 572, 588, 604, 621, 637, 653, 670, 686, 702]

COLORS = {'BLK': (20, 20, 20), 'WHT': (250, 250, 250), 'RED': (220, 30, 30), 'BLU': (30, 90, 220), 'GRN': (30, 150, 60),
          'YEL': (250, 215, 0), 'ORN': (255, 140, 0), 'PNK': (255, 150, 190)}

src = Image.open(SRC).convert('RGB')
SW, SH = src.size
W, H = 2150, 1420
img = Image.new('RGB', (W, H), 'white')
d = ImageDraw.Draw(img)

# ------------------------------------------------------------------ left: original with highlights
OX, OY = 20, 70
d.text((OX, 20), "2003 Civic DX gauge assembly connectors - marked up (Nippon Seiki cluster)", font=f24b, fill='black')

hl = Image.new('RGBA', src.size, (0, 0, 0, 0))
hd = ImageDraw.Draw(hl)
def highlight(rows, pins_status, x0, x1, last_bottom):
    for i, y in enumerate(rows):
        pin = i + 1
        st = pins_status.get(pin, 'NA')
        y_end = (rows[i + 1] - 3) if i + 1 < len(rows) else last_bottom
        c = ST[st][0]
        hd.rectangle([x0, y - 3, x1, y_end], fill=c + (60,))
        hd.rectangle([x0, y - 3, x0 + 4, y_end], fill=c + (255,))
highlight(A_ROWS, {p[0]: p[2] for p in A}, 2, 405, 616)
highlight(B_ROWS, {p[0]: p[2] for p in B}, 404, SW - 2, 716)
marked = Image.alpha_composite(src.convert('RGBA'), hl).convert('RGB')
img.paste(marked, (OX, OY))
d.rectangle([OX - 1, OY - 1, OX + SW, OY + SH], outline=(200, 200, 200))

# ------------------------------------------------------------------ left-bottom: general notes
def wrap(text, font, width):
    words, lines, cur = text.split(), [], ''
    for w in words:
        t = (cur + ' ' + w).strip()
        if d.textlength(t, font=font) <= width: cur = t
        else: lines.append(cur); cur = w
    if cur: lines.append(cur)
    return lines

ny = OY + SH + 18
d.text((OX, ny), "Read me first", font=f18b, fill='black'); ny += 28
notes = [
    "VIEW: the drawing shows the HARNESS plug from the terminal side. The socket on the back of the cluster is MIRRORED "
    "left-right - count pins from the latch, or confirm with a continuity test.",
    "VARIANT: this is the Nippon Seiki (DX) pinout. A Visteon cluster is different (speed A4, tach A3, IG1 A15, +B A16, "
    "GND A11/B11, comm A5, fuel B13). Check: ground pins A16 and B18 have continuity on Nippon Seiki.",
    "OUTPUT STAGE for pulse/lamp-to-ground pins: Nano pin -> 1 kOhm -> NPN base (2N3904/2N2222), 10 kOhm base-emitter, "
    "emitter to GND, collector to the cluster pin. The cluster supplies the pull-up.",
    "Bench power: 12-14 V supply to A17 + A18 + B10, ground to A16 + B18, Nano GND tied to the same ground.",
    "Sources: lemon-manuals.la 2003 Civic DX - Gauge Assembly Connector End View; gauge circuit diagram "
    "(2003-05 Nippon Seiki type, G01412886); VSS circuit troubleshooting; plus our bench tests.",
]
for n in notes:
    for i, line in enumerate(wrap(n, f13, SW - 20)):
        d.text((OX + (0 if i == 0 else 12), ny), ('- ' if i == 0 else '') + line, font=f13, fill=(30, 30, 30))
        ny += 17
    ny += 5

# ------------------------------------------------------------------ right: legend
RX = OX + SW + 40
ry = 70
lx = RX
for key in ['PWR', 'GND', 'OK', 'NEXT', 'PLAN', 'NA']:
    c, label = ST[key]
    d.rounded_rectangle([lx, ry, lx + 16, ry + 16], 3, fill=c)
    d.text((lx + 22, ry + 1), label, font=f13, fill='black')
    lx += 30 + d.textlength(label, font=f13) + 20
ry += 36

# ------------------------------------------------------------------ right: coloured connector diagrams
CW, CH = 34, 26
def connector(x, y, title, data, unused):
    st = {p[0]: p[2] for p in data}
    d.text((x, y), title, font=f15b, fill='black')
    y += 36
    top = {0: 1, 1: 2, 2: 3, 3: 4, 4: 5, 8: 6, 9: 7, 10: 8, 11: 9, 12: 10}
    bot = {0: 11, 1: 12, 2: 13, 3: 14, 4: 15, 5: 16, 7: 17, 8: 18, 9: 19, 10: 20, 11: 21, 12: 22}
    # latch
    d.rectangle([x + 5 * CW, y - 10, x + 8 * CW, y + CH], outline='black', width=2)
    d.line([x + 5 * CW, y + CH, x + 8 * CW, y], fill='black', width=1)
    d.line([x + 5 * CW, y, x + 8 * CW, y + CH], fill='black', width=1)
    for row, mp in ((0, top), (1, bot)):
        for col in range(13):
            bx, by = x + col * CW, y + row * CH
            if col in mp:
                pin = mp[col]
                c = ST[st.get(pin, 'NA')][0]
                d.rectangle([bx, by, bx + CW, by + CH], fill=c, outline='black')
                txt = str(pin)
                tc = 'black' if st.get(pin, 'NA') in ('NA', 'NEXT') else 'white'
                d.text((bx + (CW - d.textlength(txt, font=f13b)) / 2, by + 6), txt, font=f13b, fill=tc)
            elif row == 1 and col == 6:
                d.rectangle([bx, by, bx + CW, by + CH], fill='white', outline='black')
                d.line([bx + 6, by + 5, bx + CW - 6, by + CH - 5], fill='black', width=2)
                d.line([bx + 6, by + CH - 5, bx + CW - 6, by + 5], fill='black', width=2)
    return y + 2 * CH

connector(RX, ry, "Connector A - green (22P)", A, A_UNUSED)
yb = connector(RX + 13 * CW + 70, ry, "Connector B - light blue (22P)", B, B_UNUSED)
d.text((RX, yb + 6), "Harness-side view (same as the manual). Cluster socket is mirrored.", font=f12, fill=(90, 90, 90))
ry = yb + 34

# ------------------------------------------------------------------ right: pin table
TX = RX
COLS = [('Pin', 44), ('Wire', 108), ('Manual says', 230), ('How it works / Nano hookup', W - RX - 20 - 44 - 108 - 230)]
def table_header(y):
    x = TX
    d.rectangle([TX, y, W - 20, y + 22], fill=(235, 235, 235))
    for name, w in COLS:
        d.text((x + 6, y + 4), name, font=f13b, fill='black'); x += w
    return y + 24

def swatch(x, y, wire):
    parts = wire.split('/')
    w = 30
    for i, p in enumerate(parts):
        c = COLORS.get(p, (128, 128, 128))
        seg = w / len(parts)
        d.rectangle([x + i * seg, y, x + (i + 1) * seg, y + 12], fill=c)
    d.rectangle([x, y, x + w, y + 12], outline='black')
    d.text((x + w + 6, y - 1), wire, font=f12, fill='black')

def table(y, conn, data, unused):
    d.text((TX, y), f"Connector {conn}", font=f15b, fill='black'); y += 22
    y = table_header(y)
    for pin, wire, st, fn, how in data:
        c = ST[st][0]
        x = TX
        fn_lines = wrap(fn, f12, COLS[2][1] - 12)
        how_lines = wrap(how, f12, COLS[3][1] - 12)
        h = max(len(fn_lines), len(how_lines)) * 15 + 8
        d.rectangle([TX, y, W - 20, y + h], fill=tuple(int(v * 0.18 + 255 * 0.82) for v in c))
        d.rectangle([TX, y, TX + 5, y + h], fill=c)
        d.text((x + 10, y + 4), f"{conn}{pin}", font=f13b, fill='black'); x += COLS[0][1]
        swatch(x + 4, y + 6, wire); x += COLS[1][1]
        for i, l in enumerate(fn_lines): d.text((x + 6, y + 4 + i * 15), l, font=f12, fill='black')
        x += COLS[2][1]
        for i, l in enumerate(how_lines): d.text((x + 6, y + 4 + i * 15), l, font=f12, fill='black')
        d.line([TX, y + h, W - 20, y + h], fill='white', width=2)
        y += h + 1
    d.text((TX + 6, y + 4), f"Not used (no wire): " + ", ".join(f"{conn}{p}" for p in unused), font=f12, fill=(110, 110, 110))
    return y + 30

ry = table(ry, 'A', A, A_UNUSED)
ry = table(ry, 'B', B, B_UNUSED)

img = img.crop((0, 0, W, max(ry, ny) + 20))
img.save(OUT)
print('saved', OUT, img.size)
