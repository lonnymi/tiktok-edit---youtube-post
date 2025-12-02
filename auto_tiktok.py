import os
import argparse
import numpy as np

from moviepy import VideoFileClip, AudioFileClip, concatenate_videoclips
import librosa


# -----------------------------------------------------------
# 1. BEAT DETECTION (AGGRESSIVE)
# -----------------------------------------------------------
def detect_beats(audio_path, sr=44100):
    print(f"[INFO] Analyse de l'audio : {audio_path}")
    y, sr = librosa.load(audio_path, sr=sr, mono=True)

    # Détection d'onsets assez sensible
    onset_frames = librosa.onset.onset_detect(
        y=y,
        sr=sr,
        backtrack=True,
        pre_max=10,
        post_max=10,
        pre_avg=20,
        post_avg=20,
        delta=0.05,   # seuil bas → plus de détections
        wait=0,
    )
    onset_times = librosa.frames_to_time(onset_frames, sr=sr)

    # Filtrage pour éviter 50 cuts par seconde
    filtered = []
    last_t = -999.0
    for t in onset_times:
        if t - last_t >= 0.12:  # min 120ms entre deux cuts
            filtered.append(float(t))
            last_t = t

    print(f"[INFO] {len(filtered)} beats détectés (après filtrage).")
    return filtered


# -----------------------------------------------------------
# 2. GÉNÉRATION DES CUTS STYLE JERK / JUGG
# -----------------------------------------------------------
def build_jerk_cuts(total_duration, beat_times,
                    min_step=0.12, target_step=0.20):
    """
    Retourne une liste de temps de cut ultra dynamique.
    - Si on a assez de beats : on s'appuie dessus.
    - Sinon : on découpe toute la vidéo en tranches régulières (grid).
    """

    # On garde les beats dans la fenêtre utile
    beat_times = [t for t in beat_times
                  if 0.1 < t < total_duration - 0.1]

    # On re-filtre au cas où
    filtered = []
    last = -999.0
    for t in sorted(beat_times):
        if t - last >= min_step:
            filtered.append(t)
            last = t

    beat_times = filtered

    # Si vraiment pas assez de beats → on passe en "grid"
    if len(beat_times) < 5:
        print(f"[WARN] Beats insuffisants ({len(beat_times)}) → mode grid jerk.")
        n_steps = int(total_duration / target_step)
        beat_times = [i * target_step for i in range(1, n_steps)]

    # Construction finale des cuts
    cuts = [0.0] + beat_times + [total_duration]
    cuts = sorted(list(set([round(c, 3) for c in cuts
                            if 0 <= c <= total_duration])))

    # On retire les segments trop courts (<70ms)
    cleaned = [cuts[0]]
    for t in cuts[1:]:
        if t - cleaned[-1] >= 0.07:
            cleaned.append(t)

    print(f"[INFO] {len(cleaned) - 1} segments jerk vont être créés.")
    return cleaned


# -----------------------------------------------------------
# 3. S'ASSURER QUE LA TAILLE EST PAIRE (OBLIGATOIRE POUR x264)
# -----------------------------------------------------------
def ensure_even_size(clip):
    w, h = clip.size
    new_w = w - (w % 2)
    new_h = h - (h % 2)
    if new_w == w and new_h == h:
        return clip
    return clip.resized(new_size=(new_w, new_h))


# -----------------------------------------------------------
# 4. MONTAGE PRINCIPAL
# -----------------------------------------------------------
def build_edit(video_path, audio_path, output_path, max_duration=15.0):
    # 1. Détection
    beat_times = detect_beats(audio_path)

    # 2. Chargement des médias
    video = VideoFileClip(video_path)
    audio = AudioFileClip(audio_path)
    fps = video.fps or 30

    # 3. Durée max : on coupe si la vidéo ou l'audio est plus long
    total_duration = min(audio.duration, video.duration, max_duration)

    # 4. Génération des cuts style jerk/jugg
    cuts = build_jerk_cuts(total_duration, beat_times)

    # 5. Génération des sous-clips
    clips = []
    for i in range(len(cuts) - 1):
        start = cuts[i]
        end = cuts[i + 1]
        if end - start <= 0.07:
            continue
        clips.append(video.subclipped(start, end))

    if not clips:
        print("[ERROR] Aucun clip généré → abandon.")
        return

    # 6. Concat
    final = concatenate_videoclips(clips, method="compose")
    final = ensure_even_size(final)

    # 7. Audio calé sur la durée finale
    final_audio = audio.subclipped(0, min(audio.duration, final.duration))
    final = final.with_audio(final_audio)

    # 8. Export
    print(f"[INFO] Export vers {output_path}")
    final.write_videofile(
        output_path,
        fps=fps,
        codec="libx264",
        audio_codec="aac",
        ffmpeg_params=[
            "-preset", "slow",
            "-crf", "18",      # légerement plus compressé, toujours clean
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            "-b:a", "320k",
        ],
    )


# -----------------------------------------------------------
# 5. MAIN
# -----------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="Auto Jerk/Jugg Cutter")
    parser.add_argument("--video", required=True,
                        help="Chemin vers la vidéo source")
    parser.add_argument("--audio", required=True,
                        help="Chemin vers ta prod (wav/mp3)")
    parser.add_argument(
        "--output",
        default="output/output_tiktok.mp4",
        help="Chemin de sortie"
    )
    parser.add_argument(
        "--max_duration",
        type=float,
        default=15.0,
        help="Durée max de la vidéo finale (sec)"
    )
    args = parser.parse_args()

    if os.path.dirname(args.output):
        os.makedirs(os.path.dirname(args.output), exist_ok=True)

    build_edit(
        video_path=args.video,
        audio_path=args.audio,
        output_path=args.output,
        max_duration=args.max_duration
    )


if __name__ == "__main__":
    main()
