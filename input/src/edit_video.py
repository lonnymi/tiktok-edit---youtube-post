# src/edit_video.py

from moviepy.editor import *

def edit_on_808(video_path, audio_path, beat_times, scenes, output_path):
    clip = VideoFileClip(video_path)
    prod_audio = AudioFileClip(audio_path)

    duration = prod_audio.duration
    clip = clip.subclip(0, duration)

    beat_times = sorted([t for t in beat_times if 0 < t < duration])

    if not beat_times:
        final = clip.set_audio(prod_audio)
        final.write_videofile(output_path, codec="libx264", audio_codec="aac")
        return
    
    segments = []
    prev = 0.0

    for t in beat_times:
        valid = False
        for s in scenes:
            if s["start"] < t < s["end"]:
                valid = True
                break
        
        if not valid:
            continue

        if t - prev < 0.1:
            continue

        segments.append(clip.subclip(prev, t))
        prev = t

    if duration - prev > 0.1:
        segments.append(clip.subclip(prev, duration))

    final = concatenate_videoclips(segments)
    final = final.set_audio(prod_audio)
    final.write_videofile(output_path, codec="libx264", audio_codec="aac")
