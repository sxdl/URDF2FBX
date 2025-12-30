#!/usr/bin/env python3
"""Batch convert selected URDFs to FBX using this repo's `urdf2fbx.py`.

This script is intentionally simple and robust:
- Select files by explicit names and/or glob patterns
- Export FBX next to the URDF with the same base name
- Runs conversions sequentially (Blender/bpy is not friendly to parallelism)

Example:
  ./.venv/bin/python batch_urdf2fbx.py \
    --urdf-dir ./g1_description \
    --pattern 'g1_29dof_with_hand.urdf' \
    --pattern 'g1_29dof_lock_waist*.urdf' \
    --scale-unit 0.01 \
    --rename-materials \
    --merge-duplicate-materials
"""

from __future__ import annotations

import argparse
import glob
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List


@dataclass
class Job:
    urdf_path: Path
    fbx_path: Path


def iter_urdfs(urdf_dir: Path, patterns: Iterable[str]) -> List[Path]:
    urdfs: List[Path] = []
    for pat in patterns:
        for p in glob.glob(str(urdf_dir / pat)):
            path = Path(p)
            if path.is_file() and path.suffix.lower() == ".urdf":
                urdfs.append(path)

    # Stable + de-dupe
    deduped = sorted({p.resolve() for p in urdfs})
    return deduped


def build_jobs(urdf_paths: List[Path]) -> List[Job]:
    jobs: List[Job] = []
    for urdf in urdf_paths:
        jobs.append(Job(urdf_path=urdf, fbx_path=urdf.with_suffix(".fbx")))
    return jobs


def run_one(
    python_exe: Path,
    repo_root: Path,
    job: Job,
    scale_unit: float,
    rename_materials: bool,
    merge_duplicate_materials: bool,
    should_check_material_name: bool,
    apply_weld: bool,
    unique_name: bool,
    dry_run: bool,
) -> int:
    cmd = [
        str(python_exe),
        str(repo_root / "urdf2fbx.py"),
        "--urdf",
        str(job.urdf_path),
        "--fbx",
        str(job.fbx_path),
        "--scale_unit",
        str(scale_unit),
    ]

    if rename_materials:
        cmd.append("--rename_materials")
    if merge_duplicate_materials:
        cmd.append("--merge_duplicate_materials")
    if should_check_material_name:
        cmd.append("--should_check_material_name")
    if apply_weld:
        cmd.append("--apply_weld")
    if unique_name:
        cmd.append("--unique_name")

    if dry_run:
        print("[dry-run]", " ".join(cmd))
        return 0

    print(f"[run] {job.urdf_path.name} -> {job.fbx_path.name}")
    proc = subprocess.run(cmd, cwd=str(repo_root))
    return proc.returncode


def main() -> int:
    repo_root = Path(__file__).resolve().parent

    parser = argparse.ArgumentParser(description="Batch URDF -> FBX")
    parser.add_argument(
        "--urdf-dir",
        type=str,
        default="./g1_description",
        help="Directory holding URDF files",
    )
    parser.add_argument(
        "--pattern",
        action="append",
        default=[],
        help="Glob pattern(s) relative to --urdf-dir (repeatable)",
    )
    parser.add_argument(
        "--python",
        type=str,
        default=str(repo_root / ".venv" / "bin" / "python"),
        help="Python executable to run conversions (default: .venv/bin/python)",
    )

    # forward options
    parser.add_argument("--scale-unit", type=float, default=0.01)
    parser.add_argument("--rename-materials", action="store_true")
    parser.add_argument("--merge-duplicate-materials", action="store_true")
    parser.add_argument("--should-check-material-name", action="store_true")
    parser.add_argument("--apply-weld", action="store_true")
    parser.add_argument("--unique-name", action="store_true")

    parser.add_argument("--dry-run", action="store_true")

    args = parser.parse_args()

    urdf_dir = (repo_root / args.urdf_dir).resolve()
    if not urdf_dir.exists():
        raise SystemExit(f"URDF dir not found: {urdf_dir}")

    patterns: List[str] = args.pattern
    if not patterns:
        # sensible defaults for the ask
        patterns = ["g1_29dof_with_hand.urdf", "g1_29dof_lock_waist*.urdf"]

    urdf_paths = iter_urdfs(urdf_dir, patterns)
    if not urdf_paths:
        print("No URDF files matched patterns:")
        for p in patterns:
            print("  -", p)
        return 2

    jobs = build_jobs(urdf_paths)

    python_exe = Path(args.python).resolve()
    if not python_exe.exists():
        raise SystemExit(f"Python executable not found: {python_exe}")

    failures: List[Job] = []
    for job in jobs:
        rc = run_one(
            python_exe=python_exe,
            repo_root=repo_root,
            job=job,
            scale_unit=args.scale_unit,
            rename_materials=args.rename_materials,
            merge_duplicate_materials=args.merge_duplicate_materials,
            should_check_material_name=args.should_check_material_name,
            apply_weld=args.apply_weld,
            unique_name=args.unique_name,
            dry_run=args.dry_run,
        )
        if rc != 0:
            failures.append(job)

    print("\nSummary")
    print("- total:", len(jobs))
    print("- ok:", len(jobs) - len(failures))
    print("- failed:", len(failures))
    for j in failures:
        print("  -", j.urdf_path.name)

    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
