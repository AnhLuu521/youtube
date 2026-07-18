# YouTube Audio Dataset Pipeline

Pipeline tự động biến video YouTube (1 người đọc) thành **dataset âm thanh chất
lượng cao** để train **TTS / Voice Cloning** tiếng Việt.

Đầu ra là các clip WAV ngắn, mỗi clip là **một câu trọn vẹn**, kèm file
`metadata.csv` ánh xạ `tên_file | nội_dung_câu` — đúng định dạng nhiều bộ TTS
(LJSpeech-style) yêu cầu.

---

## Mục lục

- [Tổng quan pipeline](#tổng-quan-pipeline)
- [Yêu cầu hệ thống](#yêu-cầu-hệ-thống)
- [Cài đặt](#cài-đặt)
- [Chi tiết từng bước](#chi-tiết-từng-bước)
  - [Bước 1 — Tải audio](#bước-1--tải-audio-1_downloadpy)
  - [Bước 2 — Tách vocal](#bước-2--tách-vocal-2_clean_audiopy)
  - [Bước 3 — Transcribe](#bước-3--transcribe-3_transcribepy)
  - [Bước 4 — Cắt clip theo câu](#bước-4--cắt-clip-theo-câu-4_slice_audiopy)
  - [Bước 5 — Hậu kiểm](#bước-5--hậu-kiểm-5_qapy)
- [Cấu trúc thư mục & Output](#cấu-trúc-thư-mục--output)
- [Chạy trên Google Colab (GPU)](#chạy-trên-google-colab-gpu)
- [Vì sao dùng stable-ts thay WhisperX](#vì-sao-dùng-stable-ts-thay-whisperx)
- [Xử lý sự cố](#xử-lý-sự-cố)

---

## Tổng quan pipeline

```
YouTube ──► 01_raw/ ──► 02_separated/ ──► 04_final_dataset/
  (1)        (wav)        (vocal only)       (clips + metadata.csv)
             │             │                  │
          1_download    2_clean_audio     3_transcribe → 4_slice_audio → 5_qa
```

| Bước | Script | Công cụ | Vào → Ra | Mô tả |
|------|--------|---------|----------|-------|
| 1 | `1_download.py`   | yt-dlp    | YouTube → `01_raw/`        | Tải audio WAV (mono, 22050Hz, 16-bit) |
| 2 | `2_clean_audio.py`| Demucs    | `01_raw/` → `02_separated/`| Tách giọng khỏi nhạc nền / SFX |
| 3 | `3_transcribe.py` | stable-ts | `02_separated/` → `.json`  | Transcribe + word-level timestamps |
| 4 | `4_slice_audio.py`| librosa   | `02_separated/` + `.json` → `04_final_dataset/` | Cắt clip **theo từng câu** + `metadata.csv` |
| 5 | `5_qa.py`         | —         | `04_final_dataset/`        | Hậu kiểm: kiểm tra khớp + nghe thử |

> **Không có bước Speaker Diarization** vì mỗi video chỉ có 1 người đọc duy nhất.

---

## Yêu cầu hệ thống

- **Python 3.9 – 3.11**
- **ffmpeg** (bắt buộc — yt-dlp, Demucs, Whisper đều cần)
  - Windows: `winget install Gyan.FFmpeg` hoặc tải tại https://ffmpeg.org
  - Linux: `sudo apt install ffmpeg`
- **GPU NVIDIA** (khuyến nghị mạnh) — bước 2 và 3 rất nặng, chạy CPU sẽ **rất chậm**.
  - Không có GPU? Xem [mục Colab](#chạy-trên-google-colab-gpu) để chạy miễn phí trên GPU cloud.

---

## Cài đặt

```bash
# 1. Tạo virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # Linux/Mac

# 2. Cài PyTorch — CHỌN ĐÚNG BẢN:
#    Có GPU NVIDIA (nhanh):
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu121
#    Không có GPU (chậm):
# pip install torch torchaudio

# 3. Cài các thư viện còn lại
pip install -r requirements.txt
```

**Kiểm tra GPU** (ra `True` là dùng được GPU cho bước 2 & 3):

```bash
python -c "import torch; print(torch.cuda.is_available())"
```

---

## Chi tiết từng bước

### Bước 1 — Tải audio (`1_download.py`)

Tải audio từ YouTube về WAV chuẩn (mono, 22050Hz, 16-bit PCM) vào `data/01_raw/`.
Tên file giữ dạng `Tiêu đề [video_id].wav` để tránh trùng.

| Tham số | Bắt buộc | Mô tả |
|---------|----------|-------|
| `--url` | 1 trong 4 | Tải 1 video đơn lẻ |
| `--url-file` | 1 trong 4 | File `.txt`, mỗi dòng 1 URL (dòng bắt đầu `#` bị bỏ qua) |
| `--playlist` | 1 trong 4 | Tải toàn bộ playlist |
| `--import-existing` | 1 trong 4 | Copy các `.wav` có sẵn ở thư mục cha vào `01_raw/` |
| `--sample-rate` | không | `22050` (mặc định) hoặc `44100` |

```bash
python scripts/1_download.py --url "https://www.youtube.com/watch?v=VIDEO_ID"
python scripts/1_download.py --url-file urls.txt
python scripts/1_download.py --playlist "https://www.youtube.com/playlist?list=..."
python scripts/1_download.py --import-existing
```

> Tự bỏ qua file đã tải (`--no-overwrites`).

---

### Bước 2 — Tách vocal (`2_clean_audio.py`)

Dùng **Demucs** tách giọng người khỏi nhạc nền / hiệu ứng, lưu vào
`data/02_separated/` (giữ nguyên tên gốc). Giọng sạch giúp bước 3 & 4 chính xác hơn.

| Tham số | Mô tả |
|---------|-------|
| `--file` | Chỉ xử lý 1 file cụ thể (tên file trong `01_raw/`) |
| `--model`| Model Demucs: `htdemucs` (mặc định), `htdemucs_ft`, `htdemucs_6s`, `mdx_extra` |

```bash
python scripts/2_clean_audio.py                      # xử lý toàn bộ 01_raw/
python scripts/2_clean_audio.py --file "ten_file.wav"
python scripts/2_clean_audio.py --model htdemucs_ft  # chất lượng cao hơn, chậm hơn
```

> Tự bỏ qua file đã tách. Thư mục tạm `_demucs_tmp/` được dọn sau khi xong.

---

### Bước 3 — Transcribe (`3_transcribe.py`)

Dùng **stable-ts** (backend faster-whisper) để chuyển giọng thành text kèm
**mốc thời gian từng từ** chính xác. Tự phát hiện GPU (`cuda` + `float16`) hoặc
CPU (`int8`). Mỗi file audio sinh 1 file `.json` cùng tên trong `02_separated/`.

| Tham số | Mô tả |
|---------|-------|
| `--file` | Chỉ transcribe 1 file `.wav` cụ thể |
| `--language` | Ngôn ngữ (mặc định `vi`) |
| `--model` | `tiny` / `base` / `small` / `medium` / `large-v2` / `large-v3` (mặc định `large-v3`) |
| `--compute-type` | `float16` (GPU) / `int8` / `float32` |
| `--overwrite` | Transcribe lại cả khi đã có `.json` (mặc định: bỏ qua file đã có) |

```bash
python scripts/3_transcribe.py                    # toàn bộ, bỏ qua file đã có JSON
python scripts/3_transcribe.py --overwrite        # ép transcribe lại tất cả
python scripts/3_transcribe.py --model medium     # nhanh hơn, kém chính xác hơn
python scripts/3_transcribe.py --file "ten_file.wav"
```

**Định dạng JSON đầu ra:**

```json
{
  "source_file": "video.wav",
  "language": "vi",
  "model": "large-v3",
  "total_segments": 136,
  "total_duration_s": 388.18,
  "segments": [
    {
      "start": 1.22, "end": 2.98, "text": "Video có chứa mô tả về máu,",
      "words": [
        {"word": "Video", "start": 1.22, "end": 1.66},
        {"word": "có",    "start": 1.66, "end": 1.86}
      ]
    }
  ]
}
```

---

### Bước 4 — Cắt clip theo câu (`4_slice_audio.py`)

Đọc các `.json` từ bước 3, cắt audio gốc thành clip và ghi `metadata.csv`.

**Quy tắc cắt:**
- Duyệt **từng từ**, gặp dấu `.` `?` `!` là kết thúc 1 câu → 1 clip.
- **Không giới hạn độ dài** — độ dài clip = độ dài câu nói (dấu phẩy không tách câu).
- Đảm bảo **mỗi câu = 1 file WAV = 1 dòng metadata** (khớp tuyệt đối).
- Clip được peak-normalize và lưu mono, 22050Hz, 16-bit.

| Tham số | Mô tả |
|---------|-------|
| `--file` | Chỉ xử lý 1 file `.json` cụ thể |
| `--sample-rate` | Sample rate output (mặc định 22050) |
| `--start-index` | Số bắt đầu đánh tên clip (mặc định 1 → `0001.wav`) |

```bash
python scripts/4_slice_audio.py                   # xử lý toàn bộ .json
python scripts/4_slice_audio.py --file "ten_file.json"
```

> ⚠️ Mỗi lần chạy sẽ **xóa sạch** `04_final_dataset/wavs/` cũ rồi tạo lại từ đầu.

---

### Bước 5 — Hậu kiểm (`5_qa.py`)

Kiểm tra chất lượng dataset trước khi đem đi train.

| Tham số | Mô tả |
|---------|-------|
| `--check-only` | Chỉ kiểm tra **khớp** metadata ↔ wavs rồi thoát (exit 0 nếu khớp, 1 nếu lệch) |
| `--count` | Số mẫu nghe thử ngẫu nhiên (mặc định 50) |
| `--sequential` | Nghe lần lượt từ đầu thay vì ngẫu nhiên |
| `--auto` | Tự phát liên tục, không cần nhấn Enter |
| `--seed` | Cố định random seed để lặp lại |

```bash
python scripts/5_qa.py --check-only   # kiểm tra số lượng WAV = số dòng metadata
python scripts/5_qa.py --count 50     # nghe 50 mẫu, gõ b để đánh dấu mẫu lỗi
```

Khi nghe: `Enter` = tiếp, `r` = phát lại, `b` = đánh dấu lỗi (ghi ra
`bad_samples.txt`), `q` = thoát.

---

## Cấu trúc thư mục & Output

```
youtube_audio_dataset/
├── scripts/            # 5 script pipeline
├── requirements.txt
├── README.md
└── data/               # (KHÔNG đẩy lên git — xem .gitignore)
    ├── 01_raw/                 # WAV gốc tải về
    ├── 02_separated/           # WAV đã tách vocal + .json (bước 3)
    └── 04_final_dataset/
        ├── wavs/
        │   ├── 0001.wav        # mono, 22050Hz, 16-bit — độ dài = 1 câu
        │   ├── 0002.wav
        │   └── ...
        └── metadata.csv        # Format: filename|transcription
```

`metadata.csv` (phân tách bằng `|`):

```
0001|Video có chứa mô tả về máu, yếu tố tự gây hại cho bản thân.
0002|Khán giả cân nhắc trước khi xem.
0003|Chào mừng các nhân sự đã trở lại với kênh của SCP Foundation Việt Nam.
```

---

## Chạy trên Google Colab (GPU)

Không có GPU? Chạy bước 2 & 3 (nặng nhất) trên GPU miễn phí của Colab:

1. Runtime → Change runtime type → **GPU (T4)**.
2. Upload `01_raw/` (hoặc `02_separated/`) lên Colab / Google Drive.
3. Cài đặt và chạy như hướng dẫn ở trên — code **tự nhận GPU**.
4. Tải kết quả (`02_separated/` hoặc `04_final_dataset/`) về máy.

> GPU T4 (16GB) thừa sức chạy `large-v3` với `float16`.

---

## Vì sao dùng stable-ts thay WhisperX

WhisperX căn (align) word-level **bên trong cửa sổ segment** do Whisper đưa ra.
Khi Whisper cho timestamp segment sai/quá ngắn (rất hay gặp, kể cả trên audio
sạch), việc căn thất bại (`backtrack failed`) → WhisperX **rải đều các từ** với
khoảng cách cố định ~0.02s. Kết quả: word-timestamp bị nén, clip cắt ra **không
khớp** với text.

**stable-ts** tinh chỉnh mốc thời gian dựa trên **năng lượng audio thật** trên
toàn bộ file (không kẹt trong cửa sổ segment lỗi), nên word-timestamp bám đúng
lời nói → clip khớp text.

---

## Xử lý sự cố

| Triệu chứng | Nguyên nhân & Cách xử lý |
|-------------|--------------------------|
| `torch.cuda.is_available()` = False dù có GPU | Cài nhầm bản CPU của PyTorch. Cài lại bản CUDA (mục [Cài đặt](#cài-đặt)). |
| Bước 3 chạy rất chậm | Đang chạy CPU. Dùng GPU hoặc Colab, hoặc `--model medium`. |
| `ffmpeg not found` | Chưa cài ffmpeg (xem [Yêu cầu hệ thống](#yêu-cầu-hệ-thống)). |
| Clip nghe không khớp text | Có thể `.json` cũ từ WhisperX. Chạy lại `3_transcribe.py --overwrite` rồi `4_slice_audio.py`. |
| `5_qa.py --check-only` báo lệch | Số WAV ≠ số dòng metadata. Chạy lại bước 4. |
| Demucs OOM (hết VRAM) | Dùng GPU nhiều VRAM hơn, hoặc chạy CPU (chậm). |
