"""
QRNG Entropy Source — quantum random bytes from the XIAO SAMD21 hardware,
usable as a drop-in RNG for numpy, random, torch, and LLM sampling.
"""

import random
import struct
import threading
import time
from pathlib import Path

import serial

PORT = "COM4"
BAUD = 115200
BUFFER_MIN = 512   # bytes to keep ready in the internal buffer


class QRNGSource:
    """
    Continuously reads entropy from the QRNG serial device and exposes
    standard random-number interfaces for seeding AI/ML frameworks.

    Usage:
        qrng = QRNGSource()
        qrng.start()          # begins background filling
        seed = qrng.get_seed()  # 256-bit int for seeding
        arr  = qrng.floats(1000)  # numpy-compatible uniform [0, 1)
        qrng.stop()
    """

    def __init__(self, port: str = PORT, baud: int = BAUD):
        self._port = port
        self._baud = baud
        self._buf: bytearray = bytearray()
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._running = False

    # ------------------------------------------------------------------ #
    # Lifecycle                                                            #
    # ------------------------------------------------------------------ #

    def start(self) -> "QRNGSource":
        """Open the serial port and start the background reader thread."""
        self._running = True
        self._thread = threading.Thread(target=self._fill_loop, daemon=True)
        self._thread.start()
        # Wait until we have at least BUFFER_MIN bytes ready
        deadline = time.monotonic() + 10
        while len(self._buf) < BUFFER_MIN:
            if time.monotonic() > deadline:
                raise TimeoutError("QRNG device did not respond within 10 s")
            time.sleep(0.05)
        return self

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=2)

    def __enter__(self):
        return self.start()

    def __exit__(self, *_):
        self.stop()

    # ------------------------------------------------------------------ #
    # Internal                                                             #
    # ------------------------------------------------------------------ #

    def _fill_loop(self):
        while self._running:
            try:
                with serial.Serial(self._port, self._baud, timeout=1) as ser:
                    while self._running:
                        chunk = ser.read(256)
                        if chunk:
                            with self._lock:
                                self._buf.extend(chunk)
            except serial.SerialException as e:
                print(f"[QRNG] Serial error: {e}; retrying in 2 s…")
                time.sleep(2)

    def _get_bytes(self, n: int) -> bytes:
        """Block until n quantum bytes are available, then return them."""
        while True:
            with self._lock:
                if len(self._buf) >= n:
                    data = bytes(self._buf[:n])
                    del self._buf[:n]
                    return data
            time.sleep(0.005)

    # ------------------------------------------------------------------ #
    # Public API                                                           #
    # ------------------------------------------------------------------ #

    def get_bytes(self, n: int) -> bytes:
        """Return n raw quantum-random bytes."""
        return self._get_bytes(n)

    def get_seed(self, bits: int = 256) -> int:
        """Return a quantum-random integer suitable for seeding an RNG."""
        n_bytes = bits // 8
        return int.from_bytes(self._get_bytes(n_bytes), "big")

    def get_float(self) -> float:
        """Return one uniform float in [0, 1)."""
        raw = self._get_bytes(4)
        n = struct.unpack(">I", raw)[0]
        return n / 2**32

    def floats(self, count: int):
        """Return a list of `count` uniform floats in [0, 1)."""
        raw = self._get_bytes(4 * count)
        return [struct.unpack_from(">I", raw, i * 4)[0] / 2**32 for i in range(count)]

    def get_int(self, low: int, high: int) -> int:
        """Return a uniform integer in [low, high] (inclusive)."""
        span = high - low + 1
        # rejection sampling to avoid modulo bias
        bits_needed = span.bit_length()
        n_bytes = max(1, (bits_needed + 7) // 8)
        mask = (1 << bits_needed) - 1
        while True:
            candidate = int.from_bytes(self._get_bytes(n_bytes), "big") & mask
            if candidate < span:
                return low + candidate

    def seed_stdlib(self):
        """Seed Python's built-in `random` module with quantum entropy."""
        random.seed(self.get_seed())
        print(f"[QRNG] Seeded stdlib random with 256-bit quantum seed")

    def seed_numpy(self):
        """Seed numpy's default random generator with quantum entropy."""
        try:
            import numpy as np
            seed = self.get_seed()
            np.random.seed(seed % (2**32))          # legacy API
            rng = np.random.default_rng(seed)       # new-style Generator
            print(f"[QRNG] Seeded numpy (legacy + Generator) with 256-bit quantum seed")
            return rng
        except ImportError:
            print("[QRNG] numpy not installed; skipping")
            return None

    def seed_torch(self):
        """Seed PyTorch's RNG with quantum entropy (CPU + CUDA if available)."""
        try:
            import torch
            seed = self.get_seed(64)   # torch uses 64-bit seeds
            torch.manual_seed(seed)
            if torch.cuda.is_available():
                torch.cuda.manual_seed_all(seed)
            print(f"[QRNG] Seeded torch (CPU + CUDA) with 64-bit quantum seed")
        except ImportError:
            print("[QRNG] torch not installed; skipping")

    def seed_all(self):
        """Seed stdlib random, numpy, and torch in one call."""
        self.seed_stdlib()
        rng = self.seed_numpy()
        self.seed_torch()
        return rng

    def quantum_temperature(self, base: float = 0.7, spread: float = 0.3) -> float:
        """
        Return a quantum-jittered temperature value around `base`.
        Useful for LLM sampling when you want each call to have truly
        unpredictable (not pseudo-random) temperature variance.

        Example: quantum_temperature(0.8, 0.2) → value in [0.6, 1.0)
        """
        return base - spread / 2 + self.get_float() * spread

    def save_entropy(self, path: str | Path, n_bytes: int = 4096):
        """Write n_bytes of quantum entropy to a file for offline use."""
        data = self._get_bytes(n_bytes)
        Path(path).write_bytes(data)
        print(f"[QRNG] Saved {n_bytes} quantum bytes → {path}")


# ------------------------------------------------------------------ #
# Convenience: single-call seed without keeping the source alive      #
# ------------------------------------------------------------------ #

def quick_seed() -> int:
    """
    Open the QRNG, grab a 256-bit seed, close it, return the seed.
    Good for one-off seeding at script startup.
    """
    src = QRNGSource()
    src.start()
    seed = src.get_seed()
    src.stop()
    return seed
