# QA Assistant

Мультиагентная система генерации тест-кейсов на основе локальных LLM. Принимает описание функционала или фрагмент кода, возвращает структурированные тест-кейсы с приоритетами и оценкой покрытия.

---

## Что внутри

Пять агентов на LangGraph: **Orchestrator** определяет тип входных данных, **Analyzer** извлекает бизнес-правила и граничные условия, **TestGen** генерирует тест-кейсы, **Critic** оценивает покрытие и при необходимости возвращает на доработку, **Reporter** форматирует финальный отчёт.

Модель: `qwen2.5-coder:7b` через Ollama. Всё локально, без облака.

---

## Стек

- **LangGraph** — граф агентов с conditional edge для цикла Critic → TestGen
- **Ollama** — локальный LLM-сервер, Metal-ускорение на Apple Silicon
- **FastAPI** — REST API + Swagger UI
- **SQLite + ChromaDB** — двухуровневая память (история сессий + векторный поиск)
- **Langfuse** — трейсинг LLM-вызовов каждого агента
- **Prometheus + Grafana** — инфраструктурные метрики

---

## Быстрый старт

### 1. Зависимости

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Ollama

```bash
# Установка
brew install ollama

# Запуск сервера
ollama serve

# Загрузка модели (в отдельном терминале)
ollama pull qwen2.5-coder:7b
```

### 3. Переменные окружения

Создай `.env` в корне репо:

```
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_BASE_URL=http://localhost:3000
```

Если Langfuse не нужен — оставь пустым, система запустится без трейсинга.

### 4. Запуск

```bash
python main.py
```

API доступен на `http://localhost:8000`, Swagger UI — на `http://localhost:8000/docs`.

Prometheus метрики — `http://localhost:8002/metrics`.

---

## Использование

### REST API

```bash
curl -X POST http://localhost:8000/generate \
  -H "Content-Type: application/json" \
  -d '{
    "input": "Функция авторизации блокирует аккаунт после 3 неудачных попыток на 15 минут. Null в полях username или password отклоняется."
  }'
```

### CLI режим

```bash
python main.py --cli
```

### Два режима входных данных

**Спецификация** — текст на естественном языке, user story, acceptance criteria:
```
Пользователь вводит логин и пароль. После 3 неудачных попыток аккаунт блокируется на 15 минут.
```

**Код** — фрагмент на Java, Python, JS:
```java
public boolean login(String user, String pass) {
    if (attempts >= 3) blockAccount();
    return auth.verify(user, pass);
}
```

---

## Структура репо

```
qa_assistant/
├── main.py                    # FastAPI + CLI точка входа
├── requirements.txt
├── docker-compose.yml         # полный стек в контейнерах
├── Dockerfile
├── .env                       # ключи (не коммитить)
│
├── agents/
│   ├── state.py               # AgentState TypedDict
│   ├── base.py                # базовый класс с Langfuse трейсингом
│   ├── orchestrator.py
│   ├── analyzer.py
│   ├── testgen.py
│   ├── critic.py
│   ├── reporter.py
│   └── graph.py               # сборка LangGraph графа
│
├── tools/
│   ├── tools.py               # @tool функции для агентов
│   ├── db.py                  # SQLite
│   ├── vector_store.py        # ChromaDB
│   └── config.py
│
├── observability/
│   ├── logger.py              # structured JSON логи
│   ├── metrics.py             # Prometheus метрики
│   └── prometheus.yml
│
├── evals/
│   └── test_pipeline.py       # pytest suite
│
├── docs/
│   ├── TZ.md
│   ├── memory.md
│   ├── evals.md
│   ├── observability.md
│   ├── architecture/
│   │   ├── C4.md
│   │   └── sequence.md
│   └── research/
│       ├── llm-engines.md
│       ├── models-eval.md
│       └── framework.md
│
├── prompts/
│   └── system_prompts.md
│
├── soul/
│   └── soul.md
│
└── skills/
    └── skills.md
```

---

## Docker Compose

Поднимает полный стек: приложение + Ollama + Langfuse + Prometheus + Grafana.

```bash
# Сначала поднять Langfuse отдельно
cd langfuse && docker compose up -d && cd ..

# Затем основной стек
docker compose up -d
```

Порты:
- `8000` — QA Assistant API
- `8002` — Prometheus метрики
- `3000` — Langfuse UI
- `9090` — Prometheus
- `3001` — Grafana

---

## Запуск тестов

```bash
pytest evals/test_pipeline.py -v
```

---
