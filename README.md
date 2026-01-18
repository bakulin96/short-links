# Short Links — сервис коротких ссылок (Django + DRF)

Проект-тестовое задание: сервис сокращения ссылок с API, редиректом, статистикой кликов, импортом/экспортом Excel и генерацией QR-кодов (SVG/PDF).

## Возможности

- Создание короткой ссылки (одиночно)
- Редирект по коду + учёт кликов
- Шаблоны генерации кода + `payload`
- Batch import: загрузка `.xlsx`, обработка в фоне (worker)
- Batch export: выгрузка результата `.xlsx`
- QR-коды:
  - для одиночной ссылки: `qr.svg` и `qr.pdf`
  - для батча: `qrs.zip` (SVG + PDF для каждой ссылки)

---

## 1) Запуск без Docker (Windows / PowerShell)

Для упрощения в рамках тестового можно включить встроенный polling-воркер. В реальном проекте заменяется на Celery/Redis

### 1.1. Создать `.env` в корне проекта

```env
DJANGO_SECRET_KEY=django-insecure-dev-secret-key
DJANGO_DEBUG=1
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,0.0.0.0
PUBLIC_BASE_URL=http://127.0.0.1:8000

# Локальный авто-обработчик batch (опционально)
BATCH_WORKER_ENABLED=1
BATCH_WORKER_POLL_SECONDS=2
```

> `PUBLIC_BASE_URL` используется для формирования абсолютных URL в ответах (`short_url`, `export_url`, `qrs_url`, ссылки на QR).

### 1.2. Установить зависимости

```powershell
py -3.12 -m poetry install
```

### 1.3. Применить миграции

```powershell
py -3.12 -m poetry run python manage.py migrate
```

### 1.4. Создать суперпользователя (админка)

```powershell
py -3.12 -m poetry run python manage.py createsuperuser
```

Админка: `http://127.0.0.1:8000/admin/`

### 1.5. Запустить сервер

```powershell
py -3.12 -m poetry run python manage.py runserver
```

DRF UI: `http://127.0.0.1:8000/api/`

### 1.6. Запустить тесты

```powershell
py -3.12 -m poetry run pytest -q
```

### 1.7. Batch worker (локально) — варианты

**Вариант A (авто-воркер внутри `runserver`, только для локалки):**  
установи в `.env`:

```env
BATCH_WORKER_ENABLED=1
BATCH_WORKER_POLL_SECONDS=2
```

и запускай `runserver` как обычно.

**Вариант B (вручную одной командой):**

```powershell
py -3.12 -m poetry run python manage.py process_batches
```

---

## 2) Запуск через Docker

### 2.1. Подготовить `.env`

Создай `.env` (аналогично локальному). Если меняешь порт web на хосте, обнови `PUBLIC_BASE_URL`.

Пример для стандартного порта 8000:

```env
DJANGO_SECRET_KEY=django-insecure-dev-secret-key
DJANGO_DEBUG=1
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,0.0.0.0
PUBLIC_BASE_URL=http://127.0.0.1:8000
```

### 2.2. Сборка и запуск

```powershell
docker compose up -d --build
docker compose ps
```

Открывай:
- DRF UI: `http://127.0.0.1:8000/api/`
- Admin: `http://127.0.0.1:8000/admin/`

### 2.3. Миграции (в контейнере)

Если миграции не запускаются автоматически при старте контейнера:

```powershell
docker compose exec web python manage.py migrate
```

### 2.4. Создать суперпользователя (в контейнере)

```powershell
docker compose exec web python manage.py createsuperuser
```

### 2.5. Запустить тесты (в контейнере)

```powershell
docker compose exec web pytest -q
```

### 2.6. Логи

```powershell
docker compose logs -f web
docker compose logs -f worker
```

### 2.7. Остановить / удалить контейнеры

```powershell
docker compose down
```



## 3) Ручная проверка через DRF UI (без фронта)

Открой `http://127.0.0.1:8000/api/` и используй формы.

### Health

```http
GET /api/health/
```

### Создание ссылки (без шаблона)

```http
POST /api/links/
Content-Type: application/json

{
  "target_url": "https://example.com"
}
```

Ответ содержит: `id`, `code`, `target_url`, `short_url`, `qr_svg_url`, `qr_pdf_url`.

### Редирект по коду

```http
GET /<code>/
```

(Если включён legacy-роут)
```http
GET /r/<code>/
```

### Статистика кликов

```http
GET /api/links/<id>/stats/
```

### QR для одной ссылки

```http
GET /api/links/<id>/qr.svg
GET /api/links/<id>/qr.pdf
```

---

## 4) Шаблоны ссылок (LinkTemplate) + payload

### 4.1. Создать шаблон (через admin)

1) Открой `http://127.0.0.1:8000/admin/`
2) Раздел **Шаблоны ссылок** → **Добавить**

Пример:
- `name`: `client`
- `pattern`: `client-{client_id}-{rand:6}`

Поддерживаемые плейсхолдеры:
- `{uuid}`
- `{rand:N}`
- `{key}` — берётся из `payload` (например `{client_id}`)

### 4.2. Создать ссылку с шаблоном

```http
POST /api/links/
Content-Type: application/json

{
  "target_url": "https://example.com",
  "template_name": "client",
  "payload": {"client_id": "777"}
}
```

---

## 5) Batch import (Excel)

### 5.1. Создать батч (multipart)

```http
POST /api/batches/
Content-Type: multipart/form-data

file=<xlsx>
template_id=<uuid>               # опционально
template_name=client             # опционально
default_payload={"foo":"bar"}    # опционально, валидный JSON-объект
```

⚠️ В DRF UI поле `default_payload` должно быть валидным JSON.  
Если не нужно — оставь пустым или укажи `{}`.

Ответ содержит:
- `status_url` — проверка прогресса
- `export_url` — скачать итоговый Excel
- `qrs_url` — скачать ZIP с QR

### 5.2. Статус батча

```http
GET /api/batches/<id>/
```

Поля: `status`, `total_rows`, `processed_rows`, `success_rows`, `failed_rows`, `export_url`, `qrs_url`, `is_ready`.

### 5.3. Скачать результаты

```http
GET /api/batches/<id>/export/
GET /api/batches/<id>/qrs/
```

### 5.4. Формат Excel

Поддерживаемые колонки:
- `url` или `source_url` (обязательна)
- `payload` (опционально, JSON строкой)

Если заголовка нет — первая колонка считается URL.

---

## 6) Генерация тестового Excel

Скрипт:
- `scripts/generate_test_xlsx.py`

Пример (5000 строк, payload включён, ~2% битых строк):

```powershell
py -3.12 scripts/generate_test_xlsx.py --rows 5000 --with-payload --invalid-rate 0.02 --out big_test.xlsx
```

---

## Быстрые команды (шпаргалка)

### Локально
```powershell
py -3.12 -m poetry install
py -3.12 -m poetry run python manage.py migrate
py -3.12 -m poetry run python manage.py createsuperuser
py -3.12 -m poetry run python manage.py runserver
py -3.12 -m poetry run pytest -q
```

### Docker
```powershell
docker compose up -d --build
docker compose exec web python manage.py migrate
docker compose exec web python manage.py createsuperuser
docker compose exec web pytest -q
docker compose logs -f web
docker compose down
```
