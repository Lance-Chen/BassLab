"""Generate an original synthetic phrase and a simple backing for smoke tests."""
import wave
import numpy as np

NOTES = [23, 28, 31, 33, 35, 38, 38, 43]


def sample(mix=False):
    t = np.arange(22050) / 44100
    envelope = np.minimum(1, 200*t) * np.clip((0.40-t)*50, 0, 1)
    phrases = []
    for note in NOTES:
        phase = 2*np.pi * 440 * 2**((note-69)/12) * t
        bass = envelope * np.exp(-3*t) * sum(
            np.sin(k*phase)/k for k in range(1, 7))
        if mix:
            bass += 0.35*np.sin(2*np.pi*440*t) + np.exp(-35*t)*np.sin(380*t)
        phrases.append(bass)
    return np.concatenate(phrases)


def save(path, mix=False):
    with wave.open(str(path), "wb") as out:
        out.setparams((1, 2, 44100, 0, "NONE", ""))
        out.writeframes((sample(mix)*9000).astype("<i2").tobytes())


if __name__ == "__main__":
    from pathlib import Path

    folder = Path("exports/demo")
    folder.mkdir(parents=True)
    save(folder / "phrase.wav")
    save(folder / "mix.wav", True)
