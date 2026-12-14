Commit de xuat: docs(worklog): ghi nhan iPhone PWA parity release

# Worklog - Hoàn thiện và triển khai iPhone PWA parity

## Thoi gian

- Ngay: 2026-12-15
- Bat dau: nối tiếp phiên 2026-12-14; thời điểm bắt đầu chính xác không có trong snapshot
- Ket thuc: khoảng 00:13
- Timezone: Asia/Bangkok

## Pham vi

- Loai task: coding
- Module chinh: Flutter Web/PWA, onboarding, Food Scan, lifestyle schedule, Web Push backend/worker, PostgreSQL/Alembic, Nginx static release
- Yeu cau goc: triển khai kế hoạch giúp bản web tạm thời phục vụ khách hàng
  iPhone trong lúc chưa có bản App Store, giữ rõ các giới hạn do browser/API.

## Da lam

- Thêm install gate cho route khách hàng trên iPhone/iPad browser; yêu cầu mở
  từ Home Screen PWA trước sign-in/onboarding/data entry. Route `/admin` được
  loại khỏi gate. Hướng dẫn nêu khác biệt storage giữa Safari và PWA.
- Thêm media storage abstraction: native tiếp tục dùng file path; web lưu ảnh
  Food Scan và ảnh proof lịch trình trong IndexedDB.
- Onboarding browser TTS có lựa chọn bật/tắt, mặc định tắt; nội dung chữ vẫn
  hiển thị.
- Web Push reminder mang same-origin task route; notification có luồng mở nhiệm
  vụ/để sau và Flutter fallback prompt khi iOS không hiện action button.
- Giữ web equivalent cho Sleep Safety (foreground-only, gọi do người dùng chủ
  động) và checkout (VietQR/manual review); không tuyên bố browser có toàn bộ
  API native.
- Tạo migration nullable `target_path`, cập nhật API và worker. Backup DB trước
  khi migration; database production đã ở `0012_web_push_target_path`.
- Tạo backend release `nabi-web-20261215-01`, static release `20261215-01`,
  giữ release trước để rollback. Cập nhật systemd drop-in, chuyển static symlink
  nguyên tử và giữ timer Web Push đang hoạt động.
- Public production smoke xác nhận API/database ready, COOP/COEP headers, PWA
  asset 200, Web Push worker result success và hash service worker khớp build.

## File code/docs da sua

- `lib/core/platform/pwa_install_gate.dart` và `pwa_launch_context*.dart` -
  thêm gate và phát hiện standalone browser context.
- `lib/core/storage/media/` - thêm giao diện media store, triển khai native và
  IndexedDB web.
- `lib/app_versions/v3/features/food_scan/` - chuyển ảnh Food Scan sang media
  store đa nền tảng.
- `lib/app_versions/v1/features/lifestyle_schedule/` - lưu/đọc/upload ảnh proof
  bằng bytes để web không phụ thuộc `dart:io`.
- `lib/app_versions/v1/features/onboarding/` - thêm browser speech opt-in.
- `lib/app_versions/v1/services/notifications/`, `lib/app/router/` và
  `web/push/push_service_worker.js` - đồng bộ deep link và open/defer behavior.
- `backend/src/nanobio_backend/` và
  `backend/alembic/versions/0012_web_push_target_path.py` - lưu route trong
  reminder và mở rộng payload worker.
- `test/` và `backend/tests/test_web_push.py` - cập nhật kiểm thử media, flow
  lịch và validation Web Push.
- `docs/features/iphone-pwa-parity/001-feature-iphone-pwa-parity.md`, hai
  checklist dự án và worklog này - ghi contract, giới hạn, evidence và phần
  device acceptance còn thiếu.

## Tai lieu lien quan

- `.codex/AGENTS.md`, `.codex/workflows/coding.md`,
  `.codex/task-skills/coding.md`, `.codex/DOCS_WORKFLOW.md`
- `docs/worklog/2026-11-14/001-worklog-flutter-web-parity.md`
- `docs/worklog/2026-11-27/001-worklog-admin-backend-release.md`

