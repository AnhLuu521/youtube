"""
4_slice_audio.py - Cắt audio thành clips ngắn + tạo metadata.csv
==================================================================

Đọc JSON (chứa word-level timestamps) từ bước 3,
cắt audio gốc thành các clips ngắn (2 – 10 giây),
lưu vào data/04_final_dataset/wavs/ và ghi metadata.csv.

Chiến lược cắt:
  - Duyệt segments từ JSON
  - Merge segments quá ngắn (< min_duration) với nhau
  - Split segments quá dài (> max_duration) dựa trên word-level timestamps
  - Normalize volume (peak normalization)
  - Resample về 22050Hz mono 16-bit

Usage:
  python scripts/4_slice_audio.py
  python scripts/4_slice_audio.py --file "filename.json"
  python scripts/4_slice_audio.py --min-duration 2 --max-duration 10
"""

import argparse
import csv
import io
import json
import sys
from pathlib import Path

# Force UTF-8 tren Windows de tranh UnicodeEncodeError
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8")


import librosa
import numpy as np
import soundfile as sf
from tqdm import tqdm

# ── Đường dẫn ────────────────────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).resolve().parent.parent
SEPARATED_DIR = PROJECT_ROOT / "data" / "02_separated"
FINAL_DIR = PROJECT_ROOT / "data" / "04_final_dataset"
WAVS_DIR = FINAL_DIR / "wavs"
METADATA_PATH = FINAL_DIR / "metadata.csv"

# ── Cấu hình mặc định ───────────────────────────────────────────────────────
TARGET_SR = 22050


def ensure_dirs():
    import shutil
    if WAVS_DIR.exists():
        shutil.rmtree(WAVS_DIR)
    WAVS_DIR.mkdir(parents=True, exist_ok=True)


# ==============================================================================
#  Utilities
# ==============================================================================

def peak_normalize(audio: np.ndarray, target_peak: float = 0.95) -> np.ndarray:
    """Normalize theo peak amplitude."""
    peak = np.abs(audio).max()
    if peak > 1e-6:
        audio = audio * (target_peak / peak)
    return audio


def extract_sentences_from_segments(segments: list) -> list:
    """
    Trải phẳng tất cả các từ và gộp thành từng câu hoàn chỉnh.
    Chỉ ngắt câu khi gặp dấu câu kết thúc (., !, ?) và từ cuối cùng.
    Không ngắt theo khoảng lặng hay giới hạn độ dài.
    """
    # Trải phẳng tất cả từ
    all_words = []
    for seg in segments:
        if "words" in seg and seg["words"]:
            all_words.extend(seg["words"])

    if not all_words:
        return segments

    sentences = []
    current_sentence_words = []
    
    for i, w in enumerate(all_words):
        if "start" not in w or "end" not in w:
            continue
            
        current_sentence_words.append(w)
        word_text = w.get("word", "").strip()
        
        # 1. Kết thúc bằng dấu câu mạnh
        is_end_punct = any(word_text.endswith(p) for p in [".", "?", "!"])
        
        # Từ cuối cùng của toàn bộ audio thì tự động ngắt
        if i + 1 == len(all_words):
            is_end_punct = True
            
        if is_end_punct:
            start = current_sentence_words[0]["start"]
            end = current_sentence_words[-1]["end"]
            text = " ".join(cw["word"] for cw in current_sentence_words)
            
            # Pad để nghe tự nhiên không bị cụt âm
            start = max(0.0, start - 0.05)
            end = end + 0.1
            
            sentences.append({
                "start": round(start, 3),
                "end": round(end, 3),
                "text": text
            })
            current_sentence_words = []
            
    # Phần còn lại nếu có
    if current_sentence_words:
        start = current_sentence_words[0]["start"]
        end = current_sentence_words[-1]["end"]
        text = " ".join(cw["word"] for cw in current_sentence_words)
        
        start = max(0.0, start - 0.05)
        end = end + 0.1
        
        sentences.append({
            "start": round(start, 3),
            "end": round(end, 3),
            "text": text
        })

    return sentences


# ==============================================================================
#  Pipeline chính
# ==============================================================================

