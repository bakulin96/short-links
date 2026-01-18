# PLAN — Short Links (тестовое)

## Цель
Сервис коротких ссылок на Django + DRF:
- ручное создание
- редирект + статистика
- массовые операции через Excel + выгрузка результата + QR (SVG/PDF)
- django-admin
- большие файлы (тысячи строк) обрабатываются корректно

---

## Этап A — База проекта (готово/проверить)
- [ ] Poetry, зависимости, запуск Django
- [ ] health endpoint `/api/health/`
- [ ] pytest настроен (pytest.ini) и хотя бы 1 тест на health
**Критерий:** сервер стартует, `pytest -q` зелёный.

---

## Этап B — Ядро: ссылки, шаблоны, редирект, статистика
### Модели + админка
- [ ] LinkTemplate (UUID, name unique, pattern, created_at)
- [ ] ShortLink (UUID, code unique, target_url, payload JSON, template FK nullable, created_at, is_active)
- [ ] ClickEvent (short_link FK, created_at, ip/user_agent optional)
- [ ] django-admin: list_display/search/filter

### Генерация кода
- [ ] service `shortener/services/codegen.py`
- [ ] placeholders: {uuid}, {rand:N}, {key} из payload
- [ ] нормализация символов в URL-safe, non-empty
- [ ] уникальность: DB unique + retry/IntegrityError

### API + Redirect
- [ ] POST /api/links/ (target_url + optional template + payload)
- [ ] GET /api/links/
- [ ] GET /api/links/{id}/stats/ (кол-во кликов)
- [ ] GET /r/{code} -> 302 + запись клика

### Тесты
- [ ] создание ссылки (API)
- [ ] редирект увеличивает статистику
- [ ] генерация кода по шаблону

**Критерий:** основной функционал закрыт, тесты зелёные.

---

## Этап C — Excel импорт (большие файлы)
### Модели батча
- [ ] ImportBatch (файл, статус, progress, created_at, result_export, result_qr_zip)
- [ ] ImportRow (batch FK, source_url, payload, status/error, short_link FK)

### API
- [ ] POST /api/batches/ (upload xlsx) -> batch_id
- [ ] GET /api/batches/{id}/ (status + progress)

### Обработка больших файлов
- [ ] management command `process_batches`:
  - [ ] читать xlsx `openpyxl(read_only=True)`
  - [ ] обработка чанками (например 500-1000)
  - [ ] bulk_create/bulk_update
  - [ ] select_for_update(skip_locked=True) (если делаем несколько воркеров)

### Тесты
- [ ] загрузка файла создаёт batch
- [ ] команда обработки создаёт ссылки и проставляет статусы

**Критерий:** тысячи строк не обрабатываются в HTTP, есть прогресс.

---

## Этап D — Экспорт + QR (SVG/PDF)
- [ ] export.xlsx по батчу (source_url, code, short_url, status, error)
- [ ] qrs.zip: для каждой ссылки QR в SVG и PDF
- [ ] endpoints скачивания:
  - [ ] GET /api/batches/{id}/export/
  - [ ] GET /api/batches/{id}/qrs/
- [ ] тесты на формирование файлов (минимально)

---

## Этап E — Полировка для сдачи
- [ ] docker-compose (db + web + опционально worker)
- [ ] README.md: запуск, API примеры, структура входного Excel
- [ ] базовая проверка линтерами (ruff) — по желанию
- [ ] аккуратные коммиты (Conventional Commits)
