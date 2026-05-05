# FreedomTestTask

REST API сервис для управления заметками, построенный на FastAPI с асинхронной обработкой через RabbitMQ.

## Стек

- **FastAPI** — HTTP API
- **PostgreSQL** — основное хранилище
- **RabbitMQ** — асинхронная обработка операций (RPC-паттерн)
- **Redis** — двухуровневый кэш (L1 in-memory + L2 Redis)
- **Alembic** — миграции БД

## Архитектурные паттерны

| Паттерн | Где применён |
|---|---|
| RabbitMQ RPC | Все CRUD-операции с заметками |
| Multi-level Cache (Write-Through + Cache Tags) | `app/cache/` |
| Circuit Breaker | `app/core/circuit_breaker.py` |
| Retry + Exponential Backoff | `app/core/retry.py` |
| UnitOfWork + Repository | `app/db/` |
| Rate Limiting | `app/core/limiter.py` |
| Graceful Shutdown | `app/main.py` — lifespan с таймаутом 30s |

## Запуск

### Docker Compose (рекомендуется)

```bash
cp .env.example .env
docker compose up --build
```

### Локально

```bash
# Зависимости
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Инфраструктура (PostgreSQL, RabbitMQ, Redis должны быть запущены)
# Применить миграции
alembic upgrade head

# Запустить worker (отдельный терминал)
python worker.py

# Запустить API
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## Переменные окружения

```env
DB_HOST=localhost
DB_PORT=5432
DB_NAME=notes_db
DB_USER=postgres
DB_PASSWORD=postgres

RABBITMQ_URL=amqp://guest:guest@localhost:5672/

CACHE_BACKEND=redis        # redis | memory
REDIS_URL=redis://localhost:6379

SECRET_KEY=your-secret-key
```

## API

Документация доступна по адресу `http://localhost:8000/docs` после запуска.

### Аутентификация

| Метод | Эндпоинт | Описание | Лимит |
|---|---|---|---|
| POST | `/api/v1/auth/register` | Регистрация | 5/мин |
| POST | `/api/v1/auth/login` | Вход | 10/мин |
| POST | `/api/v1/auth/refresh` | Обновление токена | — |
| POST | `/api/v1/auth/logout` | Выход | — |
| GET | `/api/v1/auth/me` | Текущий пользователь | — |

### Заметки (требуют Bearer токен)

| Метод | Эндпоинт | Описание |
|---|---|---|
| GET | `/api/v1/notes` | Список заметок (фильтры: search, is_archived, tags) |
| POST | `/api/v1/notes` | Создать заметку |
| GET | `/api/v1/notes/{id}` | Получить заметку |
| PATCH | `/api/v1/notes/{id}` | Обновить заметку |
| POST | `/api/v1/notes/{id}/archive` | Архивировать |
| DELETE | `/api/v1/notes/{id}` | Удалить |

### Health checks

| Эндпоинт | Описание |
|---|---|
| `GET /api/v1/health/live` | Liveness — сервис запущен |
| `GET /api/v1/health/ready` | Readiness — DB, RabbitMQ, Redis, Circuit Breaker |

## Тесты

```bash
pytest
```
