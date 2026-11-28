import sqlite3
from contextlib import closing

import pytest
from fastapi.testclient import TestClient

import db
from api import app


@pytest.fixture
def test_db(tmp_path, monkeypatch):
    path = tmp_path / "test.sqlite"
    with closing(sqlite3.connect(path)) as connection:
        connection.executescript(
            """
            CREATE TABLE stores (
                관리번호 TEXT, 사업장명 TEXT, 업태 TEXT, 구 TEXT,
                도로명주소 TEXT, 지번주소 TEXT, 영업상태 TEXT
            );
            CREATE TABLE coverage (구 TEXT, 자료범위 TEXT, 설명 TEXT);
            INSERT INTO coverage VALUES ('강동구', '전체', '테스트');
            INSERT INTO stores VALUES
                ('test-1', '테스트 식당', '한식', '강동구', '주소', NULL, '영업'),
                ('outside-1', '강남 식당', '한식', '강남구', '주소', NULL, '영업');
            """
        )
    monkeypatch.setattr(db, "DB", path)
    return path


@pytest.fixture
def client(test_db):
    with TestClient(app) as test_client:
        yield test_client


def saved_reports(path):
    with closing(sqlite3.connect(path)) as connection:
        connection.row_factory = sqlite3.Row
        return [dict(r) for r in connection.execute("SELECT * FROM reports")]


def valid_body(**changes):
    body = {'storeId': 'test-1', 'kind': '위반 기록', 'content': '처분일이 실제와 달라요.'}
    body.update(changes)
    return body


def test_report_is_saved_with_review_status(client, test_db):
    response = client.post('/report', json=valid_body())

    assert response.status_code == 200
    assert response.json() == {'received': True}
    rows = saved_reports(test_db)
    assert len(rows) == 1
    assert rows[0]['관리번호'] == 'test-1'
    assert rows[0]['종류'] == '위반 기록'
    assert rows[0]['내용'] == '처분일이 실제와 달라요.'
    assert rows[0]['상태'] == '검토 중'
    assert rows[0]['신고시각'].endswith('+09:00')


def test_reports_table_has_no_personal_info_columns(client, test_db):
    client.post('/report', json=valid_body(name='홍길동', phone='010-0000-0000'))

    row = saved_reports(test_db)[0]
    assert set(row) == {'번호', '관리번호', '종류', '내용', '신고시각', '상태'}
    assert '홍길동' not in row.values()


@pytest.mark.parametrize('kind', ['상호 연결', '위반 기록', '인증 정보'])
def test_all_report_kinds_are_accepted(client, kind):
    assert client.post('/report', json=valid_body(kind=kind)).status_code == 200


def test_unknown_kind_is_rejected(client, test_db):
    response = client.post('/report', json=valid_body(kind='폐업'))

    assert response.status_code == 400
    assert '신고 종류' in response.json()['detail']


@pytest.mark.parametrize('content', ['', '   '])
def test_empty_content_is_rejected(client, content):
    response = client.post('/report', json=valid_body(content=content))

    assert response.status_code == 400
    assert response.json()['detail'] == '신고 내용을 입력해 주세요.'


def test_too_long_content_is_rejected(client):
    response = client.post('/report', json=valid_body(content='가' * 1001))

    assert response.status_code == 400


def test_unknown_store_returns_404_and_saves_nothing(client, test_db):
    response = client.post('/report', json=valid_body(storeId='missing'))

    assert response.status_code == 404
    assert response.json()['detail'] == '해당 상호가 없습니다.'
    with closing(sqlite3.connect(test_db)) as connection:
        tables = {r[0] for r in connection.execute("SELECT name FROM sqlite_master")}
    assert 'reports' not in tables


def test_store_outside_service_area_returns_404_and_saves_nothing(client, test_db):
    # 서울 가게라도 서비스 14개 구(coverage)가 아니면 가게 상세와 같이 404
    response = client.post('/report', json=valid_body(storeId='outside-1'))

    assert response.status_code == 404
    assert response.json()['detail'] == '해당 상호가 없습니다.'
    with closing(sqlite3.connect(test_db)) as connection:
        tables = {r[0] for r in connection.execute("SELECT name FROM sqlite_master")}
    assert 'reports' not in tables


def test_missing_field_returns_422(client):
    response = client.post('/report', json={'storeId': 'test-1', 'kind': '위반 기록'})

    assert response.status_code == 422


def test_old_snake_case_key_is_rejected(client):
    response = client.post(
        '/report', json={'store_id': 'test-1', 'kind': '위반 기록', 'content': '내용'})

    assert response.status_code == 422


def test_sql_like_content_is_stored_as_plain_text(client, test_db):
    tricky = "'); DROP TABLE stores; --"
    client.post('/report', json=valid_body(content=tricky))

    assert saved_reports(test_db)[0]['내용'] == tricky
    with closing(sqlite3.connect(test_db)) as connection:
        assert connection.execute("SELECT COUNT(*) FROM stores").fetchone()[0] == 2
