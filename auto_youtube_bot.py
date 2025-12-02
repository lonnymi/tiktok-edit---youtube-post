import os
import re
import argparse
import textwrap
import librosa
import numpy as np
import requests
from urllib.parse import quote_plus
from bs4 import BeautifulSoup
from PIL import Image


# ---------- ANALYSE AUDIO : BPM + KEY APPROXIMATIVE ----------

PITCH_CLASSES = ["C", "C#", "D", "D#", "E", "F",
                 "F#", "G", "G#", "A", "A#", "B"]


def analyze_audio(audio_path: str):
    print(f"[INFO] Analyse audio pour : {audio_path}")
    y, sr = librosa.load(audio_path, sr=None, mono=True)

    # BPM
    tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
    tempo_array = np.atleast_1d(tempo)
    bpm = int(round(float(tempo_array[0])))

    # Approx de la tonalité (grossière, tu pourras corriger à la main)
    chroma = librosa.feature.chroma_cqt(y=y, sr=sr)
    chroma_mean = chroma.mean(axis=1)
    pitch_index = int(np.argmax(chroma_mean))
    key_guess = PITCH_CLASSES[pitch_index]
    key_full = f"{key_guess} minor"

    print(f"[INFO] BPM estimé : {bpm}")
    print(f"[INFO] Tonalité estimée : {key_full}")
    return bpm, key_full


# ---------- GENERATION TITRE / DESCRIPTION / TAGS ----------

def generate_title(beat_name: str, artists: list[str], style_label: str):
    """
    Format inspiré Ehuncho / Wyachad / Bbuggin :
    lazerdim700 x goxan type beat - "nofuhshi" (prod. easymoneylone)
    (pas de (Free) car tu ne veux PAS free for profit)
    """
    artists_part = " x ".join(artists)
    base = f"{artists_part} type beat - \"{beat_name}\" (prod. easymoneylone)"
    return base


def generate_description(beat_name: str,
                         artists: list[str],
                         style_label: str,
                         bpm: float,
                         key: str):
    artists_text = " x ".join(artists)
    style_text = style_label if style_label else "underground"

    desc = f"""
    🔥 {artists_text} type beat // {style_text} // prod. easymoneylone

    Titre : {beat_name}
    BPM : {int(bpm)}
    Key : {key}

    📱 Instagram : @easymoneylone
    💽 YouTube : easymoneylone

    💌 Mail (placements / achat de prod) : ton_email_ici@example.com
    🔗 (optionnel) Traktrain / Beatstars / Linktree : à remplir

    Ce type beat est inspiré par la scène underground (jerk / outrap / lazerdim / rage).
    Merci de créditer "prod. easymoneylone" pour toute utilisation, et de me contacter pour les placements officiels.
    """.strip()

    # Hashtags
    base_hashtags = [
        "#typebeat",
        "#underground",
        "#trap",
    ]

    # Hashtags artistes (on enlève les espaces dans le hashtag)
    artist_hashtags = [f"#{name.lower().replace(' ', '')}" for name in artists]

    # Hashtags style
    style_hashtags = []
    sl = style_label.lower()
    if "jerk" in sl:
        style_hashtags += ["#jerk", "#jerktypebeat"]
    if "lazerdim" in sl or "outrap" in sl:
        style_hashtags += ["#lazerdim700", "#outrap"]
    if "rage" in sl:
        style_hashtags += ["#rage", "#ragetypebeat"]

    hashtags_block = " ".join(base_hashtags + artist_hashtags + style_hashtags)

    full_desc = desc + "\n\n" + hashtags_block

    return textwrap.dedent(full_desc).strip()


