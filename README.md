# Сервис коротких ссылок

Проект на Django + DRF.

Фичи:
- ручные ссылки + редирект
- статистика кликов
- шаблоны кода + payload
- batch import/export Excel
- QR (SVG/PDF)

## Локальный запуск (Windows / PowerShell)

1) Создай `.env` (пример ниже, можно взять из `.env.example`):

```
DJANGO_SECRET_KEY=django-insecure-dev-secret-key
DJANGO_DEBUG=1
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,0.0.0.0
PUBLIC_BASE_URL=http://127.0.0.1:8000
BATCH_WORKER_ENABLED=1
BATCH_WORKER_POLL_SECONDS=2
```

2) Установи зависимости и миграции:

```
py -3.12 -m poetry install
py -3.12 -m poetry run python manage.py migrate
```

3) Запусти сервер:

```
py -3.12 -m poetry run python manage.py runserver
```

4) Прогон тестов:

```
py -3.12 -m poetry run pytest -q
```

## Ручная проверка через DRF UI

Открой `http://127.0.0.1:8000/api/` и используй формы.

### Создание ссылки без шаблона

```
POST /api/links/
{
  "target_url": "https://example.com"
}
```

Ожидается ответ: `id`, `code`, `target_url`, `short_url`, `qr_svg_url`, `qr_pdf_url`.

### Создание ссылки с шаблоном

```
POST /api/links/
{
  "target_url": "https://example.com",
  "template_name": "client",
  "payload": {"client_id": "777"}
}
```

### Редирект

```
GET /<code>/
```

Legacy редирект:

```
GET /r/<code>/
```

### Статистика

```
GET /api/links/<id>/stats/
```

### QR для одной ссылки

```
GET /api/links/<id>/qr.svg
GET /api/links/<id>/qr.pdf
```

## Batch import

### Создание батча (multipart)

```
POST /api/batches/
file=<xlsx>
template_id=<uuid>              // опционально
template_name=client            // опционально
default_payload={"foo":"bar"}   // опционально, JSON строкой
```

Ответ содержит:
`status_url`, `export_url`, `qrs_url`.

### Статус батча

```
GET /api/batches/<id>/
```

Поля: `export_url`, `qrs_url`, `is_ready`.

### Скачать результаты

```
GET /api/batches/<id>/export/
GET /api/batches/<id>/qrs/
```

### Формат Excel

Колонки:
- `url` или `source_url` (обязательна)
- `payload` (опционально, JSON строкой)

Если заголовка нет, первая колонка считается URL.

## Генерация тестового Excel

Скрипт:

```
scripts/generate_test_xlsx.py
```

Пример:

```
py -3.12 scripts/generate_test_xlsx.py --rows 5000 --with-payload --invalid-rate 0.02 --out big_test.xlsx
```

## Docker

Запуск:

```
docker compose up --build
```

Сервисы:
- `web` (Django)
- `worker` (python manage.py process_batches)
- `db` (postgres:16)

Используется общий `media` volume для экспортов и QR.
