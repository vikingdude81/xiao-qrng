"""
QRNG Capture — reads debiased entropy bytes from COM4 and displays/saves them.
"""

import serial
import time
import sys
from pathlib import Path

PORT = "COM4"
BAUD = 115200
OUTPUT_FILE = "entropy.bin"


def hex_dump(data: bytes, width: int = 16) -> str:
    lines = []
    for i in range(0, len(data), width):
        chunk = data[i:i + width]
        hex_part = " ".join(f"{b:02x}" for b in chunk)
        ascii_part = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        lines.append(f"{i:06x}  {hex_part:<{width*3}}  {ascii_part}")
    return "\n".join(lines)


def main():
    print(f"Connecting to QRNG on {PORT} at {BAUD} baud...")

    try:
        ser = serial.Serial(PORT, BAUD, timeout=1)
    except serial.SerialException as e:
        print(f"ERROR: {e}")
        print("Is the XIAO plugged in and the sketch uploaded?")
        sys.exit(1)

    time.sleep(2)  # let the serial port settle
    ser.reset_input_buffer()

    print(f"Connected. Streaming entropy bytes. Writing to {OUTPUT_FILE}")
    print("Press Ctrl+C to stop.\n")

    outfile = open(OUTPUT_FILE, "ab")
    buffer = bytearray()
    total = 0

    try:
        while True:
            chunk = ser.read(16)
            if not chunk:
                continue
            buffer.extend(chunk)
            outfile.write(chunk)
            outfile.flush()
            total += len(chunk)

            # Print hex dump of latest 64 bytes
            if len(buffer) >= 64:
                print(f"\r[{total:,} bytes] " + " ".join(f"{b:02x}" for b in buffer[-16:]), end="", flush=True)
                buffer = buffer[-64:]

    except KeyboardInterrupt:
        print(f"\n\nStopped. Total bytes captured: {total:,}")
        print(f"Saved to: {Path(OUTPUT_FILE).resolve()}")
    finally:
        outfile.close()
        ser.close()


if __name__ == "__main__":
    main()