def generate_keyword_tags(beat_name: str, artists: list[str], style_label: str):
    """
    Génère une ligne de tags à coller en bas de la description
    ou dans les "tags" YouTube.
    """
    tags = []

    # Artistes type beat
    for a in artists:
        base = a.lower().strip()
        tags.append(f"{base} type beat")
        tags.append(f"free {base} type beat")  # ça aide l'algorithme même si ce n'est pas free
        tags.append(f"{base} type beat 2025")

    style_lower = style_label.lower()
    if "jerk" in style_lower:
        tags += [
            "jerk type beat",
            "emotional jerk type beat",
            "xaviersobased type beat",
            "yhapojj type beat",
        ]
    if "lazerdim" in style_lower or "outrap" in style_lower:
        tags += [
            "lazerdim700 type beat",
            "outrap type beat",
            "digital trap type beat",
        ]
    if "rage" in style_lower:
        tags += [
            "rage type beat",
            "osamason type beat",
        ]

    tags.append(f"{beat_name} type beat")
    tags.append("underground type beat")

    # Unique + propre
    clean = []
    for t in tags:
        if t not in clean:
            clean.append(t)

    return ", ".join(clean)


# ---------- MINIATURES : URL / FICHIER LOCAL ----------

def suggest_queries(style_label: str, artists: list[str]):
    sl = style_label.lower()
    main_artist = artists[0].lower() if artists else "underground"

    q = []

    if "jerk" in sl:
        q = [
            f"{main_artist} jerk cover art",
            "xaviersobased jerk cover art",
            "jerk underground cover art",
            "jerk aesthetic art",
        ]
    elif "lazerdim" in sl or "outrap" in sl:
        q = [
            f"{main_artist} type beat cover art",
            "lazerdim700 aesthetic cover",
            "digital glitchcore cover art",
            "underground outrap cover art",
        ]
    elif "rage" in sl:
        q = [
            f"{main_artist} rage cover art",
            "osamason rage cover art",
            "dark rage underground cover",
        ]
    else:
        q = [
            "underground type beat cover art",
            "weirdcore glitch cover art",
            "dark underground aesthetic art",
        ]

    return q


def resolve_image_url(url: str) -> str:
    """
    Si l'URL est déjà une image (.jpg/.png/.webp), on la garde.
    Sinon on essaie de récupérer og:image dans la page (Pinterest, etc.).
    """
    lower = url.lower()
    if lower.endswith((".jpg", ".jpeg", ".png", ".webp")):
        return url

    print("[INFO] L'URL ne semble pas être une image directe, on essaie de trouver og:image...")
    resp = requests.get(url, timeout=10)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    og = soup.find("meta", property="og:image") or soup.find("meta", attrs={"name": "og:image"})
    if og and og.get("content"):
        img_url = og["content"]
        print(f"[INFO] og:image trouvé : {img_url}")
        return img_url

    # fallback : on prend la première <img>
    img = soup.find("img")
    if img and img.get("src"):
        img_url = img["src"]
        print(f"[WARN] og:image non trouvé, utilisation du premier <img> : {img_url}")
        return img_url

    raise ValueError("Impossible de trouver une URL d'image dans cette page.")


def download_image_from_url(url: str, dest_path: str):
    print(f"[INFO] Téléchargement de l'image depuis : {url}")
    resp = requests.get(url, stream=True, timeout=20)
    resp.raise_for_status()
    with open(dest_path, "wb") as f:
        for chunk in resp.iter_content(chunk_size=8192):
            if chunk:
                f.write(chunk)
    print(f"[OK] Image téléchargée dans : {dest_path}")


def create_thumbnail_image(input_path: str, output_path: str,
                           target_size=(1280, 720)):
    """
    Ouvre l'image, la recadre en 16:9 centré, puis la redimensionne en 1280x720.
    Pas de texte ni watermark pour garder un style "type beat underground".
    """
    print(f"[INFO] Création de la miniature depuis : {input_path}")
    img = Image.open(input_path).convert("RGB")
    w, h = img.size

    target_w, target_h = target_size
    target_ratio = target_w / target_h
    current_ratio = w / h

    # Crop pour obtenir du 16:9
    if current_ratio > target_ratio:
        # trop large → crop sur les côtés
        new_w = int(h * target_ratio)
        x1 = (w - new_w) // 2
        x2 = x1 + new_w
        y1, y2 = 0, h
    else:
        # trop haut → crop en haut/bas
        new_h = int(w / target_ratio)
        y1 = (h - new_h) // 2
        y2 = y1 + new_h
        x1, x2 = 0, w

    img_cropped = img.crop((x1, y1, x2, y2))
    img_resized = img_cropped.resize(target_size, Image.LANCZOS)

    img_resized.save(output_path, format="JPEG", quality=95)
    print(f"[OK] Miniature sauvegardée : {output_path}")


