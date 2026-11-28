"""검색 API(/search) 테스트 — 진짜 DB 대신 가게 몇 개만 넣은 임시 SQLite 를 쓴다."""
import sqlite3
from contextlib import closing

import pytest
from fastapi.testclient import TestClient

import db
from api import app


def make_db(path, with_scores=False):
    """테스트용 임시 DB: 강동구 가게 5곳 + 다른 구 1곳"""
    with closing(sqlite3.connect(path)) as con:
        con.executescript(
            """
            CREATE TABLE stores (관리번호 TEXT, 사업장명 TEXT, 구 TEXT, 도로명주소 TEXT, 영업상태 TEXT);
            CREATE TABLE coverage (구 TEXT, 자료범위 TEXT);
            INSERT INTO coverage VALUES ('강동구', '전체'), ('광진구', '과태료 미제공');
            INSERT INTO stores VALUES
                ('s1', '하나김밥',   '강동구', '주소1', '영업/정상'),
                ('s2', '김밥',       '강동구', '주소2', '영업/정상'),
                ('s3', '가나김밥',   '강동구', '주소3', '영업/정상'),
                ('s4', '김밥천국',   '강동구', '주소4', '폐업'),
                ('s5', '떡볶이',     '강동구', '주소5', '영업/정상'),
                ('s6', '김밥나라',   '광진구', '주소6', '영업/정상');
            -- 지도 좌표 (build_coords.py 가 채우는 칸). s1 만 좌표 있음
            ALTER TABLE stores ADD COLUMN lat REAL;
            ALTER TABLE stores ADD COLUMN lng REAL;
            UPDATE stores SET lat = 37.530091, lng = 127.123688 WHERE 관리번호 = 's1';
            """
        )
        if with_scores:
            con.executescript(
                """
                CREATE TABLE scores (관리번호 TEXT, 점수 REAL, 백분위 REAL);
                INSERT INTO scores VALUES ('s1', 8.5, 92);
                CREATE TABLE score_evaluated (관리번호 TEXT PRIMARY KEY);
                INSERT INTO score_evaluated VALUES ('s1'), ('s2'), ('s6');
                """
            )
        con.commit()


@pytest.fixture
def client(tmp_path, monkeypatch):
    test_db = tmp_path / "test.sqlite"
    make_db(test_db)
    monkeypatch.setattr(db, "DB", test_db)
    with TestClient(app) as test_client:
        yield test_client


def test_exact_match_first_then_alphabetical(client):
    response = client.get("/search", params={"gu": "강동구", "q": "김밥"})

    assert response.status_code == 200
    names = [store["name"] for store in response.json()]
    # 정확히 '김밥' 이 맨 위, 나머지는 가나다순
    # 폐업한 '김밥천국', 다른 구의 '김밥나라', 검색어가 없는 '떡볶이' 는 빠짐
    assert names == ["김밥", "가나김밥", "하나김밥"]


def test_response_fields_use_camel_case_without_score(client):
    store = client.get("/search", params={"gu": "강동구", "q": "하나"}).json()[0]

    assert store == {
        "storeId": "s1",
        "name": "하나김밥",
        "roadAddress": "주소1",
        "status": "영업/정상",
        "lat": 37.530091,
        "lng": 127.123688,
        "score": None,  # scores 표가 아직 없으면 null
        "scoreStatus": "DATA_NOT_READY",
    }


def test_store_without_coordinates_has_null_lat_lng(client):
    store = client.get("/search", params={"gu": "강동구", "q": "떡볶이"}).json()[0]

    assert store["lat"] is None and store["lng"] is None   # 프론트는 지도에 안 찍고 안내 문구


def test_score_is_attached_when_scores_table_exists(tmp_path, monkeypatch):
    test_db = tmp_path / "scored.sqlite"
    make_db(test_db, with_scores=True)
    monkeypatch.setattr(db, "DB", test_db)

    with TestClient(app) as test_client:
        stores = test_client.get("/search", params={"gu": "강동구", "q": "김밥"}).json()

    scores = {store["storeId"]: store["score"] for store in stores}
    assert scores == {"s1": 8.5, "s2": None, "s3": None}
    assert {s['storeId']: s['scoreStatus'] for s in stores} == {
        's1': 'AVAILABLE', 's2': 'NO_SCORABLE_RECORD', 's3': 'DATA_NOT_READY',
    }
    with TestClient(app) as test_client:
        partial = test_client.get('/search', params={'gu': '광진구', 'q': '김밥'}).json()[0]
    assert partial['scoreStatus'] == 'INSUFFICIENT_COVERAGE'


def test_legacy_scores_without_evaluation_are_not_ready(tmp_path, monkeypatch):
    test_db = tmp_path / 'legacy.sqlite'
    make_db(test_db, with_scores=True)
    with sqlite3.connect(test_db) as con:
        con.execute('DROP TABLE score_evaluated')
    monkeypatch.setattr(db, 'DB', test_db)
    with TestClient(app) as test_client:
        store = test_client.get('/search', params={'gu': '강동구', 'q': '하나'}).json()[0]
    assert (store['score'], store['scoreStatus']) == (None, 'DATA_NOT_READY')


def test_query_is_trimmed(client):
    response = client.get("/search", params={"gu": "강동구", "q": "  떡볶이  "})

    assert [store["storeId"] for store in response.json()] == ["s5"]


def test_blank_query_returns_empty_list(client):
    response = client.get("/search", params={"gu": "강동구", "q": "   "})

    assert response.status_code == 200
    assert response.json() == []


def test_no_result_returns_empty_list(client):
    response = client.get("/search", params={"gu": "강동구", "q": "없는가게"})

    assert response.status_code == 200
    assert response.json() == []


def test_non_service_gu_returns_400(client):
    response = client.get("/search", params={"gu": "강남구", "q": "김밥"})

    assert response.status_code == 400
    assert response.json()["detail"] == "서비스 지역이 아닙니다."


@pytest.mark.parametrize("params", [{}, {"gu": "강동구"}, {"gu": "강동구", "q": ""}])
def test_missing_or_empty_parameters_return_422(client, params):
    assert client.get("/search", params=params).status_code == 422
