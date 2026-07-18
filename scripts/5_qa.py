
"""
5_qa.py - Hậu kiểm định chất lượng dataset (Quality Assurance)
================================================================

Bốc ngẫu nhiên 50-100 file trong wavs/, phát âm thanh và in text
tương ứng ra màn hình để bạn nghe/nhìn kiểm tra xem chúng có khớp nhau không.

Usage:
  python scripts/5_qa.py                     # Kiểm tra 50 mẫu ngẫu nhiên
  python scripts/5_qa.py --count 100         # Kiểm tra 100 mẫu
  python scripts/5_qa.py --sequential        # Kiểm tra lần lượt từ đầu (không ngẫu nhiên)
  python scripts/5_qa.py --auto              # Tự động phát, không cần nhấn Enter
"""

import argparse
import csv
import random
import sys
import io
import platform

# Force UTF-8 trên Windows để tránh UnicodeEncodeError
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8")
import subprocess
import time
from pathlib import Path

# ── Đường dẫn ────────────────────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).resolve().parent.parent
FINAL_DIR = PROJECT_ROOT / "data" / "04_final_dataset"
WAVS_DIR = FINAL_DIR / "wavs"
METADATA_PATH = FINAL_DIR / "metadata.csv"


def load_metadata() -> dict:
    """Đọc metadata.csv → dict {filename: text}."""
    if not METADATA_PATH.exists():
        print(f"[error] Không tìm thấy: {METADATA_PATH}")
        sys.exit(1)

    metadata = {}
    with open(METADATA_PATH, "r", encoding="utf-8") as f:
        reader = csv.reader(f, delimiter="|", quoting=csv.QUOTE_NONE, escapechar="\\")
        for row in reader:
            if len(row) >= 2:
                filename = row[0].strip()
                text = row[1].strip()
                metadata[filename] = text

    return metadata


def check_consistency(metadata: dict) -> bool:
    """
    Kiểm tra tính nhất quán giữa metadata.csv và thư mục wavs/.

    So khớp 2 chiều:
      - Mỗi dòng metadata phải có file .wav tương ứng.
      - Mỗi file .wav phải có 1 dòng metadata tương ứng.

    Trả về True nếu khớp hoàn toàn, False nếu có lệch (và in chi tiết).
    """
    meta_names = set(metadata.keys())
    wav_names = {p.stem for p in WAVS_DIR.glob("*.wav")}

    missing_wav = sorted(meta_names - wav_names)   # có metadata, thiếu wav
    orphan_wav = sorted(wav_names - meta_names)     # có wav, thiếu metadata

    print(f"\n{'='*60}")
    print(f"  KIỂM TRA TÍNH NHẤT QUÁN (metadata ↔ wavs)")
    print(f"{'='*60}")
    print(f"  Số dòng metadata : {len(meta_names)}")
    print(f"  Số file .wav     : {len(wav_names)}")

    if not missing_wav and not orphan_wav:
        print(f"  ✓ Khớp hoàn toàn — mỗi câu = 1 file WAV = 1 dòng metadata.")
        return True

    if missing_wav:
        print(f"\n  ✗ {len(missing_wav)} dòng metadata KHÔNG có file .wav:")
        for name in missing_wav[:20]:
            print(f"      - {name}")
        if len(missing_wav) > 20:
            print(f"      ... và {len(missing_wav) - 20} dòng khác")

    if orphan_wav:
        print(f"\n  ✗ {len(orphan_wav)} file .wav KHÔNG có dòng metadata:")
        for name in orphan_wav[:20]:
            print(f"      - {name}.wav")
        if len(orphan_wav) > 20:
            print(f"      ... và {len(orphan_wav) - 20} file khác")

    print()
    return False


def play_audio(wav_path: Path):
    """
    Phát file audio. Hỗ trợ Windows, macOS, Linux.
    """
    system = platform.system()

    try:
        if system == "Windows":
            # Dùng Windows Media Player command line
            # Hoặc dùng PowerShell
            subprocess.run(
                ["powershell", "-c",
                 f'(New-Object Media.SoundPlayer "{wav_path}").PlaySync()'],
                check=True, timeout=30,
            )
        elif system == "Darwin":  # macOS
            subprocess.run(["afplay", str(wav_path)], check=True, timeout=30)
        else:  # Linux
            # Thử aplay (ALSA), rồi paplay (PulseAudio)
            try:
                subprocess.run(["aplay", str(wav_path)], check=True, timeout=30)
            except FileNotFoundError:
                subprocess.run(["paplay", str(wav_path)], check=True, timeout=30)
    except subprocess.TimeoutExpired:
        print("  [timeout] Audio quá dài, bỏ qua.")
    except Exception as e:
        print(f"  [error] Không thể phát audio: {e}")
        print(f"  [info]  Hãy mở thủ công: {wav_path}")


