import json
from pathlib import Path

from ..agent.models import KBArticle


class KnowledgeBase:
    def __init__(self, data_path: Path) -> None:
        self._articles: list[KBArticle] = []
        self._load(data_path)

    def _load(self, path: Path) -> None:
        with open(path) as f:
            data = json.load(f)
        self._articles = [KBArticle(**item) for item in data]

    def search(self, query: str, max_results: int = 3) -> list[KBArticle]:
        query_terms = set(query.lower().split())
        scored: list[tuple[int, KBArticle]] = []

        for article in self._articles:
            score = 0
            title_lower = article.title.lower()
            tags_lower = [t.lower() for t in article.tags]
            content_lower = article.content.lower()

            for term in query_terms:
                if len(term) < 3:
                    continue
                if term in title_lower:
                    score += 3
                elif term in tags_lower:
                    score += 2
                elif term in content_lower:
                    score += 1

            if score > 0:
                scored.append((score, article))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [article for _, article in scored[:max_results]]

    @property
    def all_articles(self) -> list[KBArticle]:
        return list(self._articles)
