"""
QRNG Analysis — basic statistical tests on captured entropy.bin
"""

import sys
import math
from pathlib import Path
from collections import Counter


def byte_frequency(data: bytes) -> dict:
    counts = Counter(data)
    return {b: counts.get(b, 0) for b in range(256)}


def entropy_bits(data: bytes) -> float:
    n = len(data)
    counts = Counter(data)
    return -sum((c / n) * math.log2(c / n) for c in counts.values() if c > 0)


def monobit_test(data: bytes) -> float:
    bits = sum(bin(b).count("1") for b in data)
    total = len(data) * 8
    return bits / total  # should be ~0.5


def main():
    path = Path("entropy.bin")
    if not path.exists():
        print("No entropy.bin found. Run capture.py first.")
        sys.exit(1)

    data = path.read_bytes()
    n = len(data)

    print(f"=== QRNG Analysis ===")
    print(f"Bytes captured : {n:,}")
    print(f"Bits captured  : {n*8:,}")
    print()

    ent = entropy_bits(data)
    print(f"Shannon entropy: {ent:.4f} bits/byte  (ideal = 8.0000)")

    ones_ratio = monobit_test(data)
    print(f"Monobit ratio  : {ones_ratio:.4f}  (ideal = 0.5000)")

    freq = byte_frequency(data)
    min_b, max_b = min(freq, key=freq.get), max(freq, key=freq.get)
    print(f"Rarest byte    : 0x{min_b:02x} ({freq[min_b]} times)")
    print(f"Most common    : 0x{max_b:02x} ({freq[max_b]} times)")

    chi_expected = n / 256
    chi_sq = sum((c - chi_expected) ** 2 / chi_expected for c in freq.values())
    print(f"Chi-squared    : {chi_sq:.1f}  (255 dof; good range ~200–310)")

    print()
    if ent > 7.9 and abs(ones_ratio - 0.5) < 0.01 and 200 < chi_sq < 310:
        print("PASS — All basic tests pass, looks like good entropy.")
    else:
        print("WARN — Some tests outside ideal range, check your hardware.")


if __name__ == "__main__":
    main()
