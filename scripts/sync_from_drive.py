"""
sync_from_drive.py - Tai ket qua 02_separated/ tu Google Drive ve may local
=============================================================================

Chay sau khi Colab da xu ly xong Demucs.
Download 02_separated/ tu Drive ve may local.

Yeu cau:
  - rclone da cai dat va cau hinh (xem sync_to_drive.py)

Usage:
  python scripts/sync_from_drive.py                     # Download ket qua
  python scripts/sync_from_drive.py --dry-run            # Xem truoc
  python scripts/sync_from_drive.py --remote mygdrive    # Dung remote ten khac
"""

import argparse
import subprocess
import sys
import wave
from pathlib import Path

# Import helper tim rclone
sys.path.insert(0, str(Path(__file__).resolve().parent))
from find_rclone import get_rclone_or_exit

# ── Duong dan ────────────────────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).resolve().parent.parent
SEPARATED_DIR = PROJECT_ROOT / "data" / "02_separated"

# Duong dan tuong ung tren Google Drive
DRIVE_SEPARATED_PATH = "youtube_audio_dataset/data/02_separated"


def check_rclone():
    """Tim va kiem tra rclone."""
    global RCLONE
    RCLONE = get_rclone_or_exit()
    return True


def check_remote(remote_name: str):
    """Kiem tra remote da cau hinh chua."""
    result = subprocess.run(
        [RCLONE, "listremotes"],
        capture_output=True, text=True, encoding="utf-8"
    )
    remotes = [r.strip().rstrip(":") for r in result.stdout.strip().split("\n")]
    if remote_name not in remotes:
        print(f"[error] Remote '{remote_name}' chua duoc cau hinh!")
        print(f"  Chay: rclone config")
        return False
    print(f"[sync] Remote: {remote_name}")
    return True


def sync_from_drive(remote_name: str, dry_run: bool = False):
    """Download 02_separated/ tu Drive ve local."""
    SEPARATED_DIR.mkdir(parents=True, exist_ok=True)

    # Kiem tra so file tren Drive
    list_cmd = [
        RCLONE, "ls",
        f"{remote_name}:{DRIVE_SEPARATED_PATH}",
        "--include", "*.wav",
    ]
    result = subprocess.run(list_cmd, capture_output=True, text=True, encoding="utf-8")
    drive_files = [
        line.strip() for line in result.stdout.strip().split("\n")
        if line.strip()
    ]

    print(f"[sync] File tren Drive: {len(drive_files)}")
    print(f"[sync] Thu muc local: {SEPARATED_DIR.relative_to(PROJECT_ROOT)}")

    if not drive_files:
        print("[error] Khong co file WAV nao tren Drive!")
        print("  Hay chay Demucs tren Colab truoc.")
        sys.exit(1)

    cmd = [
        RCLONE, "copy",
        f"{remote_name}:{DRIVE_SEPARATED_PATH}",
        str(SEPARATED_DIR),
        "--progress",
        "--transfers", "4",
        "--checkers", "8",
        "--filter", "+ *.wav",
        "--filter", "- *",
    ]

    if dry_run:
        cmd.append("--dry-run")
        print("\n[dry-run] Chi xem truoc:\n")

    print(f"\n{'='*60}")
    print("[sync] Bat dau download...")
    print(f"{'='*60}\n")

    try:
        subprocess.run(cmd, check=True)

        if not dry_run:
            # Thong ke ket qua
            local_files = sorted(SEPARATED_DIR.glob("*.wav"))
            total_seconds = 0
            for f in local_files:
                try:
                    with wave.open(str(f), 'rb') as w:
                        total_seconds += w.getnframes() / w.getframerate()
                except Exception:
                    pass

            h = int(total_seconds // 3600)
            m = int((total_seconds % 3600) // 60)
            s = int(total_seconds % 60)

            print(f"\n{'='*60}")
            print(f"[sync] HOAN TAT!")
            print(f"  So file: {len(local_files)}")
            print(f"  Tong thoi gian audio: {h}h {m}m {s}s")
            print(f"  Thu muc: {SEPARATED_DIR.relative_to(PROJECT_ROOT)}")
            print(f"\nBuoc tiep: python scripts/3_transcribe.py")
            print(f"{'='*60}")
        else:
            print("\n[dry-run] Bo --dry-run de download that.")

    except subprocess.CalledProcessError as e:
        print(f"\n[error] Download that bai: {e}")
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        description="Download 02_separated/ tu Google Drive ve may local"
    )
    parser.add_argument(
        "--remote", type=str, default="gdrive",
        help="Ten remote rclone (mac dinh: gdrive)"
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Xem truoc, khong download that"
    )

    args = parser.parse_args()

    if not check_rclone():
        sys.exit(1)
    if not check_remote(args.remote):
        sys.exit(1)

    sync_from_drive(remote_name=args.remote, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
