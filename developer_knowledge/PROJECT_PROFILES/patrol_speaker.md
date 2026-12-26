# patrol_speaker

- Path: `D:\python_workspace\speaker-pyside6\patrol_speaker`
- Remote: `https://github.com/Halovi-Vietnam/patrol_speaker`
- Stack: Python 3.10+, pygame/MCI, edge-tts/piper, pysher, requests, python-dotenv. Tên thư mục cha `speaker-pyside6` nhưng app không dùng PySide6.
- Mục đích: phát loa cảnh báo tuần đường hoặc gác chắn trên Windows

## Cấu trúc

Gần như một module `patrol_speaker.py`, `.env.example`, `install.bat`, `build.bat`, `PatrolSpeaker.spec`.

## Chạy

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python patrol_speaker.py
```

Đóng gói: `build.bat` → `PatrolSpeaker.exe`.

## Convention

- Cấu hình qua `.env`: `COMPANY_ID` hoặc `GUARD_ID`/`GUARD_USERNAME`, không bật cả hai
- WS Pusher, fallback poll API
- Log xoay vòng

## Test

Không có unit test. Kiểm tra tay: WS, TTS, âm lượng, cooldown.

## Thận trọng

Đổi API RailwayPatrol phải đối chiếu README và docs alert. Không commit `.env`.
