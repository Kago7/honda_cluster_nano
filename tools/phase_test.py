"""Battery-lamp investigation: run labelled phases on the emulated SEFMJ bus so the lamp's
behaviour can be matched to a cause (a byte-2 value, a change of value, or a gap in the bus).

usage: python tools/phase_test.py [--port COM4] [--secs 8] [--log file]
keys: N = next phase, Q = quit
"""
import argparse, msvcrt, time
import serial


class Nano:
    def __init__(self, port):
        self.s = serial.Serial()
        self.s.port, self.s.baudrate, self.s.timeout = port, 115200, 0.05
        self.s.dtr = False; self.s.rts = False
        self.s.open(); time.sleep(0.3); self.s.reset_input_buffer()

    def cmd(self, line, wait=0.02):
        self.s.write((line + '\n').encode()); time.sleep(wait)
        return self.s.read(4096).decode(errors='replace').strip()


def steady(v):
    return lambda n, k: n.cmd(f'#F0x{v:02X}') if k == 0 else None


def toggle(a, b):
    return lambda n, k: n.cmd(f'#F0x{(a, b)[k % 2]:02X}')


def gap(ms):
    def f(n, k):
        n.cmd('#F0x00') if k == 0 else None
        n.cmd('#E0', wait=0); time.sleep(ms / 1000); n.cmd('#E1')
    return f


PHASES = [
    ('baseline   byte2 = 00 steady', steady(0x00)),
    ('byte2 = 08 steady (bit 3)', steady(0x08)),
    ('byte2 = 10 steady (bit 4)', steady(0x10)),
    ('byte2 = 18 steady (bits 3+4)', steady(0x18)),
    ('byte2 toggles 00 <-> 08 every 1 s', toggle(0x00, 0x08)),
    ('byte2 toggles 00 <-> 10 every 1 s', toggle(0x00, 0x10)),
    ('byte2 toggles 08 <-> 10 every 1 s', toggle(0x08, 0x10)),
    ('CONTROL: byte2 = 00, same value re-sent every 1 s', lambda n, k: n.cmd('#F0x00')),
    ('CONTROL: bus stops for 50 ms every 1 s', gap(50)),
    ('CONTROL: bus stops for 200 ms every 1 s', gap(200)),
    ('CONTROL: bus stops for 1000 ms every 2 s', gap(1000)),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', default='COM4')
    ap.add_argument('--secs', type=float, default=8)
    ap.add_argument('--log', default=None)
    a = ap.parse_args()
    log = open(a.log, 'w', buffering=1) if a.log else None

    def out(msg=''):
        print(msg, flush=True)
        if log: log.write(time.strftime('%H:%M:%S ') + msg + '\n')

    n = Nano(a.port)
    n.cmd('Z'); n.cmd('#R0'); n.cmd('#H 02 00 00 70 00 00'); n.cmd('#U 01 00 00')
    out(n.cmd('#E1'))
    out('=' * 64)
    out(f' BATTERY LAMP PHASES: {len(PHASES)} phases x {a.secs:g} s.  Watch the battery light.')
    out(' keys: N next phase   Q quit')
    out('=' * 64)
    for i in range(5, 0, -1):
        print(f'\r starting in {i} ...', end='', flush=True); time.sleep(1)
    print()
    try:
        for p, (name, act) in enumerate(PHASES, 1):
            out()
            out(f'PHASE {p:2d}/{len(PHASES)}:  {name}')
            t0 = time.time(); k = 0
            interval = 2.0 if '2 s' in name else 1.0
            nxt = t0
            while time.time() - t0 < a.secs:
                if msvcrt.kbhit():
                    key = msvcrt.getwch().lower()
                    if key == 'n': break
                    if key == 'q': raise KeyboardInterrupt
                if time.time() >= nxt:
                    act(n, k); k += 1; nxt += interval
                print(f'\r          {a.secs - (time.time() - t0):4.1f} s ', end='', flush=True)
                time.sleep(0.02)
            print()
        out('\nDONE.')
    except KeyboardInterrupt:
        out('\nstopped.')
    finally:
        n.cmd('#F0x00'); out('back to baseline: ' + n.cmd('#E1')); n.s.close()


if __name__ == '__main__':
    main()
