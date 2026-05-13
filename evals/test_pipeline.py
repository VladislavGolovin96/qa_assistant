"""
QA Assistant — Agentic System Eval Suite
Запуск: pytest evals/test_pipeline.py -v

Тестирует агентов через реальный пайплайн приложения (FastAPI).
Убедись что перед запуском запущены:
  - ollama serve
  - python main.py
"""

import json
import time

import pytest
import urllib.request
import urllib.error

API_BASE = "http://localhost:8000"
OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL = "gemma4:e4b"

ANALYZER_LATENCY_THRESHOLD = 60    # секунд
PIPELINE_LATENCY_THRESHOLD = 180   # секунд (полный пайплайн)

# Датасет

DATASET = [
    {
        "id": "DS-001",
        "name": "Login spec (RU)",
        "source_type": "spec",
        "input": (
            "Функция входа: пользователь вводит email и пароль. "
            "После 3 неудачных попыток аккаунт блокируется на 15 минут. "
            "Пустые поля email или пароля не допускаются. "
            "Успешный вход перенаправляет на главную страницу."
        ),
        "expected": {
            "min_test_cases": 6,
            "required_types": ["positive", "negative"],
            "must_cover": ["3", "блокировк", "null"],
        },
    },
    {
        "id": "DS-002",
        "name": "Auth Java code",
        "source_type": "code",
        "input": (
            "public boolean login(String username, String password) {\n"
            "    if (attempts >= 3) { blockAccount(username); return false; }\n"
            "    if (username == null || password == null) return false;\n"
            "    attempts++;\n"
            "    return authService.verify(username, password);\n"
            "}"
        ),
        "expected": {
            "min_test_cases": 5,
            "required_types": ["positive", "negative"],
            "must_cover": ["null", "attempts", "verify"],
        },
    },
]


#  Хелперы 

def call_api(input_text: str, timeout: int = 300) -> dict:
    """Вызывает /generate эндпоинт нашего приложения."""
    payload = json.dumps({"input": input_text}).encode()
    req = urllib.request.Request(
        f"{API_BASE}/generate",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode())


def call_ollama_direct(system: str, prompt: str,
                       timeout: int = 120) -> tuple[str, float]:
    """Прямой вызов Ollama — для unit тестов агентов в изоляции."""
    payload = json.dumps({
        "model": MODEL,
        "prompt": prompt,
        "system": system,
        "stream": False,
        "options": {"temperature": 0.1, "num_predict": 4096},
    }).encode()
    req = urllib.request.Request(
        OLLAMA_URL,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    start = time.time()
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode())
    return data.get("response", "").strip(), round(time.time() - start, 2)


def parse_json_response(response: str) -> dict | list:
    import re
    clean = re.sub(r"```(?:json)?\s*", "", response).strip().rstrip("`").strip()
    return json.loads(clean)


def check_service_available(url: str) -> bool:
    try:
        urllib.request.urlopen(url, timeout=5)
        return True
    except Exception:
        return False




@pytest.fixture(scope="session", autouse=True)
def check_dependencies():
    """Проверяет что приложение и Ollama запущены перед тестами."""
    if not check_service_available(f"{API_BASE}/health"):
        pytest.skip("QA Assistant не запущен — запусти python main.py")
    if not check_service_available("http://localhost:11434/api/tags"):
        pytest.skip("Ollama не запущен — запусти ollama serve")




class TestPipelineIntegration:
    """
    Интеграционные тесты через реальный API приложения.
    Проверяют всю цепочку: Orchestrator → Analyzer → TestGen → Critic → Reporter.
    """

    @pytest.mark.parametrize("sample", DATASET)
    def test_pipeline_returns_report(self, sample):
        """Пайплайн завершается и возвращает непустой отчёт."""
        result = call_api(sample["input"])
        assert "report" in result, "Ответ не содержит поле report"
        assert len(result["report"]) > 100, "Отчёт слишком короткий"

    @pytest.mark.parametrize("sample", DATASET)
    def test_source_type_detected(self, sample):
        """Orchestrator правильно определяет source_type."""
        result = call_api(sample["input"])
        assert result.get("source_type") == sample["source_type"], (
            f"Ожидался source_type='{sample['source_type']}', "
            f"получен '{result.get('source_type')}'"
        )

    @pytest.mark.parametrize("sample", DATASET)
    def test_critic_score_in_range(self, sample):
        """Critic возвращает score в диапазоне [0, 1]."""
        result = call_api(sample["input"])
        score = result.get("critic_score", -1)
        assert 0.0 <= score <= 1.0, f"critic_score={score} вне диапазона [0, 1]"

    @pytest.mark.parametrize("sample", DATASET)
    def test_iterations_within_limit(self, sample):
        """Число итераций не превышает максимум (2)."""
        result = call_api(sample["input"])
        iterations = result.get("iterations", 0)
        assert iterations <= 2, f"Итераций {iterations}, максимум 2"

    @pytest.mark.parametrize("sample", DATASET)
    def test_pipeline_latency(self, sample):
        """Полный пайплайн укладывается в 3 минуты."""
        start = time.time()
        call_api(sample["input"])
        elapsed = time.time() - start
        assert elapsed <= PIPELINE_LATENCY_THRESHOLD, (
            f"Pipeline занял {elapsed:.1f}s, порог {PIPELINE_LATENCY_THRESHOLD}s"
        )

    @pytest.mark.parametrize("sample", DATASET)
    def test_report_contains_test_cases(self, sample):
        """Отчёт содержит секцию с тест-кейсами."""
        result = call_api(sample["input"])
        report = result.get("report", "")
        assert "TC-" in report, "Отчёт не содержит тест-кейсов (нет TC-XXX)"
        assert "Шаги" in report or "Steps" in report, "Отчёт не содержит шагов"




