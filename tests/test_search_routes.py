from fastapi.testclient import TestClient

from api import app


def test_separated_routes_remain_accessible():
    # /search 는 구현 완료 → tests/test_search_api.py 에서 확인
    with TestClient(app) as client:
        suggest = client.get("/suggest", params={"gu": "강동구", "q": "김밥"})

    assert suggest.status_code == 501
    assert suggest.json()["detail"] == "아직 구현 전 (담당: 준구)"


def test_suggest_requires_query_parameters():
    with TestClient(app) as client:
        response = client.get("/suggest")

    assert response.status_code == 422
