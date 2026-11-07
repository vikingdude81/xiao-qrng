// QRNG fallback sketch — Seeed XIAO SAMD21 (original purple XIAO / Arduino Zero chip).
// EMERGENCY FALLBACK: try the on-board firmware first (plug in, run capture.py).
// Only flash this if the board was wiped. Rebuilds the same conditioning chain as
// E:/xiao-c6-lab/qrng-shotnoise/src/main.cpp so capture.py / qrng_source.py work unchanged.
//
// Wiring (same front end as the C6 version): Zener module OUT -> A0 (pin "A0"), GND -> GND.
// Output: raw conditioned BYTES on Serial (115200) — same protocol as the original.

#include <Arduino.h>

const uint8_t ADC_PIN = 0;      // A0 on the XIAO silkscreen
const uint8_t FOLD = 10;        // XOR-fold depth (must match firmware reference)

// parity of a 12-bit value
static uint8_t parity12(uint16_t v) {
  v ^= v >> 16; v ^= v >> 8; v ^= v >> 4; v ^= v >> 2; v ^= v >> 1;
  return v & 1;
}

void setup() {
  Serial.begin(115200);
  analogReadResolution(12);     // SAMD21 supports 12-bit low-speed mode
  ADC->ADCCTRLA.bit.ENABLE = 1; // best-effort: leave default Arduino ADC config
}

void loop() {
  // 1) collect FOLD raw samples, XOR-fold their parities -> one fair-ish bit
  uint8_t bit = 0;
  for (uint8_t i = 0; i < FOLD; i++) {
    bit ^= parity12((uint16_t)analogRead(ADC_PIN));
  }

  // 2) von Neumann debias on the folded stream
  static int8_t pending = -1;
  static uint8_t acc = 0, nbits = 0;
  if (pending < 0) { pending = bit; return; }
  if (pending != (int8_t)bit) {
    acc = (acc << 1) | (uint8_t)pending;
    if (++nbits == 8) { Serial.write(acc); acc = 0; nbits = 0; }
  }
  pending = -1;
}
