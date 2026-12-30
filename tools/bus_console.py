"""Interactive console for the emulated SEFMJ bus: type a value and the Nano sends it immediately.

usage: python tools/bus_console.py [--port COM4]

  08            byte 2 = 0x08          (hex, 0x prefix optional)
  b00011000     byte 2 in binary       (bit 7 ... bit 0)
  t 70          coolant byte (TT) = 0x70
  g 50          coolant gauge in % (0 = C = TT 0x50, 100 = H = TT 0xAF)
  B4 1A         set any ECU byte: B<index 0-5> <hex>
  h 02 00 08 70 00 00   whole ECU packet
  u 01 00 00    whole BCM packet
  v 00 40 06 00 whole status packet (3rd packet: seatbelt etc.)
  on / off      start / stop the bus
  ?             show the packets
  q             quit (the bus keeps running)
"""
import argparse, time
import serial


def hx(bs):
    return ' '.join(f'{b:02X}' for b in bs)


def bits(v):
    return ' '.join(f'{(v >> i) & 1}' for i in range(7, -1, -1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', default='COM4')
    a = ap.parse_args()
    s = serial.Serial()
    s.port, s.baudrate, s.timeout = a.port, 115200, 0.05
    s.dtr = False; s.rts = False                  # don't auto-reset the Nano
    s.open(); time.sleep(0.3); s.reset_input_buffer()

    def cmd(line):
        s.write((line + '\n').encode()); time.sleep(0.05)
        return s.read(4096).decode(errors='replace').strip()

    ecu = [0x02, 0x00, 0x00, 0x70, 0x00, 0x00]
    bcm = [0x01, 0x00, 0x00]
    sts = [0x00, 0x40, 0x06, 0x00]
    running = True

    def push():
        cmd('#H ' + hx(ecu)); cmd('#U ' + hx(bcm)); cmd('#V ' + hx(sts))
        return cmd('#E1' if running else '#E0')

    def show(nano_line):
        print(f'   byte 2 = 0x{ecu[2]:02X}   bits 7..0: {bits(ecu[2])}   coolant TT = 0x{ecu[3]:02X}')
        print(f'   Nano: {nano_line}')

    cmd('Z'); cmd('#R0')
    print(__doc__.split('\n', 3)[3])
    show(push())
    while True:
        try:
            line = input('\nbyte2> ').strip().lower()
        except (EOFError, KeyboardInterrupt):
            break
        if not line:
            continue
        try:
            if line == 'q':
                break
            elif line == '?':
                pass
            elif line == 'on':
                running = True
            elif line == 'off':
                running = False
            elif line.startswith('b') and len(line) > 2 and set(line[1:]) <= {'0', '1'}:
                ecu[2] = int(line[1:], 2) & 0xFF
            elif line.startswith('g'):
                pct = min(100.0, max(0.0, float(line[1:])))
                ecu[3] = round(0x50 + (0xAF - 0x50) * pct / 100)
            elif line.startswith('t'):
                ecu[3] = int(line[1:].strip(), 16) & 0xFF
            elif line.startswith('b') and ' ' in line:
                idx, val = line[1:].split()
                if not 0 <= int(idx) <= 5: raise ValueError
                ecu[int(idx)] = int(val, 16) & 0xFF
            elif line.startswith('h'):
                v = [int(x, 16) & 0xFF for x in line[1:].split()]
                if len(v) != 6: raise ValueError
                ecu[:] = v
            elif line.startswith('v'):
                v = [int(x, 16) & 0xFF for x in line[1:].split()]
                if len(v) != 4: raise ValueError
                sts[:] = v
            elif line.startswith('u'):
                v = [int(x, 16) & 0xFF for x in line[1:].split()]
                if len(v) != 3: raise ValueError
                bcm[:] = v
            else:
                ecu[2] = int(line, 16) & 0xFF
        except ValueError:
            print('   ? not understood (examples: 08   b00011000   t 70   b4 1a)')
            continue
        show(push())
    print('bus left running:', cmd('#E1' if running else '#E0'))
    s.close()


if __name__ == '__main__':
    main()
