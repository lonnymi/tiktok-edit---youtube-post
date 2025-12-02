import os
import argparse
from pathlib import Path

from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

from moviepy import ImageClip, AudioFileClip

# Portée minimale pour uploader sur YouTube
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]

YT_OUTPUT_DIR = "yt_output"
AUDIO_DIR = "input/audio"


# ---------- AUTH YOUTUBE ----------

def get_credentials():
    """
    Charge les credentials YouTube (token.json),
    ou lance le flow OAuth en mode console (sans localhost).
    """
    creds = None
    token_path = "token.json"

    # Si on a déjà un token valide, on le réutilise
    if os.path.exists(token_path):
        creds = Credentials.from_authorized_user_file(token_path, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists("client_secret.json"):
                raise FileNotFoundError(
                    "client_secret.json introuvable. "
                    "Assure-toi de l'avoir mis dans le dossier du projet."
                )

            # ⚠️ ICI : flow en mode console -> PAS de localhost
            flow = InstalledAppFlow.from_client_secrets_file(
                "client_secret.json", SCOPES
            )
            # Cette ligne va afficher une URL + demander un code dans le terminal
            creds = flow.run_console()

        # On sauvegarde le token pour les prochaines fois
        with open(token_path, "w", encoding="utf-8") as token:
            token.write(creds.to_json())

    return creds

    """
    Charge les credentials YouTube (token.json),
    ou lance le flow OAuth la première fois.
    """
    creds = None
    token_path = "token.json"

    if os.path.exists(token_path):
        creds = Credentials.from_authorized_user_file(token_path, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists("client_secret.json"):
                raise FileNotFoundError(
                    "client_secret.json introuvable. "
                    "Assure-toi de l'avoir mis dans le dossier du projet."
                )
            flow = InstalledAppFlow.from_client_secrets_file(
                "client_secret.json", SCOPES
            )
            # port=0 -> prend un port libre, évite les problèmes de port
            creds = flow.run_local_server(port=0)

        with open(token_path, "w", encoding="utf-8") as token:
            token.write(creds.to_json())

    return creds


# ---------- UTILITAIRES FICHIERS ----------

def pick_latest_base_name(yt_output_dir: str) -> str:
    """
    Cherche le dernier *_title.txt dans yt_output
    et en déduit le base_name (nom de la prod).
    """
    files = list(Path(yt_output_dir).glob("*_title.txt"))
    if not files:
        raise FileNotFoundError(
            f"Aucun *_title.txt trouvé dans {yt_output_dir}. "
            "Lance d'abord auto_youtube_bot.py."
        )

    latest = max(files, key=lambda p: p.stat().st_mtime)
    base = latest.name.replace("_title.txt", "")
    print(f"[INFO] Dernier projet détecté : {base}")
    return base


def load_text(path: str) -> str:
    with open(path, "r", encoding="utf-8") as f:
        return f.read().strip()


def pick_audio_file(audio_dir: str) -> str:
    """
    Choisit le fichier audio dans input/audio.
    S'il y en a plusieurs, on te demande lequel.
    """
    exts = (".wav", ".mp3", ".flac", ".ogg", ".m4a")
    candidates = [
        os.path.join(audio_dir, f)
        for f in os.listdir(audio_dir)
        if f.lower().endswith(exts)
    ]

    if not candidates:
        raise FileNotFoundError(
            f"Aucun fichier audio trouvé dans {audio_dir}."
        )

    if len(candidates) == 1:
        print(f"[INFO] Un seul audio trouvé : {candidates[0]}")
        return candidates[0]

    print("[INFO] Plusieurs fichiers audio trouvés :")
    for idx, path in enumerate(candidates, start=1):
        print(f"  {idx}) {os.path.basename(path)}")

    while True:
        choice = input("Numéro de l'audio à utiliser : >>> ").strip()
        if not choice.isdigit():
            print("Entre un numéro valide.")
            continue
        idx = int(choice)
        if 1 <= idx <= len(candidates):
            return candidates[idx - 1]
        print("Numéro hors limite, recommence.")


# ---------- CONSTRUCTION DE LA VIDEO (cover + audio) ----------

def build_youtube_video_from_audio(audio_path: str,
                                   thumbnail_path: str,
                                   base_name: str) -> str:
    """
    Crée une vidéo MP4 simple :
    - image (thumbnail) en 1280x720
    - audio de la prod
    """
    print("[INFO] Génération de la vidéo MP4 (cover statique + audio)...")

    audio = AudioFileClip(audio_path)
    duration = audio.duration

    # MoviePy 2.x : with_duration + resized
    img_clip = ImageClip(thumbnail_path).with_duration(duration)
    img_clip = img_clip.resized(new_size=(1280, 720))

    # MoviePy 2.x : with_audio
    video = img_clip.with_audio(audio)

    os.makedirs(YT_OUTPUT_DIR, exist_ok=True)
    output_video = os.path.join(YT_OUTPUT_DIR, f"{base_name}_yt.mp4")

    video.write_videofile(
        output_video,
        fps=30,
        codec="libx264",
        audio_codec="aac",
        threads=4
    )

    # libérer les ressources
    video.close()
    audio.close()
    img_clip.close()

    print(f"[OK] Vidéo générée : {output_video}")
    return output_video


# ---------- UPLOAD YOUTUBE ----------

def upload_to_youtube(video_path: str,
                      title: str,
                      description: str,
                      tags: list[str],
                      privacy_status: str = "unlisted"):
    creds = get_credentials()
    youtube = build("youtube", "v3", credentials=creds)

    body = {
        "snippet": {
            "title": title,
            "description": description,
            "tags": tags,
            "categoryId": "10",  # 10 = Music
        },
        "status": {
            "privacyStatus": privacy_status
        }
    }

    media = MediaFileUpload(video_path, chunksize=-1, resumable=True)

    print("[INFO] Upload sur YouTube en cours...")
    request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=media
    )

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"[UPLOAD] {int(status.progress() * 100)}%")

    video_id = response["id"]
    print(f"[OK] Vidéo uploadée ! ID = {video_id}")
    return youtube, video_id


