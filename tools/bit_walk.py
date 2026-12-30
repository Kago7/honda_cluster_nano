"""Walk every bit of the emulated SEFMJ bus packets and show which one is being tested.

The Nano's firmware keeps the bus running (BCM 01 00 00 + CRC, ECU 02 .. + CRC every 10 ms).
For each bit this sets ONLY that bit for --on seconds, then returns to the baseline for --off seconds,
so any lamp/needle that reacts turns on with the bit and off again at baseline.

usage: python tools/bit_walk.py [sts|ecu|bcm|bus|all]   (bus = sts + ecu, default) [--port COM4] [--on 4] [--off 1.5] [--temp 0x70] [--log file]
Each step FLIPS one bit of the baseline (so bits that are 1 in the baseline are tested by clearing them).
keys while running:  SPACE = pause/resume   B = back one bit   N = next bit   Q = quit
"""
import argparse, msvcrt, sys, time
import serial

ECU_BASE = [0x02, 0x00, 0x00, 0x70, 0x00, 0x00]   # byte 3 = coolant (TT), not walked
BCM_BASE = [0x01, 0x00, 0x00]
STS_BASE = [0x00, 0x40, 0x06, 0x00]                # 3rd packet of the car's cycle (seatbelt etc.)
WALKS = {
    'sts': [('STS', 1), ('STS', 2), ('STS', 3)],
    'ecu': [('ECU', 1), ('ECU', 2), ('ECU', 4), ('ECU', 5)],
    'bcm': [('BCM', 1), ('BCM', 2)],
}


def hx(bs):
    return ' '.join(f'{b:02X}' for b in bs)


class Nano:
    def __init__(self, port):
        self.s = serial.Serial()
        self.s.port, self.s.baudrate, self.s.timeout = port, 115200, 0.05
        self.s.dtr = False; self.s.rts = False        # don't auto-reset the Nano
        self.s.open(); time.sleep(0.3); self.s.reset_input_buffer()

    def cmd(self, line):
        self.s.write((line + '\n').encode()); time.sleep(0.05)
        return self.s.read(4096).decode(errors='replace').strip()

    def set(self, ecu, bcm, sts):
        self.cmd('#H ' + hx(ecu)); self.cmd('#V ' + hx(sts))
        return self.cmd('#U ' + hx(bcm))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('which', nargs='?', default='bus', choices=['sts', 'ecu', 'bcm', 'bus', 'all'])
    ap.add_argument('--port', default='COM4')
    ap.add_argument('--on', type=float, default=4.0)
    ap.add_argument('--off', type=float, default=1.5)
    ap.add_argument('--temp', type=lambda x: int(x, 0), default=0x70)
    ap.add_argument('--log', default=None)
    a = ap.parse_args()
    log = open(a.log, 'w', buffering=1) if a.log else None

    def out(msg=''):
        print(msg, flush=True)
        if log: log.write(time.strftime('%H:%M:%S ') + msg + '\n')

    ECU_BASE[3] = a.temp
    walk = {'all': WALKS['sts'] + WALKS['ecu'] + WALKS['bcm'],
            'bus': WALKS['sts'] + WALKS['ecu']}.get(a.which) or WALKS[a.which]
    tests = [(pk, by, bit) for pk, by in walk for bit in range(8)]
    n = Nano(a.port)
    n.cmd('Z'); n.cmd('#R0'); n.cmd('#M1')          # status packet ON (slot 3) for the whole walk
    n.set(ECU_BASE, BCM_BASE, STS_BASE)
    out(n.cmd('#E1'))
    out('=' * 64)
    out(f' BIT WALK: {len(tests)} bits, {a.on:g} s ON then {a.off:g} s baseline each')
    out(f' baseline  ECU {hx(ECU_BASE)}   BCM {hx(BCM_BASE)}   STS {hx(STS_BASE)}')
    out(' keys: SPACE pause/resume   B back   N next   Q quit')
    out('=' * 64)
    for i in range(5, 0, -1):
        print(f'\r starting in {i} ...', end='', flush=True); time.sleep(1)
    print()

    i = 0
    paused = False
    try:
        while i < len(tests):
            pk, by, bit = tests[i]
            ecu, bcm, sts = ECU_BASE[:], BCM_BASE[:], STS_BASE[:]
            pkt = {'ECU': ecu, 'BCM': bcm, 'STS': sts}[pk]
            pkt[by] ^= 1 << bit
            n.set(ecu, bcm, sts)
            state = 'ON' if pkt[by] >> bit & 1 else 'OFF (cleared)'
            out()
            out(f'[{i + 1:2d}/{len(tests)}]  >>> {pk} byte {by}  bit {bit}  (0x{1 << bit:02X}) {state} <<<')
            out(f'         ECU {hx(ecu)}   BCM {hx(bcm)}   STS {hx(sts)}')
            step, t_end, phase = 1, time.time() + a.on, 'ON '
            while True:
                if msvcrt.kbhit():
                    k = msvcrt.getwch().lower()
                    if k == ' ':
                        paused = not paused
                        out('   -- PAUSED (bit still set), SPACE to resume --' if paused else '   -- resumed --')
                        if not paused: t_end = time.time() + (a.on if phase == 'ON ' else a.off)
                    elif k == 'b': step = -1; break
                    elif k == 'n': step = 1; break
                    elif k == 'q': raise KeyboardInterrupt
                if paused:
                    time.sleep(0.05); continue
                left = t_end - time.time()
                if left <= 0:
                    if phase == 'ON ':
                        n.set(ECU_BASE, BCM_BASE, STS_BASE)
                        phase, t_end = 'off', time.time() + a.off
                        continue
                    break
                print(f'\r         {phase} {left:4.1f} s ', end='', flush=True)
                time.sleep(0.05)
            print()
            i = max(0, i + step)
        out('\nDONE - all bits tested.')
    except KeyboardInterrupt:
        out('\nstopped.')
    finally:
        n.set(ECU_BASE, BCM_BASE, STS_BASE)
        out('back to baseline: ' + n.cmd('#E1'))
        n.s.close()


if __name__ == '__main__':
    main()
