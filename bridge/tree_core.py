"""Talk to an iDeal LED tree (TYPE1 command set) over Bluetooth LE.

Shared by the bridge (schedule + Alexa). The web page has its own copy of
the same packets in index.html.
"""
import asyncio
import logging
import threading

from bleak import BleakClient, BleakScanner
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

log = logging.getLogger("tree")

KEY = bytes([0x34, 0x52, 0x2A, 0x5B, 0x7A, 0x6E, 0x49, 0x2C,
             0x08, 0x09, 0x0A, 0x9D, 0x8D, 0x2A, 0x23, 0xF8])
CMD_CHAR = "d44bc439-abfd-45a2-b575-925416129600"     # encrypted commands
DATA_CHAR = "d44bc439-abfd-45a2-b575-92541612960a"    # plain picture frames
NOTIFY_CHAR = "d44bc439-abfd-45a2-b575-925416129601"  # acks


def encrypt(block: bytes) -> bytes:
    block = block.ljust(16, b"\0")[:16]
    enc = Cipher(algorithms.AES(KEY), modes.ECB()).encryptor()
    return enc.update(block) + enc.finalize()


def cmd(name: str, *args: int) -> bytes:
    body = name.encode() + bytes(args)
    return encrypt(bytes([len(body) + 1]) + body)


ON = lambda: cmd("LEDON")
OFF = lambda: cmd("LEDOFF")
COLOR = lambda r, g, b: cmd("COLO", g, r, b)              # G R B order
LIGHT = lambda v: cmd("LIGHT", max(1, min(100, v)))
SPEED = lambda v: cmd("SPEED", max(0, min(100, v)))
MODE = lambda n: cmd("MODE", n)

# The 11 animation styles the app offers. They have no names in the app;
# mode numbers 1-8 and 10-12 (9 is never used).
EFFECT_MODES = [1, 2, 3, 4, 5, 6, 7, 8, 10, 11, 12]

# Presets: an animation style with our own colours. "mode" is our best guess
# and is tuned on the real tree (the web page has a "Try next style" button).
PRESETS = {
    "ice sparkle": {"mode": 4, "speed": 60, "brightness": 10,
                    "colors": [(150, 220, 255), (60, 170, 255), (210, 245, 255), (0, 120, 255), (255, 255, 255)]},
    "warm sparkle": {"mode": 4, "speed": 60, "brightness": 10,
                     "colors": [(255, 170, 60), (255, 130, 25), (255, 205, 130), (255, 110, 10)]},
    "color fade": {"mode": 2, "speed": 30, "brightness": 10,
                   "colors": [(255, 60, 60), (255, 160, 40), (255, 230, 80), (80, 230, 120),
                              (70, 200, 255), (110, 110, 255), (200, 90, 255)]},
}


def effect_frames(mode: int, colors: list) -> list:
    """EFF packets: 0E 'EFF' mode count (index<<4 | n) then up to 3 GRB colours."""
    frames = [colors[i:i + 3] for i in range(0, len(colors), 3)]
    out = []
    for index, chunk in enumerate(frames):
        p = bytearray(16)
        p[0:4] = b"\x0eEFF"
        p[4] = mode
        p[5] = len(colors)
        p[6] = (index << 4) | len(chunk)
        for n, c in enumerate(chunk):
            p[7 + n * 3:10 + n * 3] = bytes([c[1], c[0], c[2]])   # G R B, like COLO
        out.append(encrypt(bytes(p)))
    return out


def fire_picture(rows: int = 20, cols: int = 20) -> bytes:
    """Pink flames in the bottom rows of the tree's 20 x 20 picture grid.

    Data is G, R, B per LED, column by column, row 0 at the top.
    """
    heights = [5, 7, 4, 8, 6, 5, 7, 9, 6, 4, 6, 8, 5, 7, 4, 6, 8, 5, 7, 6]
    data = bytearray()
    for c in range(cols):
        h = heights[c % len(heights)]
        for r in range(rows):
            depth = rows - 1 - r            # 0 = bottom row
            if depth >= h:
                rgb = (0, 0, 0)
            elif depth >= h - 2:
                rgb = (255, 120, 200)       # pale pink tips
            elif depth >= h - 4:
                rgb = (255, 40, 150)        # hot pink
            else:
                rgb = (200, 0, 90)          # deep pink base
            data += bytes([rgb[1], rgb[0], rgb[2]])
    return bytes(data)


