"""
3_transcribe.py - Chuyển ngữ và gióng hàng bằng stable-ts (stable-whisper)
==========================================================================

Chạy stable-ts (backend faster-whisper) trên các file audio đã tách vocal
(02_separated/):
  1) Transcription           — chuyển audio thành text (tiếng Việt)
  2) Word-level timestamps   — stable-ts tinh chỉnh mốc thời gian từng từ
                               trên TOÀN BỘ audio, không bị kẹt trong cửa sổ
                               segment sai của Whisper.

Vì sao đổi từ WhisperX sang stable-ts:
  WhisperX căn (align) word-level BÊN TRONG cửa sổ [start,end] của từng segment
  do Whisper đưa ra. Khi Whisper cho timestamp segment sai/quá ngắn (rất hay gặp,
  kể cả trên audio sạch), việc căn thất bại ("backtrack failed") và WhisperX rải
  đều từ với khoảng cách cố định ~0.02s -> word timestamp thành rác -> clip cắt
  ra không khớp text. stable-ts tự tinh chỉnh mốc thời gian dựa trên năng lượng
  audio thật nên tránh được lỗi này.

Output: file JSON chứa danh sách segments với word-level timestamps,
        lưu vào data/02_separated/ (cùng thư mục, đuôi .json).
        Format giữ nguyên như trước để bước 4 (4_slice_audio.py) dùng lại.

Usage:
  python scripts/3_transcribe.py
  python scripts/3_transcribe.py --file "filename.wav"
  python scripts/3_transcribe.py --model medium     # nhanh hơn, kém chính xác hơn
  python scripts/3_transcribe.py --language vi       # mặc định là tiếng Việt
"""

import argparse
import io
import json
import sys
from pathlib import Path

# Force UTF-8 tren Windows de tranh UnicodeEncodeError
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8")

import torch

# ── Đường dẫn ────────────────────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).resolve().parent.parent
SEPARATED_DIR = PROJECT_ROOT / "data" / "02_separated"


def get_device():
    """Phát hiện GPU/CPU."""
    if torch.cuda.is_available():
        name = torch.cuda.get_device_name(0)
        print(f"[device] GPU: {name}")
        return "cuda"
    print("[device] CPU (sẽ rất chậm với model large)")
    return "cpu"


def transcribe_file(
    audio_path: Path,
    output_path: Path,
    language: str = "vi",
    model_name: str = "large-v3",
    compute_type: str = "float16",
):
    """
    Transcribe + word-level timestamps cho 1 file audio bằng stable-ts.
    Lưu kết quả ra file JSON (giữ format cũ để bước 4 dùng lại).
    """
    import stable_whisper

    device = get_device()
    if device == "cpu":
        compute_type = "int8"

    # ── 1. Load model (backend faster-whisper) ───────────────────────────
    print(f"[transcribe] Đang load model {model_name}...")
    model = stable_whisper.load_faster_whisper(
        model_name,
        device=device,
        compute_type=compute_type,
    )

    # ── 2. Transcribe + tinh chỉnh word-level timestamps ─────────────────
    print(f"[transcribe] Đang transcribe: {audio_path.name}")
    result = model.transcribe(
        str(audio_path),
        language=language,
        word_timestamps=True,   # bắt buộc để có mốc thời gian từng từ
        vad=True,               # dùng VAD để cắt câu theo lời nói thật
        regroup=True,           # gom segment hợp lý theo dấu câu/khoảng lặng
        suppress_silence=True,  # nắn mốc thời gian ra khỏi vùng im lặng
        verbose=False,
    )

    n_segments = len(result.segments)
    print(f"[transcribe] ✓ {n_segments} segments")

    # Giải phóng VRAM
    del model
    if device == "cuda":
        torch.cuda.empty_cache()

    # ── 3. Chuẩn hóa và lưu JSON (giữ format cũ) ─────────────────────────
    segments_out = []
    for seg in result.segments:
        entry = {
            "start": round(seg.start, 3),
            "end": round(seg.end, 3),
            "text": seg.text.strip(),
            "words": [
                {
                    # stable-ts để nguyên khoảng trắng đầu từ -> strip cho khớp
                    # format cũ mà bước 4 mong đợi
                    "word": (w.word or "").strip(),
                    "start": round(w.start, 3),
                    "end": round(w.end, 3),
                }
                for w in (seg.words or [])
                if w.start is not None and w.end is not None
            ],
        }
        segments_out.append(entry)

    # Tổng thời lượng thực (mốc cuối - mốc đầu), tránh cộng dồn gây sai
    if segments_out:
        total_duration = segments_out[-1]["end"] - segments_out[0]["start"]
    else:
        total_duration = 0.0

    output_data = {
        "source_file": audio_path.name,
        "language": language,
        "model": model_name,
        "total_segments": len(segments_out),
        "total_duration_s": round(total_duration, 2),
        "segments": segments_out,
    }

    output_path.write_text(
        json.dumps(output_data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(
        f"[save] ✓ {len(segments_out)} segments, "
        f"~{total_duration:.1f}s → {output_path.name}"
    )

    return output_data


# ── Entry point ──────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(
        description="stable-ts: Transcribe + Word-level timestamps"
    )
    parser.add_argument(
        "--file", type=str, default=None,
        help="Xử lý 1 file cụ thể (tên file trong 02_separated/)"
    )
    parser.add_argument(
        "--language", type=str, default="vi",
        help="Ngôn ngữ audio (mặc định: vi)"
    )
    parser.add_argument(
        "--model", type=str, default="large-v3",
        choices=["tiny", "base", "small", "medium", "large-v2", "large-v3"],
        help="Model Whisper (mặc định: large-v3)"
    )
    parser.add_argument(
        "--compute-type", type=str, default="float16",
        choices=["float16", "float32", "int8"],
        help="Kiểu tính toán (mặc định: float16)"
    )
    parser.add_argument(
        "--overwrite", action="store_true",
        help="Ghi đè cả khi JSON đã tồn tại (mặc định: bỏ qua file đã có JSON)"
    )

    args = parser.parse_args()

    if args.file:
        audio_path = SEPARATED_DIR / args.file
        if not audio_path.exists():
            print(f"[error] Không tìm thấy: {audio_path}")
            sys.exit(1)

        json_path = SEPARATED_DIR / (audio_path.stem + ".json")
        transcribe_file(
            audio_path, json_path,
            language=args.language,
            model_name=args.model,
            compute_type=args.compute_type,
        )
    else:
        wav_files = sorted(SEPARATED_DIR.glob("*.wav"))
        if not wav_files:
            print(f"[error] Không tìm thấy .wav trong {SEPARATED_DIR}")
            sys.exit(1)

        print(f"[start] Transcribe {len(wav_files)} file...\n")
        for i, wav_file in enumerate(wav_files, 1):
            json_path = SEPARATED_DIR / (wav_file.stem + ".json")
            if json_path.exists() and not args.overwrite:
                print(f"[{i}/{len(wav_files)}] Bỏ qua (đã có JSON): {wav_file.name[:50]}...")
                continue

            print(f"{'='*60}")
            print(f"[{i}/{len(wav_files)}] {wav_file.name[:60]}")
            print(f"{'='*60}")

            try:
                transcribe_file(
                    wav_file, json_path,
                    language=args.language,
                    model_name=args.model,
                    compute_type=args.compute_type,
                )
            except Exception as e:
                print(f"[error] ✗ {wav_file.name}: {e}")
                import traceback
                traceback.print_exc()

    print(f"\n[done] Hoan tat transcribe! Output: {SEPARATED_DIR}")


if __name__ == "__main__":
    main()
