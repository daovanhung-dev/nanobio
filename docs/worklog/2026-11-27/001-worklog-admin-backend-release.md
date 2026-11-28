Commit de xuat: docs(worklog): ghi nhan phien release backend-admin-web

# Worklog - Release backend va Admin Web production

## Thoi gian

- Ngay: 2026-11-27
- Bat dau: truoc 21:25 (timestamp artifact dau tien; moc bat dau chinh xac khong co trong snapshot)
- Ket thuc: 21:50
- Timezone: Asia/Bangkok

## Pham vi

- Loai task: coding
- Module chinh: backend `meal_catalog`, Admin Web, PostgreSQL/Alembic, systemd, Nginx
- Yeu cau goc: nap context NanoBio, cap nhat source Backend va Web, trien khai theo plan da xac nhan

## Da lam

- Chon `main` tai `afd72fd2` lam source base; giu endpoint production `GET /api/v1/meal-catalog` va cac dieu kien duyet/phan trang hien hanh.
- Bo sung model, query, view, router va API tests cho `meal_catalog`; bo sung migration merge lich su local va production. Revision merge dung ID `0011_merge_prod_histories` de tuong thich cot Alembic `version_num` dai 32 ky tu.
- Cau hinh Admin Web build duoi `/admin/`, trong khi giu `/NanoBioAI/` lam mac dinh cho GitHub Pages.
- Tao backend release rieng tai `/opt/nanobio/releases/nabi-web-20261127-01`; khong ghi de checkout production cu co thay doi rieng.
- Sao luu PostgreSQL truoc migration tai `/var/backups/nanobio-deploy-20261127/nanobio-before-release-20261127.dump`; custom-format backup da duoc `pg_restore --list` doc thanh cong.
- Dien tap migration tren database rong va database dung lich su production `0010_web_push`; dong du lieu MealCatalog tong hop duoc giu nguyen sau merge.
- Cap nhat production Alembic toi `0011_merge_prod_histories`; ap dung drop-in systemd cho Backend va speech worker; route Nginx `/admin/` toi release moi.
- Chuyen Admin symlink toi release `20261127-01`. Giu trang Nabi tai `/` va duong dan API/health hien tai.
- Xoa hai database dien tap va cac script/archive tam sau khi deploy.

## File code/docs da sua

- `backend/src/nanobio_backend/db/models.py` - them ORM model `MealCatalog` theo schema production.
- `backend/src/nanobio_backend/modules/meal_catalog/` - tao model response, query eligibility/filter/pagination, view va router.
- `backend/src/nanobio_backend/api/v1/router.py` - dang ky meal catalog API.
- `backend/alembic/versions/0009_meal_catalog.py` - migration idempotent cho schema meal catalog.
- `backend/alembic/versions/0010_web_push.py` - lich su migration web push production.
- `backend/alembic/versions/0011_merge_production_migration_histories.py` - merge hai nhanh migration voi revision ID ngan.
- `backend/tests/test_meal_catalog_api.py` - kiem tra auth, eligibility, bo loc, phan trang va validation.
- `backend/.agents/modules/README.md` - cap nhat module index.
- `admin-web/vite.config.ts`, `admin-web/src/vite-env.d.ts`, `admin-web/README.md` - ho tro Vite base path theo moi truong.
- `docs/worklog/2026-11-27/001-worklog-admin-backend-release.md` - ghi nhan thay doi va bang chung.
- Ngoai checkout: systemd drop-ins cho hai service va `/etc/nginx/sites-available/nanobio-api.conf`; Nginx route `/admin/` duoc them, `/` khong doi.

## Tai lieu lien quan

- `.codex/AGENTS.md`
- `.codex/workflows/coding.md`
- `.codex/DOCS_WORKFLOW.md`
- `.codex/task-skills/coding.md`
- `backend/.agents/context-map.md`

## Commands

- `uv run ruff check .`: PASS.
- `uv run ruff format --check .`: PASS (159 files).
- `uv run mypy src/nanobio_backend`: PASS (111 files).
- `uv run pytest`: PASS (93 passed, 2 skipped).
- `uv run alembic heads`: PASS; mot head `0011_merge_prod_histories`.
- `npm ci`, `npm run typecheck`, `npm test`: PASS (6 tests).
- `VITE_BASE_PATH=/admin/ VITE_API_BASE_URL= npm run build`: PASS; asset URLs bat dau bang `/admin/assets/`.
- Migration rehearsal: PASS tren database rong va production-history; row meal catalog tong hop duoc bao toan.
- PostgreSQL pre-release dump: PASS; `pg_restore --list` chay duoi user `postgres`; thu muc mode 700 va file mode 600.
- Production `alembic upgrade head`: PASS; revision hien tai la `0011_merge_prod_histories`.
- `systemd-analyze verify nanobio-backend.service nanobio-iot-speech-worker.service`: PASS; co warning tu unit XFS he thong cu ve `CPUAccounting` da bi bo.
- `nginx -t`: PASS.
- Backend, speech worker, Nginx: `active`; backend health/database ready; speech worker `/health` tra ready.
- HTTPS smoke check: PASS; `/admin` redirect toi `/admin/`, Admin HTML, asset va SPA route fallback 200, `/` van la Nabi, health live/ready 200, OpenAPI co `/api/v1/meal-catalog`.
- `python3 tools/validate_docs_source_truth.py`: FAIL - repo hien khong co `docs/audit/source_truth_manifest.json`; khong tao manifest ngoai pham vi release.
- `.codex/tools/validate_codex_integrity.ps1`: SKIPPED - executor khong co `pwsh`; `git diff --check` PASS.
- `git diff --check`: PASS.

## Loi/Rui ro

- Da fix: rehearsal phat hien revision merge dai hon gioi han `varchar(32)` cua `alembic_version.version_num`; rut gon thanh `0011_merge_prod_histories`, dien tap lai va production upgrade deu thanh cong.
- Chua fix (ngoai pham vi release): source-truth validator bao thieu `docs/audit/source_truth_manifest.json`; PowerShell wrapper khong chay duoc tren executor nay do khong co `pwsh`.
- Can kiem tra tiep: phuc hoi hoac tao manifest trong mot phien audit docs rieng. Khong co loi service/runtime; production migration chi ghi nhan merge revision va backup truoc release con duoc luu trong thu muc bao ve.

## Ty le hoan thanh

- Hoan thanh: 100% - source, migration, Backend, speech worker, Admin Web va route production da cap nhat; smoke checks dat.
- Dang do: khong co.

## Tu danh gia va toi uu phien sau

- Chat luong dau ra: tot - thay doi duoc dien tap tren production-history va kiem tra qua endpoint HTTPS truoc khi ket thuc.
- Muc do hoan thanh task: hoan tat source Backend/Web va deploy production theo pham vi da xac nhan.
- Bang chung kiem chung: local lint/typecheck/tests/build; rehearsal hai nhanh migration; verified PostgreSQL backup; production migration head; systemd/Nginx checks; worker readiness; public HTTPS smoke checks.
- Diem ton token/chua toi uu: can nhieu lan xac thuc SSH va xu ly quoting khi chay SQL qua remote shell.
- Cach toi uu cho phien sau: dung SSH key/agent da duoc cap cau hinh va mot remote deploy script co log da loc secret, them health probes vao script rollout.
- Task-skill can doc lan sau: `.codex/task-skills/coding.md`
