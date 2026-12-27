"""Offline checks for the catalog, variation links, and exercise-media registry."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
import json
from pathlib import Path, PurePosixPath
import re
import unicodedata
from urllib.parse import urlsplit

from exercise_media import EXERCISE_MEDIA, get_exercise_media
from exercises import all_exercises, exercises
from recommendation import EQUIPMENT_LABELS, GOALS, VALID_LEVELS, audit_catalog

FORMATS = {"gif": {".gif"}, "png": {".png"}, "jpg": {".jpg", ".jpeg"},
           "webp": {".webp"}, "mp4": {".mp4"}}


@dataclass(frozen=True, order=True)
class Finding:
    severity: str
    code: str
    subject: str
    message: str


def name_key(value: str) -> str:
    """Match a title across case, punctuation and spacing without changing its display."""
    return " ".join(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", value).casefold()))


def _valid_id(value: object) -> bool:
    return type(value) is int and value > 0


def valid_http_reference(value: object) -> bool:
    if not isinstance(value, str) or any(c.isspace() for c in value):
        return False
    try:
        parts = urlsplit(value)
        return parts.scheme in {"https", "http"} and bool(parts.hostname) and parts.username is None
    except ValueError:
        return False


def _local_asset(root: Path, reference: object) -> Path | None:
    """Use the app's relative static paths and reject links outside that directory."""
    if not isinstance(reference, str) or not reference.strip() or ":" in reference:
        return None
    path = PurePosixPath(reference.replace("\\", "/"))
    if path.is_absolute() or not path.parts or ".." in path.parts:
        return None
    try:
        resolved = root.joinpath(*path.parts).resolve()
        return resolved if resolved.is_relative_to(root) else None
    except (OSError, RuntimeError, ValueError):
        return None


def _format_of(header: bytes) -> str | None:
    if header.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    if header.startswith(bytes.fromhex("89504e470d0a1a0a")):
        return "png"
    if header.startswith(bytes.fromhex("ffd8ff")):
        return "jpg"
    if header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return "webp"
    if header[4:8] == b"ftyp":
        return "mp4"
    return None


def _cycle_groups(graph: dict[int, set[int]]) -> list[list[int]]:
    """Return only actual cycles, excluding descendants of a cycle."""
    reversed_graph = {node: set() for node in graph}
    for source, targets in graph.items():
        for target in targets:
            reversed_graph[target].add(source)

    visited = set()
    finished = []
    for start in sorted(graph):
        if start in visited:
            continue
        visited.add(start)
        stack = [(start, iter(sorted(graph[start])))]
        while stack:
            node, edges = stack[-1]
            other = next(edges, None)
            if other is None:
                finished.append(node)
                stack.pop()
            elif other not in visited:
                visited.add(other)
                stack.append((other, iter(sorted(graph[other]))))

    groups = []
    visited.clear()
    for start in reversed(finished):
        if start in visited:
            continue
        stack, group = [start], []
        visited.add(start)
        while stack:
            node = stack.pop()
            group.append(node)
            for other in reversed_graph[node] - visited:
                visited.add(other)
                stack.append(other)
        if len(group) > 1:
            groups.append(sorted(group))
    return sorted(groups)


def _audit_variations(source: list[dict], curated: set[int], add) -> dict:
    names = defaultdict(list)
    by_id = {}
    for row in source:
        if _valid_id(row.get("id")) and isinstance(row.get("name"), str) and name_key(row["name"]):
            by_id[row["id"]] = row
            names[name_key(row["name"])].append(row["id"])
    for title, ids in sorted(names.items()):
        if len(ids) > 1:
            add("warning", "ambiguous_title", title, f"Multiple exercises share this normalized title ({sorted(ids)}).")

    graph = {exercise_id: set() for exercise_id in by_id}
    total_links = resolved_links = catalog_only_links = 0
    for exercise_id, record in by_id.items():
        for attribute in ("easier_variation", "harder_variation"):
            label = record.get(attribute)
            if label is None:
                continue
            total_links += 1
            subject = f"{exercise_id}/{attribute}"
            targets = names.get(name_key(label), ()) if isinstance(label, str) else ()
            if not targets:
                add("warning", "variation_missing", subject, "The referenced title is absent from the source catalog.")
            elif len(targets) != 1:
                add("warning", "variation_ambiguous", subject, "The referenced title resolves to multiple exercises.")
            elif targets[0] == exercise_id:
                add("error", "variation_self_link", subject, "The exercise points to itself.")
            else:
                target = targets[0]
                resolved_links += 1
                if exercise_id in curated and target not in curated:
                    catalog_only_links += 1
                lower, higher = (target, exercise_id) if attribute == "easier_variation" else (exercise_id, target)
                graph[lower].add(higher)

    cycles = _cycle_groups(graph)
    for ids in cycles:
        add("warning", "variation_cycle", ",".join(map(str, ids)), "The listed easier-to-harder links form a cycle.")
    return dict(links=total_links, resolved=resolved_links, catalog_only=catalog_only_links, cycles=len(cycles))


