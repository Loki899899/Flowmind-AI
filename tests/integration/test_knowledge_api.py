import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.asyncio


class TestKnowledgeBase:
    async def test_create_document_indexes_it(self, client: AsyncClient, auth_headers):
        res = await client.post(
            "/api/knowledge/documents",
            json={"title": "Test Doc", "content": "# Heading\n\nSome policy content about refunds.", "tags": ["policy"]},
            headers=auth_headers,
        )
        assert res.status_code == 201
        body = res.json()
        assert body["indexed"] is True
        assert body["chunk_count"] >= 1

    async def test_get_document_includes_raw_content(self, client: AsyncClient, auth_headers):
        create = await client.post(
            "/api/knowledge/documents", json={"title": "Raw Doc", "content": "raw markdown body"}, headers=auth_headers
        )
        doc_id = create.json()["id"]
        res = await client.get(f"/api/knowledge/documents/{doc_id}", headers=auth_headers)
        assert res.status_code == 200
        assert res.json()["raw_content"] == "raw markdown body"

    async def test_search_returns_ranked_chunks(self, client: AsyncClient, auth_headers):
        await client.post(
            "/api/knowledge/documents",
            json={"title": "Refunds", "content": "Refunds are issued within 5-7 business days."},
            headers=auth_headers,
        )
        res = await client.post("/api/knowledge/search", json={"query": "refund timeline", "top_k": 3}, headers=auth_headers)
        assert res.status_code == 200
        results = res.json()["results"]
        assert len(results) >= 1
        for chunk in results:
            assert 0 <= chunk["similarity"] <= 1

    async def test_delete_document(self, client: AsyncClient, auth_headers):
        create = await client.post(
            "/api/knowledge/documents", json={"title": "Delete Me", "content": "content"}, headers=auth_headers
        )
        doc_id = create.json()["id"]
        res = await client.delete(f"/api/knowledge/documents/{doc_id}", headers=auth_headers)
        assert res.status_code == 204
        assert (await client.get(f"/api/knowledge/documents/{doc_id}", headers=auth_headers)).status_code == 404
