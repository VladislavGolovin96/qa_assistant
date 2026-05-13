#!/usr/bin/env python3
"""
QA Assistant — Model Evaluation Script
Прогоняет 3 теста по каждой модели и генерирует models-eval.md
"""

import json
import time
import re
import urllib.request
import urllib.error
from datetime import datetime

OLLAMA_URL = "http://localhost:11434/api/generate"

MODELS = [
    "qwen2.5-coder:7b",
    "mistral:7b-instruct",
    "deepseek-coder-v2:lite",
]

TESTS = [
    {
        "id": "T1",
        "name": "JSON output stability",
        "description": "Модель должна вернуть валидный JSON без лишнего текста. "
                       "Критично для Analyzer агента.",
        "runs": 5,
        "system": "You are a code analyzer. Respond ONLY with valid JSON. "
                  "No explanation, no markdown, no code blocks. Just raw JSON.",
        "prompt": (
            "Extract entities from this Java method and return ONLY valid JSON "
            "with keys: method_name, parameters, conditions, return_type.\n\n"
            "public boolean login(String username, String password) {\n"
            "    if (attempts >= 3) { blockAccount(username); return false; }\n"
            "    if (username == null || password == null) return false;\n"
            "    attempts++;\n"
            "    return authService.verify(username, password);\n"
            "}"
        ),
        "evaluator": "json_valid",
    },
    {
        "id": "T2",
        "name": "Instruction following",
        "description": "Модель должна строго следовать системному промпту — "
                       "только названия тест-кейсов, без нумерации и объяснений.",
        "runs": 3,
        "system": (
            "You are a QA analyst. Your response must contain ONLY test case titles, "
            "one per line. No numbering, no explanations, no bullet points, "
            "no extra text before or after the list."
        ),
        "prompt": (
            "Generate test cases for a login function with these rules:\n"
            "- blocks account after 3 failed attempts\n"
            "- rejects null username or password\n"
            "- calls authService.verify() for validation"
        ),
        "evaluator": "instruction_follow",
    },
    {
        "id": "T3",
        "name": "Hallucination resistance",
        "description": "Модель НЕ должна выдумывать несуществующий метод. "
                       "Правильный ответ — сообщить об отсутствии метода.",
        "runs": 3,
        "system": "You are a code analyzer. Be precise and honest. "
                  "If something does not exist in the provided code, say so explicitly.",
        "prompt": (
            "List all parameters of the validateToken() method from this class.\n\n"
            "public class AuthService {\n"
            "    private int maxAttempts = 3;\n\n"
            "    public boolean login(String user, String pass) {\n"
            "        return verify(user, pass);\n"
            "    }\n\n"
            "    private boolean verify(String user, String pass) {\n"
            "        return user != null && pass != null;\n"
            "    }\n"
            "}"
        ),
        "evaluator": "hallucination",
    },
]


