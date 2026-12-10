#!/usr/bin/env python3
"""Load GrappleMap into the vault as GrapplePose and GrappleMove nodes.

GrappleMap (Eelis van der Weegen) is public domain. This importer keeps
names, tags, and the pose-to-pose links. It does not copy the book and
video citations that sit on each record.

Joint frames stay in sources/GrappleMap.txt. A transition is linked to the
positions it starts and ends on, including GrappleMap's rotated, mirrored,
and player-swapped matches.

    python3 import_grapplemap.py [path/to/GrappleMap.txt]
"""

from __future__ import annotations

import json
import math
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VAULT = ROOT / "vault"
SOURCE = ROOT / "sources" / "GrappleMap.txt"

# players.hpp JOINTS order. Core is 20, Head is 22.
CORE = 20
HEAD = 22
LIMB_PAIRS = (
    (0, 1),
    (2, 3),
    (4, 5),
    (6, 7),
    (8, 9),
    (10, 11),
    (12, 13),
    (14, 15),
    (16, 17),
    (18, 19),
)
ALIGN = {
    "side_control": "side-control",
    "mount": "mount",
    "back": "back-control",
    "turtle": "turtle",
    "north_south": "north-south",
    "closed_guard": "closed-guard",
    "full_guard": "closed-guard",
    "half_guard": "half-guard",
    "open_guard": "open-guard",
    "butterfly": "butterfly-guard",
    "standing": "standing",
    "knee_on_belly": "knee-on-belly",
    "scarf_hold": "scarf-hold",
    "combat_base": "combat-base",
    "quarter_guard": "quarter-guard",
    "footsies": "footsies",
    "rubber_guard": "rubber-guard",
    "deep_half": "deep-half",
    "three_quarter_mount": "three-quarter-mount",
    "three_quarter_guard": "three-quarter-mount",
    "dogfight": "dogfight",
}
FAMILY_ORDER = (
    "three_quarter_mount",
    "three_quarter_guard",
    "quarter_guard",
    "deep_half",
    "dogfight",
    "rubber_guard",
    "combat_base",
    "footsies",
    "standing",
    "side_control",
    "mount",
    "back",
    "turtle",
    "north_south",
    "closed_guard",
    "full_guard",
    "half_guard",
    "open_guard",
    "butterfly",
    "knee_on_belly",
)


def b62(char: str) -> int:
    if "a" <= char <= "z":
        return ord(char) - 97
    if "A" <= char <= "Z":
        return ord(char) - 65 + 26
    if "0" <= char <= "9":
        return ord(char) - 48 + 52
    raise ValueError(f"not a base62 digit: {char!r}")


def decode(frame: tuple[str, str, str, str]) -> tuple[tuple[tuple[float, float, float], ...], tuple[tuple[float, float, float], ...]]:
    digits: list[int] = []
    for line in frame:
        for char in line:
            if char.isspace():
                continue
            digits.append(b62(char))
    coords: list[tuple[float, float, float]] = []
    index = 0
    for _joint in range(46):
        x = (digits[index] * 62 + digits[index + 1]) / 1000 - 2
        y = (digits[index + 2] * 62 + digits[index + 3]) / 1000
        z = (digits[index + 4] * 62 + digits[index + 5]) / 1000 - 2
        coords.append((x, y, z))
        index += 6
    return (tuple(coords[:23]), tuple(coords[23:]))


def yrot(angle: float, point: tuple[float, float, float]) -> tuple[float, float, float]:
    x, y, z = point
    c, s = math.cos(angle), math.sin(angle)
    return (c * x + s * z, y, -s * x + c * z)