def interactive_thumbnail_flow(beat_name: str, style_label: str, artists: list[str], output_dir: str):
    print("\n[PHASE MINIATURE] On va préparer la thumbnail YouTube.")

    queries = suggest_queries(style_label, artists)
    print("\n[IDÉES DE RECHERCHE POUR TES COVERS (Pinterest / Google Images / etc.)] :")
    for q in queries:
        print("  -", q)

    print("\nTu peux aller sur Pinterest / Google Images avec ces recherches,")
    print("choisir une image qui te plaît, puis :")
    print("  - soit la télécharger sur ton PC")
    print("  - soit copier l'URL de la page ou de l'image")

    print("\n[QUESTION] Colle ici soit :")
    print("  - le chemin COMPLET du fichier (ex: C:\\Users\\lonny\\Pictures\\cover.jpg)")
    print("  - OU l'URL d'une page/image (Pinterest, etc.)")
    img_input = input(">>> ").strip()

    if not img_input:
        print("[WARN] Aucune image fournie, on saute la génération de miniature.")
        return

    base_name = beat_name.replace(" ", "_").lower()
    thumb_path = os.path.join(output_dir, f"{base_name}_thumbnail.jpg")

    # URL ou chemin local ?
    if img_input.startswith("http://") or img_input.startswith("https://"):
        try:
            resolved = resolve_image_url(img_input)
        except Exception as e:
            print(f"[ERROR] Impossible de résoudre l'URL en image : {e}")
            return

        ext = ".jpg"
        for e_ext in [".jpg", ".jpeg", ".png", ".webp"]:
            if resolved.lower().endswith(e_ext):
                ext = e_ext
                break

        temp_path = os.path.join(output_dir, f"{base_name}_raw_img{ext}")
        try:
            download_image_from_url(resolved, temp_path)
            create_thumbnail_image(temp_path, thumb_path)
        except Exception as e:
            print(f"[ERROR] Impossible de créer la miniature : {e}")
            return
    else:
        # Chemin local
        if not os.path.isfile(img_input):
            print("[ERROR] Le chemin fourni ne correspond pas à un fichier existant.")
            print(f"       Reçu : {img_input}")
            return
        try:
            create_thumbnail_image(img_input, thumb_path)
        except Exception as e:
            print(f"[ERROR] Impossible de créer la miniature : {e}")
            return

    print(f"[OK] Miniature prête : {thumb_path}")


# ---------- SELECTION AUTOMATIQUE DE L'AUDIO SI NON DONNÉ ----------

def pick_audio_file(audio_cli: str | None, audio_dir: str) -> str:
    if audio_cli:
        return audio_cli

    # On cherche un fichier dans audio_dir
    exts = (".wav", ".mp3", ".flac", ".ogg", ".m4a")
    candidates = [
        os.path.join(audio_dir, f)
        for f in os.listdir(audio_dir)
        if f.lower().endswith(exts)
    ]

    if not candidates:
        raise FileNotFoundError(
            f"Aucun fichier audio trouvé dans {audio_dir}. "
            f"Utilise --audio ou mets un .wav/.mp3 dedans."
        )

    if len(candidates) == 1:
        print(f"[INFO] Un seul fichier audio trouvé : {candidates[0]}")
        return candidates[0]

    print("[INFO] Plusieurs fichiers audio trouvés, choisis lequel utiliser :")
    for idx, path in enumerate(candidates, start=1):
        print(f"  {idx}) {os.path.basename(path)}")

    while True:
        choice = input("Numéro du fichier à utiliser : >>> ").strip()
        if not choice.isdigit():
            print("Entre un numéro valide.")
            continue
        idx = int(choice)
        if 1 <= idx <= len(candidates):
            return candidates[idx - 1]
        print("Numéro hors limite, recommence.")


