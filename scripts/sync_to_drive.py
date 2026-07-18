"""
sync_to_drive.py - Upload 01_raw/ len Google Drive
===================================================

Su dung rclone de dong bo thu muc 01_raw/ len Google Drive
truoc khi chay Demucs tren Colab.

Yeu cau:c
  - Cai dat rclone: https://rclone.org/install/
  - Cau hinh rclone voi Google Drive:
      rclone config
      -> New remote -> drive -> Google Drive
      -> Dat ten remote la "gdrive"

Usage:
  python scripts/sync_to_drive.py                    # Upload 01_raw/
  python scripts/sync_to_drive.py --dry-run           # Xem truoc, khong upload
  python scripts/sync_to_drive.py --remote mygdrive   # Dung remote ten khac
"""

import argparse
import subprocess
import sys
from pathlib import Path

# Import helper tim rclone
sys.path.insert(0, str(Path(__file__).resolve().parent))
from find_rclone import get_rclone_or_exit

# ── Duong dan ────────────────────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "01_raw"

# Duong dan tuong ung tren Google Drive
DRIVE_DATASET_PATH = "youtube_audio_dataset/data/01_raw"


def check_rclone():
    """Tim va kiem tra rclone."""
    global RCLONE
    RCLONE = get_rclone_or_exit()
    return True


def check_remote(remote_name: str):
    """Kiem tra remote da cau hinh chua."""
    result = subprocess.run(
        [RCLONE, "listremotes"],
        capture_output=True, text=True
    )
    remotes = [r.strip().rstrip(":") for r in result.stdout.strip().split("\n")]
    if remote_name not in remotes:
        print(f"[error] Remote '{remote_name}' chua duoc cau hinh!")
        print(f"  Cac remote hien co: {remotes}")
        print(f"  Chay: rclone config")
        return False
    print(f"[sync] Remote: {remote_name}")
    return True


def sync_to_drive(remote_name: str, dry_run: bool = False):
    """Upload 01_raw/ len Google Drive."""
    if not RAW_DIR.exists():
        print(f"[error] Thu muc khong ton tai: {RAW_DIR}")
        sys.exit(1)

    wav_count = len(list(RAW_DIR.glob("*.wav")))
    print(f"[sync] Thu muc local: {RAW_DIR}")
    print(f"[sync] So file WAV: {wav_count}")
    print(f"[sync] Dich: {remote_name}:{DRIVE_DATASET_PATH}")

    if wav_count == 0:
        print("[error] Khong co file WAV nao de upload!")
        sys.exit(1)

    cmd = [
        RCLONE, "copy",
        str(RAW_DIR),
        f"{remote_name}:{DRIVE_DATASET_PATH}",
        "--progress",
        "--transfers", "4",        # 4 file song song
        "--checkers", "8",
        "--drive-chunk-size", "64M",  # Upload chunk lon hon cho nhanh
        "--filter", "+ *.wav",     # Chi upload file .wav
        "--filter", "- *",         # Bo qua moi thu khac
    ]

    if dry_run:
        cmd.append("--dry-run")
        print("\n[dry-run] Chi xem truoc, khong upload that:\n")

    print(f"\n{'='*60}")
    print("[sync] Bat dau upload...")
    print(f"{'='*60}\n")

    try:
        subprocess.run(cmd, check=True)
        if not dry_run:
            print(f"\n[sync] HOAN TAT upload {wav_count} file len Drive!")
            print(f"  Drive path: {remote_name}:{DRIVE_DATASET_PATH}")
            print("\nBuoc tiep: Mo demucs_colab.ipynb tren Google Colab de chay Demucs.")
        else:
            print("\n[dry-run] Ket thuc xem truoc. Bo --dry-run de upload that.")
    except subprocess.CalledProcessError as e:
        print(f"\n[error] Upload that bai: {e}")
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        description="Upload 01_raw/ len Google Drive bang rclone"
    )
    parser.add_argument(
        "--remote", type=str, default="gdrive",
        help="Ten remote rclone (mac dinh: gdrive)"
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Xem truoc cac file se upload, khong upload that"
    )

    args = parser.parse_args()

    if not check_rclone():
        sys.exit(1)
    if not check_remote(args.remote):
        sys.exit(1)

    sync_to_drive(remote_name=args.remote, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