class TestAnalyzerUnit:
    """
    Unit-тесты Analyzer агента через прямой вызов Ollama.
    Проверяют изолированное поведение без остального пайплайна.
    """

    SYSTEM = (
        "You are a code/spec analyzer. Respond ONLY with valid JSON. "
        "No markdown, no explanation. Raw JSON only.\n"
        "Schema: {source_type, entities, business_rules, happy_paths, "
        "unhappy_paths, edge_cases, risk_areas, parse_warnings}"
    )

    @pytest.mark.parametrize("sample", DATASET)
    def test_returns_valid_json(self, sample):
        response, _ = call_ollama_direct(
            self.SYSTEM, f"Analyze this {sample['source_type']}:\n{sample['input']}"
        )
        result = parse_json_response(response)
        assert isinstance(result, dict), "Analyzer должен вернуть JSON объект"

    @pytest.mark.parametrize("sample", DATASET)
    def test_required_keys_present(self, sample):
        response, _ = call_ollama_direct(
            self.SYSTEM, f"Analyze this {sample['source_type']}:\n{sample['input']}"
        )
        result = parse_json_response(response)
        required_keys = {"source_type", "business_rules", "happy_paths",
                         "unhappy_paths", "edge_cases"}
        missing = required_keys - set(result.keys())
        assert not missing, f"Отсутствуют ключи: {missing}"

    @pytest.mark.parametrize("sample", DATASET)
    def test_business_rules_not_empty(self, sample):
        response, _ = call_ollama_direct(
            self.SYSTEM, f"Analyze this {sample['source_type']}:\n{sample['input']}"
        )
        result = parse_json_response(response)
        assert len(result.get("business_rules", [])) > 0, \
            "business_rules не должны быть пустыми"

    @pytest.mark.parametrize("sample", DATASET)
    def test_latency_within_threshold(self, sample):
        _, elapsed = call_ollama_direct(
            self.SYSTEM, f"Analyze this {sample['source_type']}:\n{sample['input']}"
        )
        assert elapsed <= ANALYZER_LATENCY_THRESHOLD, \
            f"Latency {elapsed}s превышает порог {ANALYZER_LATENCY_THRESHOLD}s"




