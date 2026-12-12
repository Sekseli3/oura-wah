"""Plot a recording through the filters to see what the settings do."""

import argparse
import csv

import matplotlib.pyplot as plt
import numpy as np

from filters import Gravity, LowPass, OneEuro, tilt

DT = 1 / 50


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("csv")
    parser.add_argument("--axes", default="z,y")
    parser.add_argument("--lowpass", type=float, default=5.0, help="plain low-pass to compare against, Hz")
    parser.add_argument("--min-cutoff", type=float, default=1.0)
    parser.add_argument("--beta", type=float, default=0.05)
    parser.add_argument("--tolerance", type=float, default=700)
    parser.add_argument("--trust-floor", type=float, default=0.1)
    parser.add_argument("--out", help="save to a PNG instead of opening a window")
    args = parser.parse_args()

    with open(args.csv) as f:
        rows = list(csv.DictReader(f))
    x = np.array([int(r["x"]) for r in rows])
    y = np.array([int(r["y"]) for r in rows])
    z = np.array([int(r["z"]) for r in rows])
    mag = np.sqrt(x**2 + y**2 + z**2)
    t = np.arange(len(rows)) * DT

    a, b = args.axes.split(",")
    ia = "xyz".index(a)
    ib = "xyz".index(b)

    lowpass = LowPass(args.lowpass)
    gravity = Gravity(tolerance=args.tolerance, floor=args.trust_floor)
    euro = OneEuro(args.min_cutoff, args.beta)
    raw, plain, smooth, trust = [], [], [], []
    for i in range(len(rows)):
        sample = (x[i], y[i], z[i])
        angle = tilt(sample[ia], sample[ib])
        g = gravity(x[i], y[i], z[i], DT)
        raw.append(angle)
        plain.append(lowpass(angle, DT))
        smooth.append(euro(tilt(g[ia], g[ib]), DT))
        trust.append(gravity.trust(mag[i]))

    fig, ax = plt.subplots(3, 1, figsize=(13, 9), sharex=True)
    ax[0].plot(t, x, lw=0.7, label="x")
    ax[0].plot(t, y, lw=0.7, label="y")
    ax[0].plot(t, z, lw=0.7, label="z")
    ax[0].plot(t, mag, "k", lw=0.7, label="|a|")
    ax[0].axhline(1000, color="gray", ls=":")
    ax[0].set_ylabel("milli-g")
    ax[0].legend(loc="upper right", ncol=4)

    ax[1].plot(t, raw, color="lightgray", lw=0.7, label="raw")
    ax[1].plot(t, plain, lw=1.2, label=f"low-pass {args.lowpass:g} Hz")
    ax[1].plot(t, smooth, lw=1.2, label="what live.py sends")
    ax[1].set_ylabel("tilt °")
    ax[1].legend(loc="upper right")

    ax[2].plot(t, trust, color="tab:red", lw=0.7)
    ax[2].set_ylim(-0.05, 1.05)
    ax[2].set_ylabel("trust")
    ax[2].set_xlabel("seconds")

    fig.tight_layout()
    if args.out:
        fig.savefig(args.out, dpi=120)
    else:
        plt.show()


if __name__ == "__main__":
    main()
