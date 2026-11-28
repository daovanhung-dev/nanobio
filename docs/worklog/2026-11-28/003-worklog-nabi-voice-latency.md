Commit de xuat: perf(iot): giam do tre tra loi giong noi Nabi ESP

# Worklog - Giảm độ trễ trả lời giọng nói Nabi ESP

## Thời gian

- Ngày: 2026-11-28
- Timezone: Asia/Bangkok

## Phạm vi

- Loại task: coding
- Module chính: backend IoT voice, Nabi ESP cloud WebSocket v3.
- Yêu cầu: giảm thời gian chờ câu trả lời có nội dung sau khi người dùng dừng nói; ưu tiên P50 dưới 1 giây cho câu hỏi tiếng Việt ngắn.

## Đã làm

- Bắt đầu nhận dạng transcript tạm trong khi ESP đang gửi audio; giới hạn tối đa bốn lần nhận dạng tạm mỗi lượt.
- Khi hai transcript tạm liên tiếp ổn định, chuẩn bị câu trả lời bằng luồng token Ollama và tổng hợp từng câu bằng Piper trong lúc người dùng còn nói.
- Chỉ phát sau khi có transcript cuối. Nếu nội dung transcript khác, hủy kết quả tạm và tạo lại theo transcript cuối.
- Giữ nguyên protocol v3; gửi transcript hiển thị và văn bản assistant tích lũy theo câu; gửi `tts.stop` khi luồng kết thúc hoặc lỗi sau khi phát bắt đầu.
- Tái sử dụng HTTP client tới speech worker trong cùng lượt và thêm log thời gian cho STT, token LLM đầu, câu TTS đầu và frame audio đầu gửi từ backend. Log không chứa transcript hoặc audio.
- Làm rõ trong backend context rằng cloud WebSocket v3 dùng speech worker backend cho STT/TTS; tách riêng khỏi đường voice local/offline.
- Thêm kiểm thử transcript khớp/khác, TTS theo câu và gửi `tts.stop` nếu tổng hợp câu sau lỗi sau khi phát đã bắt đầu.

## File đã sửa

- `backend/src/nanobio_backend/modules/iot/voice.py`
- `backend/tests/test_iot_api.py`
- `backend/.agents/project/03-technology.md`
- `backend/.agents/project/05-api-contract.md`
- `docs/worklog/2026-11-28/003-worklog-nabi-voice-latency.md`

## Kiểm chứng

- `uv run ruff check .` (tại `backend/`): PASS.
- `uv run ruff format --check .` (tại `backend/`): PASS.
- `uv run mypy src/nanobio_backend` (tại `backend/`): PASS - 111 source files.
- `uv run pytest` (tại `backend/`): PASS - 97 passed, 2 skipped.
- `git diff --check`: PASS.
- `systemctl is-active nanobio-backend nanobio-iot-speech-worker`: cả hai inactive trong môi trường hiện tại.

## Giới hạn / việc cần kiểm tra tiếp

- Chưa deploy/restart backend và speech worker; chưa đo P50/P95 trên ESP thật. Log `stop_to_first_packet_ms` đo lúc backend gửi frame đầu qua WebSocket, chưa đo lúc loa ESP phát ra âm thanh.
- Sau khi chạy dịch vụ mới, kiểm tra 20 câu hỏi ngắn tiếng Việt, mỗi câu lặp 3 lần; đối chiếu thời điểm `listen.stop`, log frame đầu phía ESP và độ chính xác câu trả lời. Chỉ xác nhận mục tiêu P50 < 1 giây nếu số đo thiết bị đạt.

## Tự đánh giá và tối ưu phiên sau

- Chất lượng đầu ra: tốt - giảm tuần tự hóa STT → LLM → TTS bằng chuẩn bị tạm và phát audio theo câu, vẫn xác thực transcript cuối trước khi phát.
- Mức độ hoàn thành: code và test hoàn tất; benchmark trên phần cứng còn chờ dịch vụ được triển khai/chạy.
- Bằng chứng: 97 backend tests, 2 skipped, Ruff, format check và mypy đều pass.
- Điểm chưa xác minh: tốc độ thực tế trên board/loa và P50/P95; test dùng fake provider nên không thay cho benchmark thật.
- Tối ưu phiên sau: đo stage trên cùng bộ câu hỏi và cùng cấu hình backend; không dùng latency từ fake provider để suy ra hiệu năng thiết bị.
- Task-skill cần đọc lần sau: `.codex/task-skills/coding.md`.
