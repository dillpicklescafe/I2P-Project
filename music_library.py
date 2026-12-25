import hashlib
import json
import random
import sqlite3
import urllib.request
import subprocess
import imageio_ffmpeg
from dataclasses import asdict, dataclass
from pathlib import Path

from mutagen.mp3 import MP3


MUSIC_ROOT = Path(__file__).with_name("static") / "music"
LICENSE_URL = "https://mixkit.co/license/#musicFree"


@dataclass(frozen=True)
class MusicTrack:
    id: int
    title: str
    artist: str
    genre: str
    duration_seconds: int
    preview_url: str
    download_url: str
    path: str
    license: str
    license_url: str
    attribution: str


MIXKIT_TRACKS = (
    ("cat-walk", "Cat Walk", "Arulo", "house", "House / EDM", 124, 371),
    ("cant-get-you-off-my-mind", "Can't Get You Off My Mind", "Michael Ramir C.", "future-bass", "Future bass / EDM", 91, 1210),
    ("rising-forest", "Rising Forest", "Diego Nava", "house", "House / EDM", 99, 471),
    ("karma", "Karma", "Michael Ramir C.", "dance-pop", "Dance-pop / EDM", 135, 1183),
    ("techno-fest-vibes", "Techno Fest Vibes", "Alejandro Magaña (A. M.)", "festival-edm", "House / EDM", 134, 124),
    ("lets-move", "Let's Move", "Michael Ramir C.", "house", "House / EDM", 101, 836),
    ("house-fest", "House Fest", "Alejandro Magaña (A. M.)", "festival-edm", "House / EDM", 136, 113),
    ("talent-in-the-air", "Talent in the Air", "Diego Nava", "house", "House / EDM", 114, 473),
    ("golden-storm", "Golden Storm", "Diego Nava", "melodic-edm", "EDM / Festival", 95, 470),
    ("house-vibez", "House Vibez", "Lily J", "house", "House / EDM", 111, 745),
    ("take-this-higher", "Take This Higher", "Michael Ramir C.", "progressive-house", "Pop / EDM", 99, 1012),
    ("infected-mushroom-vibes", "Infected Mushroom Vibes", "Alejandro Magaña (A. M.)", "electro-house", "Electronic / EDM", 90, 136),
    ("dance-zero", "Dance Zero", "Lily J", "house", "House / EDM", 93, 740),
    ("positive-energy", "Positive Energy", "Michael Ramir C.", "edm", "EDM", 91, 973),
    ("beating-break", "Beating Break", "Alejandro Magaña (A. M.)", "breakbeat", "Breakbeat / EDM", 107, 174),
    ("gear", "Gear", "Andrew Ev", "house", "House / EDM", 246, 180),
    ("expressive-courage", "Expressive Courage", "Diego Nava", "electro-house", "Electro house / EDM", 96, 468),
    ("winter-breeze", "Winter Breeze", "Arulo", "house", "House / EDM", 140, 207),
    ("hiding-under", "Hiding Under", "House", "electro-house", "Electro house", 106, 707),
    ("friday-routine", "Friday Routine", "Michael Ramir C.", "house", "House / EDM", 101, 1062),
    ("summer-dream", "Summer Dream", "Eugenio Mininni", "house", "House / EDM", 176, 628),
    ("swish-swed", "Swish Swed", "Arulo", "tech-house", "Tech house / EDM", 144, 201),
    ("loner", "Loner", "Arulo", "house", "House / EDM", 105, 199),
    ("super-strong", "Super Strong", "Michael Ramir C.", "edm", "EDM", 110, 1010),
    ("techno-fest-feel", "Techno Fest Feel", "Alejandro Magaña (A. M.)", "techno", "Techno / EDM", 114, 125),
    ("minimal-techno-02", "Minimal Techno 02", "Alejandro Magaña (A. M.)", "techno", "Techno / House", 94, 161),
    ("savana", "Savana", "Andrew Ev", "house", "House", 296, 186),
    ("techno-fights", "Techno Fights", "Alejandro Magaña (A. M.)", "techno", "Electronica / House", 109, 171),
    ("the-clique", "The Clique", "Michael Ramir C.", "house", "House", 110, 1156),
    ("a-game", "A Game", "Michael Ramir C.", "electro-house", "Electro house / EDM", 113, 777),
)


