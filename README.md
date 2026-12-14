# oura-wah

Hand wah from an Oura ring, Herman Li style. Rock your hand and the wah follows.

[![demo](media/demo.gif)](media/demo.mp4)

Click it for the full video with sound.

It reads the ring's accelerometer over Bluetooth, figures out the tilt and sends it out as MIDI CC, so pretty much any plugin with MIDI learn can use it. I built it for my own amp sims, [Camel Impulse](https://camelimpulse.com).

Only tested with an Oura Ring 4 on macOS.

<details open>
<summary><b>Use a spare ring</b></summary>

You have to put your own key on the ring to talk to it. After that the Oura app can't use it anymore until you reset it again. So don't do this with the ring you actually wear.

</details>

<details>
<summary><b>Pairing</b></summary>

Pair the ring with [open_oura](https://github.com/Th0rgal/open_oura), their README covers it. You need two things from that: the ring's Bluetooth address and its key file.

Put the key in this folder as `ring.key` (it's gitignored) and the address in an env var:

```sh
export OURA_ADDRESS=<address>
```

</details>

<details>
<summary><b>Check it works</b></summary>

```sh
uv sync
uv run record.py --seconds 10 --out data/test.csv
```

You should see x/y/z bars move when you turn your hand, and around 50 samples per second at the end. Values are in milli-g. When the ring is still `|a|` is about 1000, that's just gravity.

</details>

<details>
<summary><b>Play</b></summary>

```sh
uv run live.py
```

It asks you to hold your hand like the wah is all the way up, then pressed all the way down. Then you get this:

```
 up ████████████████······················· down   CC  52   |a|  1003
```

It prints a `--calib=...` you can pass next time to skip the calibration. `--dry-run` runs without MIDI.

If the bar barely moves, try `--axes x,y` or `--axes z,x`. It depends on how the ring sits on your finger.

</details>

<details>
<summary><b>MIDI</b></summary>

`live.py` makes a virtual MIDI port called "Oura Wah" (channel 1):

| CC | |
|---|---|
| 4 | wah position, 0 = up, 127 = all the way down |
| 5 | on/off, 127 when it starts and 0 when it stops |

The position gets resent every 250 ms even if you don't move, so the plugin can tell the ring is still there. If you quit or the connection drops it sends CC 5 = 0 so the wah doesn't get stuck on.

The port only exists while `live.py` is running, so start it before your plugin.

</details>

<details>
<summary><b>Using it with a plugin</b></summary>

Start `live.py`, set the plugin's MIDI input to "Oura Wah", MIDI learn the wah and rock your hand.

For example Neural DSP (Petrucci, Cory Wong and the others with a wah), standalone:

1. Settings, set MIDI input to "Oura Wah"
2. Right click the wah, "Enable MIDI Learn", move your hand
3. If you want the wah to turn off when you stop `live.py`, add a mapping by hand: CC Gate, Wah Active, CC 5

Their guide: [Controlling plugins with MIDI](https://neuraldsp.com/getting-started/controlling-plugins-with-midi). In a DAW it depends on the DAW.

</details>

<details>
<summary><b>Tuning</b></summary>

- wah shakes when you hold still: lower `--min-cutoff` (default 1)
- wah is late when you rock fast: raise `--beta` (default 0.05, try 0.1)
- strumming moves the wah: lower `--tolerance` (default 700)
- fast rocking feels sticky: raise `--tolerance`

Easiest is to record yourself playing and compare settings on that, since the recording stays the same:

```sh
uv run record.py --seconds 60 --out data/guitar.csv
uv run compare.py data/guitar.csv --tolerance 400 --beta 0.1
```

</details>

<details>
<summary><b>How it works</b></summary>

When the ring is still it only feels gravity, so the direction of gravity tells you the tilt. Moving or strumming adds acceleration on top of that, so samples that are far from 1 g count less. The angle then goes through a [One Euro filter](https://gery.casiez.net/1euro/), which smooths a lot when your hand is still and very little when it moves. Then it's scaled between your up and down positions and sent as 0 to 127.

The ring has a gyro too but you can't stream it, so turning your hand left and right while it stays flat does nothing. Only tilting works.

</details>

<details>
<summary><b>Files</b></summary>

- `ring.py` Bluetooth, auth, accelerometer stream
- `filters.py` the filters
- `record.py` record to CSV
- `compare.py` plot a recording through the filters
- `live.py` the actual wah
- `media/` the demo video

</details>

Thanks to [open_oura](https://github.com/Th0rgal/open_oura) for working out the ring's protocol.