def _audit_assets(registry, source, root: Path, add) -> dict[int, bool]:
    paths = defaultdict(list)
    checked = {}
    for exercise_id, entry in sorted(registry.items(), key=lambda pair: str(pair[0])):
        subject = str(exercise_id)
        if not _valid_id(exercise_id) or not isinstance(entry, dict):
            add("error", "media_record_invalid", subject, "A media entry must be keyed by an exercise ID.")
            continue
        exercise = source.get(exercise_id)
        if exercise is None:
            add("warning", "media_orphan", subject, "The media entry has no source exercise.")
        else:
            device_name = entry.get("lockin_name")
            if not isinstance(device_name, str) or name_key(device_name) != name_key(exercise["name"]):
                add("warning", "media_title_mismatch", subject, "The registry display title differs from the catalog title.")
        provider = entry.get("source_provider")
        if not isinstance(provider, str) or not provider.strip():
            add("warning", "media_provider_missing", subject, "The registry has no recorded provider.")
        for field in ("source_url", "license_url"):
            if entry.get(field) and not valid_http_reference(entry[field]):
                add("warning", "media_url_invalid", f"{subject}/{field}", "The reference is not a valid HTTP or HTTPS URL.")
        if entry.get("attribution_required") and not all(
                isinstance(entry.get(key), str) and entry[key].strip() for key in ("attribution", "license_name")):
            add("error", "media_credit_missing", subject, "An asset requiring attribution lacks a credit or license name.")

        declared = entry.get("media_type")
        if not isinstance(declared, str) or declared not in FORMATS:
            add("error", "media_type_unknown", subject, "The registry declares an unsupported media format.")
            checked[exercise_id] = False
            continue
        path = _local_asset(root, entry.get("media_path"))
        if path is None:
            add("error", "media_path_invalid", subject, "The reference does not resolve within the static directory.")
            checked[exercise_id] = False
            continue
        paths[path].append(exercise_id)
        if path.suffix.lower() not in FORMATS[declared]:
            add("error", "media_extension_mismatch", subject, "The extension differs from the registered media type.")
            checked[exercise_id] = False
            continue
        try:
            with path.open("rb") as stream:
                header = stream.read(32)
        except OSError:
            add("error", "media_file_missing", subject, "The registered file cannot be read.")
            checked[exercise_id] = False
            continue
        checked[exercise_id] = _format_of(header) == declared
        if not checked[exercise_id]:
            add("error", "media_header_mismatch", subject, "The file signature differs from the registered media type.")

    for path, ids in sorted(paths.items()):
        if len(ids) > 1:
            add("notice", "media_reused", path.relative_to(root).as_posix(), f"These exercises share the asset ({sorted(ids)}).")
    return checked


def _inventory(records: tuple[dict, ...]) -> dict:
    """Count declared metadata per level, separately from planner eligibility."""
    goal_counts = {goal: Counter() for goal in GOALS}
    equipment_counts = {key: Counter() for key in (*EQUIPMENT_LABELS, "bodyweight")}
    for row in records:
        for goal in set(row["goals"]).intersection(goal_counts):
            goal_counts[goal][row["level"]] += 1
        for key in set(row["equipment"] or ["bodyweight"]):
            equipment_counts[key][row["level"]] += 1
    return {name: {key: {level: counts[level] for level in VALID_LEVELS} for key, counts in group.items()}
            for name, group in (("goals", goal_counts), ("equipment", equipment_counts))}


