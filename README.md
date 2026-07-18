# YouTube Audio Dataset Pipeline

Tự động tạo dataset âm thanh chất lượng cao từ YouTube, phục vụ train TTS / Voice Cloning.

## Pipeline

```
YouTube → 01_raw/ → 02_separated/ → 03_diarized/ → 04_final_dataset/
           (wav)     (vocal only)    (1 speaker)     (clips + metadata)
```

| Bước | Script | Công cụ | Mô tả |
|------|--------|---------|-------|
| 1 | `1_download.py` | yt-dlp | Tải audio WAV từ YouTube |
| 2 | `2_clean_audio.py` | Demucs + Pyannote | Tách vocal + giữ speaker chính |
| 3 | `3_transcribe.py` | WhisperX | Chuyển ngữ + gióng hàng word-level |
| 4 | `4_slice_audio.py` | librosa | Cắt clips 2-10s + tạo metadata.csv |
| 5 | `5_qa.py` | — | Hậu kiểm định: nghe audio + đọc text |

## Cài đặt

```bash
# 1. Tạo virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # Linux/Mac

# 2. Cài PyTorch (chọn CUDA phù hợp): https://pytorch.org
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu121

# 3. Cài các thư viện còn lại
pip install -r requirements.txt

# 4. HuggingFace token cho Pyannote:
#    - Đăng ký: https://huggingface.co
#    - Accept license: https://huggingface.co/pyannote/speaker-diarization-3.1
#    - Tạo token: https://huggingface.co/settings/tokens
```

## Sử dụng

```bash
# Bước 1: Tải audio
python scripts/1_download.py --url "https://youtube.com/watch?v=..."
python scripts/1_download.py --playlist "https://youtube.com/playlist?list=..."
python scripts/1_download.py --import-existing   # import .wav đã có

# Bước 2: Tách vocal + Diarization
python scripts/2_clean_audio.py --hf-token "hf_YOUR_TOKEN"

# Bước 3: Transcribe
python scripts/3_transcribe.py

# Bước 4: Cắt clips
python scripts/4_slice_audio.py

# Bước 5: Kiểm tra chất lượng
python scripts/5_qa.py --count 50
```

## Output

```
data/04_final_dataset/
├── wavs/
│   ├── 0001.wav    # 2-10 giây, mono, 22050Hz, 16-bit
│   ├── 0002.wav
│   └── ...
└── metadata.csv    # Format: filename|transcription
```
