import sqlite3
from contextlib import closing

import pytest
from fastapi.testclient import TestClient

import db
from api import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    test_db = tmp_path / "test.sqlite"
    with closing(sqlite3.connect(test_db)) as connection:
        connection.executescript(
            """
            CREATE TABLE stores (
                관리번호 TEXT, 사업장명 TEXT, 업태 TEXT, 구 TEXT,
                도로명주소 TEXT, 지번주소 TEXT, 영업상태 TEXT
            );
            CREATE TABLE coverage (구 TEXT, 자료범위 TEXT, 설명 TEXT);
            CREATE TABLE violations (
                관리번호 TEXT, 처분일 TEXT, 처분 TEXT, 소분류 TEXT,
                출처 TEXT, 위생 INTEGER, 원문 TEXT
            );
            CREATE TABLE good_records (
                관리번호 TEXT, 종류 TEXT, 등급 TEXT, 지정일 TEXT, 만료일 TEXT
            );
            INSERT INTO stores VALUES
                ('test-1', '테스트 식당', '한식', '강동구', '주소', NULL, '영업');
            INSERT INTO coverage VALUES ('강동구', '전체', '테스트');
            INSERT INTO violations VALUES
                ('test-1', '2024-03-01', '시정명령', '위생', '테스트', 1, '비공개 원문'),
                ('test-1', '2023-01-01', '과태료', '위생', '테스트', 1, '오래된 원문'),
                ('test-1', '2024-04-01', '과태료', '기타', '테스트', 0, '무관한 원문');
            INSERT INTO good_records VALUES
                ('test-1', '위생등급', '우수', '2024-01-01', '2000-01-01'),
                ('test-1', '모범음식점', NULL, '2024-02-01', NULL);
            """
        )
    monkeypatch.setattr(db, "DB", test_db)
    with TestClient(app) as test_client:
        yield test_client


def test_store_returns_only_relevant_records_without_original_text(client):
    response = client.get('/store/test-1')

    assert response.status_code == 200
    body = response.json()
    assert body['가게']['상호'] == '테스트 식당'
    assert len(body['위반기록']) == 1
    assert body['위반기록'][0]['처분일'] == '2024-03-01'
    assert '원문' not in body['위반기록'][0]
    assert '비공개 원문' not in response.text
    assert body['좋은기록'] == [
        {'종류': '위생등급', '등급': '우수', '지정일': '2024-01-01', '만료일': '2000-01-01', '유효': 0},
        {'종류': '모범음식점', '등급': None, '지정일': '2024-02-01', '만료일': None, '유효': 1},
    ]


def test_store_returns_404_for_unknown_id(client):
    response = client.get('/store/missing')

    assert response.status_code == 404
    assert response.json()['detail'] == '해당 상호가 없습니다.'
