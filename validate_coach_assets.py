"""Validate registered local exports before offering them in the Coach gallery."""
import json
from pathlib import Path

PERSONAS = {"Alex", "Blaze", "Luna", "Nova", "Mochi", "Ziggy"}
EVENTS = set("welcome selection learn setup ready denied frame visibility ambiguous lost recovered calibrate calibrated movement uncertain set pause rest resume transition end saved".split())


def validate():
    root = Path(__file__).parent.resolve()
    manifest = json.loads((root / "static/coach/assets.json").read_text())
    count = 0
    for name, events in manifest.items():
        if name not in PERSONAS:
            raise ValueError("Unknown character")
        for event, entry in events.items():
            if event == "portrait":
                url = entry.get("src", "")
                path = (root / url.lstrip("/")).resolve()
                if not (entry.get("credit") and url.startswith("/static/coach/characters/") and path.is_relative_to(root/"static/coach/characters") and path.suffix.lower() in {".webp",".png",".jpg"} and path.is_file() and path.stat().st_size):
                    raise ValueError(f"Invalid portrait for {name}")
                continue
            lesson = event in {"lesson-4", "lesson-11", "lesson-17"}
            if event not in EVENTS and not lesson:
                raise ValueError("Unknown feedback event")
            variants = entry.get("variants", [entry])
            if not isinstance(variants, list) or not variants:
                raise ValueError("Provide at least one clip")
            for asset in variants:
                if lesson and not str(asset.get("caption") or "").strip():
                    raise ValueError("Provide the complete spoken lesson transcript")
                if not asset.get("credit") or str(asset["credit"]).startswith("REPLACE") or not asset.get("audio"):
                    raise ValueError("Provide the audio export and provenance record")
                for kind, folder, extensions in [("audio","voices",{".mp3",".wav",".m4a"}),("video","videos",{".mp4",".webm"})]:
                    url = asset.get(kind)
                    if not url:
                        continue
                    parent = root / "static/coach" / folder
                    path = (root / url.lstrip("/")).resolve()
                    if not (url.startswith("/static/coach/" + folder + "/") and path.is_relative_to(parent) and path.suffix.lower() in extensions and path.is_file() and path.stat().st_size):
                        raise ValueError(f"Missing or invalid {name}/{event} {kind} export")
                count += 1
    return count


if __name__ == "__main__":
    print(validate(), "registered clips")