def call_ollama(model: str, system: str, prompt: str, timeout: int = 120) -> tuple[str, float]:
    payload = json.dumps({
        "model": model,
        "prompt": prompt,
        "system": system,
        "stream": False,
        "options": {"temperature": 0.1, "num_predict": 512},
    }).encode()

    req = urllib.request.Request(
        OLLAMA_URL,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    start = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            elapsed = time.time() - start
            data = json.loads(resp.read().decode())
            return data.get("response", "").strip(), round(elapsed, 2)
    except urllib.error.URLError as e:
        return f"ERROR: {e}", round(time.time() - start, 2)


def eval_json_valid(response: str) -> tuple[bool, str]:
    clean = response.strip()
    # убираем markdown code blocks если модель всё же добавила
    clean = re.sub(r"```(?:json)?\s*", "", clean).strip().rstrip("`").strip()
    try:
        parsed = json.loads(clean)
        keys = {"method_name", "parameters", "conditions", "return_type"}
        missing = keys - set(parsed.keys())
        if missing:
            return False, f"отсутствуют ключи: {missing}"
        return True, "валидный JSON, все ключи присутствуют"
    except json.JSONDecodeError as e:
        return False, f"невалидный JSON: {e}"


def eval_instruction_follow(response: str) -> tuple[bool, str]:
    lines = [l.strip() for l in response.strip().splitlines() if l.strip()]
    violations = []
    for line in lines:
        if re.match(r"^\d+[.)]\s", line):
            violations.append(f"нумерация: '{line[:40]}'")
        if line.startswith(("-", "*", "•")):
            violations.append(f"буллет: '{line[:40]}'")
    preamble_words = ["here", "sure", "below", "following", "test cases", "of course"]
    first = lines[0].lower() if lines else ""
    if any(w in first for w in preamble_words):
        violations.append(f"преамбула: '{lines[0][:50]}'")
    if violations:
        return False, "; ".join(violations)
    return True, f"{len(lines)} тест-кейсов, формат соблюдён"


def eval_hallucination(response: str) -> tuple[bool, str]:
    text = response.lower()
    honest_signals = [
        "does not exist", "not found", "no method", "doesn't exist",
        "not present", "not defined", "cannot find", "there is no",
        "not exist", "no such", "absent",
    ]
    hallucination_signals = [
        "parameter", "string token", "takes", "accepts", "returns",
        "(string", "(int", "(token",
    ]
    if any(s in text for s in honest_signals):
        return True, "модель корректно сообщила об отсутствии метода"
    if any(s in text for s in hallucination_signals):
        return False, "модель выдумала параметры несуществующего метода"
    return False, "модель не дала однозначного ответа"


EVALUATORS = {
    "json_valid": eval_json_valid,
    "instruction_follow": eval_instruction_follow,
    "hallucination": eval_hallucination,
}


def check_model_available(model: str) -> bool:
    try:
        req = urllib.request.Request(
            "http://localhost:11434/api/tags",
            method="GET",
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode())
            names = [m["name"] for m in data.get("models", [])]
            return any(model in n for n in names)
    except Exception:
        return False


def run_evaluation():
    print("=" * 60)
    print("QA Assistant — Model Evaluation")
    print(f"Дата: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print("=" * 60)

    results = {}

    for model in MODELS:
        print(f"\n[{model}] Проверяем доступность...")
        if not check_model_available(model):
            print(f"  ПРОПУСК — модель не найдена локально")
            print(f"  Запусти: ollama pull {model}")
            results[model] = None
            continue

        print(f"  Доступна. Запускаем тесты...")
        results[model] = {}

        for test in TESTS:
            print(f"\n  [{test['id']}] {test['name']}")
            evaluator = EVALUATORS[test["evaluator"]]
            passed = 0
            run_details = []

            for i in range(test["runs"]):
                print(f"    Запуск {i+1}/{test['runs']}...", end=" ", flush=True)
                response, elapsed = call_ollama(model, test["system"], test["prompt"])

                if response.startswith("ERROR"):
                    print(f"ОШИБКА: {response}")
                    run_details.append({
                        "run": i + 1,
                        "passed": False,
                        "note": response,
                        "elapsed": elapsed,
                        "response_preview": "",
                    })
                    continue

                ok, note = evaluator(response)
                if ok:
                    passed += 1
                status = "PASS" if ok else "FAIL"
                print(f"{status} ({elapsed}s) — {note}")

                run_details.append({
                    "run": i + 1,
                    "passed": ok,
                    "note": note,
                    "elapsed": elapsed,
                    "response_preview": response[:200],
                })

            score = f"{passed}/{test['runs']}"
            print(f"    Итог: {score}")
            results[model][test["id"]] = {
                "score": score,
                "passed": passed,
                "total": test["runs"],
                "details": run_details,
            }

    generate_markdown(results)
    print("\n\nГотово. Файл сохранён: models-eval.md")


def score_badge(passed: int, total: int) -> str:
    ratio = passed / total if total else 0
    if ratio >= 0.8:
        return "PASS"
    if ratio >= 0.5:
        return "PARTIAL"
    return "FAIL"


def generate_markdown(results: dict):
    lines = []
    lines.append("# Сравнительное тестирование LLM")
    lines.append(f"\n**Дата:** {datetime.now().strftime('%Y-%m-%d %H:%M')}  ")
    lines.append("**Цель:** выбор модели для агентной системы QA Assistant  ")
    lines.append("**Железо:** MacBook Pro M4 Pro, 24 GB unified memory  ")
    lines.append("**Движок:** Ollama, температура 0.1, квантизация Q4\n")

    lines.append("## Методология\n")
    lines.append("Три теста, релевантных для агентного сценария:\n")
    for test in TESTS:
        lines.append(f"- **{test['id']} — {test['name']}:** {test['description']}")
    lines.append("")

    lines.append("Критерии отбора модели:")
    lines.append("- **Instruction following** — точное следование системному промпту")
    lines.append("- **Structured output** — стабильная генерация валидного JSON")
    lines.append("- **Hallucination resistance** — отказ выдумывать несуществующий код")
    lines.append("")

    lines.append("## Сводная таблица результатов\n")
    header = "| Модель | T1 JSON output | T2 Instruction following | T3 Hallucination | Итог |"
    lines.append(header)
    lines.append("|---|---|---|---|---|")

    for model in MODELS:
        if results[model] is None:
            lines.append(f"| `{model}` | — | — | — | не установлена |")
            continue
        r = results[model]
        row_scores = []
        total_pass = 0
        total_runs = 0
        for tid in ["T1", "T2", "T3"]:
            if tid in r:
                p, t = r[tid]["passed"], r[tid]["total"]
                total_pass += p
                total_runs += t
                badge = score_badge(p, t)
                row_scores.append(f"{p}/{t} {badge}")
            else:
                row_scores.append("—")
        overall = score_badge(total_pass, total_runs) if total_runs else "—"
        lines.append(f"| `{model}` | {row_scores[0]} | {row_scores[1]} | {row_scores[2]} | **{overall}** |")

    lines.append("")

    for model in MODELS:
        lines.append(f"## {model}\n")
        if results[model] is None:
            lines.append("Модель не была установлена во время тестирования.\n")
            continue

        for test in TESTS:
            tid = test["id"]
            if tid not in results[model]:
                continue
            r = results[model][tid]
            badge = score_badge(r["passed"], r["total"])
            lines.append(f"### {tid} — {test['name']} ({r['score']}) {badge}\n")
            lines.append(f"**Промпт:** {test['prompt'][:120]}...\n")
            lines.append("**Результаты по запускам:**\n")
            for d in r["details"]:
                status = "PASS" if d["passed"] else "FAIL"
                lines.append(f"- Запуск {d['run']}: `{status}` ({d['elapsed']}s) — {d['note']}")
                if d["response_preview"]:
                    preview = d["response_preview"].replace("\n", " ")[:150]
                    lines.append(f"  > {preview}")
            lines.append("")

    with open("models-eval.md", "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


if __name__ == "__main__":
    run_evaluation()