## Commands

- Focused Flutter tests (5 files): PASS, 22 tests.
- `dart analyze` trên các Dart file thay đổi: PASS, không có issue.
- `flutter build web --release --no-wasm-dry-run`: PASS, `build/web` hoàn tất.
- Backend Ruff trên file đã đổi: PASS.
- `backend/.venv/bin/python -m pytest backend/tests/test_web_push.py`: PASS,
  5 tests.
- `node --check web/push/push_service_worker.js`: PASS.
- `alembic heads`: PASS, một head `0012_web_push_target_path`.
- PostgreSQL custom-format backup + `pg_restore --list`: PASS trước migration.
- Production `alembic upgrade head`: PASS; production revision `0012`.
- `systemd-analyze verify nanobio-backend.service nanobio-web-push.service
  nanobio-web-push.timer`: PASS; chỉ có warning CPUAccounting từ unit XFS hệ thống.
- Backend service active; `/health/live` và `/health/ready` trả live/ready;
  OpenAPI chứa `target_path`.
- Web Push timer active; scheduled worker `Result=success`, exit status 0.
- HTTPS production: `/health/ready`, `/`, `/version.json` và
  `/push/push_service_worker.js` trả 200; COOP/COEP headers đúng; public worker
  SHA-256 khớp `build/web/push/push_service_worker.js`.
- `git diff --check`: PASS.
- `python3 .codex/tools/update_worklog_learning.py --write` and `--check`: PASS;
  generated history/task-skill files match the new worklog.
- `.codex/tools/validate_codex_integrity.ps1`: SKIPPED because PowerShell is not
  installed; targeted worklog-link checks and `git diff --check` pass.
- Full `flutter analyze`: còn lỗi có sẵn ngoài phạm vi tại
  `integration_test/ai_chat_local_runtime_smoke_test.dart` (import và class
  `LocalAiRuntimeService` không tồn tại); analyzer trên toàn bộ file thay đổi
  vẫn PASS.
- Alembic offline `upgrade head --sql`: FAIL ở migration cũ
  `0002_nullable_admin_phone.py` do `inspect()` dùng với Alembic MockConnection;
  migration mới đã chạy online thành công trên production.
- Physical iPhone/iOS PWA acceptance: chưa chạy vì runner không có iPhone gắn
  kèm.

## Loi/Rui ro

- Da fix: Web Push worker production trước đây trỏ release 2026-11-14 trong khi
  API ở release 2026-11-27; cả hai hiện dùng source release 2026-12-15.
- Chua fix: chưa thể xác nhận UX trên iPhone thật; iOS/browser còn kiểm soát
  quyền thông báo, thời điểm push, notification action buttons và quota storage.
- Can kiem tra tiep: cài PWA trên iPhone và chạy flow sign-in, reopen media,
  push open/defer, TTS, camera, Sleep Safety foreground và checkout.

## Ty le hoan thanh

- Hoan thanh: source, web build, backend migration, production API/worker và
  static site đã triển khai; smoke checks đạt.
- Dang do: iPhone device acceptance và các khác biệt cố hữu của browser so với
  native app.

## Tu danh gia va toi uu phien sau

- Chat luong dau ra: tốt - code, migration và static asset đã được kiểm tra trên
  production; giữ được rollback release.
- Muc do hoan thanh task: production implementation hoàn tất; không claim parity
  100% native vì còn browser/device acceptance và giới hạn iOS.
- Bang chung kiem chung: Flutter tests/analyze/build; backend tests/Ruff; backup
  và online migration; service health; public HTTPS checks và hash match.
- Diem ton token/chua toi uu: cần nhiều bước xác minh qua SSH do prod dùng
  password SSH và tách riêng API/worker/static release.
- Cach toi uu cho phien sau: cấp SSH key cho deploy account và giữ script rollout
  có preflight, hash check, health probes, symlink rollback.
- Task-skill can doc lan sau: `.codex/task-skills/coding.md`
