# src/detect_808.py

import librosa
import numpy as np
from scipy.signal import butter, filtfilt, find_peaks

def detect_808(audio_path, sr=44100):
    y, sr = librosa.load(audio_path, sr=sr, mono=True)

    lowcut = 120
    b, a = butter(4, lowcut / (sr / 2), btype='low')
    y_low = filtfilt(b, a, y)

    frame = int(0.03 * sr)
    hop = int(0.01 * sr)
    rms = []
    for i in range(0, len(y_low) - frame, hop):
        chunk = y_low[i:i+frame]
        rms.append(np.sqrt(np.mean(chunk**2)))
    rms = np.array(rms)

    rms = (rms - rms.min()) / (rms.max() - rms.min() + 1e-6)

    peaks, props = find_peaks(
        rms,
        height=0.45,
        distance=12
    )

    times = (peaks * hop) / sr
    return times.tolist()