# ---------- PIPELINE INTERACTIF GLOBAL ----------

def interactive_flow(audio_path: str, output_dir: str):
    os.makedirs(output_dir, exist_ok=True)

    bpm, key = analyze_audio(audio_path)

    # Permettre de corriger BPM / Key à la main
    print(f"\n[INFO] BPM détecté : {bpm}")
    user_bpm = input("[QUESTION] Tu veux garder ce BPM ? (enter pour garder, ou tape un nombre) >>> ").strip()
    if user_bpm:
        try:
            bpm = int(user_bpm)
        except ValueError:
            print("[WARN] Valeur BPM invalide, on garde le BPM détecté.")

    print(f"\n[INFO] Tonalité détectée : {key}")
    user_key = input("[QUESTION] Tu veux garder cette key ? (enter pour garder, ou tape ex: C# minor) >>> ").strip()
    if user_key:
        key = user_key

    print("\n[QUESTION] Comment s'appelle la prod ? (nom du beat)")
    beat_name = input(">>> ").strip()
    if not beat_name:
        beat_name = "untitled"

    print("\n[QUESTION] Quels artistes tu veux cibler dans le titre ?")
    print('Exemple : lazerdim700, goxan, glock40spazz')
    artists_input = input(">>> ").strip()

    # On split sur virgules ET espaces pour éviter "goxan glock40spazz" collés
    raw_parts = re.split(r"[,\s]+", artists_input.strip())
    artists = [p for p in raw_parts if p]
    if not artists:
        artists = ["underground"]

    print("\n[QUESTION] Quel type de prod ? (ex: jerk, lazerdim / outrap, rage, etc.)")
    style_label = input(">>> ").strip()
    if not style_label:
        style_label = "underground"

    # Génération texte
    title = generate_title(beat_name, artists, style_label)
    description = generate_description(beat_name, artists, style_label, bpm, key)
    tags_line = generate_keyword_tags(beat_name, artists, style_label)

    print("\n[RESULTAT] Titre proposé :")
    print(title)

    print("\n[RESULTAT] Description proposée :")
    print("-" * 40)
    print(description)
    print("-" * 40)

    print("\n[RESULTAT] Tags (keywords) :")
    print(tags_line)

    # Sauvegarde texte
    base_name = beat_name.replace(" ", "_").lower()
    with open(os.path.join(output_dir, f"{base_name}_title.txt"), "w", encoding="utf-8") as f:
        f.write(title + "\n")

    with open(os.path.join(output_dir, f"{base_name}_description.txt"), "w", encoding="utf-8") as f:
        f.write(description + "\n\n" + tags_line + "\n")

    with open(os.path.join(output_dir, f"{base_name}_tags.txt"), "w", encoding="utf-8") as f:
        f.write(tags_line + "\n")

    print(f"\n[OK] Fichiers texte générés dans : {output_dir}")
    print(f" - {base_name}_title.txt")
    print(f" - {base_name}_description.txt")
    print(f" - {base_name}_tags.txt")

    # Phase miniature
    interactive_thumbnail_flow(beat_name, style_label, artists, output_dir)


def main():
    parser = argparse.ArgumentParser(
        description="Assistant YouTube pour type beats (audio -> titre + description + tags + miniature)."
    )
    parser.add_argument("--audio", help="Chemin vers ta prod (wav/mp3) (optionnel si tu utilises --audio_dir)")
    parser.add_argument("--audio_dir", default="input/audio",
                        help="Dossier où chercher l'audio si --audio n'est pas fourni")
    parser.add_argument("--output_dir", default="yt_output",
                        help="Dossier de sortie pour les fichiers texte & thumbnail")
    args = parser.parse_args()

    audio_path = pick_audio_file(args.audio, args.audio_dir)
    interactive_flow(audio_path, args.output_dir)


if __name__ == "__main__":
    main()