class Tree:
    """Runs its own asyncio loop in a thread; methods are safe to call from anywhere.

    It connects only when there's something to send and drops the connection
    after `idle` seconds, so the web page can still connect in between.
    """

    def __init__(self, name: str, idle: float = 20):
        self.name = name
        self.idle = idle
        self.client = None
        self.acks = asyncio.Queue()
        self.is_on = None
        self.loop = asyncio.new_event_loop()
        self._timer = None
        threading.Thread(target=self.loop.run_forever, daemon=True).start()

    def run(self, coro, timeout=25):
        return asyncio.run_coroutine_threadsafe(coro, self.loop).result(timeout)

    async def _connect(self):
        if self.client and self.client.is_connected:
            return self.client
        log.info("scanning for %s", self.name)
        dev = await BleakScanner.find_device_by_name(self.name, timeout=15)
        if not dev:
            raise RuntimeError(f"{self.name} not found (is it powered, and is the iDeal LED app or the web page connected?)")
        self.client = BleakClient(dev)
        await self.client.connect()
        try:
            await self.client.start_notify(NOTIFY_CHAR, lambda _, d: self.acks.put_nowait(bytes(d)))
        except Exception as e:  # acks are a nicety
            log.warning("no notifications: %s", e)
        log.info("connected")
        return self.client

    def _arm_idle(self):
        if self._timer:
            self._timer.cancel()
        self._timer = self.loop.call_later(self.idle, lambda: asyncio.ensure_future(self._drop()))

    async def _drop(self):
        if self.client and self.client.is_connected:
            await self.client.disconnect()
            log.info("disconnected (idle)")

    async def _send(self, packets, char=CMD_CHAR, wait_ack=False, gap=0.06):
        c = await self._connect()
        for p in packets:
            while not self.acks.empty():
                self.acks.get_nowait()
            await c.write_gatt_char(char, p, response=False)
            if wait_ack:
                try:
                    await asyncio.wait_for(self.acks.get(), 1.0)
                except asyncio.TimeoutError:
                    pass
            await asyncio.sleep(gap)
        self._arm_idle()

    # ---- public API ------------------------------------------------------
    def on(self):
        self.run(self._send([ON()])); self.is_on = True

    def off(self):
        self.run(self._send([OFF()])); self.is_on = False

    def color(self, r, g, b, brightness=None):
        packets = [ON(), COLOR(r, g, b)] + ([LIGHT(brightness)] if brightness else [])
        self.run(self._send(packets)); self.is_on = True

    def preset(self, name: str):
        if name == "pink fire":
            return self.fire()
        p = PRESETS[name]
        async def go():
            await self._send([ON()])
            await self._send(effect_frames(p["mode"], p["colors"]), wait_ack=True)
            await self._send([LIGHT(p["brightness"]), SPEED(p["speed"])])
        self.run(go()); self.is_on = True

    def fire(self, mode: int = 2, speed: int = 40, brightness: int = 10):
        data = fire_picture()
        frames = []
        for i in range(0, len(data), 18):           # small frames work at any MTU
            chunk = data[i:i + 18]
            frames.append((bytes([len(chunk) + 1, i // 18]) + chunk).ljust(20, b"\0"))
        async def go():
            await self._send([ON()])
            await self._send([cmd("DATS", 1, len(data) >> 8, len(data) & 0xFF)], wait_ack=True)
            await self._send(frames, char=DATA_CHAR, wait_ack=True, gap=0.01)
            await self._send([cmd("DATCP")], wait_ack=True)
            await self._send([MODE(mode), SPEED(speed), LIGHT(brightness)])
        self.run(go(), timeout=90); self.is_on = True
