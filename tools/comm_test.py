"""Comm-line (cluster A2) experiments. Drives the Nano's '#' comm commands over USB serial.

usage: python tools/comm_test.py p30 [--port COM4] [--secs 90]

p30: replays Honda OBD1 (P30-style) K-line traffic on the comm line, exactly as it would appear on a
     real bus: scanner request  20 05 <addr> 10 <chk>
               ECU reply        00 13 <16 data bytes> <chk>      (chk = 0x100 - sum)
     Block 0x00 carries rpm/speed/flags (MIL = data[11] bit5, AltC = data[12] bit0),
     block 0x10 carries the coolant thermistor byte in data[0].
     The coolant byte sweeps 0x10 <-> 0xF0 every 10 s; the flag bits toggle every 2 s.
"""
import argparse, sys, time
import serial


def ect_c(raw):  # P30 thermistor polynomial (from fedorenkoalex/CIVP30OBD_BT)
    x = raw
    return (155.04149 - x * 3.0414878 + x**2 * 0.03952185 - x**3 * 0.00029383913
            + x**4 * 0.0000010792568 - x**5 * 0.0000000015618437)


def open_nano(port):
    s = serial.Serial()
    s.port, s.baudrate, s.timeout = port, 115200, 0.05
    s.dtr = False; s.rts = False          # don't auto-reset the Nano
    s.open()
    time.sleep(0.3); s.reset_input_buffer()
    return s


def send(s, line, wait=0.025):
    s.write((line + '\n').encode()); time.sleep(wait)
    return s.read(4096).decode(errors='replace')


def hx(bs):
    return ' '.join(f'{b:02X}' for b in bs)


def p30(s, secs):
    send(s, '#R0'); send(s, '#B9600'); send(s, '#P0'); send(s, 'Z')
    t0 = time.time(); last_print = -1
    while time.time() - t0 < secs:
        t = time.time() - t0
        ph = (t % 10) / 10
        raw = int(0x10 + (0xF0 - 0x10) * (2 * ph if ph < 0.5 else 2 - 2 * ph))
        flags = int(t / 2) % 2 == 1
        rpm = 3000
        rraw = int(1875000 / rpm)
        blk0 = [rraw >> 8, rraw & 0xFF, 60, 0, 0, 0, 0, 0,
                0x00, 0, 0, 0x20 if flags else 0, 0x01 if flags else 0, 0, 0, 0]
        blk1 = [raw, 0x80, 0, 0x60, 0x60, 0x40, 0x80, 146, 0x40, 0, 0, 0, 0, 0, 0, 0]
        for addr, blk in ((0x00, blk0), (0x10, blk1)):
            send(s, f'#Q 20 05 {addr:02X} 10')
            send(s, '#Q 00 13 ' + hx(blk), wait=0.03)
        sec = int(t)
        if sec != last_print:
            last_print = sec
            print(f't={sec:3d}s  ECT raw 0x{raw:02X} (~{ect_c(raw):5.0f} C)  MIL/AltC bits {"ON " if flags else "off"}', flush=True)
    send(s, '#R0')
    print('done')


def crc8(data):  # Honda SEFMJ CRC: poly 0x1D reflected (0xB8), init FF, xorout FF
    c = 0xFF
    for b in data:
        c ^= b
        for _ in range(8):
            c = (c >> 1) ^ 0xB8 if c & 1 else c >> 1
    return c ^ 0xFF


def pkt(*b):
    return '#Z ' + hx(list(b) + [crc8(b)])


def sefmj(s, secs, temp=None, flag_period=2.0):
    """Emulate the 2004 Civic SEFMJ bus cycle (rusEFI captures):
       BCM: 01 00 00 8C   then ECU: 02 00 <flags> <TT> 00 00 <crc>   (TT ~ coolant, seen 0x50..0x74)
       TT sweeps 0x40 <-> 0xB0 every 10 s (or is fixed with --temp); <flags> toggles 0x00/0x10."""
    send(s, '#R0'); send(s, '#B9600'); send(s, '#P0'); send(s, 'Z')
    t0 = time.time(); last_print = -1
    while time.time() - t0 < secs:
        t = time.time() - t0
        ph = (t % 10) / 10
        tt = temp if temp is not None else int(0x40 + (0xB0 - 0x40) * (2 * ph if ph < 0.5 else 2 - 2 * ph))
        flg = 0x10 if flag_period and int(t / flag_period) % 2 == 1 else 0x00
        send(s, pkt(0x01, 0x00, 0x00), wait=0.003)
        send(s, pkt(0x02, 0x00, flg, tt, 0x00, 0x00), wait=0.006)
        sec = int(t)
        if sec != last_print:
            last_print = sec
            print(f't={sec:3d}s  TT=0x{tt:02X} (if C+40: {tt - 40:4d} C)  byte2=0x{flg:02X}', flush=True)
    send(s, '#R0')
    print('done')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('test', choices=['p30', 'sefmj'])
    ap.add_argument('--temp', type=lambda x: int(x, 0), default=None, help='sefmj: fixed TT byte, e.g. 0x70')
    ap.add_argument('--port', default='COM4')
    ap.add_argument('--secs', type=float, default=90)
    a = ap.parse_args()
    s = open_nano(a.port)
    try:
        if a.test == 'p30':
            p30(s, a.secs)
        else:
            sefmj(s, a.secs, temp=a.temp)
    finally:
        s.close()
