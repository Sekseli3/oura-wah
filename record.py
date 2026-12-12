"""Record the ring's accelerometer to a CSV file."""

import argparse
import asyncio
import csv
from pathlib import Path

from ring import Ring, add_ring_args


def bar(v, width=21):
    """-1000..1000 milli-g as a bar with | at zero."""
    mid = width // 2
    end = mid + round(v / 1000 * mid)
    end = max(0, min(width - 1, end))
    cells = ["·"] * width
    for i in range(min(mid, end), max(mid, end) + 1):
        cells[i] = "█"
    cells[mid] = "|"
    return "".join(cells)


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=float, default=30)
    parser.add_argument("--out", default="data/recording.csv")
    add_ring_args(parser)
    args = parser.parse_args()

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    start = None
    seqs = []

    async with Ring(args.address, args.key_file) as ring:
        print(f"recording {args.seconds:.0f} s to {out}\n")
        with out.open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["t", "seq", "rate", "x", "y", "z"])
            async for s in ring.accel(args.seconds):
                if start is None:
                    start = s.t
                writer.writerow([f"{s.t - start:.5f}", s.seq, s.rate, s.x, s.y, s.z])
                count += 1
                if not seqs or seqs[-1] != s.seq:
                    seqs.append(s.seq)
                if count % 20 == 0:
                    line = f"x {bar(s.x)} {s.x:6d}   y {bar(s.y)} {s.y:6d}   z {bar(s.z)} {s.z:6d}"
                    print(f"\r{line}   |a| {s.mag:5.0f} ", end="", flush=True)

    dropped = 0
    for a, b in zip(seqs, seqs[1:]):
        dropped += (b - a) % 256 - 1
    print(f"\n\n{count} samples, {count / args.seconds:.0f} per second, {dropped} messages dropped")
    print(f"saved {out}")


if __name__ == "__main__":
    asyncio.run(main())
