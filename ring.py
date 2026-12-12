"""Connect to an Oura ring over Bluetooth and stream its accelerometer."""

import asyncio
import math
import os
import struct
import time
from dataclasses import dataclass
from pathlib import Path

from bleak import BleakClient, BleakScanner
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad

# Protocol from open_oura. Every packet is [tag, length, payload].
NOTIFY_UUID = "98ed0003-a541-11e4-b6a0-0002a5d5c51b"
WRITE_UUID = "98ed0002-a541-11e4-b6a0-0002a5d5c51b"
ACCEL_BIT = 0x20
ACCEL_TAG = 0x33
STALL_S = 2.0


def packet(tag, payload=b""):
    return bytes([tag, len(payload)]) + payload


@dataclass
class Sample:
    t: float  # when it arrived (both samples in a message share it)
    seq: int  # message counter, wraps at 256
    rate: int
    x: int  # milli-g
    y: int
    z: int

    @property
    def mag(self):
        return math.sqrt(self.x**2 + self.y**2 + self.z**2)


def parse_accel(data, t):
    """One message holds one or two x/y/z samples."""
    if len(data) < 10 or data[0] != ACCEL_TAG:
        return []
    rate, seq = data[2], data[3]
    samples = []
    for offset in (4, 10):
        if offset + 6 <= len(data):
            x, y, z = struct.unpack_from("<hhh", data, offset)
            samples.append(Sample(t, seq, rate, x, y, z))
    return samples


def add_ring_args(parser):
    address = os.environ.get("OURA_ADDRESS")
    default_key = os.environ.get("OURA_KEY_FILE", str(Path(__file__).parent / "ring.key"))
    parser.add_argument("--address", default=address, required=address is None, help="or set OURA_ADDRESS")
    parser.add_argument("--key-file", default=default_key)


class Ring:
    def __init__(self, address, key_file):
        self.address = address
        self.key = bytes.fromhex(Path(key_file).read_text().strip())
        self.client = None
        self.inbox = asyncio.Queue()

    async def __aenter__(self):
        print(f"looking for {self.address} ...")
        device = await BleakScanner.find_device_by_address(self.address, timeout=30)
        if device is None:
            raise SystemExit("ring not found, try moving it or putting it on the charger for a sec")
        self.client = BleakClient(device, disconnected_callback=self.on_disconnect)
        await self.client.connect()
        await self.client.start_notify(NOTIFY_UUID, self.on_message)
        await self.authenticate()
        print("connected")
        return self

    async def __aexit__(self, *exc):
        if not (self.client and self.client.is_connected):
            return
        try:
            # the ring keeps streaming unless told to stop
            await self.write(packet(0x06, bytes(4)))
            await self.client.disconnect()
        except Exception as e:
            print(f"couldn't disconnect cleanly: {e}")

    def on_disconnect(self, _client):
        self.inbox.put_nowait((time.perf_counter(), b""))

    def on_message(self, _sender, data):
        self.inbox.put_nowait((time.perf_counter(), bytes(data)))

    async def write(self, data):
        await self.client.write_gatt_char(WRITE_UUID, data, response=True)

    async def wait_for(self, tag):
        while True:
            _, data = await asyncio.wait_for(self.inbox.get(), 5)
            if len(data) > 3 and data[0] == 0x2F and data[2] == tag:
                return data

    async def authenticate(self):
        # the ring sends a random nonce, we send it back encrypted with the key
        await self.write(packet(0x2F, b"\x2b"))
        nonce = (await self.wait_for(0x2C))[3:]
        answer = AES.new(self.key, AES.MODE_ECB).encrypt(pad(nonce, 16))
        await self.write(packet(0x2F, b"\x2d" + answer))
        result = (await self.wait_for(0x2E))[3]
        if result != 0:
            raise SystemExit("auth failed, wrong key file?")

    async def accel(self, seconds):
        minutes = max(1, math.ceil(seconds / 60))
        await self.write(packet(0x06, struct.pack("<IHB", ACCEL_BIT, minutes, 0)))
        end = time.perf_counter() + seconds
        while time.perf_counter() < end:
            try:
                t, data = await asyncio.wait_for(self.inbox.get(), STALL_S)
            except asyncio.TimeoutError:
                raise ConnectionError("no data from the ring for 2 s")
            if not data:
                raise ConnectionError("the ring disconnected")
            for sample in parse_accel(data, t):
                yield sample