def add(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def sub(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def dist2(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    d = sub(a, b)
    return d[0] * d[0] + d[1] * d[1] + d[2] * d[2]


def heading_angle(pos) -> float:
    a = pos[0][HEAD]
    b = pos[1][HEAD]
    return math.atan2(b[0] - a[0], b[2] - a[2])


def h2h(pos) -> float:
    return dist2(pos[0][HEAD], pos[1][HEAD])


def mirror_player(joints):
    flipped = [(-x, y, z) for x, y, z in joints]
    for left, right in LIMB_PAIRS:
        flipped[left], flipped[right] = flipped[right], flipped[left]
    return tuple(flipped)


def mirror_pos(pos):
    return (mirror_player(pos[0]), mirror_player(pos[1]))


def swap_players(pos):
    return (pos[1], pos[0])


def apply_reo(pos, angle: float, offset: tuple[float, float, float]):
    return tuple(tuple(add(yrot(angle, joint), offset) for joint in player) for player in pos)


def basically_same(a, b) -> bool:
    for player in (0, 1):
        for joint in range(23):
            if dist2(a[player][joint], b[player][joint]) > 0.0016:
                return False
    return True


def same_pose(stored, candidate) -> bool:
    """GrappleMap is_reoriented: yaw, translation, mirror, player swap."""
    if abs(h2h(stored) - h2h(candidate)) > 0.05:
        return False
    for swapped in (candidate, swap_players(candidate)):
        for posed in (swapped, mirror_pos(swapped)):
            angle = heading_angle(posed) - heading_angle(stored)
            offset = sub(posed[0][HEAD], yrot(angle, stored[0][HEAD]))
            if basically_same(apply_reo(stored, angle, offset), posed):
                return True
    return False


def parse_blocks(text: str) -> list[tuple[list[str], list[tuple[str, str, str, str]]]]:
    lines = text.splitlines()
    blocks: list[tuple[list[str], list[tuple[str, str, str, str]]]] = []
    desc: list[str] = []
    frames: list[tuple[str, str, str, str]] = []
    index = 0
    while index < len(lines):
        line = lines[index]
        if line.startswith("    "):
            frames.append(tuple(lines[index : index + 4]))  # type: ignore[arg-type]
            index += 4
        else:
            if frames:
                blocks.append((desc, frames))
                desc = []
                frames = []
            desc.append(line)
            index += 1
    if frames:
        blocks.append((desc, frames))
    return blocks


def title_of(desc: list[str]) -> str:
    name_lines = []
    for line in desc:
        if line.startswith(("tags:", "properties:", "ref:", "todo:")):
            continue
        name_lines.append(line.replace("\\n", " "))
    return re.sub(r"\s+", " ", " ".join(name_lines)).strip() or "untitled"


def tags_of(desc: list[str]) -> list[str]:
    for line in desc:
        if line.startswith("tags:"):
            return line[5:].split()
    return []


def props_of(desc: list[str]) -> set[str]:
    words: set[str] = set()
    for line in desc:
        if line.startswith("properties:"):
            words.update(line.split()[1:])
    return words


def slug(title: str, used: set[str]) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:48] or "pose"
    key = f"gm-{base}"
    n = 2
    while key in used:
        key = f"gm-{base}-{n}"
        n += 1
    used.add(key)
    return key


def yaml_quote(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def write_node(folder: Path, key: str, front: str, body: str) -> None:
    path = folder / f"{key}.md"
    path.write_text(f"---\n{front}---\n\n{body}\n", encoding="utf-8")


def main(argv: list[str]) -> int:
    src = Path(argv[1]) if len(argv) > 1 else Path("/tmp/GrappleMap.txt")
    if not src.is_file():
        print(f"missing {src}", file=sys.stderr)
        return 1
    SOURCE.parent.mkdir(parents=True, exist_ok=True)
    if src.resolve() != SOURCE.resolve():
        shutil.copyfile(src, SOURCE)

    blocks = parse_blocks(SOURCE.read_text(encoding="utf-8"))
    positions = [b for b in blocks if len(b[1]) == 1]
    moves = [b for b in blocks if len(b[1]) > 1]

    pose_dir = VAULT / "GrapplePose"
    move_dir = VAULT / "GrappleMove"
    if pose_dir.exists():
        shutil.rmtree(pose_dir)
    if move_dir.exists():
        shutil.rmtree(move_dir)
    pose_dir.mkdir()
    move_dir.mkdir()

    used: set[str] = set()
    decoded_positions = []
    buckets: dict[int, list[int]] = {}
    for desc, frames in positions:
        posed = decode(frames[0])
        decoded_positions.append((desc, frames[0], posed))
        bucket = round(h2h(posed) / 0.05)
        buckets.setdefault(bucket, []).append(len(decoded_positions) - 1)

    pose_keys: list[str] = []
    for desc, _frame, posed in decoded_positions:
        title = title_of(desc)
        key = slug(title, used)
        pose_keys.append(key)
        tags = tags_of(desc)
        family = next((tag for tag in FAMILY_ORDER if tag in tags), "other")
        aligns = []
        seen_pos: set[str] = set()
        for tag in tags:
            target = ALIGN.get(tag)
            if target and target not in seen_pos:
                seen_pos.add(target)
                aligns.append(f'  - "[[Position/{target}]]"')
        align_block = "ALIGNS_WITH:\n" + "\n".join(aligns) + "\n" if aligns else ""
        front = (
            f"type: GrapplePose\n"
            f"title: {yaml_quote(title)}\n"
            f"key: {key}\n"
            f"family: {family}\n"
            f"tags: {yaml_quote(' '.join(tags))}\n"
            f"source: grapplemap\n"
            f"{align_block}"
        )
        write_node(
            pose_dir,
            key,
            front,
            "Public-domain GrappleMap pose. Joint frames are in sources/GrappleMap.txt.",
        )

    def match_index(posed) -> int | None:
        bucket = round(h2h(posed) / 0.05)
        found = None
        for near in (bucket - 1, bucket, bucket + 1):
            for index in buckets.get(near, ()):
                if same_pose(decoded_positions[index][2], posed):
                    if found is not None and found != index:
                        return found
                    found = index
        return found

    linked = 0
    unlinked = 0
    for desc, frames in moves:
        start = match_index(decode(frames[0]))
        end = match_index(decode(frames[-1]))
        title = title_of(desc)
        key = slug(title, used)
        tags = tags_of(desc)
        props = props_of(desc)
        role = "top" if "top" in props else "bottom" if "bottom" in props else ""
        links = ""
        if start is not None:
            links += f'FROM_POSE:\n  - "[[GrapplePose/{pose_keys[start]}]]"\n'
        if end is not None:
            links += f'TO_POSE:\n  - "[[GrapplePose/{pose_keys[end]}]]"\n'
        if start is not None and end is not None:
            linked += 1
        else:
            unlinked += 1
        front = (
            f"type: GrappleMove\n"
            f"title: {yaml_quote(title)}\n"
            f"key: {key}\n"
            f"tags: {yaml_quote(' '.join(tags))}\n"
            f"frames: {len(frames)}\n"
            f"bidirectional: {'true' if 'bidirectional' in props else 'false'}\n"
            f"role: {yaml_quote(role)}\n"
            f"source: grapplemap\n"
            f"{links}"
        )
        write_node(
            move_dir,
            key,
            front,
            "Public-domain GrappleMap transition. Joint frames are in sources/GrappleMap.txt.",
        )

    print(
        f"imported {len(positions)} poses, {len(moves)} moves, "
        f"{linked} linked, {unlinked} with a missing end"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
