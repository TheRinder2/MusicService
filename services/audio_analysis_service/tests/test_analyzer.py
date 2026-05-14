from io import BytesIO
import wave

import numpy as np
import pytest

from analyzer import extract_audio_features


def wav_bytes(samples: np.ndarray, sample_rate: int = 22050) -> bytes:
    clipped = np.clip(samples, -1.0, 1.0)
    pcm = (clipped * 32767).astype(np.int16)
    buffer = BytesIO()
    with wave.open(buffer, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sample_rate)
        handle.writeframes(pcm.tobytes())
    return buffer.getvalue()


def sine_wave(frequency: float, duration: float = 3.0, amplitude: float = 0.08, sample_rate: int = 22050) -> np.ndarray:
    t = np.linspace(0, duration, int(sample_rate * duration), endpoint=False)
    return amplitude * np.sin(2 * np.pi * frequency * t)


def beat_wave(duration: float = 3.0, sample_rate: int = 22050) -> np.ndarray:
    y = np.zeros(int(sample_rate * duration))
    rng = np.random.default_rng(17)
    click = np.hanning(900) * np.sin(np.linspace(0, 22 * np.pi, 900)) * 0.45
    click[:520] += np.hanning(520) * rng.uniform(-0.9, 0.9, 520)
    for beat in np.arange(0, duration, 0.25):
        start = int(beat * sample_rate)
        end = min(start + len(click), len(y))
        y[start:end] += click[: end - start]
    y += sine_wave(110, duration=duration, amplitude=0.08, sample_rate=sample_rate)
    return np.clip(y, -1.0, 1.0)


def test_quiet_sine_scores_as_calm():
    features = extract_audio_features(wav_bytes(sine_wave(220, amplitude=0.035)), suffix=".wav")

    assert features["calmScore"] > features["energeticScore"]
    assert features["calmScore"] >= 0.55


def test_clicky_beat_scores_as_energetic():
    features = extract_audio_features(wav_bytes(beat_wave()), suffix=".wav")

    assert features["energeticScore"] > features["calmScore"]
    assert features["energeticScore"] >= 0.45


def test_mid_energy_stable_audio_scores_as_focus_candidate():
    y = sine_wave(330, amplitude=0.09) + sine_wave(660, amplitude=0.035)
    features = extract_audio_features(wav_bytes(y), suffix=".wav")

    assert features["focusScore"] >= 0.45
    assert features["focusScore"] >= features["energeticScore"] * 0.8


def test_empty_audio_is_controlled_error():
    with pytest.raises(ValueError):
        extract_audio_features(b"", suffix=".wav")
