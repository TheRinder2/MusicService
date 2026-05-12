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

    loudness_drive = norm(rms_mean, 0.04, 0.28)
    attack_drive = norm(onset_mean, 0.12, 1.7)
    rhythm_drive = norm(rhythm_density, 1.2, 5.8)
    rhythmic_activity = rhythm_drive * norm(onset_mean, 0.02, 0.28)
    brightness_drive = norm(centroid, 1200, 5200)
    noise_drive = norm(zcr, 0.04, 0.20)
    energy_level = clamp01(
        loudness_drive * 0.16
        + attack_drive * 0.28
        + rhythmic_activity * 0.36
        + brightness_drive * 0.14
        + noise_drive * 0.06
    )
    tempo_energy = norm(tempo, 95, 180)
    steadiness = 1.0 - clamp01(norm(rms_std, 0.012, 0.09) * 0.68 + norm(dynamic_range, 5, 20) * 0.32)
    low_onset = 1.0 - norm(onset_mean, 0.06, 0.6)
    low_rhythm = 1.0 - rhythmic_activity
    low_loudness = 1.0 - norm(rms_mean, 0.025, 0.18)
    low_brightness = 1.0 - norm(centroid, 1000, 4200)

    energetic_score = clamp01(
        (energy_level**1.15) * 0.58
        + tempo_energy * 0.10
        + rhythmic_activity * 0.26
        + attack_drive * 0.06
    )
    calm_raw = (
        low_loudness * 0.22
        + low_onset * 0.22
        + low_rhythm * 0.18
        + steadiness * 0.14
        + low_brightness * 0.10
        + (1.0 - energy_level) * 0.14
        - rhythmic_activity * 0.09
        - attack_drive * 0.04
    )
    calm_score = clamp01(0.05 + calm_raw * 1.03 - max(0.0, energetic_score - 0.62) * 0.22)
    focus_energy_fit = 1.0 - clamp01(abs(energy_level - 0.42) / 0.42)
    focus_rhythm_fit = 1.0 - clamp01(abs(rhythm_density - 1.4) / 2.5)
    focus_score = clamp01(
        focus_energy_fit * 0.36
        + steadiness * 0.30
        + (1.0 - norm(onset_mean, 1.4, 3.0)) * 0.17
        + focus_rhythm_fit * 0.17
    )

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
