# Auto TikTok Beats

Auto synchronisation vidéo sur les 808 d'une prod.

## Features
- Détection automatique des 808
- Découpage du clip sur les hits détectés
- Détection de changement de scènes via modèle IA (Hugging Face)
- Génération automatique de l'edit final

## Stack
- Python
- Librosa
- MoviePy
- Hugging Face models (via transformers)
- n8n (automation)

## Usage
- Mettre le clip dans `/inputs`
- Mettre la prod dans `/inputs`
- Lancer `python src/main.py`
- Récupérer la sortie dans `/outputs`



---------------------------------------------------------------------------------------------

ce programme créer des edits ajutés avec un musique en foncrion des basses 808 kick ect, la video sorti dure pas plus de 15s. Mais peut aussi publier automatiquement sur youtube des videos en analysant son Bpm, sa Gamme, créer une bonne description, un titre, trouver une image sur pinterest en accord avec le style de la prod

activer l'environnement:
.\venv\Scripts\activate



la commande à lancer pour les edits :


python auto_tiktok.py --video "input/video/test_video.mp4" --audio "input/audio/test_prod.mp3" --output "output/test_final_hd.mp4"


**Remplacer test_video.mp4 et test_prod.mp3 par le nom des fichiers.



lancer pour youtube :

python auto_youtube_bot.py --audio "input/audio/test_prod.mp3"


python upload_youtube.py --privacy unlisted
