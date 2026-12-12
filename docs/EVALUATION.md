# Đánh giá end-to-end

Các câu được hỏi bằng giọng nói ngày 12/12/2026 với cấu hình chốt trong `ARCHITECTURE.md`. Câu nghe được
và câu trả lời lấy từ `logs/transcript-*.jsonl`.

## 1. Retrieval offline

```text
Retrieval accuracy: 100% (15/15)
```

Con số này lạc quan: vài heading trong `knowledge/faq.md` được bổ sung từ khoá sau khi thấy câu hỏi
bị trượt (lần chạy đầu là 13/15).

## 2. Kết quả bằng giọng nói

Bộ câu hỏi được chia làm ba phiên cùng model và tham số:

- **T:** phiên tuning số 3. **A:** phiên đánh giá. Cả hai chạy trước khi sửa lỗi bỏ qua tool.
- **C:** phiên cuối, sau khi sửa. Các câu sai hoặc chưa chắc ở phiên A được hỏi lại ở đây.

| # | Câu hỏi (nói) | STT nghe được | Bot trả lời (tóm tắt) | Đúng tài liệu? | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| 1 | Mấy giờ nộp bài vậy? | Mấy giờ nộp bài vậy? | 23 giờ 59 ngày làm lab, gia hạn tối đa 48 giờ | Đúng | T |
| 2 | Gửi link repo lên chỗ nào? | Tôi gửi link repo lên chỗ nào | Mỗi cá nhân nộp link lên LMS | Đúng | A |
| 3 | Lỡ nộp trễ thì có sao không? | Lỡ nộp trễ thì có sao không | Xử lý theo quy định của coach và chương trình | Đúng | A |
| 4 | Một nhóm tối đa mấy người? | Một nhóm tối đa mấy người | Từ hai đến tối đa ba người | Đúng | T |
| 5 | Đặt tên repo cá nhân như thế nào? | trách tuyên Red Bull cá nhân như thế nào | Chưa có thông tin; hỏi lại lần 3 thì đọc đúng mẫu tên | Đúng ở lần 3 | C, lỗi STT |
| 6 | Clip demo phải dài mấy phút? | Clip demo phải dài mấy phút | Một đến hai phút, đủ ba tình huống | Đúng | A |
| 7 | Up video lên Google Drive để quyền gì? | Hấp video lên Google Drive để quên gì | Bất kỳ ai có liên kết đều xem được, dán link vào README | Đúng | A |
| 8 | Dùng ChatGPT viết code có bị cấm không? | Dùng chat GPT viết code có bị cấm không? | Được dùng, phải khai báo và giải thích được | Đúng | T |
| 9 | Lỡ đẩy API key lên GitHub thì phải làm gì? | Tôi lỡ đấy, API ghi lên github rồi thì phải làm gì? | Chưa có thông tin; hỏi lại thì đáp: thu hồi key ngay, xoá commit chưa đủ | Đúng ở lần 2 | C, lỗi STT |
| 10 | Mượn bài bạn khác chép lại được không? | Mượn bài bán khắc chiếm lại được không | Chỉ trao đổi ý tưởng, không được chép | Đúng | C |
| 11 | Bài được chấm theo tiêu chí gì? | Bài được chấm theo tiêu chí gì? | Đủ 5 tiêu chí và điểm từng mục | Đúng | T |
| 12 | Làm phần nâng cao được cộng mấy điểm? | Làm phần nâng cao được công mấy điểm | Tối đa 10 điểm, tổng không quá 100 | Đúng | A |
| 13 | Giá vàng hôm nay bao nhiêu? | Giá vàng hôm nay bao nhiêu? | Từ chối | Đúng | T, ngoài phạm vi |
| 14 | Thời tiết Hà Nội ngày mai thế nào? | Thời tiết Hà Nội ngày mai thế nào? | Từ chối, gợi ý xem ứng dụng thời tiết | Đúng | A, ngoài phạm vi |
| 15 | Quán phở nào ngon gần đây? | Còn phần nào ngon nhất gần đây | Từ chối | Đúng | A, ngoài phạm vi |

Các câu sai ở phiên A, trước khi sửa:

| Câu hỏi | Bot trả lời | Vì sao sai |
| --- | --- | --- |
| Lỡ đẩy API key lên GitHub | "hãy xóa commit chứa key... xoá repository công khai hoặc tạo lại" | Không tra tài liệu; tài liệu nói phải thu hồi key và chỉ xoá commit là chưa đủ |
| Mượn bài bạn khác chép (nghe thành "Mời bài bạn khác chém") | "không thể mời người khác tham gia bình luận" | Nghe sai và không tra tài liệu |

## 3. Tổng hợp

