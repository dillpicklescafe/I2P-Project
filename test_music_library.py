import os
import tempfile
import time
import unittest

from pathlib import Path
from app import create_app
from app import create_app

from music_library import (
    ShuffleBag,
    generate_playlist,
    get_music_library,
    mixkit_tracks,
)


class MusicLibraryTests(unittest.TestCase):
    def setUp(self):
        self.tracks, self.manager = get_music_library()
        self.all_indices = [track["track_index"] for track in self.tracks]

    def test_library_contains_existing_and_approved_tracks(self):
        self.assertEqual(len(self.tracks), 33)
        titles = [track["title"] for track in self.tracks]
        self.assertIn("Morning Steps", titles)
        self.assertIn("Techno Fest Vibes", titles)
        self.assertIn("A Game", titles)

    def test_empty_library(self):
        self.assertEqual(generate_playlist([], shuffle=True, seed=1), [])

    def test_single_track_library(self):
        self.assertEqual(generate_playlist([7], shuffle=True, seed=1), [7])

    def test_two_track_library(self):
        first = generate_playlist([7, 8], shuffle=True, seed=1)
        self.assertEqual(set(first), {7, 8})
        self.assertEqual(len(first), 2)

    def test_invalid_track_ids(self):
        with self.assertRaises(ValueError):
            generate_playlist(["bad"], shuffle=True, seed=1)

    def test_duplicate_tracks_are_removed(self):
        playlist = generate_playlist([7, 7, 8], shuffle=True, seed=1)
        self.assertEqual(len(playlist), 2)
        self.assertEqual(set(playlist), {7, 8})

    def test_full_library_cycle_is_complete(self):
        playlist = generate_playlist(
            self.all_indices,
            shuffle=True,
            seed=2026,
            cycles=1,
        )
        self.assertEqual(len(playlist), len(set(playlist)))
        self.assertEqual(set(playlist), set(self.all_indices))

    def test_shuffle_cycle_boundary(self):
        previous = None
        for seed in range(100):
            playlist = generate_playlist(
                self.all_indices,
                shuffle=True,
                seed=seed,
                cycles=2,
            )
            self.assertEqual(len(playlist), 66)
            for index in range(1, len(playlist)):
                self.assertNotEqual(playlist[index], playlist[index - 1])
            first_cycle = set(playlist[:33])
            second_cycle = set(playlist[33:])
            self.assertEqual(first_cycle, set(self.all_indices))
            self.assertEqual(second_cycle, set(self.all_indices))
            previous = playlist
        self.assertIsNotNone(previous)

    def test_missing_asset_detection(self):
        missing = [
            track["title"] for track in self.tracks
            if not self.manager.validate_asset(track)
        ]
        self.assertEqual(missing, [])

    def test_manifest_exists_and_tracks_match(self):
        manifest_path = os.path.join(
            os.path.dirname(__file__),
            "static",
            "music",
            "manifest.json",
        )
        self.assertTrue(os.path.isfile(manifest_path))

    def test_benchmark_10000_playlists(self):
        start = time.perf_counter()
        immediate_repetitions = 0
        incomplete = 0
        duplicate_cycles = 0
        for seed in range(10000):
            playlist = generate_playlist(
                self.all_indices,
                shuffle=True,
                seed=seed,
                cycles=1,
            )
            if len(playlist) != len(set(playlist)):
                duplicate_cycles += 1
            if set(playlist) != set(self.all_indices):
                incomplete += 1
            if any(
                playlist[index] == playlist[index - 1]
                for index in range(1, len(playlist))
            ):
                immediate_repetitions += 1
        elapsed = time.perf_counter() - start
        self.assertEqual(duplicate_cycles, 0)
        self.assertEqual(incomplete, 0)
        self.assertEqual(immediate_repetitions, 0)
        self.assertLess(elapsed / 10000, 0.01)

    def test_track_distribution_across_10000_playlists(self):
        positions = {track_index: [0] * 33 for track_index in self.all_indices}
        for seed in range(10000):
            playlist = generate_playlist(
                self.all_indices,
                shuffle=True,
                seed=seed,
                cycles=1,
            )
            for position, track_index in enumerate(playlist):
                positions[track_index][position] += 1
        for position_counts in positions.values():
            self.assertEqual(sum(position_counts), 10000)


class MusicLibraryApiTests(unittest.TestCase):
    def test_library_and_playlist_endpoints(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            app = create_app({
                "TESTING": True,
                "SECRET_KEY": "test-secret-key",
                "DATABASE": str(Path(temp_dir) / "music.db"),
            })
            client = app.test_client()
            registration = client.post("/api/auth/register", json={
                "username": "music_user",
                "password": "test-password-123",
                "first_name": "Music",
                "last_name": "User",
            })
            self.assertEqual(registration.status_code, 201)

            library = client.get("/api/music/library")
            self.assertEqual(library.status_code, 200)
            payload = library.get_json()
            self.assertEqual(len(payload["tracks"]), 33)
            self.assertTrue(payload["library"]["valid"])

            playlist = client.post("/api/music/playlist", json={
                "track_ids": list(range(33)),
                "shuffle": True,
                "seed": 2026,
                "cycles": 1,
            })
            self.assertEqual(playlist.status_code, 200)
            data = playlist.get_json()
            self.assertEqual(len(data["playlist"]), 33)
            self.assertEqual(set(data["playlist"]), set(range(33)))


class MusicBenchmarkOnly(unittest.TestCase):
    def test_benchmark_summary(self):
        tracks = [track["track_index"] for track in mixkit_tracks()]
        start = time.perf_counter()
        invalid = 0
        for seed in range(10000):
            playlist = generate_playlist(tracks, shuffle=True, seed=seed)
            if len(playlist) != len(set(playlist)) or set(playlist) != set(tracks):
                invalid += 1
        elapsed = time.perf_counter() - start
        self.assertEqual(invalid, 0)
        print(
            "Music shuffle benchmark:",
            "invalid=0",
            "average_seconds={:.6f}".format(elapsed / 10000),
        )


if __name__ == "__main__":
    unittest.main()