def run_qa(count: int = 50, sequential: bool = False, auto: bool = False,
           check_only: bool = False):
    """
    Chạy hậu kiểm định: kiểm tra nhất quán → bốc mẫu → phát audio → hiển thị text.
    """
    metadata = load_metadata()

    if not metadata:
        print("[error] metadata.csv rỗng!")
        sys.exit(1)

    # Bước 0: Kiểm tra tính nhất quán giữa metadata và wavs trước khi nghe
    consistent = check_consistency(metadata)
    if check_only:
        sys.exit(0 if consistent else 1)

    # Lấy danh sách các file có cả audio + text
    available = []
    for filename, text in metadata.items():
        wav_path = WAVS_DIR / f"{filename}.wav"
        if wav_path.exists():
            available.append((filename, text, wav_path))

    if not available:
        print("[error] Không tìm thấy file .wav nào khớp với metadata.")
        sys.exit(1)

    # Chọn mẫu
    count = min(count, len(available))

    if sequential:
        samples = available[:count]
    else:
        samples = random.sample(available, count)

    print(f"\n{'='*60}")
    print(f"  HẬU KIỂM ĐỊNH CHẤT LƯỢNG — {count} mẫu")
    print(f"  Tổng dataset: {len(available)} clips")
    print(f"{'='*60}")
    print()
    print("Hướng dẫn:")
    print("  - Nghe audio và đọc text bên dưới")
    print("  - Kiểm tra xem audio có khớp 100% với text không")
    print("  - Nhấn Enter để tiếp tục, hoặc gõ 'q' để thoát")
    print("  - Gõ 'r' để phát lại audio")
    print("  - Gõ 'b' để đánh dấu BAD (lỗi)")
    print()

    bad_samples = []

    for i, (filename, text, wav_path) in enumerate(samples, 1):
        print(f"─── [{i}/{count}] ────────────────────────────────────────")
        print(f"  File : {filename}.wav")
        print(f"  Text : {text}")
        print()

        # Phát audio
        play_audio(wav_path)

        if auto:
            time.sleep(0.5)
            continue

        # Chờ input
        while True:
            user_input = input("  [Enter=tiếp | r=phát lại | b=bad | q=thoát] → ").strip().lower()

            if user_input == "q":
                print("\n[quit] Dừng kiểm tra.")
                _print_summary(bad_samples, i, count)
                return
            elif user_input == "r":
                play_audio(wav_path)
            elif user_input == "b":
                bad_samples.append((filename, text))
                print(f"  ✗ Đã đánh dấu BAD: {filename}")
                break
            else:
                break

        print()

    _print_summary(bad_samples, count, count)


def _print_summary(bad_samples: list, checked: int, total: int):
    """In tóm tắt kết quả kiểm tra."""
    print(f"\n{'='*60}")
    print(f"  KẾT QUẢ KIỂM TRA")
    print(f"{'='*60}")
    print(f"  Đã kiểm tra : {checked}/{total} mẫu")
    print(f"  Lỗi (BAD)   : {len(bad_samples)}")
    print(f"  Tỉ lệ lỗi  : {len(bad_samples)/max(checked,1)*100:.1f}%")

    if bad_samples:
        print(f"\n  Danh sách mẫu lỗi:")
        for fname, text in bad_samples:
            print(f"    - {fname}: {text[:60]}...")

        # Ghi ra file để tiện xử lý
        bad_file = PROJECT_ROOT / "data" / "04_final_dataset" / "bad_samples.txt"
        with open(bad_file, "w", encoding="utf-8") as f:
            for fname, text in bad_samples:
                f.write(f"{fname}|{text}\n")
        print(f"\n  Đã lưu danh sách lỗi: {bad_file}")

    print()


# ── Entry point ──────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(
        description="Hậu kiểm định: phát audio + hiển thị text để so khớp"
    )
    parser.add_argument(
        "--count", type=int, default=50,
        help="Số mẫu kiểm tra (mặc định: 50)"
    )
    parser.add_argument(
        "--sequential", action="store_true",
        help="Kiểm tra lần lượt từ đầu (không ngẫu nhiên)"
    )
    parser.add_argument(
        "--auto", action="store_true",
        help="Tự động phát liên tục, không cần nhấn Enter"
    )
    parser.add_argument(
        "--seed", type=int, default=None,
        help="Random seed (để lặp lại kết quả)"
    )
    parser.add_argument(
        "--check-only", action="store_true",
        help="Chỉ kiểm tra nhất quán metadata ↔ wavs rồi thoát (không phát audio)"
    )

    args = parser.parse_args()

    if args.seed is not None:
        random.seed(args.seed)

    run_qa(
        count=args.count,
        sequential=args.sequential,
        auto=args.auto,
        check_only=args.check_only,
    )


if __name__ == "__main__":
    main()
