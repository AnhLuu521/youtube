# YouTube Audio Dataset Pipeline

Tự động tạo dataset âm thanh chất lượng cao từ YouTube, phục vụ train TTS / Voice Cloning.

## Pipeline

```
YouTube → 01_raw/ → 02_separated/ → 04_final_dataset/
           (wav)     (vocal only)     (clips + metadata)
```

| Bước | Script | Công cụ | Mô tả |
|------|--------|---------|-------|
| 1 | `1_download.py` | yt-dlp | Tải audio WAV từ YouTube |
| 2 | `2_clean_audio.py` | Demucs | Tách vocal khỏi nhạc nền / SFX |
| 3 | `3_transcribe.py` | stable-ts | Transcribe + word-level timestamps (tự dùng GPU nếu có) |
| 4 | `4_slice_audio.py` | librosa | Cắt clip theo **từng câu** + tạo metadata.csv |
| 5 | `5_qa.py` | — | Hậu kiểm: kiểm tra khớp metadata↔wav + nghe thử |

> **Ghi chú:** Tất cả video chỉ có **1 người đọc** nên không cần Speaker Diarization.
> Bước 3 dùng **stable-ts** (thay cho WhisperX) để mốc thời gian từng từ bám đúng
> audio thật — tránh lỗi timestamp bị lệch khiến clip không khớp text.

## Cài đặt

```bash
# 1. Tạo virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # Linux/Mac

# 2. Cài PyTorch (chọn CUDA phù hợp): https://pytorch.org
#    - Có GPU:  bản CUDA (transcribe nhanh hơn nhiều)
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu121
#    - Không GPU: bản CPU (chạy được nhưng chậm)
# pip install torch torchaudio

# 3. Cài các thư viện còn lại
pip install -r requirements.txt
```

Kiểm tra máy có dùng được GPU không (ra `True` là dùng được):

```bash
python -c "import torch; print(torch.cuda.is_available())"
```

## Sử dụng

```bash
# Bước 1: Tải audio
python scripts/1_download.py --url "https://youtube.com/watch?v=..."
python scripts/1_download.py --playlist "https://youtube.com/playlist?list=..."
python scripts/1_download.py --import-existing   # import .wav đã có

# Bước 2: Tách vocal (Demucs)
python scripts/2_clean_audio.py                  # xử lý toàn bộ 01_raw/
python scripts/2_clean_audio.py --file "ten_file.wav"

# Bước 3: Transcribe (stable-ts, tự dùng GPU nếu có)
python scripts/3_transcribe.py                   # bỏ qua file đã có JSON
python scripts/3_transcribe.py --overwrite       # transcribe lại tất cả
python scripts/3_transcribe.py --model medium    # nhanh hơn, kém chính xác hơn

# Bước 4: Cắt clip theo câu + tạo metadata
python scripts/4_slice_audio.py

# Bước 5: Hậu kiểm
python scripts/5_qa.py --check-only              # chỉ kiểm tra khớp số lượng
python scripts/5_qa.py --count 50                # nghe thử 50 mẫu ngẫu nhiên
```

## Cách cắt clip (bước 4)

- Duyệt theo **từng câu**: hết dấu `.` `?` `!` là kết thúc 1 câu → 1 clip.
- **Không giới hạn độ dài** câu — độ dài clip = độ dài câu nói.
- Đảm bảo **mỗi câu = 1 file WAV = 1 dòng metadata** (khớp tuyệt đối).

## Output

```
data/04_final_dataset/
├── wavs/
│   ├── 0001.wav    # mono, 22050Hz, 16-bit — độ dài = 1 câu
│   ├── 0002.wav
│   └── ...
└── metadata.csv    # Format: filename|transcription
```
