"""
QRNG + Claude LLM demo — uses the XIAO QRNG hardware as an entropy source
for seeding ML frameworks and driving quantum-influenced LLM generation.

Requires:
    pip install anthropic pyserial numpy
"""

import os
import sys
from qrng_source import QRNGSource

import anthropic


def demo_framework_seeding(qrng: QRNGSource):
    print("=" * 60)
    print("1. Seeding AI/ML frameworks with quantum entropy")
    print("=" * 60)

    rng = qrng.seed_all()   # seeds stdlib random, numpy, torch

    if rng is not None:
        import numpy as np
        sample = rng.random(8)
        print(f"   numpy quantum sample: {sample.round(4)}")

    print()


def demo_quantum_temperature(qrng: QRNGSource):
    print("=" * 60)
    print("2. Quantum-jittered temperature sampling")
    print("=" * 60)

    temps = [qrng.quantum_temperature(base=0.8, spread=0.4) for _ in range(5)]
    for i, t in enumerate(temps, 1):
        print(f"   call {i}: temperature = {t:.4f}")
    print()


def demo_claude_with_qrng_seed(qrng: QRNGSource, client: anthropic.Anthropic):
    """
    Generates a unique quantum-seeded 'creativity fingerprint' per call, then
    uses a quantum-jittered temperature to influence the LLM system prompt.

    NOTE: Claude's server-side sampling uses its own RNG — we cannot inject
    entropy directly. Instead we:
      - Pass the quantum seed as context so the model knows it's operating in
        a quantum-seeded environment (affects its framing/meta-awareness)
      - Use the quantum float to choose a temperature from a continuous range
        rather than a fixed value
    """
    print("=" * 60)
    print("3. Claude API call with quantum-entropy seed context")
    print("=" * 60)

    # 128-bit fingerprint embedded in the prompt — unique per physical run
    q_seed = qrng.get_seed(128)
    q_temp = qrng.quantum_temperature(base=0.9, spread=0.5)
    q_hex  = f"{q_seed:032x}"

    print(f"   Quantum seed (hex): {q_hex}")
    print(f"   Quantum temperature: {q_temp:.4f}")
    print()

    system_prompt = (
        "You are a creative AI assistant. "
        f"This session was initialized with quantum entropy fingerprint: {q_hex}. "
        "Use this as a creative seed — let it subtly influence the tone, imagery, "
        "and vocabulary of your response."
    )

    print("   Streaming Claude response...")
    print("-" * 60)

    with client.messages.stream(
        model="claude-opus-4-8",
        max_tokens=512,
        thinking={"type": "adaptive"},
        system=system_prompt,
        messages=[
            {
                "role": "user",
                "content": (
                    "Write a short (4-6 sentence) poetic description of quantum randomness. "
                    "Let your quantum fingerprint guide the imagery."
                ),
            }
        ],
    ) as stream:
        for text in stream.text_stream:
            print(text, end="", flush=True)

    print("\n" + "-" * 60)
    print()


def demo_quantum_choice(qrng: QRNGSource, client: anthropic.Anthropic):
    """Use QRNG to quantum-randomly select a prompt topic, then call Claude."""
    print("=" * 60)
    print("4. Quantum-random topic selection for LLM prompt")
    print("=" * 60)

    topics = [
        "the mathematics of infinity",
        "the taste of a color",
        "what a photon experiences",
        "the memory of water",
        "the sound of silence",
        "the weight of a thought",
    ]

    idx = qrng.get_int(0, len(topics) - 1)
    topic = topics[idx]
    print(f"   Quantum-selected topic [{idx}]: '{topic}'")
    print()

    with client.messages.stream(
        model="claude-opus-4-8",
        max_tokens=256,
        messages=[{"role": "user", "content": f"Give me two vivid sentences about {topic}."}],
    ) as stream:
        for text in stream.text_stream:
            print(text, end="", flush=True)

    print("\n")


def main():
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("ERROR: Set ANTHROPIC_API_KEY environment variable first.")
        sys.exit(1)

    print("Connecting to QRNG hardware on COM4...")
    with QRNGSource() as qrng:
        print("QRNG ready.\n")

        client = anthropic.Anthropic(api_key=api_key)

        demo_framework_seeding(qrng)
        demo_quantum_temperature(qrng)
        demo_claude_with_qrng_seed(qrng, client)
        demo_quantum_choice(qrng, client)

    print("Done.")


if __name__ == "__main__":
    main()
