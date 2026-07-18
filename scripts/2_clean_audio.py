"""
2_clean_audio.py - Tách vocal khỏi nhạc nền bằng Demucs
========================================================

Vì tất cả file chỉ có 1 người nói duy nhất nên không cần
Speaker Diarization. Script chỉ chạy Demucs để bóc tách vocal
khỏi nhạc nền / sound effects.

  Input:  data/01_raw/
  Output: data/02_separated/

Usage:
  python scripts/2_clean_audio.py
  python scripts/2_clean_audio.py --file "filename.wav"
  python scripts/2_clean_audio.py --model htdemucs_ft

Lưu ý:
  - Demucs rất nặng, cần GPU NVIDIA hoặc chờ lâu trên CPU.
"""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from tqdm import tqdm

# ── Đường dẫn ────────────────────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "01_raw"
SEPARATED_DIR = PROJECT_ROOT / "data" / "02_separated"
DEMUCS_TEMP = PROJECT_ROOT / "data" / "_demucs_tmp"


def ensure_dirs():
    SEPARATED_DIR.mkdir(parents=True, exist_ok=True)
    DEMUCS_TEMP.mkdir(parents=True, exist_ok=True)


# ==============================================================================
#  DEMUCS: Bóc tách vocal
# ==============================================================================

def run_demucs_on_file(wav_path: Path, model: str = "htdemucs"):
    """
    Chạy Demucs tách 2 stem (vocals + accompaniment).
    Trả về đường dẫn tới file vocals.wav.
    """
    print(f"[demucs] Dang xu ly: {wav_path.name}")

    cmd = [
        sys.executable, "-m", "demucs",
        "--two-stems", "vocals",
        "-n", model,
        "--out", str(DEMUCS_TEMP),
        str(wav_path),
    ]
    subprocess.run(cmd, check=True)

    # Demucs tạo output: <out>/<model>/<track_stem>/vocals.wav
    track_stem = wav_path.stem
    vocals_path = DEMUCS_TEMP / model / track_stem / "vocals.wav"

    # Demucs đôi khi sanitize tên file → tìm thử trong thư mục model
    if not vocals_path.exists():
        model_dir = DEMUCS_TEMP / model
        if model_dir.exists():
            for subdir in model_dir.iterdir():
                candidate = subdir / "vocals.wav"
                if candidate.exists():
                    vocals_path = candidate
                    break

    if not vocals_path.exists():
        raise FileNotFoundError(
            f"Khong tim thay vocals.wav cho: {wav_path.name}"
        )

    return vocals_path


def stage_demucs(file_filter: str = None, model: str = "htdemucs"):
    """
    Chạy Demucs trên toàn bộ 01_raw/ → 02_separated/.
    """
    if file_filter:
        wav_files = [RAW_DIR / file_filter]
        if not wav_files[0].exists():
            print(f"[error] File khong ton tai: {wav_files[0]}")
            sys.exit(1)
    else:
        wav_files = sorted(RAW_DIR.glob("*.wav"))

    if not wav_files:
        print(f"[error] Khong co file .wav trong {RAW_DIR}")
        sys.exit(1)

    print(f"\n{'='*60}")
    print(f"[DEMUCS] Tach vocal ({len(wav_files)} file)")
    print(f"{'='*60}")

    for i, wav_file in enumerate(wav_files, 1):
        out_path = SEPARATED_DIR / wav_file.name
        if out_path.exists():
            print(f"[{i}/{len(wav_files)}] Bo qua (da co): {wav_file.name[:50]}...")
            continue

        print(f"\n[{i}/{len(wav_files)}] {wav_file.name[:60]}...")
        try:
            vocals_path = run_demucs_on_file(wav_file, model)

            # Copy vocal ra 02_separated/ giữ nguyên tên gốc
            shutil.copy2(vocals_path, out_path)
            print(f"[demucs] OK - Luu: {out_path.name[:50]}...")

        except Exception as e:
            print(f"[demucs] LOI: {e}")

    # Dọn thư mục tạm Demucs
    if DEMUCS_TEMP.exists():
        shutil.rmtree(DEMUCS_TEMP, ignore_errors=True)
        print("[demucs] Da xoa thu muc tam.")


# ── Entry point ──────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(
        description="Tach vocal khoi nhac nen bang Demucs"
    )
    parser.add_argument(
        "--file", type=str, default=None,
        help="Xu ly 1 file cu the (ten file, khong can duong dan day du)"
    )
    parser.add_argument(
        "--model", type=str, default="htdemucs",
        choices=["htdemucs", "htdemucs_ft", "htdemucs_6s", "mdx_extra"],
        help="Model Demucs (mac dinh: htdemucs)"
    )

    args = parser.parse_args()
    ensure_dirs()

    stage_demucs(file_filter=args.file, model=args.model)

    print(f"\n{'='*60}")
    print("[done] Hoan tat tach vocal!")
    print(f"  Output: {SEPARATED_DIR}")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