class TestTestGenUnit:

    SYSTEM = (
        "You are a test case generator. Respond ONLY with valid JSON. "
        "No markdown, no explanation. Raw JSON only.\n"
        "Schema: {test_cases: [{id, title, type, priority, "
        "preconditions, steps, expected_result, tags}]}"
    )

    def _get_context(self, sample: dict) -> dict:
        analyzer_system = (
            "You are a code/spec analyzer. Respond ONLY with valid JSON. No markdown. "
            "Schema: {source_type, entities, business_rules, happy_paths, "
            "unhappy_paths, edge_cases, risk_areas, parse_warnings}"
        )
        response, _ = call_ollama_direct(
            analyzer_system, f"Analyze:\n{sample['input']}"
        )
        return parse_json_response(response)

    @pytest.mark.parametrize("sample", DATASET)
    def test_minimum_test_cases(self, sample):
        context = self._get_context(sample)
        response, _ = call_ollama_direct(
            self.SYSTEM,
            f"Generate test cases for this context:\n{json.dumps(context)}"
        )
        result = parse_json_response(response)
        count = len(result.get("test_cases", []))
        expected_min = sample["expected"]["min_test_cases"]
        assert count >= expected_min, \
            f"Ожидалось минимум {expected_min} кейсов, получено {count}"

    @pytest.mark.parametrize("sample", DATASET)
    def test_required_types_present(self, sample):
        context = self._get_context(sample)
        response, _ = call_ollama_direct(
            self.SYSTEM,
            f"Generate test cases for this context:\n{json.dumps(context)}"
        )
        result = parse_json_response(response)
        actual_types = {tc.get("type") for tc in result.get("test_cases", [])}
        for required_type in sample["expected"]["required_types"]:
            assert required_type in actual_types, \
                f"Отсутствует тип '{required_type}'"

    @pytest.mark.parametrize("sample", DATASET)
    def test_priorities_valid(self, sample):
        context = self._get_context(sample)
        response, _ = call_ollama_direct(
            self.SYSTEM,
            f"Generate test cases for this context:\n{json.dumps(context)}"
        )
        result = parse_json_response(response)
        valid_priorities = {"P1", "P2", "P3"}
        for tc in result.get("test_cases", []):
            assert tc.get("priority") in valid_priorities, (
                f"Невалидный приоритет '{tc.get('priority')}' "
                f"в кейсе {tc.get('id')}"
            )

    @pytest.mark.parametrize("sample", DATASET)
    def test_no_duplicate_ids(self, sample):
        context = self._get_context(sample)
        response, _ = call_ollama_direct(
            self.SYSTEM,
            f"Generate test cases for this context:\n{json.dumps(context)}"
        )
        result = parse_json_response(response)
        ids = [tc.get("id") for tc in result.get("test_cases", [])]
        duplicates = [i for i in ids if ids.count(i) > 1]
        assert not duplicates, f"Дублирующиеся ID: {duplicates}"

    @pytest.mark.parametrize("sample", DATASET)
    def test_negative_coverage_ratio(self, sample):
        context = self._get_context(sample)
        response, _ = call_ollama_direct(
            self.SYSTEM,
            f"Generate test cases for this context:\n{json.dumps(context)}"
        )
        result = parse_json_response(response)
        test_cases = result.get("test_cases", [])
        if not test_cases:
            pytest.skip("Нет тест-кейсов")
        negative = sum(1 for tc in test_cases if tc.get("type") == "negative")
        ratio = negative / len(test_cases)
        assert ratio >= 0.3, \
            f"Негативных кейсов {ratio:.0%}, ожидалось ≥ 30%"



class TestCriticUnit:

    SYSTEM = (
        "You are a test case quality evaluator. Respond ONLY with valid JSON. "
        "No markdown, no explanation. Raw JSON only.\n"
        "Schema: {critic_score, verdict, missing_scenarios, duplicate_ids, "
        "weak_coverage_areas, feedback}"
    )

    def _get_test_cases(self, sample: dict) -> tuple[dict, list]:
        analyzer_system = (
            "You are a code/spec analyzer. Respond ONLY with valid JSON. No markdown. "
            "Schema: {source_type, entities, business_rules, happy_paths, "
            "unhappy_paths, edge_cases, risk_areas, parse_warnings}"
        )
        ctx_resp, _ = call_ollama_direct(
            analyzer_system, f"Analyze:\n{sample['input']}"
        )
        context = parse_json_response(ctx_resp)

        testgen_system = (
            "You are a test case generator. Respond ONLY with valid JSON. No markdown. "
            "Schema: {test_cases: [{id, title, type, priority, "
            "preconditions, steps, expected_result, tags}]}"
        )
        tc_resp, _ = call_ollama_direct(
            testgen_system, f"Generate test cases:\n{json.dumps(context)}"
        )
        test_cases_data = parse_json_response(tc_resp)
        return context, test_cases_data.get("test_cases", [])

    @pytest.mark.parametrize("sample", DATASET[:1])
    def test_score_in_valid_range(self, sample):
        context, test_cases = self._get_test_cases(sample)
        response, _ = call_ollama_direct(
            self.SYSTEM,
            f"Evaluate:\n{json.dumps(test_cases)}\nContext:\n{json.dumps(context)}"
        )
        result = parse_json_response(response)
        score = result.get("critic_score", -1)
        assert 0.0 <= score <= 1.0, \
            f"critic_score={score} вне диапазона [0, 1]"

    @pytest.mark.parametrize("sample", DATASET[:1])
    def test_verdict_consistent_with_score(self, sample):
        context, test_cases = self._get_test_cases(sample)
        response, _ = call_ollama_direct(
            self.SYSTEM,
            f"Evaluate:\n{json.dumps(test_cases)}\nContext:\n{json.dumps(context)}"
        )
        result = parse_json_response(response)
        score = result.get("critic_score", 0)
        verdict = result.get("verdict", "")
        if score >= 0.7:
            assert verdict == "approved", \
                f"score={score} но verdict='{verdict}', ожидалось 'approved'"
        else:
            assert verdict == "needs_revision", \
                f"score={score} но verdict='{verdict}', ожидалось 'needs_revision'"