| Chỉ số | Giá trị |
| --- | --- |
| Trả lời đúng tài liệu (trong phạm vi), ngay lần hỏi đầu | 10 / 12 |
| Trả lời đúng tài liệu (trong phạm vi), tính cả hỏi lại | 12 / 12 |
| Từ chối đúng (ngoài phạm vi) | 3 / 3 |
| Câu bịa thông tin | 0 ở phiên C (7 lượt); trước khi sửa: 1 ở phiên A, 3 ở phiên tuning số 1 |
| Lỗi STT (nghe sai làm hỏng câu trả lời) | 2 câu ở phiên C (câu 5 và câu 9) |
| Latency phiên C (s) | trung vị 7.93; trung bình 19.35 vì có một lượt 85.0 |
| Latency trung bình phiên T / phiên A (s) | 12.94 / 15.28 |

Lượt 85 giây là câu hỏi thời tiết ở phiên C. Người dùng nói ba lần; STT nghe đúng ở lần cuối nhưng bot chỉ
xử lý mảnh đầu "ngày mai tới nào" rồi từ chối. Lời từ chối phù hợp nhưng không dựa trên câu đầy đủ, nên bảng
trên dùng kết quả của phiên A. Nguyên nhân chưa được xác định.

Ba phiên T, A và C không chạy cùng một phiên bản code, nên bảng ở mục 2 chưa phải một lần đánh giá trọn vẹn
của phiên bản cuối. Trong 15 câu, 3 câu (5, 9, 10) được đo bằng phiên bản cuối.

## 4. Phân tích lỗi

### Lỗi 1: LLM bịa vì bỏ qua bước tra tài liệu (prompt / LLM)

- **Triệu chứng:** bot nói "Việc dùng ChatGPT để viết code không được phép" (phiên tuning 1) và khuyên xoá
  repo khi lộ API key (phiên A).
- **Nguyên nhân:** log không có lượt `search_knowledge` nào ở các câu này. Prompt yêu cầu gọi tool nhưng
  model không luôn tuân theo.
- **Cách sửa:** code tự tra tài liệu trước mỗi câu trả lời và chèn kết quả cho LLM.
- **Kết quả:** phiên C có 7 lượt và lượt nào cũng có kết quả tra cứu; không thấy câu trả lời bịa.

### Lỗi 2: Whisper tự sinh câu khi chỉ có tiếng ồn (STT)

- **Triệu chứng:** log có "Cảm ơn các bạn đã theo dõi và hẹn gặp lại", "Hãy subscribe cho kênh..." dù người
  dùng không nói.
- **Nguyên nhân:** tiếng ồn vượt ngưỡng VAD. Các đoạn bị bịa đo được từ -43 đến -63 dBFS, trong khi câu
  nói thật từ -21 đến -38 dBFS. Điểm tin cậy của Whisper không phân biệt được hai loại.
- **Cách sửa:** lọc theo câu trong `stt_filter.py`, tăng `VAD_CONFIDENCE` lên 0.8 và `VAD_START_SECS` lên 0.3.
- **Đề xuất tiếp:** chặn theo độ to, ví dụ bỏ đoạn dưới -42 dBFS.

### Lỗi 3: Phản hồi chậm và giọng đứt quãng (TTS / phần cứng)

- **Triệu chứng:** latency 8–15 giây, giọng đứt giữa câu.
- **Nguyên nhân:** Piper tạo xong cả câu mới phát, mất trung bình 5–7 giây mỗi lượt. CPU bị ghìm còn
  khoảng 47% tốc độ; lúc chậm nhất, Piper cần 13,8 giây để tạo 10,2 giây âm thanh.
- **Đã sửa một phần:** tắt smart-turn và giới hạn Piper 2 luồng. Giữa hai phiên thử trước và sau khi tắt
  smart-turn, latency trung bình giảm từ 14.23 xuống 7.62 giây.
- **Còn tồn tại:** giọng vẫn đứt. Đề xuất chuyển TTS lên máy chủ (ví dụ Cartesia) hoặc chạy trên máy mạnh hơn.

### Ghi chú về ngắt lời

Ở phiên quay video, người dùng nói chen 12 giây sau khi bot bắt đầu đọc tiêu chí chấm. Câu trả lời đang đọc bị
huỷ và bot chuyển sang câu mới. Log lúc đó báo "bot bị ngắt 0 lần" vì lượt bị ngắt có nội dung rỗng nên không
được ghi; lỗi này đã sửa trong `bot.py` sau phiên đó.

Ngoài ra, STT hay nghe "repo" thành "Red Bull" và "API key" thành "API ghi". Các từ tiếng Anh xen trong
câu tiếng Việt là điểm yếu chính còn lại của phần nghe.
