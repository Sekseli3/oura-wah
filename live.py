"""Turn ring tilt into a wah position and send it as MIDI CC."""

import argparse
import asyncio
import time

import mido

from filters import Gravity, OneEuro, tilt
from ring import Ring, add_ring_args

RATE = 50  # samples per second from the ring
DT = 1 / RATE
HEARTBEAT_S = 0.25
CC_ON_OFF = 5


def wrap(deg):
    """Keep an angle between -180 and 180."""
    return (deg + 180) % 360 - 180


def bar(pos, width=40):
    n = round(pos * width)
    return "█" * n + "·" * (width - n)


async def hold(stream, gravity, ia, ib, prompt):
    """Ask for a pose, give 2 s to get there, then average 2 s of it."""
    print(prompt)
    sum_a = 0.0
    sum_b = 0.0
    n = 0
    async for s in stream:
        g = gravity(s.x, s.y, s.z, DT)
        n += 1
        if n > 2 * RATE:
            sum_a += g[ia]
            sum_b += g[ib]
        if n == 4 * RATE:
            # average the vector, not the angle, so ±180° can't mess it up
            return tilt(sum_a, sum_b)


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--axes", default="z,y")
    parser.add_argument("--calib", help="up,down angles printed by an earlier run")
    parser.add_argument("--tolerance", type=float, default=700)
    parser.add_argument("--trust-floor", type=float, default=0.1)
    parser.add_argument("--min-cutoff", type=float, default=1.0)
    parser.add_argument("--beta", type=float, default=0.05)
    parser.add_argument("--cc", type=int, default=4)
    parser.add_argument("--channel", type=int, default=1)
    parser.add_argument("--minutes", type=float, default=10)
    parser.add_argument("--dry-run", action="store_true", help="no MIDI, just the bar")
    add_ring_args(parser)
    args = parser.parse_args()

    a, b = args.axes.split(",")
    ia = "xyz".index(a)
    ib = "xyz".index(b)
    gravity = Gravity(tolerance=args.tolerance, floor=args.trust_floor)
    euro = OneEuro(args.min_cutoff, args.beta)

    midi = None
    if not args.dry_run:
        midi = mido.open_output("Oura Wah", virtual=True)
        print(f'MIDI port "Oura Wah": CC {args.cc} = wah position, CC {CC_ON_OFF} = on/off')

    def send(control, value):
        if midi:
            midi.send(mido.Message("control_change", channel=args.channel - 1, control=control, value=value))

    try:
        async with Ring(args.address, args.key_file) as ring:
            stream = ring.accel(args.minutes * 60)

            if args.calib:
                up, down = [float(v) for v in args.calib.split(",")]
            else:
                up = await hold(stream, gravity, ia, ib, "hold as if the wah is all the way up")
                down = await hold(stream, gravity, ia, ib, "hold as if the wah is pressed all the way down")

            span = wrap(down - up)
            if abs(span) < 20:
                raise SystemExit("up and down are less than 20° apart, try another --axes")
            if not args.calib:
                print(f"\nready (next time you can skip this with --calib={up:.0f},{down:.0f})\n")

            send(CC_ON_OFF, 127)
            last_cc = None
            last_sent = 0.0
            n = 0
            async for s in stream:
                g = gravity(s.x, s.y, s.z, DT)
                # degrees from the up position, positive towards down
                angle = wrap(tilt(g[ia], g[ib]) - up)
                if span < 0:
                    angle = -angle
                angle = euro(angle, DT)
                pos = min(1.0, max(0.0, angle / abs(span)))
                cc = round(pos * 127)

                # resend now and then so a plugin knows we're still here
                now = time.monotonic()
                if cc != last_cc or now - last_sent > HEARTBEAT_S:
                    send(args.cc, cc)
                    last_cc = cc
                    last_sent = now

                n += 1
                if n % 3 == 0:
                    print(f"\r up {bar(pos)} down   CC {cc:3d}   |a| {s.mag:5.0f} ", end="", flush=True)
    except ConnectionError as e:
        print(f"\n\nlost the ring: {e}. Run live.py again to reconnect.")
    finally:
        send(CC_ON_OFF, 0)
        if midi:
            time.sleep(0.05)
            midi.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nstopped")