def process_json(
    json_path: Path,
    clip_counter: int,
    target_sr: int = TARGET_SR,
) -> tuple:
    """
    Xử lý 1 file JSON → cắt audio → trả về (metadata_entries, next_counter).
    """
    # Load JSON
    data = json.loads(json_path.read_text(encoding="utf-8"))
    segments = data.get("segments", [])
    source_file = data.get("source_file", "")

    if not segments:
        print(f"[warn] Không có segments: {json_path.name}")
        return [], clip_counter

    # Sửa lỗi timestamp của WhisperX: Mốc start/end của đoạn (segment) thường bị sai
    # -> Cập nhật lại mốc start/end của segment dựa trên mốc start/end của từ đầu/cuối
    for seg in segments:
        if "words" in seg and seg["words"]:
            first_w_start = seg["words"][0].get("start", seg["start"])
            last_w_end = seg["words"][-1].get("end", seg["end"])
            
            seg["start"] = max(0.0, min(seg["start"], first_w_start) - 0.05)
            seg["end"] = max(seg["end"], last_w_end) + 0.1

    # Tìm file audio gốc (cùng thư mục, cùng tên, đuôi .wav)
    audio_path = SEPARATED_DIR / source_file
    if not audio_path.exists():
        # Thử tìm bằng stem
        audio_path = SEPARATED_DIR / (json_path.stem + ".wav")
    if not audio_path.exists():
        print(f"[error] Không tìm thấy audio: {source_file}")
        return [], clip_counter

    # Load audio
    print(f"[load] {audio_path.name[:60]}...")
    audio, sr = librosa.load(str(audio_path), sr=target_sr, mono=True)

    # ── Bước 1: Trích xuất câu từ các mốc thời gian của từ ────────────────────
    # Duyệt theo từng câu, hết dấu chấm (. ? !) là 1 câu → 1 clip.
    # KHÔNG lọc theo độ dài: mỗi câu có text đều được cắt để WAV luôn khớp metadata.
    final_segments = extract_sentences_from_segments(segments)

    # Chỉ bỏ những câu rỗng (không có chữ), giữ nguyên mọi độ dài
    final_segments = [s for s in final_segments if s["text"].strip()]

    print(f"[slice] {len(segments)} segments → {len(final_segments)} câu/clips")

    # ── Bước 3: Cắt và lưu clips ────────────────────────────────────────
    metadata_entries = []
    for seg in final_segments:
        start_sample = int(seg["start"] * sr)
        end_sample = min(int(seg["end"] * sr), len(audio))
        clip = audio[start_sample:end_sample]

        if len(clip) == 0:
            continue

        # Normalize volume
        clip = peak_normalize(clip)

        # Tên file
        clip_name = f"{clip_counter:04d}.wav"
        clip_path = WAVS_DIR / clip_name

        # Lưu WAV 16-bit
        sf.write(str(clip_path), clip, sr, subtype="PCM_16")

        # Ghi metadata
        text = seg["text"].strip()
        metadata_entries.append((clip_name.replace(".wav", ""), text))
        clip_counter += 1

    return metadata_entries, clip_counter





# ── Entry point ──────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(
        description="Cắt audio thành clips theo từng câu và tạo metadata.csv"
    )
    parser.add_argument(
        "--file", type=str, default=None,
        help="Xử lý 1 file JSON cụ thể (tên file trong 02_separated/)"
    )
    parser.add_argument(
        "--sample-rate", type=int, default=TARGET_SR,
        help=f"Sample rate output (mặc định: {TARGET_SR}Hz)"
    )
    parser.add_argument(
        "--start-index", type=int, default=1,
        help="Chỉ số bắt đầu đánh tên file (mặc định: 1)"
    )

    args = parser.parse_args()
    ensure_dirs()

    all_metadata = []
    counter = args.start_index

    if args.file:
        json_path = SEPARATED_DIR / args.file
        if not json_path.exists():
            print(f"[error] Không tìm thấy: {json_path}")
            sys.exit(1)
        entries, counter = process_json(json_path, counter, args.sample_rate)
        all_metadata.extend(entries)
    else:
        json_files = sorted(SEPARATED_DIR.glob("*.json"))
        if not json_files:
            print(f"[error] Không tìm thấy .json trong {SEPARATED_DIR}")
            sys.exit(1)

        print(f"[start] Cắt clips từ {len(json_files)} file JSON...\n")
        for i, jf in enumerate(json_files, 1):
            print(f"{'='*60}")
            print(f"[{i}/{len(json_files)}] {jf.name[:60]}")
            print(f"{'='*60}")

            try:
                entries, counter = process_json(jf, counter, args.sample_rate)
                all_metadata.extend(entries)
            except Exception as e:
                print(f"[error] ✗ {jf.name}: {e}")
                import traceback
                traceback.print_exc()

    # ── Ghi metadata.csv ─────────────────────────────────────────────────
    if all_metadata:
        with open(METADATA_PATH, "w", encoding="utf-8", newline="") as f:
            writer = csv.writer(
                f, delimiter="|", quoting=csv.QUOTE_NONE, escapechar="\\"
            )
            for filename, text in all_metadata:
                writer.writerow([filename, text])

        print(f"\n{'='*60}")
        print(f"[done] ✓ Dataset hoàn chỉnh!")
        print(f"  Tổng clips : {len(all_metadata)}")
        print(f"  Wavs       : {WAVS_DIR}")
        print(f"  Metadata   : {METADATA_PATH}")
        print(f"{'='*60}")

        # Preview
        print("\n[preview] Một vài mẫu đầu tiên:")
        for fname, text in all_metadata[:5]:
            display = text[:80] + ("..." if len(text) > 80 else "")
            print(f"  {fname} | {display}")
    else:
        print("\n[warn] Không có clip nào được tạo.")


if __name__ == "__main__":
    main()
