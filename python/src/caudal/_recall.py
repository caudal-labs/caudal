"""Shared recall helper built on next(), used by both Store and Server."""

from __future__ import annotations

from typing import Any, Iterable


def recall_items(
    client: Any,
    space_id: str,
    user: str = "user:me",
    topics: Iterable[str] | str | None = None,
    k: int = 5,
) -> list[dict]:
    """Rank items for a user, scoped to topics when given, by topic score plus user score."""
    if k <= 0:
        return []
    raw_topics = [topics] if isinstance(topics, str) else list(topics or ())
    topic_list = list(dict.fromkeys(raw_topics))
    topic_set = set(topic_list)

    fetch_k = max(50, k)
    mine = {
        item["id"]: float(item["score"])
        for item in client.next(space_id, user, k=fetch_k)
    }

    if topic_list:
        linked: dict[str, float] = {}
        for topic in topic_list:
            for item in client.next(space_id, topic, k=fetch_k):
                item_id = item["id"]
                if item_id in topic_set or item_id.startswith("topic:"):
                    continue
                linked[item_id] = linked.get(item_id, 0.0) + float(item["score"])
        candidates: Iterable[str] = linked.keys()
    else:
        linked = {}
        candidates = (
            item_id
            for item_id in mine
            if not item_id.startswith("topic:")
        )

    ranked_items = sorted(
        (
            (item_id, score)
            for item_id in candidates
            if (score := linked.get(item_id, 0.0) + mine.get(item_id, 0.0)) > 0
        ),
        key=lambda pair: (-pair[1], pair[0]),
    )
    return [{"id": item_id, "score": score} for item_id, score in ranked_items[:k]]