def catalog_report(curated=exercises, source=all_exercises, registry=EXERCISE_MEDIA,
                   static_root=None, fallback=None) -> dict:
    """Produce a deterministic report without writing files or changing catalog records."""
    root = Path(static_root or Path(__file__).with_name("static")).resolve()
    lookup_fallback = fallback if fallback is not None else get_exercise_media
    findings = []
    def add(severity, code, subject, message):
        findings.append(Finding(severity, code, subject, message))

    source_records = [row for row in source if isinstance(row, dict)]
    accepted, rejected = audit_catalog(tuple(curated))
    for exercise_id, reason in rejected:
        add("error", reason, str(exercise_id), "The existing catalog metadata validator rejected the record.")

    identifiers = Counter(row["id"] for row in source_records if _valid_id(row.get("id")))
    for exercise_id, count in identifiers.items():
        if count > 1:
            add("error", "source_duplicate_id", str(exercise_id), "The full source catalog repeats this ID.")
    by_id = {row["id"]: row for row in source_records if _valid_id(row.get("id"))
             and isinstance(row.get("name"), str)}
    metadata_ids = {row["id"] for row in accepted}
    for row in accepted:
        key = row["id"]
        source_record = by_id.get(key)
        if source_record is None:
            add("error", "curated_source_missing", str(key), "The curated record has no source entry.")
        elif name_key(source_record["name"]) != name_key(row["name"]):
            add("warning", "curated_title_mismatch", str(key), "The curated and source titles differ.")
        for goal in sorted(set(row["goals"]).difference(GOALS)):
            add("warning", "unlisted_goal", f"{key}/{goal}", "The goal is missing from the planner's published goal list.")

    variation = _audit_variations(source_records, metadata_ids, add)
    checked = _audit_assets(registry, by_id, root, add)
    media_modes = Counter()
    for exercise_id in sorted(metadata_ids):
        if checked.get(exercise_id):
            media_modes["direct"] += 1
            continue
        if exercise_id in checked:
            media_modes["broken_direct"] += 1
        alternative = lookup_fallback(exercise_id)
        path = _local_asset(root, alternative.get("media_path")) if isinstance(alternative, dict) else None
        if path and path.is_file() and registry.get(exercise_id) != alternative:
            media_modes["fallback"] += 1
        else:
            media_modes["instructions_only"] += 1
            if exercise_id not in checked:
                add("notice", "media_unmapped", str(exercise_id), "No direct or fallback media is registered.")

    return dict(version=1, counts=dict(source=len(source_records), curated=len(accepted), rejected=len(rejected),
                                       direct=media_modes["direct"], broken_direct=media_modes["broken_direct"],
                                       fallback=media_modes["fallback"], instructions_only=media_modes["instructions_only"],
                                       errors=sum(item.severity == "error" for item in findings),
                                       warnings=sum(item.severity == "warning" for item in findings)),
                variation=variation, inventory=_inventory(accepted),
                findings=[asdict(item) for item in sorted(set(findings))])


def compare_inventory(previous: dict, current: dict) -> list[dict]:
    """Report counts that changed even when no catalog finding was opened or closed."""
    def collect(report):
        if not isinstance(report, dict) or report.get("version") != 1:
            raise ValueError("Provide a version 1 catalog report.")
        counts = report.get("counts", {})
        inventory = report.get("inventory", {})
        if not isinstance(counts, dict) or not isinstance(inventory, dict):
            raise ValueError("The comparison report contains invalid inventory.")
        values = {}
        for field in ("curated", "direct", "fallback", "instructions_only", "broken_direct"):
            if field in counts:
                values[("counts", field, "")] = counts[field]
        for group in ("goals", "equipment"):
            entries = inventory.get(group, {})
            if not isinstance(entries, dict):
                raise ValueError("The comparison report contains invalid inventory.")
            for label, levels in entries.items():
                if not isinstance(label, str) or not isinstance(levels, dict):
                    raise ValueError("The comparison report contains invalid inventory.")
                for level in VALID_LEVELS:
                    if level in levels:
                        values[(group, label, level)] = levels[level]
        if any(type(value) is not int or value < 0 for value in values.values()):
            raise ValueError("Inventory counts must be nonnegative integers.")
        return values

    old, new = collect(previous), collect(current)
    changes = []
    for group, label, level in sorted(old.keys() | new.keys()):
        key = (group, label, level)
        first, second = old.get(key, 0), new.get(key, 0)
        if first != second:
            changes.append(dict(group=group, label=label, level=level or None,
                                before=first, after=second, delta=second-first))
    return changes


def compare_findings(previous: dict, current: dict) -> dict:
    """Compare finding identities so a revised message is not a new issue."""
    def index(report):
        if not isinstance(report, dict) or report.get("version") != 1 or not isinstance(report.get("findings"), list):
            raise ValueError("Provide a version 1 catalog report.")
        try:
            return {(row["severity"], row["code"], row["subject"]): row for row in report["findings"]}
        except (KeyError, TypeError) as error:
            raise ValueError("The comparison report contains invalid findings.") from error
    old, new = index(previous), index(current)
    return dict(added=[new[key] for key in sorted(new.keys() - old.keys())],
                resolved=[old[key] for key in sorted(old.keys() - new.keys())])


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", type=Path, metavar="REPORT", help="Compare with a previously saved JSON report.")
    parser.add_argument("--fail-on", choices=("error", "warning"), help="Return a failing status for the specified severity.")
    options = parser.parse_args(argv)
    report = catalog_report()
    if options.compare:
        try:
            previous = json.loads(options.compare.read_text(encoding="utf-8-sig"))
            report["changes"] = compare_findings(previous, report)
            report["inventory_changes"] = compare_inventory(previous, report)
        except (OSError, ValueError) as error:
            parser.error(f"Could not compare catalog reports: {error}")
    print(json.dumps(report, ensure_ascii=True, indent=2))
    if options.fail_on:
        return int(bool(report["counts"]["errors"] or
                        (options.fail_on == "warning" and report["counts"]["warnings"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