EXISTING_TRACKS = (
    {
        "id": "morning-steps",
        "title": "Morning Steps",
        "artist": "LockIn",
        "genre": "Existing local",
        "duration_seconds": None,
        "preview_url": "/static/music/morning-steps.wav",
        "download_url": "/static/music/morning-steps.wav",
        "path": "static/music/morning-steps.wav",
        "license": "Existing LockIn asset",
        "license_url": "",
        "attribution": "",
    },
    {
        "id": "easy-current",
        "title": "Easy Current",
        "artist": "LockIn",
        "genre": "Existing local",
        "duration_seconds": None,
        "preview_url": "/static/music/easy-current.wav",
        "download_url": "/static/music/easy-current.wav",
        "path": "static/music/easy-current.wav",
        "license": "Existing LockIn asset",
        "license_url": "",
        "attribution": "",
    },
    {
        "id": "night-walk",
        "title": "Night Walk",
        "artist": "LockIn",
        "genre": "Existing local",
        "duration_seconds": None,
        "preview_url": "/static/music/night-walk.wav",
        "download_url": "/static/music/night-walk.wav",
        "path": "static/music/night-walk.wav",
        "license": "Existing LockIn asset",
        "license_url": "",
        "attribution": "",
    },
)


class MusicLibraryError(ValueError):
    pass


class MusicLibraryManager:
    def __init__(self, root=MUSIC_ROOT, tracks=None):
        self.root = Path(root)
        self._project_root = self.root.parent.parent
        self.tracks = list(EXISTING_TRACKS)
        if tracks is not None:
            self.tracks = list(tracks)

    def all_tracks(self):
        normalized = []
        for track in self.tracks:
            if isinstance(track, dict):
                normalized.append(dict(track))
            else:
                normalized.append(asdict(track))
        return normalized

    def find(self, track_id):
        for track in self.all_tracks():
            if track["id"] == track_id:
                return track
        return None

    def validate_track_id(self, track_id):
        if type(track_id) is not int:
            raise MusicLibraryError("Choose a valid music track.")
        if track_id < 0 or track_id >= len(self.tracks):
            raise MusicLibraryError("Choose a valid music track.")
        return True

    def validate_asset(self, track):
        path = self._project_root / track["path"]
        if not path.is_file():
            return False
        if path.suffix.lower() == ".mp3":
            try:
                audio = MP3(str(path))
                return audio.info is not None and audio.info.length > 0
            except Exception:
                return False
        return path.stat().st_size > 0

    def available_tracks(self):
        return [track for track in self.all_tracks() if self.validate_asset(track)]

    def validate_library(self):
        ids = [track["id"] for track in self.all_tracks()]
        duplicate_ids = len(ids) != len(set(ids))
        missing = [
            track["title"] for track in self.all_tracks()
            if not self.validate_asset(track)
        ]
        return {
            "valid": not duplicate_ids and not missing,
            "duplicates": duplicate_ids,
            "missing": missing,
            "count": len(self.all_tracks()),
            "available_count": len(self.available_tracks()),
        }


class ShuffleBag:
    def __init__(self, seed=None, metadata=None):
        self.rng = random.Random(seed)
        self.history = []
        self.metadata = metadata or {}

    def generate(self, track_ids, cycles=1):
        if not track_ids:
            return []
        unique = list(dict.fromkeys(track_ids))
        if len(unique) == 1:
            return unique * cycles
        result = []
        previous = None
        for _ in range(max(1, cycles)):
            bag = unique[:]
            self.rng.shuffle(bag)
            if previous is not None and bag and bag[0] == previous:
                bag.insert(0, bag.pop()) if len(bag) > 1 else bag
            cycle_result = []
            while bag:
                candidates = bag[:]
                if cycle_result:
                    previous_id = cycle_result[-1]
                    previous_meta = self.metadata.get(previous_id, {})
                    diverse = [
                        track_id for track_id in candidates
                        if self.metadata.get(track_id, {}).get("artist") != previous_meta.get("artist")
                        and self.metadata.get(track_id, {}).get("genre") != previous_meta.get("genre")
                    ]
                    if diverse:
                        candidates = diverse
                chosen = self.rng.choice(candidates)
                bag.remove(chosen)
                cycle_result.append(chosen)
            if result and cycle_result and cycle_result[0] == result[-1]:
                cycle_result.insert(0, cycle_result.pop()) if len(cycle_result) > 1 else cycle_result
            result.extend(cycle_result)
            if cycle_result:
                previous = cycle_result[-1]
        if len(result) > 1:
            for index in range(1, len(result)):
                if result[index] == result[index - 1]:
                    candidates = [track_id for track_id in unique if track_id != result[index]]
                    if candidates:
                        result[index] = self.rng.choice(candidates)
        self.history = result[:]
        return result


