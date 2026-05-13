"""
tools/tools.py — инструменты агентов

Только @tool функции. Вся работа с БД — в db.py и vector_store.py.
"""

import ast
import json
import re
from pathlib import Path
from typing import Optional

from langchain_core.tools import tool

from tools.config import MAX_FILE_SIZE_BYTES
from tools.db import get_recent_sessions, save_test_cases_to_db
from tools.vector_store import save_test_cases_to_vector_store, search_similar


# ── Analyzer tools ──────────────────────────────────────────────────────────

@tool
def read_file(path: str) -> dict:
    """
    Read a spec or code file from disk.
    Returns file content and metadata including extension and size.
    """
    file_path = Path(path)

    if not file_path.exists():
        return {"success": False, "error": f"File not found: {path}"}

    if file_path.stat().st_size > MAX_FILE_SIZE_BYTES:
        return {"success": False, "error": "File too large (> 100KB)"}

    content = file_path.read_text(encoding="utf-8", errors="replace")
    return {
        "success": True,
        "content": content,
        "filename": file_path.name,
        "extension": file_path.suffix.lstrip("."),
        "size_bytes": file_path.stat().st_size,
    }


@tool
def detect_language(code: str) -> dict:
    """
    Detect the programming language of a code snippet.
    Returns language name and confidence level: high, medium, or low.
    """
    signatures = {
        "java": [
            r"\bpublic\s+(class|interface|enum)\b",
            r"\bprivate\s+\w+\s+\w+\s*\(",
            r"\bSystem\.out\.print",
            r"@Override",
        ],
        "python": [
            r"\bdef\s+\w+\s*\(",
            r"\bclass\s+\w+.*:",
            r"\bimport\s+\w+",
            r"\bif\s+__name__\s*==",
        ],
        "javascript": [
            r"\bconst\s+\w+\s*=",
            r"\bfunction\s+\w+\s*\(",
            r"\bconsole\.log\(",
            r"=>\s*\{",
        ],
        "typescript": [
            r":\s*(string|number|boolean|void)\b",
            r"\binterface\s+\w+",
            r"\btype\s+\w+\s*=",
        ],
    }

    scores = {
        lang: sum(1 for p in patterns if re.search(p, code))
        for lang, patterns in signatures.items()
    }
    scores = {k: v for k, v in scores.items() if v > 0}

    if not scores:
        return {"language": "unknown", "confidence": "low"}

    best = max(scores, key=lambda k: scores[k])
    ratio = scores[best] / sum(scores.values())
    confidence = "high" if ratio > 0.7 else "medium" if ratio > 0.4 else "low"

    return {"language": best, "confidence": confidence, "scores": scores}


@tool
def extract_code_structure(code: str) -> dict:
    """
    Extract structure from a code snippet: functions, parameters, conditions, exceptions.
    Uses Python AST for Python code, regex fallback for Java/JS.
    """
    # Python AST — точный разбор
    try:
        tree = ast.parse(code)
        functions = []

        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                functions.append({
                    "name": node.name,
                    "parameters": [arg.arg for arg in node.args.args],
                    "conditions": [
                        ast.unparse(child.test)
                        for child in ast.walk(node)
                        if isinstance(child, ast.If)
                    ][:10],
                    "exceptions": [
                        ast.unparse(child.exc)
                        for child in ast.walk(node)
                        if isinstance(child, ast.Raise) and child.exc
                    ],
                    "lineno": node.lineno,
                })

        return {"language": "python", "functions": functions, "parse_method": "ast"}

    except SyntaxError:
        pass

    # Regex fallback для Java/JS
    method_pattern = r"(?:public|private|protected)?\s*\w+\s+(\w+)\s*\(([^)]*)\)"
    functions = [
        {
            "name": m.group(1),
            "parameters": [
                p.strip().split()[-1]
                for p in m.group(2).split(",")
                if p.strip()
            ],
        }
        for m in re.finditer(method_pattern, code)
    ]

    return {
        "language": "unknown",
        "functions": functions,
        "conditions": list(set(re.findall(r"\b(if|else if|switch)\s*\(", code))),
        "exceptions": list(set(re.findall(r"\bthrow\s+new\s+(\w+)", code))),
        "parse_method": "regex",
    }


# ── TestGen tools ───────────────────────────────────────────────────────────

@tool
def search_similar_tests(query: str, n_results: int = 5) -> dict:
    """
    Search for similar test cases from previous sessions using semantic search.
    Use this before generating to avoid duplicates across sessions.
    """
    try:
        results = search_similar(query, n_results)
        return {"found": len(results), "results": results}
    except Exception as e:
        return {"found": 0, "results": [], "error": str(e)}


@tool
def save_test_cases(session_id: str, test_cases: list) -> dict:
    """
    Persist generated test cases to SQLite and ChromaDB.
    Call this after Reporter formats the final output.
    """
    errors = []

    try:
        saved_sql = save_test_cases_to_db(session_id, test_cases)
    except Exception as e:
        saved_sql = 0
        errors.append(f"SQLite: {e}")

    try:
        saved_chroma = save_test_cases_to_vector_store(session_id, test_cases)
    except Exception as e:
        saved_chroma = 0
        errors.append(f"ChromaDB: {e}")

    return {
        "saved_sql": saved_sql,
        "saved_chroma": saved_chroma,
        "errors": errors,
    }


# ── Shared tools ────────────────────────────────────────────────────────────

@tool
def get_session_history(n: int = 5) -> dict:
    """
    Return the last N sessions from history.
    Use to provide context about previous requests to the Orchestrator.
    """
    try:
        sessions = get_recent_sessions(n)
        return {"count": len(sessions), "sessions": sessions}
    except Exception as e:
        return {"count": 0, "sessions": [], "error": str(e)}


@tool
def validate_json(data: str, schema_keys: Optional[list] = None) -> dict:
    """
    Validate that a string is valid JSON and optionally check for required keys.
    Strips markdown code blocks if the model added them.
    """
    clean = re.sub(r"```(?:json)?\s*", "", data).strip().rstrip("`").strip()

    try:
        parsed = json.loads(clean)
    except json.JSONDecodeError as e:
        return {"valid": False, "error": str(e), "parsed": None}

    missing_keys = []
    if schema_keys and isinstance(parsed, dict):
        missing_keys = [k for k in schema_keys if k not in parsed]

    return {
        "valid": True,
        "parsed": parsed,
        "missing_keys": missing_keys,
        "has_all_keys": len(missing_keys) == 0,
    }


@tool
def format_output(data: dict, fmt: str = "markdown") -> str:
    """
    Format a dict as markdown or JSON string.
    Used by Reporter for final output.
    """
    if fmt == "json":
        return json.dumps(data, ensure_ascii=False, indent=2)

    lines = []
    for key, value in data.items():
        if isinstance(value, list):
            lines.append(f"**{key}:**")
            lines.extend(f"- {item}" for item in value)
        else:
            lines.append(f"**{key}:** {value}")
    return "\n".join(lines)


# ── Реестры тулов по агентам ────────────────────────────────────────────────

ANALYZER_TOOLS = [read_file, detect_language, extract_code_structure]
TESTGEN_TOOLS  = [search_similar_tests, save_test_cases, validate_json]
CRITIC_TOOLS   = [validate_json]
REPORTER_TOOLS = [save_test_cases, format_output]
SHARED_TOOLS   = [get_session_history, validate_json, format_output]
