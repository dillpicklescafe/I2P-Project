"""Rank related Exercise Library entries without touching workout eligibility."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import cache
import re
import unicodedata

from exercises import exercises
from recommendation import EQUIPMENT_LABELS

QUERY_LENGTH = 96
MAX_TERMS = 12
STOP_WORDS = frozenset({"a", "an", "and", "exercise", "exercises", "for", "the", "with"})
ALIASES = {
    "bicep": "biceps", "calf": "calves", "glute": "glutes", "hamstring": "hamstrings",
    "lat": "lats", "quad": "quads", "tricep": "triceps",
    "dumbbell": "dumbbells", "bands": "band",
}
PHRASES = {
    ("press", "ups"): ("push", "up"), ("press", "up"): ("push", "up"),
    ("pushups",): ("push", "up"), ("pushup",): ("push", "up"), ("push", "ups"): ("push", "up"),
    ("pullups",): ("pull", "up"), ("pullup",): ("pull", "up"), ("pull", "ups"): ("pull", "up"),
    ("situp",): ("sit", "up"), ("situps",): ("sit", "up"), ("sit", "ups"): ("sit", "up"),
    ("body", "weight"): ("bodyweight",), ("hand", "weights"): ("dumbbells",),
    ("no", "equipment"): ("bodyweight",),
    ("lower", "abs"): ("core",), ("abdominals",): ("core",), ("abs",): ("core",),
}
FIELD_STRENGTH = {"name": 46, "variant": 29, "equipment": 24, "target": 22,
                  "goal": 13, "category": 12}
QUALITY_BONUS = {"exact": 20, "prefix": 7, "typo": 0}


@dataclass(frozen=True)
class SearchDocument:
    identifier: int
    ordinal: int
    label: str
    name: tuple[str, ...]
    fields: tuple[tuple[str, frozenset[str]], ...]


@dataclass(frozen=True)
class Match:
    field: str
    quality: str
    term: str
    word: str
    points: int
    distance: int = 0


def _raw_words(value: str) -> tuple[str, ...]:
    decomposed = unicodedata.normalize("NFKD", value.casefold())
    folded = "".join(c for c in decomposed if not unicodedata.combining(c))
    return tuple(re.findall(r"[^\W_]+", folded))


def terms(value: str) -> tuple[str, ...]:
    """Share the same normalization between query terms and indexed terms."""
    raw = _raw_words(value)
    result = []
    position = 0
    while position < len(raw):
        pair = raw[position:position + 2]
        if len(pair) == 2 and pair in PHRASES:
            result.extend(PHRASES[pair])
            position += 2
        else:
            word = raw[position]
            result.extend(PHRASES.get((word,), (ALIASES.get(word, word),)))
            position += 1
    return tuple(result)


def parse_query(value: object) -> tuple[str, tuple[str, ...]]:
    if not isinstance(value, str) or len(value) > QUERY_LENGTH:
        raise ValueError(f"Search terms must be text up to {QUERY_LENGTH} characters.")
    query = value.strip()
    words = tuple(dict.fromkeys(word for word in terms(query) if word not in STOP_WORDS))
    if len(words) > MAX_TERMS:
        raise ValueError(f"Use up to {MAX_TERMS} different search terms.")
    return query, words


def _document(row: dict, ordinal: int) -> SearchDocument:
    label = row["name"]
    title = terms(label)
    equipment = [row["equipment"], [EQUIPMENT_LABELS.get(key, key) for key in row["equipment"]]]
    fields = {
        "name": title,
        "variant": [word for key in ("easier_variation", "harder_variation")
                    if isinstance(row.get(key), str) for word in terms(row[key])],
        "equipment": [word for values in equipment for value in values for word in terms(value)]
                     if row["equipment"] else ("bodyweight",),
        "target": [word for value in row["body_area"] for word in terms(value)],
        "goal": [word for value in row["goals"] for word in terms(value)],
        "category": terms(row["type"]) + terms(row["movement_type"]),
    }
    return SearchDocument(row["id"], ordinal, label, title,
                          tuple((key, frozenset(words).difference(STOP_WORDS)) for key, words in fields.items()))


def edit_distance(left: str, right: str, limit: int) -> int | None:
    """Optimal string alignment with adjacent transpositions and a bounded diagonal."""
    if abs(len(left) - len(right)) > limit:
        return None
    beyond = limit + 1
    previous = list(range(len(right) + 1))
    before = None
    for i, a in enumerate(left, 1):
        row = [beyond] * (len(right) + 1)
        row[0] = i
        for j in range(max(1, i - limit), min(len(right), i + limit) + 1):
            row[j] = min(previous[j] + 1, row[j - 1] + 1, previous[j - 1] + (a != right[j - 1]))
            if i > 1 and j > 1 and a == right[j - 2] and left[i - 2] == right[j - 1]:
                row[j] = min(row[j], before[j - 2] + 1)
        before, previous = previous, row
    return previous[-1] if previous[-1] <= limit else None


class ExerciseIndex:
    """Inverted indexes over the curated Library. All returned IDs come from it."""

    def __init__(self, records):
        self.documents = {}
        self.postings = defaultdict(dict)
        self.title_words = set()
        for ordinal, row in enumerate(records):
            document = _document(row, ordinal)
            if document.identifier in self.documents:
                raise ValueError("Exercise Library IDs must be unique.")
            self.documents[document.identifier] = document
            self.title_words.update(document.name)
            for field, words in document.fields:
                for word in words:
                    by_document = self.postings[word]
                    if by_document.get(document.identifier) is None:
                        by_document[document.identifier] = field
        self.prefixes = defaultdict(list)
        for word in sorted(self.postings):
            for end in range(3, len(word)):
                self.prefixes[word[:end]].append(word)
        self.title_by_length = defaultdict(list)
        for word in sorted(self.title_words):
            self.title_by_length[len(word)].append(word)
        self.frequency = Counter({word: len(hits) for word, hits in self.postings.items()})

    def _term_matches(self, term: str) -> dict[int, Match]:
        chosen = {}
        def include(word, allowed_fields, kind, distance=0):
            for key, field in self.postings.get(word, {}).items():
                if field not in allowed_fields:
                    continue
                points = FIELD_STRENGTH[field] + QUALITY_BONUS[kind] - distance * 8
                points += 3 if self.frequency[word] <= 3 else 0
                candidate = Match(field, kind, term, word, points, distance)
                previous = chosen.get(key)
                if previous is None or (points, -distance) > (previous.points, -previous.distance):
                    chosen[key] = candidate

        include(term, FIELD_STRENGTH, "exact")
        for word in self.prefixes.get(term, ()):
            include(word, {"name", "variant", "equipment", "target"}, "prefix")
        tolerance = 2 if len(term) >= 7 else 1
        # Very short inputs have too many unrelated neighbors.
        if len(term) >= 4:
            for length in range(len(term) - tolerance, len(term) + tolerance + 1):
                for word in self.title_by_length.get(length, ()):
                    if word == term or word.startswith(term):
                        continue
                    distance = edit_distance(term, word, tolerance)
                    if distance is not None:
                        include(word, {"name"}, "typo", distance)
        return chosen

    def search(self, value: object) -> list[dict]:
        query, words = parse_query(value)
        if not query:
            return []
        literal_ids = {key for key, item in self.documents.items() if query.lower() in item.label.lower()}
        literal = [{"id": key, "reason": "literal"} for key in self.documents if key in literal_ids]
        if not words:
            return literal
        postings = [self._term_matches(word) for word in words]
        candidates = set(postings[0]).intersection(*(set(p) for p in postings[1:])) - literal_ids
        ranked = []
        sequence = " ".join(words)
        for key in candidates:
            document = self.documents[key]
            matches = [term_matches[key] for term_matches in postings]
            # One fuzzy hit may fix a typo. Several approximate hits can make
            # a completely different exercise appear to satisfy the query.
            if sum(hit.quality == "typo" for hit in matches) > 1:
                continue
            title = " ".join(document.name)
            exact_phrase = title == sequence
            contains_phrase = f" {sequence} " in f" {title} "
            score = sum(hit.points for hit in matches)
            primary = max(matches, key=lambda hit: (hit.quality == "typo", hit.points))
            reason = ("normalized_name" if exact_phrase else "spelling" if primary.quality == "typo"
                      else "metadata" if primary.field != "name" else "related_name")
            ranked.append(((exact_phrase, contains_phrase, score, -document.ordinal),
                           {"id": key, "reason": reason}))
        ranked.sort(key=lambda row: row[0], reverse=True)
        return literal + [row[1] for row in ranked]


@cache
def library_index() -> ExerciseIndex:
    # Construct once on the first search. Existing Library and workout routes
    # never pay the indexing cost.
    return ExerciseIndex(exercises)
