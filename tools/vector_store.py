"""
tools/vector_store.py — работа с ChromaDB

Отвечает только за хранение и поиск эмбеддингов тест-кейсов.
"""

import chromadb

from tools.config import CHROMA_PATH

_client: chromadb.PersistentClient | None = None
_collection = None


def get_collection():
    """
    Возвращает ChromaDB коллекцию. Инициализирует при первом вызове.
    Singleton — один клиент на весь процесс.
    """
    global _client, _collection
    if _collection is None:
        CHROMA_PATH.mkdir(parents=True, exist_ok=True)
        _client = chromadb.PersistentClient(path=str(CHROMA_PATH))
        _collection = _client.get_or_create_collection(
            name="test_cases",
            metadata={"hnsw:space": "cosine"},
        )
    return _collection


def save_test_cases_to_vector_store(session_id: str, test_cases: list) -> int:
    """
    Сохраняет тест-кейсы как эмбеддинги.
    Возвращает число сохранённых записей.
    """
    collection = get_collection()
    docs, metas, ids = [], [], []

    for tc in test_cases:
        tc_id = tc.get("id", "")
        title = tc.get("title", "")
        steps = " ".join(tc.get("steps", []))
        text = f"{title} {steps}".strip()

        if text and tc_id:
            docs.append(text)
            metas.append({
                "session_id": session_id,
                "type": tc.get("type", ""),
                "priority": tc.get("priority", ""),
            })
            ids.append(f"{session_id}_{tc_id}")

    if docs:
        collection.add(documents=docs, metadatas=metas, ids=ids)

    return len(docs)


def search_similar(query: str, n_results: int = 5) -> list[dict]:
    """
    Семантический поиск по существующим тест-кейсам.
    Возвращает список похожих кейсов с дистанцией.
    """
    collection = get_collection()

    if collection.count() == 0:
        return []

    results = collection.query(
        query_texts=[query],
        n_results=min(n_results, collection.count()),
    )

    items = []
    for i, doc in enumerate(results["documents"][0]):
        items.append({
            "title": doc,
            "metadata": results["metadatas"][0][i],
            "distance": round(results["distances"][0][i], 3),
        })

    return items
