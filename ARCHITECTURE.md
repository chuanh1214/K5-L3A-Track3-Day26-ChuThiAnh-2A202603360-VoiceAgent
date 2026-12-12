# Voice Agent Architecture Record

Trợ lý giọng nói trả lời câu hỏi về quy định và cách nộp bài lab Day 26. Mọi số liệu dưới đây lấy
từ phiên chạy thật ngày 12/12/2026, đọc bằng `voice-agent latency` và transcript trong `logs/`.

## 1. System overview

```mermaid
flowchart LR
    MIC([Mic]) --> RTC1[WebRTC] --> VAD[Silero VAD] --> STT[Groq Whisper]
    STT --> FIL[stt_filter: bỏ câu bịa] --> RET[Tra knowledge/faq.md]
    RET --> LLM[Groq gpt-oss-120b] --> TTS[Piper chạy trên máy] --> RTC2[WebRTC] --> SPK([Loa])
    LLM <-.->|tra thêm nếu cần| KB[search_knowledge]
    LLM -.-> LOG[(logs/transcript-*.jsonl)]
```

- **Domain:** quy định, cách nộp và cách chấm lab Day 26. Nguồn là `README.md`, `CHECKPOINTS.md`,
  `SUBMISSION.md`, `RUBRIC.md`, `RULES.md` của đề bài.
- **Người dùng:** học viên đang làm lab, muốn hỏi nhanh bằng giọng nói.
- **Phạm vi:** hạn nộp, nơi nộp, nhóm, tên repo, video demo, dùng AI, API key, thang điểm, bonus.
  Câu ngoài các chủ đề này phải bị từ chối.

## 2. Thành phần và cấu hình chốt

| Thành phần | Provider / model | Tham số chính | Lý do chọn |
| --- | --- | --- | --- |
| STT | Groq `whisper-large-v3` | tiếng Việt, có lọc câu bịa | Không cần nạp tiền; bản `turbo` nghe sai nhiều hơn khi thử |
| LLM | Groq `openai/gpt-oss-120b` | temperature 0.3, max 300 token, reasoning `low` | Phiên tuning đúng 5/5; chỉ chậm hơn bản 20b khoảng 0,5 giây |
| TTS | Piper `vi_VN-vais1000-medium` | tốc độ 1.0, 2 luồng CPU | Không cần key; hai giọng nhẹ hơn (`25hours_single-low`, `vivos-x_low`) thiếu âm vị dấu thanh |
| VAD / turn-taking | Silero, `TURN_DETECTION=vad` | stop 0.2s, start 0.3s, confidence 0.8 | smart-turn mất khoảng 1 giây CPU mỗi lần trên máy này |
| Knowledge base | `knowledge/faq.md`, 16 mục, từ tài liệu đề bài | `KB_TOP_K=3`, `KB_MIN_SCORE=0.2` | Từ khoá có IDF, chạy offline; eval 15/15 |

## 3. Grounding và an toàn

- **Luôn tra trước khi trả lời.** `with_search_result()` trong `services.py` tra tài liệu ngay khi
  người dùng nói xong và chèn kết quả vào context gửi cho LLM. LLM vẫn có thể tự gọi
  `search_knowledge` thêm.
- **Vì sao không chỉ dựa vào system prompt:** prompt đã yêu cầu gọi tool trước, nhưng cả 20b và
  120b đều có lượt bỏ qua rồi bịa. Thử `tool_choice="required"` thì Groq trả lỗi 400 khi model
  không gọi tool.
- **`found=false`:** prompt yêu cầu nói "chưa có thông tin này trong tài liệu" và gợi ý hỏi chủ đề khác.
- **Nghe nhầm tiếng ồn:** `stt_filter.py` bỏ các câu Whisper tự sinh như "Cảm ơn các bạn đã theo dõi".
- **Log:** có lời thoại, câu tra cứu, độ to của mic và latency. Không ghi âm thanh và API key.
  `logs/` và `.env` không được commit.

## 4. Thí nghiệm tuning

Latency tính từ lúc người dùng ngừng nói đến lúc server phát tiếng đầu tiên của bot (chưa gồm mạng và
bộ đệm trình duyệt). Mỗi phiên hỏi cùng 5 chủ đề: hạn nộp, số người mỗi nhóm, dùng ChatGPT, tiêu chí
chấm, giá vàng.

Baseline ở đây là cấu hình Groq + Piper, không phải OpenAI trong `.env.example`, vì tài khoản
OpenAI không đủ credit để chạy.

