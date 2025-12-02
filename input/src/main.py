# src/main.py

from detect_808 import detect_808
from detect_scenes import detect_scenes
from edit_video import edit_on_808

VIDEO = "inputs/video.mp4"
AUDIO = "inputs/prod.wav"
OUTPUT = "outputs/edit.mp4"

if __name__ == "__main__":
    beats = detect_808(AUDIO)
    scenes = detect_scenes(VIDEO)
    edit_on_808(VIDEO, AUDIO, beats, scenes, OUTPUT)
