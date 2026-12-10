#!/usr/bin/env python3
"""Ingest real martial-arts optical MoCap dataset metadata into Combat Flow.

Datasets:
  1. Szczesna, Blaszczyszyn & Pawlyta (2021), Nature Scientific Data
     DOI: 10.1038/s41597-021-00801-5
     Figshare collection: 10.6084/m9.figshare.c.4981073
     Sample athlete B0367 archive: 10.6084/m9.figshare.12925757.v1 (26 C3D files)
  2. Zhang et al. (2017), Image and Vision Computing 61:22-39 (MADS dataset)
     DOI: 10.1016/j.imavis.2017.02.002
     URL: https://visal.cs.cityu.edu.hk/projects/mads/

Usage:
  python3 ingest_mocap.py                  # build extracted/mocap_manifest.json from cached Figshare index
  python3 ingest_mocap.py --refresh        # re-read B0367.zip central directory over HTTP Range (~3 KB)
  python3 ingest_mocap.py --emit-burns DIR # emit 26 per-trial RepBurn markdown files into DIR
"""

from __future__ import annotations

import argparse
import json
import re
import struct
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EXTRACTED = ROOT / "extracted"
B0367_CACHE = EXTRACTED / "b0367_files.json"
MANIFEST_OUT = EXTRACTED / "mocap_manifest.json"

FIGSHARE_B0367_URL = "https://ndownloader.figshare.com/files/24601574"

# Exact technique & condition codes from Nature Scientific Data (10.1038/s41597-021-00801-5), Data Records.
KYOKUSHIN_TECHNIQUES = {
    "S01": ("gyaku-zuki", "Gyaku-Zuki"),
    "S02": ("mae-geri", "Mae-Geri"),
    "S03": ("mawashi-geri", "Mawashi-Geri gedan"),
    "S04": ("mawashi-geri", "Mawashi-Geri jodan"),
    "S05": ("ushiro-mawashi-geri", "Ushiro-Mawashi-Geri"),
}

KYOKUSHIN_CONDITIONS = {
    "E01": "air",
    "E02": "shield",
    "E03": "attacker",
    "E04": "defender",
}

C3D_RE = re.compile(
    r"(?P<date>\d{4}-\d{2}-\d{2})-(?P<subject>[A-Z]\d+)-(?P<tech>S\d{2})-(?P<cond>E\d{2})-(?P<trial>T\d{2})\.c3d$"
)


def fetch_b0367_central_directory() -> list[dict]:
    """Read the ZIP central directory of B0367.zip via HTTP Range requests."""
    req = urllib.request.Request(FIGSHARE_B0367_URL, method="HEAD")
    with urllib.request.urlopen(req, timeout=20) as resp:
        size = int(resp.headers["Content-Length"])
        final_url = resp.geturl()

    tail = min(size, 131072)
    req_tail = urllib.request.Request(
        final_url, headers={"Range": f"bytes={size - tail}-{size - 1}"}
    )
    with urllib.request.urlopen(req_tail, timeout=20) as r_tail:
        buf = r_tail.read()

    eocd = buf.rfind(b"PK\x05\x06")
    if eocd == -1:
        raise RuntimeError("ZIP end-of-central-directory signature not found")
    cd_size, cd_offset = struct.unpack_from("<II", buf, eocd + 12)

    req_cd = urllib.request.Request(
        final_url, headers={"Range": f"bytes={cd_offset}-{cd_offset + cd_size - 1}"}
    )
    with urllib.request.urlopen(req_cd, timeout=20) as r_cd:
        cd = r_cd.read()

    pos = 0
    entries: list[dict] = []
    while pos < len(cd):
        if cd[pos : pos + 4] != b"PK\x01\x02":
            break
        _, uncomp_size, name_len, extra_len, comment_len = struct.unpack_from(
            "<IIHHH", cd, pos + 20
        )
        name = cd[pos + 46 : pos + 46 + name_len].decode("utf-8", errors="replace")
        entries.append({"name": name, "size": uncomp_size})
        pos += 46 + name_len + extra_len + comment_len
    return entries