| # | Thay đổi so với baseline | Latency TB (s) | Số lần bị cắt lời | Đúng / tổng | Nhận xét |
| --- | --- | ---: | ---: | ---: | --- |
| 0 | Baseline: `gpt-oss-20b`, VAD stop 0.2s | 10.21 | 0 | 5/5 | Câu dài nhất mất 13,9s chỉ để tạo giọng |
| 1 | `VAD_STOP_SECS=0.6` | 7.79 | 0 | 3/5 | LLM bỏ qua tool và bịa câu hạn nộp, câu ChatGPT |
| 2 | `VAD_STOP_SECS=1.0` | 19.26 | 0 | 4/5 (*) | Từ chối nhầm câu ChatGPT |
| 3 | `LLM_MODEL=openai/gpt-oss-120b` | 12.94 | 0 | 5/5 | LLM trung bình 1,04s so với 0,55s của baseline |

(*) Câu giá vàng của phiên 2 được hỏi bổ sung sau, khi code đã có bước tra tài liệu bắt buộc: bot từ chối
đúng, latency 7,44 giây, không cắt lời. Latency này không gộp vào trung bình 19.26 của 4 câu đầu.

Tách phần tạo giọng để so sánh công bằng hơn:

| # | Số lượt đo | TTS trung bình (s) | Phần còn lại, trung vị (s) |
| --- | ---: | ---: | ---: |
| 0 | 5 | 5.81 | 4.02 |
| 1 | 7 | 2.88 | 4.75 |
| 2 | 4 | 8.30 | 11.70 |
| 3 | 6 | 7.34 | 5.42 |

**Cấu hình chốt: số 3** (`gpt-oss-120b`, VAD stop 0.2s).

- Phiên 1 có latency thấp nhất nhưng chủ yếu vì câu trả lời ngắn hơn. Bỏ phần TTS ra thì nó chậm
  hơn baseline 0,7 giây, hợp với việc chờ im lặng lâu hơn 0,4 giây.
- VAD 0.2s không cắt lời lần nào, nên không có lý do để chờ lâu hơn.
- Chọn 120b để ưu tiên độ đúng, chấp nhận LLM chậm hơn khoảng 0,5 giây.

**Giới hạn của số liệu:** mỗi phiên chỉ có 4–7 lượt, cách nói giữa các phiên không giống hệt nhau, và CPU
đang bị ghìm còn khoảng 47% tốc độ nên TTS dao động từ 1,8 đến 17,7 giây. Phiên đánh giá sau đó cho
thấy 120b cũng có lúc bỏ qua tool, nên kết quả 5/5 không đủ để kết luận model này không bịa. Lỗi đó
được xử lý bằng code (mục 3), không phải bằng cách đổi model.

## 5. Failure policy

| Tình huống | Hành vi mong muốn | Đã kiểm tra? |
| --- | --- | --- |
| Câu hỏi ngoài tài liệu | Từ chối lịch sự, gợi ý chủ đề khác | Có: giá vàng, thời tiết, quán phở |
| STT nghe sai / câu mơ hồ | Báo chưa có thông tin hoặc hỏi lại, không đoán | Có: "Red Bull cá nhân như thế nào" |
| Mic chỉ có tiếng ồn | Bỏ câu bịa, không trả lời | Có, nhưng một lần bot vẫn đọc lại câu trước |
| Người dùng ngắt lời | Dừng đọc, nghe câu mới (`ALLOW_INTERRUPTIONS=true`) | Có, ở phiên quay video: người dùng nói chen khi bot đọc tiêu chí chấm, câu trả lời bị huỷ và bot xử lý câu mới |
| Provider lỗi 401/429/timeout | `check --online` báo key sai trước khi chạy; lỗi giữa phiên chỉ hiện ở log, bot im lặng | Mới kiểm tra lỗi 401 ở bước `check` |
| Người dùng im lặng lâu | Chờ, không tự nói | Chưa xử lý riêng; xem hướng nâng cao D |

## 6. Reproducibility

- Python 3.12.4, `pipecat-ai` 1.18.0, `piper-tts` 1.9.1, Windows 10.
- Máy đo: Intel i5-4210U (2 nhân), RAM 8GB, không dùng GPU, trình duyệt chạy cùng máy.
- Cài đặt: `pip install -e ".[dev,piper]"`, copy `.env.example` thành `.env`, rồi đặt:

```text
GROQ_API_KEY=<key của bạn>
LLM_PROVIDER=groq
LLM_MODEL=openai/gpt-oss-120b
STT_PROVIDER=groq
STT_MODEL=whisper-large-v3
TTS_PROVIDER=piper
TTS_MODEL=
TTS_VOICE=vi_VN-vais1000-medium
VAD_CONFIDENCE=0.8
VAD_START_SECS=0.3
VAD_STOP_SECS=0.2
TURN_DETECTION=vad
```

- Chạy `voice-agent check --online`, `voice-agent run`; xem số đo bằng `voice-agent latency`.