def set_thumbnail(youtube, video_id: str, thumbnail_path: str):
    print("[INFO] Envoi de la miniature...")
    media = MediaFileUpload(thumbnail_path)
    youtube.thumbnails().set(
        videoId=video_id,
        media_body=media
    ).execute()
    print("[OK] Miniature définie.")


# ---------- MAIN ----------

def main():
    parser = argparse.ArgumentParser(
        description="Upload automatique sur YouTube à partir des fichiers générés par auto_youtube_bot."
    )
    parser.add_argument("--base", help="Nom du beat (base_name) si tu ne veux pas utiliser le dernier.")
    parser.add_argument("--privacy", default="unlisted",
                        choices=["public", "unlisted", "private"],
                        help="Statut de la vidéo YouTube.")
    args = parser.parse_args()

    # 1. Récupérer base_name
    if args.base:
        base_name = args.base
    else:
        base_name = pick_latest_base_name(YT_OUTPUT_DIR)

    title_path = os.path.join(YT_OUTPUT_DIR, f"{base_name}_title.txt")
    desc_path = os.path.join(YT_OUTPUT_DIR, f"{base_name}_description.txt")
    tags_path = os.path.join(YT_OUTPUT_DIR, f"{base_name}_tags.txt")
    thumb_path = os.path.join(YT_OUTPUT_DIR, f"{base_name}_thumbnail.jpg")

    if not os.path.isfile(title_path):
        raise FileNotFoundError(f"Fichier titre introuvable : {title_path}")
    if not os.path.isfile(desc_path):
        raise FileNotFoundError(f"Fichier description introuvable : {desc_path}")
    if not os.path.isfile(tags_path):
        raise FileNotFoundError(f"Fichier tags introuvable : {tags_path}")
    if not os.path.isfile(thumb_path):
        raise FileNotFoundError(f"Miniature introuvable : {thumb_path}")

    title = load_text(title_path)
    full_desc = load_text(desc_path)
    tags_line = load_text(tags_path)
    tags = [t.strip() for t in tags_line.split(",") if t.strip()]

    # 2. Choisir l'audio (dans input/audio)
    audio_path = pick_audio_file(AUDIO_DIR)

    # 3. Générer la vidéo locale
    video_path = build_youtube_video_from_audio(audio_path, thumb_path, base_name)

    # 4. Upload sur YouTube
    youtube, video_id = upload_to_youtube(
        video_path, title, full_desc, tags, privacy_status=args.privacy
    )

    # 5. Miniature
    set_thumbnail(youtube, video_id, thumb_path)

    print("\n[FINI] Ta vidéo est en ligne (ou en cours de processing) sur YouTube.")
    print(f"       https://www.youtube.com/watch?v={video_id}")


if __name__ == "__main__":
    main()