def build_manifest(entries: list[dict]) -> dict:
    trials: list[dict] = []
    by_movement: dict[str, dict] = {}
    for entry in entries:
        name = entry["name"]
        m = C3D_RE.search(name)
        if not m:
            continue
        tech_code = m.group("tech")
        cond_code = m.group("cond")
        move_key, tech_label = KYOKUSHIN_TECHNIQUES[tech_code]
        cond_label = KYOKUSHIN_CONDITIONS[cond_code]
        trial = {
            "file": name,
            "bytes": entry["size"],
            "date": m.group("date"),
            "subject": m.group("subject"),
            "technique_code": tech_code,
            "technique_label": tech_label,
            "movement_key": move_key,
            "condition_code": cond_code,
            "condition": cond_label,
            "trial": m.group("trial"),
        }
        trials.append(trial)
        bucket = by_movement.setdefault(
            move_key,
            {"movement_key": move_key, "codes": set(), "conditions": set(), "c3d_files": 0, "total_bytes": 0},
        )
        bucket["codes"].add(f"{tech_code} ({tech_label})")
        bucket["conditions"].add(cond_label)
        bucket["c3d_files"] += 1
        bucket["total_bytes"] += entry["size"]

    kyokushin_summary = []
    for k in sorted(by_movement):
        b = by_movement[k]
        kyokushin_summary.append(
            {
                "movement_key": b["movement_key"],
                "codes": sorted(b["codes"]),
                "conditions": sorted(b["conditions"]),
                "b0367_c3d_files": b["c3d_files"],
                "b0367_bytes": b["total_bytes"],
            }
        )

    return {
        "datasets": [
            {
                "game_key": "kyokushin-mocap-2021",
                "title": "Kyokushin Karate 3D MoCap Dataset (250 Hz)",
                "doi": "10.1038/s41597-021-00801-5",
                "source_url": "https://doi.org/10.1038/s41597-021-00801-5",
                "figshare_collection": "10.6084/m9.figshare.c.4981073",
                "sample_archive_doi": "10.6084/m9.figshare.12925757.v1",
                "sample_rate_hz": 250,
                "markers": 39,
                "athletes": 37,
                "total_c3d_files": 1411,
                "total_strikes": 3229,
                "b0367_indexed_c3d_files": len(trials),
                "by_movement": kyokushin_summary,
                "b0367_trials": trials,
            },
            {
                "game_key": "mads-mocap-2017",
                "title": "MADS Multi-View 3D Pose Dataset (60 Hz)",
                "doi": "10.1016/j.imavis.2017.02.002",
                "source_url": "https://doi.org/10.1016/j.imavis.2017.02.002",
                "project_url": "https://visal.cs.cityu.edu.hk/projects/mads/",
                "mocap_fps": 60,
                "multiview_rgb_fps": 15,
                "stereo_depth_fps": [10, 20],
                "total_frames_approx": 53000,
                "martial_arts_categories": [
                    {
                        "art_key": "tai-chi",
                        "sequences": 6,
                        "movements": ["tui-shou", "peng-ward-off"],
                    },
                    {
                        "art_key": "karate",
                        "sequences": 6,
                        "movements": ["gyaku-zuki", "mae-geri"],
                    },
                ],
            },
        ]
    }


def emit_burns(manifest: dict, out_dir: Path) -> int:
    out_dir.mkdir(parents=True, exist_ok=True)
    trials = manifest["datasets"][0]["b0367_trials"]
    for t in trials:
        slug = f"mocap-{t['subject'].lower()}-{t['technique_code'].lower()}-{t['condition_code'].lower()}-{t['trial'].lower()}"
        md = (
            "---\n"
            "type: RepBurn\n"
            f'title: "MoCap {t["subject"]} {t["technique_label"]} ({t["condition"]}, {t["trial"]})"\n'
            f"key: {slug}\n"
            "OF_MOVEMENT:\n"
            f'  - "[[Movement/{t["movement_key"]}]]"\n'
            "VIA_POSITION:\n"
            '  - "[[Position/standing]]"\n'
            "---\n\n"
            f"Vicon 250 Hz C3D recording `{t['file']}` ({t['bytes']:,} bytes), "
            f"condition `{t['condition']}` (`{t['condition_code']}`), trial `{t['trial']}`. "
            "Source: https://doi.org/10.1038/s41597-021-00801-5 "
            "(Figshare athlete B0367: https://doi.org/10.6084/m9.figshare.12925757.v1).\n"
        )
        (out_dir / f"{slug}.md").write_text(md, encoding="utf-8")
    return len(trials)


def main() -> int:
    parser = argparse.ArgumentParser(description="Ingest MoCap dataset metadata for Combat Flow.")
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="Re-fetch B0367.zip central directory from Figshare via HTTP Range.",
    )
    parser.add_argument(
        "--emit-burns",
        type=Path,
        default=None,
        help="Emit per-trial RepBurn markdown files for all 26 B0367 C3D recordings into this directory.",
    )
    args = parser.parse_args()

    if args.refresh or not B0367_CACHE.is_file():
        entries = fetch_b0367_central_directory()
        B0367_CACHE.write_text(json.dumps(entries, indent=2) + "\n", encoding="utf-8")
    else:
        entries = json.loads(B0367_CACHE.read_text(encoding="utf-8"))

    manifest = build_manifest(entries)
    MANIFEST_OUT.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    n_trials = manifest["datasets"][0]["b0367_indexed_c3d_files"]
    print(f"wrote {MANIFEST_OUT} ({n_trials} B0367 C3D trials + MADS Tai-chi/Karate metadata)")

    if args.emit_burns is not None:
        emitted = emit_burns(manifest, args.emit_burns)
        print(f"emitted {emitted} MoCap RepBurn markdown files into {args.emit_burns}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
