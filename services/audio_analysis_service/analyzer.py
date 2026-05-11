from pathlib import Path
import tempfile

import librosa
import numpy as np

from config import settings


def clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def norm(value: float, low: float, high: float) -> float:
    if high <= low:
        return 0.0
    return clamp01((float(value) - low) / (high - low))


def mean_feature(value: np.ndarray) -> float:
    if value.size == 0:
        return 0.0
    return float(np.nan_to_num(value).mean())


def extract_audio_features(audio_bytes: bytes, suffix: str = ".mp3") -> dict:
    if not audio_bytes:
        raise ValueError("Audio file is empty")

    suffix = suffix if suffix.startswith(".") else f".{suffix}"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as handle:
        handle.write(audio_bytes)
        temp_path = Path(handle.name)

    try:
        y, sr = librosa.load(temp_path, sr=22050, mono=True, duration=settings.max_audio_seconds)
    finally:
        temp_path.unlink(missing_ok=True)

    if y.size == 0:
        raise ValueError("Audio file has no decodable samples")

    rms = librosa.feature.rms(y=y)[0]
    rms_mean = mean_feature(rms)
    rms_std = float(np.nan_to_num(rms).std()) if rms.size else 0.0
    loudness = float(20 * np.log10(max(rms_mean, 1e-6)))
    centroid = mean_feature(librosa.feature.spectral_centroid(y=y, sr=sr))
    bandwidth = mean_feature(librosa.feature.spectral_bandwidth(y=y, sr=sr))
    zcr = mean_feature(librosa.feature.zero_crossing_rate(y))
    onset_env = librosa.onset.onset_strength(y=y, sr=sr)
    onset_mean = mean_feature(onset_env)
    tempo_values = librosa.feature.tempo(onset_envelope=onset_env, sr=sr)
    tempo = float(tempo_values[0]) if len(tempo_values) else 0.0
    onset_peaks = librosa.onset.onset_detect(onset_envelope=onset_env, sr=sr, units="time")
    duration = max(float(librosa.get_duration(y=y, sr=sr)), 1.0)
    rhythm_density = float(len(onset_peaks) / duration)
    peak = float(np.max(np.abs(y))) if y.size else 0.0
    dynamic_range = float(peak / max(rms_mean, 1e-6))

    energy_level = clamp01(
        norm(rms_mean, 0.012, 0.16) * 0.26
        + norm(onset_mean, 0.08, 1.8) * 0.31
        + norm(rhythm_density, 0.35, 4.2) * 0.28
        + norm(centroid, 900, 4200) * 0.12
        + norm(zcr, 0.025, 0.16) * 0.03
    )
    tempo_energy = norm(tempo, 80, 180)
    steadiness = 1.0 - clamp01(norm(rms_std, 0.01, 0.08) * 0.65 + norm(dynamic_range, 6, 22) * 0.35)
    attack_penalty = norm(onset_mean, 0.12, 1.7)
    rhythm_drive = norm(rhythm_density, 1.0, 4.0)

    calm_score = clamp01(
        (1.0 - energy_level) * 0.58
        + steadiness * 0.16
        + (1.0 - attack_penalty) * 0.08
        + (1.0 - rhythm_drive) * 0.18
    )
    energetic_score = clamp01(
        energy_level * 0.74
        + tempo_energy * 0.08
        + norm(onset_mean, 0.15, 1.9) * 0.08
        + rhythm_drive * 0.10
    )
    focus_score = clamp01((1.0 - abs(energy_level - 0.46) / 0.46) * 0.58 + steadiness * 0.32 + (1.0 - norm(onset_mean, 1.8, 4.0)) * 0.10)

    return {
        "tempoBpm": round(tempo, 2),
        "rmsEnergy": round(rms_mean, 6),
        "loudnessProxy": round(loudness, 3),
        "spectralCentroid": round(centroid, 3),
        "spectralBandwidth": round(bandwidth, 3),
        "zeroCrossingRate": round(zcr, 6),
        "onsetStrength": round(onset_mean, 6),
        "rhythmDensity": round(rhythm_density, 6),
        "dynamicRange": round(dynamic_range, 6),
        "calmScore": round(calm_score, 4),
        "energeticScore": round(energetic_score, 4),
        "focusScore": round(focus_score, 4),
        "analyzerVersion": settings.analyzer_version,
    }
