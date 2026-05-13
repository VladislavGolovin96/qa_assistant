# Sequence Diagram — QA Assistant

**Описание:** полный флоу обработки запроса от пользователя до результата  
**Нотация:** UML Sequence Diagram  

---

## Участники

| Участник | Тип | Описание |
|---|---|---|
| User | Person | QA-инженер или разработчик |
| Orchestrator | Component | Управляет графом, инициализирует AgentState |
| Analyzer | Component | Парсит входной артефакт → нормализованный JSON |
| TestGen | Component | Генерирует тест-кейсы по контексту |
| Critic | Component | Оценивает качество, возвращает score + feedback |
| Reporter | Component | Форматирует финальный вывод |
| Ollama | External System | LLM-сервер, модель qwen2.5-coder:7b |

---

## Основной флоу

```
User          Orchestrator   Analyzer      TestGen       Critic        Reporter      Ollama
 │                │              │             │             │             │             │
 │──input──────▶ │              │             │             │             │             │
 │    (spec|code) │              │             │             │             │             │
 │                │──analyze()──▶│             │             │             │             │
 │                │              │──LLM call──────────────────────────────────────────▶│
 │                │              │   extract entities        │             │             │
 │                │              │◀─────────────────────────────────────── JSON ───────│
 │                │◀─AgentState──│             │             │             │             │
 │                │──generate()───────────────▶│             │             │             │
 │                │              │             │──LLM call──────────────────────────────▶│
 │                │              │             │   gen test cases          │             │
 │                │              │             │◀──────────────────────── list ──────────│
 │                │              │             │──review()──▶│             │             │
 │                │              │             │             │──LLM call──────────────▶│
 │                │              │             │             │   evaluate  │             │
 │                │              │             │             │◀─────────── score+fb ────│
 │                │              │             │             │             │             │
```

---

## Условный блок: цикл Critic → TestGen

```
alt [score < 0.7 AND iteration < 2]
    Critic ──needs_revision──▶ TestGen
    TestGen ──LLM call (regenerate)──▶ Ollama
    Ollama ──updated test_cases──▶ TestGen
    TestGen ──review()──▶ Critic
    (повторяется максимум 2 раза)

[score ≥ 0.7 OR iteration = 2]
    Critic ──approved──▶ Orchestrator
end
```

**Логика маршрутизации:**

```python
def route_after_critic(state: AgentState) -> Literal["testgen", "reporter"]:
    if state["critic_score"] < 0.7 and state["iteration"] < 2:
        return "testgen"
    return "reporter"
```

---

## Завершение флоу

```
Orchestrator   Reporter      User
     │             │           │
     │──format()──▶│           │
     │             │           │
     │◀─ Markdown ─│           │
     │                         │
     │──test cases────────────▶│
```

Reporter упаковывает тест-кейсы в Markdown или JSON, добавляет метаданные:
- время генерации
- версия модели
- coverage score от Critic
- source_type (spec | code)

---

## Observability

Каждый LLM-вызов (`Analyzer → Ollama`, `TestGen → Ollama`, `Critic → Ollama`) асинхронно отправляет трейс в Langfuse. Трейс содержит:
- входной промпт
- системный промпт агента
- ответ модели
- латентность
- количество токенов (input / output)

---

## Граничные случаи

| Ситуация | Поведение |
|---|---|
| Ollama недоступен | Orchestrator возвращает ошибку с описанием |
| Analyzer не смог распарсить входные данные | Возвращает частичный контекст с флагом `parse_warning` |
| Critic дал низкий score после 2 итераций | Reporter всё равно формирует отчёт, добавляет `quality_warning` |
| Пустой входной артефакт | Orchestrator возвращает ошибку валидации до запуска агентов |