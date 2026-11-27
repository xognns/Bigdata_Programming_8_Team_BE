from fastapi.testclient import TestClient

from api import app


# /search 는 tests/test_search_api.py, /suggest 는 tests/test_suggest_api.py 에서 확인
def test_suggest_requires_query_parameters():
    with TestClient(app) as client:
        response = client.get("/suggest")

    assert response.status_code == 422
