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
                ('test-1', '테스트 식당', '한식', '강동구', '주소', NULL, '영업'),
                ('test-2', '깨끗한 식당', '분식', '강동구', '주소2', '지번2', '영업');
            INSERT INTO coverage VALUES ('강동구', '전체', '테스트');
            INSERT INTO violations VALUES
                ('test-1', '2024-03-01', '시정명령', '위생', '테스트', 1, '비공개 원문'),
                ('test-1', '2023-01-01', '과태료', '위생', '테스트', 1, '오래된 원문'),
                ('test-1', '2024-04-01', '과태료', '기타', '테스트', 0, '무관한 원문');
            INSERT INTO good_records VALUES
                ('test-1', '위생등급', '우수', '2024-01-01', '2000-01-01'),
                ('test-1', '모범음식점', NULL, '2024-02-01', NULL),
                ('test-2', '위생등급', '매우우수', '2025-01-01', '2999-12-31');
            -- 지도 좌표 (build_coords.py 가 채우는 칸). test-2 만 좌표 있음
            ALTER TABLE stores ADD COLUMN lat REAL;
            ALTER TABLE stores ADD COLUMN lng REAL;
            UPDATE stores SET lat = 37.530091, lng = 127.123688 WHERE 관리번호 = 'test-2';
            """
        )
    monkeypatch.setattr(db, "DB", test_db)
    with TestClient(app) as test_client:
        yield test_client


def test_store_returns_only_relevant_records_without_original_text(client):
    response = client.get('/store/test-1')

    assert response.status_code == 200
    body = response.json()
    assert body['store']['name'] == '테스트 식당'
    assert body['hasHistory'] is True
    # 위생 관련 + 2024-01-01 이후 1건만 (2023년 것, 위생 무관한 것은 빠짐)
    assert body['violations'] == [
        {'date': '2024-03-01', 'action': '시정명령', 'reason': '위생', 'source': '테스트', 'nth': 1},
    ]
    assert '비공개 원문' not in response.text
    # 만료된 위생등급(만료일 2000-01-01)은 빠지고, 만료일 없는 것만 남음
    assert body['goodRecords'] == [
        {'kind': '모범음식점', 'grade': None, 'startDate': '2024-02-01', 'endDate': None},
    ]


def test_store_shows_good_record_until_expiry_date(client):
    # 만료일이 아직 안 지난 위생등급은 보여줌
    body = client.get('/store/test-2').json()

    assert body['goodRecords'] == [
        {'kind': '위생등급', 'grade': '매우우수', 'startDate': '2025-01-01', 'endDate': '2999-12-31'},
    ]


def test_store_fields_use_camel_case(client):
    body = client.get('/store/test-2').json()

    assert body['store'] == {
        'storeId': 'test-2',
        'name': '깨끗한 식당',
        'businessType': '분식',
        'gu': '강동구',
        'roadAddress': '주소2',
        'lotAddress': '지번2',
        'status': '영업',
        'lat': 37.530091,
        'lng': 127.123688,
        'coverage': '전체',
        'coverageNote': '테스트',
    }
    assert set(body) == {'store', 'score', 'scoreStatus', 'hasHistory', 'violations', 'goodRecords',
                         'violationStatus', 'certificationStatus', 'reviewPending', 'notice'}


def test_store_without_violations_has_no_history_and_no_score(client):
    body = client.get('/store/test-2').json()

    assert body['hasHistory'] is False
    assert body['violations'] == []
    assert body['score'] is None
    assert body['scoreStatus'] == 'DATA_NOT_READY'


def test_store_without_coordinates_has_null_lat_lng(client):
    store = client.get('/store/test-1').json()['store']

    assert store['lat'] is None and store['lng'] is None


def test_store_returns_404_for_unknown_id(client):
    response = client.get('/store/missing')

    assert response.status_code == 404
    assert response.json()['detail'] == '해당 상호가 없습니다.'


def test_record_status_reflects_only_returned_records(client):
    first = client.get('/store/test-1').json()
    second = client.get('/store/test-2').json()
    assert (first['violationStatus'], first['certificationStatus']) == ('HAS_RECORD', 'HAS_RECORD')
    assert (second['violationStatus'], second['certificationStatus']) == ('UNVERIFIED', 'HAS_RECORD')
    assert first['reviewPending'] == {'storeLink': None, 'violations': None, 'certifications': None}


def test_review_pending_by_store_and_kind(client):
    for kind in ('위반 기록', '인증 정보'):
        assert client.post('/report', json={'storeId': 'test-1', 'kind': kind, 'content': '오류 신고'}).status_code == 200
    assert client.post('/report', json={'storeId': 'test-2', 'kind': '상호 연결', 'content': '오류 신고'}).status_code == 200

    first = client.get('/store/test-1').json()['reviewPending']
    second = client.get('/store/test-2').json()['reviewPending']
    assert first == {'storeLink': False, 'violations': True, 'certifications': True}
    assert second == {'storeLink': True, 'violations': False, 'certifications': False}

    with sqlite3.connect(db.DB) as con:
        con.execute("UPDATE reports SET 상태 = '처리 완료' WHERE 관리번호 = ? AND 종류 = ?", ('test-1', '인증 정보'))
    assert client.get('/store/test-1').json()['reviewPending'] == {
        'storeLink': False, 'violations': True, 'certifications': False,
    }


def test_missing_record_tables_are_unverified(client):
    with sqlite3.connect(db.DB) as con:
        con.execute('DROP TABLE violations')
        con.execute('DROP TABLE good_records')
    body = client.get('/store/test-1').json()
    assert body['violations'] == [] and body['violationStatus'] == 'UNVERIFIED'
    assert body['goodRecords'] == [] and body['certificationStatus'] == 'UNVERIFIED'


def test_only_expired_certification_is_unverified(client):
    with sqlite3.connect(db.DB) as con:
        con.execute("DELETE FROM good_records WHERE 관리번호 = ? AND 만료일 IS NULL", ('test-1',))
    body = client.get('/store/test-1').json()
    assert body['goodRecords'] == []
    assert body['certificationStatus'] == 'UNVERIFIED'