def mixkit_tracks():
    tracks = []
    for slug, title, artist, genre_key, genre, duration_seconds, mixkit_id in MIXKIT_TRACKS:
        filename = f"mixkit-{slug}.mp3"
        preview_url = f"/static/music/{filename}"
        tracks.append({
            "id": mixkit_id,
            "title": title,
            "artist": artist,
            "genre": genre_key,
            "genre_label": genre,
            "duration_seconds": duration_seconds,
            "preview_url": preview_url,
            "download_url": preview_url,
            "source_preview_url": f"https://assets.mixkit.co/music/{mixkit_id}/{mixkit_id}.mp3",
            "source_download_url": f"https://assets.mixkit.co/music/{mixkit_id}/{mixkit_id}.mp3",
            "path": f"static/music/{filename}",
            "license": "Mixkit Stock Music Free License",
            "license_url": LICENSE_URL,
            "attribution": "Not required",
            "public_web_application": True,
            "public_github_bundled_app": True,
            "standalone_asset_repo_distribution": False,
            "mixkit_id": mixkit_id,
        })
    existing = [dict(track) for track in EXISTING_TRACKS]
    existing.extend(tracks)
    for index, track in enumerate(existing):
        track["track_index"] = index
    return existing


def get_music_library():
    tracks = mixkit_tracks()
    manager = MusicLibraryManager(tracks=tracks)
    return tracks, manager


def generate_playlist(track_ids, shuffle=True, seed=None, cycles=1):
    if not isinstance(track_ids, list) or not all(type(track_id) is int for track_id in track_ids):
        raise MusicLibraryError("Choose valid music tracks.")
    unique = list(dict.fromkeys(track_ids))
    if not unique:
        return []
    if len(unique) == 1:
        return unique
    if not shuffle:
        return unique * max(1, cycles)
    tracks = mixkit_tracks()
    metadata = {track["track_index"]: track for track in tracks}
    return ShuffleBag(seed=seed, metadata=metadata).generate(unique, cycles=cycles)


def download_mixkit_assets(project_root=None):
    project_root = Path(project_root or Path(__file__).parent)
    destination = project_root / "static" / "music"
    destination.mkdir(parents=True, exist_ok=True)
    results = []
    for slug, title, artist, genre_key, genre, duration_seconds, mixkit_id in MIXKIT_TRACKS:
        target = destination / f"mixkit-{slug}.mp3"
        source = f"https://assets.mixkit.co/music/{mixkit_id}/{mixkit_id}.mp3"
        urllib.request.urlretrieve(source, target)
        results.append({
            "title": title,
            "artist": artist,
            "source": source,
            "path": str(target),
            "bytes": target.stat().st_size,
        })
    return results


def optimize_mixkit_assets(project_root=None, bitrate="128k"):
    project_root = Path(project_root or Path(__file__).parent)
    destination = project_root / "static" / "music"
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    optimized = []
    for slug, title, artist, genre_key, genre, duration_seconds, mixkit_id in MIXKIT_TRACKS:
        source = destination / f"mixkit-{slug}.mp3"
        if not source.is_file():
            continue
        temporary = destination / f".mixkit-{slug}.tmp.mp3"
        command = [
            ffmpeg,
            "-y",
            "-i", str(source),
            "-vn",
            "-af", "loudnorm=I=-16:LRA=7:TP=-1.5",
            "-codec:a", "libmp3lame",
            "-b:a", bitrate,
            "-map_metadata", "-1",
            str(temporary),
        ]
        subprocess.run(command, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        temporary.replace(source)
        try:
            measured = MP3(str(source)).info.length
        except Exception:
            measured = float(duration_seconds)
        optimized.append({
            "title": title,
            "artist": artist,
            "path": str(source),
            "bytes": source.stat().st_size,
            "duration_seconds": round(measured, 3),
            "bitrate": bitrate,
        })
    return optimized


def write_license_manifest(project_root=None):
    project_root = Path(project_root or Path(__file__).parent)
    destination = project_root / "static" / "music"
    destination.mkdir(parents=True, exist_ok=True)
    tracks = mixkit_tracks()
    manifest = {
        "license": "Mixkit Stock Music Free License",
        "license_url": LICENSE_URL,
        "attribution_required": False,
        "commercial_use": True,
        "public_web_application": True,
        "public_github_bundled_app": True,
        "standalone_asset_repo_distribution": False,
        "disallowed": [
            "CD/DVD distribution",
            "TV/radio broadcast",
            "video games",
            "remixing or incorporating into a music-only track",
            "registering on a rights-management service",
            "claiming ownership",
        ],
        "tracks": [],
    }
    for track in tracks:
        path = project_root / track["path"]
        sha256 = None
        size = None
        duration = track.get("duration_seconds")
        if path.is_file():
            sha256 = hashlib.sha256(path.read_bytes()).hexdigest()
            size = path.stat().st_size
            if track["preview_url"].endswith(".mp3"):
                try:
                    duration = round(MP3(str(path)).info.length, 3)
                except Exception:
                    pass
        manifest["tracks"].append({
            **track,
            "sha256": sha256,
            "file_size_bytes": size,
            "measured_duration_seconds": duration,
        })
    manifest_path = destination / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest_path
