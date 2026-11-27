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
            CREATE TABLE coverage (구 TEXT, 자료범위 TEXT, 설명 TEXT, 시작 TEXT, 끝 TEXT);
            INSERT INTO coverage VALUES
                ('금천구', '영업정지 이상만', '구에서 영업정지 이상만 제공', '2024-01-03', '2026-11-04'),
                ('관악구', '과태료 미제공', '과태료 자료 미제공', '2024-01-02', '2026-11-10'),
                ('강동구', '전체', '모두 제공', '2024-01-06', '2026-11-11'),
                ('광진구', '전체', '모두 제공', '2024-01-02', '2026-11-09');
            """
        )
    monkeypatch.setattr(db, "DB", test_db)
    with TestClient(app) as test_client:
        yield test_client


def test_about_returns_all_sections(client):
    response = client.get('/about')

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {'coverage', 'sources', 'collectedAt', 'notices'}
    assert body['collectedAt'] == '2026-11'


def test_about_coverage_uses_camel_case_and_db_values(client):
    first = client.get('/about').json()['coverage'][0]

    assert first == {
        'gu': '강동구', 'coverage': '전체', 'note': '모두 제공',
        'startDate': '2024-01-06', 'endDate': '2026-11-11',
    }


def test_about_coverage_lists_full_range_first_then_by_name(client):
    gus = [c['gu'] for c in client.get('/about').json()['coverage']]

    assert gus == ['강동구', '광진구', '관악구', '금천구']


def test_about_names_providers_and_methods(client):
    sources = client.get('/about').json()['sources']

    assert {s['provider'] for s in sources} == {'행정안전부', '각 구청', '식품의약품안전처'}
    assert all(set(s) == {'data', 'provider', 'method'} for s in sources)


def test_about_includes_required_notices(client):
    notices = client.get('/about').json()['notices']

    assert '기록 없음은 위반 없음이나 현재 위생 상태가 양호하다는 뜻이 아닙니다.' in notices
    assert any('2024-01-01' in n for n in notices)
