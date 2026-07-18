"""
1_download.py - Tải audio từ YouTube bằng yt-dlp
==================================================

Hỗ trợ:
  - 1 URL video đơn lẻ
  - Danh sách URL từ file .txt (mỗi dòng 1 URL)
  - 1 URL playlist YouTube

Output: file .wav (mono, 22050Hz, 16-bit PCM) vào data/01_raw/

Usage:
  python scripts/1_download.py --url "https://www.youtube.com/watch?v=VIDEO_ID"
  python scripts/1_download.py --url-file urls.txt
  python scripts/1_download.py --playlist "https://www.youtube.com/watch?v=o5ksUDz9Avs&list=PLkBEFxxenj_gdv9rYOZZzO7BTTMdP_UXB"
  python scripts/1_download.py --import-existing
"""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path


# ── Đường dẫn ────────────────────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "01_raw"

# ── Cấu hình mặc định ───────────────────────────────────────────────────────
DEFAULT_SAMPLE_RATE = 22050  # 22050 hoặc 44100


def ensure_dirs():
    """Tạo thư mục output nếu chưa tồn tại."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)


def build_ytdlp_cmd(url: str, sample_rate: int) -> list:
    """Tạo lệnh yt-dlp để tải audio dạng WAV."""
    return [
        "yt-dlp",
        "--extract-audio",
        "--audio-format", "wav",
        # Chuyển đổi sang mono, sample rate chỉ định, 16-bit PCM
        "--postprocessor-args",
        f"ffmpeg:-ar {sample_rate} -ac 1 -sample_fmt s16",
        # Template tên file: giữ lại tên video + ID để tránh trùng
        "--output", str(RAW_DIR / "%(title)s [%(id)s].%(ext)s"),
        # Bỏ qua file đã tải
        "--no-overwrites",
        url,
    ]


def download_single(url: str, sample_rate: int = DEFAULT_SAMPLE_RATE):
    """Tải 1 video YouTube."""
    print(f"\n[download] URL: {url}")
    cmd = build_ytdlp_cmd(url, sample_rate)
    try:
        subprocess.run(cmd, check=True)
        print("[download] ✓ Thành công")
    except subprocess.CalledProcessError as e:
        print(f"[download] ✗ Lỗi: {e}")


def download_from_file(filepath: str, sample_rate: int = DEFAULT_SAMPLE_RATE):
    """Đọc danh sách URL từ file .txt, tải lần lượt."""
    path = Path(filepath)
    if not path.exists():
        print(f"[error] Không tìm thấy file: {filepath}")
        sys.exit(1)

    urls = [
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]

    if not urls:
        print("[error] File không chứa URL nào.")
        sys.exit(1)

    print(f"[download] Tìm thấy {len(urls)} URL trong {filepath}")
    for i, url in enumerate(urls, 1):
        print(f"\n{'='*60}")
        print(f"[{i}/{len(urls)}]")
        download_single(url, sample_rate)

    print(f"\n[done] ✓ Hoàn tất tải {len(urls)} video.")


def download_playlist(playlist_url: str, sample_rate: int = DEFAULT_SAMPLE_RATE):
    """Tải toàn bộ playlist YouTube."""
    print(f"[download] Playlist: {playlist_url}")
    cmd = build_ytdlp_cmd(playlist_url, sample_rate)
    cmd.append("--yes-playlist")
    try:
        subprocess.run(cmd, check=True)
        print("[download] ✓ Hoàn tất tải playlist")
    except subprocess.CalledProcessError as e:
        print(f"[download] ✗ Lỗi: {e}")


def import_existing(sample_rate: int = DEFAULT_SAMPLE_RATE):
    """
    Import các file .wav đã tải sẵn ở thư mục cha (New folder/) vào 01_raw/.
    Dùng khi bạn đã tải file trước đó mà chưa nằm đúng thư mục.
    """
    parent_dir = PROJECT_ROOT.parent
    wav_files = sorted(parent_dir.glob("*.wav"))

    if not wav_files:
        print(f"[import] Không tìm thấy file .wav nào trong: {parent_dir}")
        return

    print(f"[import] Tìm thấy {len(wav_files)} file .wav")
    copied = 0
    for i, src in enumerate(wav_files, 1):
        dst = RAW_DIR / src.name
        if dst.exists():
            print(f"  [{i}/{len(wav_files)}] Bỏ qua (đã tồn tại): {src.name[:60]}...")
            continue
        print(f"  [{i}/{len(wav_files)}] Copy: {src.name[:60]}...")
        shutil.copy2(src, dst)
        copied += 1

    print(f"[import] ✓ Đã copy {copied} file vào {RAW_DIR}")


# ── Entry point ──────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(
        description="Tải audio từ YouTube về dạng WAV (mono, 22050Hz, 16-bit)"
    )

    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--url", type=str, help="URL video YouTube đơn lẻ")
    source.add_argument("--url-file", type=str, help="File .txt chứa danh sách URL")
    source.add_argument("--playlist", type=str, help="URL playlist YouTube")
    source.add_argument(
        "--import-existing", action="store_true",
        help="Import file .wav đã có ở thư mục cha vào 01_raw/",
    )

    parser.add_argument(
        "--sample-rate", type=int, default=DEFAULT_SAMPLE_RATE,
        choices=[22050, 44100],
        help="Tần số lấy mẫu (mặc định: 22050Hz)",
    )

    args = parser.parse_args()
    ensure_dirs()

    if args.import_existing:
        import_existing(args.sample_rate)
    elif args.url:
        download_single(args.url, args.sample_rate)
    elif args.url_file:
        download_from_file(args.url_file, args.sample_rate)
    elif args.playlist:
        download_playlist(args.playlist, args.sample_rate)


if __name__ == "__main__":
    main()
