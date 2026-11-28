import sqlite3
from contextlib import closing

import pytest
from fastapi.testclient import TestClient

import db
from api import app

SHARED = '서울특별시강동구성안로201,1층103호(천호동)'


@pytest.fixture
def client(tmp_path, monkeypatch):
    test_db = tmp_path / "test.sqlite"
    with closing(sqlite3.connect(test_db)) as connection:
        connection.executescript(
            f"""
            CREATE TABLE stores (
                관리번호 TEXT, 사업장명 TEXT, 업태 TEXT, 구 TEXT,
                도로명주소 TEXT, 지번주소 TEXT, 영업상태 TEXT, 주방키 TEXT
            );
            CREATE TABLE coverage (구 TEXT, 자료범위 TEXT, 설명 TEXT);
            CREATE TABLE violations (
                관리번호 TEXT, 처분일 TEXT, 처분 TEXT, 소분류 TEXT,
                출처 TEXT, 위생 INTEGER, 원문 TEXT
            );
            INSERT INTO coverage VALUES ('강동구', '전체', '테스트');
            INSERT INTO stores VALUES
                ('k-1', '카츠가게', '일식', '강동구', '서울특별시 강동구 성안로 201, 1층 103호 (천호동)', NULL, '영업/정상', '{SHARED}'),
                ('k-2', '식탁가게', '한식', '강동구', '서울특별시 강동구 성안로 201, 1층 103호 (천호동)', NULL, '영업/정상', '{SHARED}'),
                ('k-3', '버거가게', '패스트푸드', '강동구', '서울특별시 강동구 성안로 201, 1층 103호 (천호동)', NULL, '영업/정상', '{SHARED}'),
                ('k-closed', '닫은가게', '한식', '강동구', '서울특별시 강동구 성안로 201, 1층 103호 (천호동)', NULL, '폐업', NULL),
                ('solo', '혼자가게', '한식', '강동구', '서울특별시 강동구 천호대로 1, 2층 201호 (천호동)', NULL, '영업/정상', NULL),
                ('no-unit', '건물가게', '한식', '강동구', '서울특별시 강동구 천호대로 2 (천호동)', NULL, '영업/정상', NULL),
                ('subway', '역사가게', '분식', '강동구', '서울특별시 강동구 천호대로 지하 3 (천호동, 5호선 역사내)', NULL, '영업/정상', NULL),
                ('closed', '폐업가게', '한식', '강동구', '서울특별시 강동구 천호대로 4, 1층 101호 (천호동)', NULL, '폐업', NULL),
                ('closed-no-unit', '폐업호수없음', '한식', '강동구', '서울특별시 강동구 천호대로 4', NULL, '폐업', NULL),
                ('outside', '다른구가게', '한식', '강남구', '서울특별시 강남구 논현로 1, 1층 101호', NULL, '영업/정상', 'x');
            INSERT INTO violations VALUES
                ('k-2', '2024-03-01', '과태료', '건강진단 미실시', '정보공개청구', 1, '비공개 원문'),
                ('k-2', '2025-05-01', '시정명령', '위생모 미착용', '식약처 공개(I2630)', 1, '비공개 원문2'),
                ('k-2', '2023-01-01', '과태료', '오래된 위반', '정보공개청구', 1, '오래된 원문'),
                ('k-2', '2024-04-01', '과태료', '주류 제공', '정보공개청구', 0, '무관한 원문'),
                ('k-1', '2024-06-01', '과태료', '선택한 가게 위반', '정보공개청구', 1, '내 원문');
            """
        )
    monkeypatch.setattr(db, "DB", test_db)
    with TestClient(app) as test_client:
        yield test_client


def test_kitchen_lists_other_open_stores_with_their_records(client):
    response = client.get('/store/k-1/kitchen')

    assert response.status_code == 200
    body = response.json()
    assert body['status'] == 'shared'
    assert set(body) == {'status', 'message', 'stores', 'exclusionReason'}
    assert body['exclusionReason'] is None
    assert body['message'] == ('같은 주소(호수까지)에서 영업 중인 다른 상호입니다. '
                               '이 상호들의 위반 기록은 선택한 가게의 점수에 반영되지 않습니다.')
    # 나 자신과 폐업한 가게는 빠지고, 상호 가나다순
    assert [s['name'] for s in body['stores']] == ['버거가게', '식탁가게']
    burger, table = body['stores']
    assert burger == {
        'storeId': 'k-3', 'name': '버거가게',
        'roadAddress': '서울특별시 강동구 성안로 201, 1층 103호 (천호동)', 'violations': [],
    }
    # 위생 관련 + 2024-01-01 이후만, 최근 순
    assert table['violations'] == [
        {'date': '2025-05-01', 'action': '시정명령', 'reason': '위생모 미착용', 'source': '식약처 공개(I2630)'},
        {'date': '2024-03-01', 'action': '과태료', 'reason': '건강진단 미실시', 'source': '정보공개청구'},
    ]


def test_kitchen_never_returns_original_text_or_own_records(client):
    response = client.get('/store/k-1/kitchen')

    assert '원문' not in response.text
    assert '선택한 가게 위반' not in response.text


def test_kitchen_with_unit_but_no_partner_is_none(client):
    body = client.get('/store/solo/kitchen').json()

    assert body['status'] == 'none'
    assert body['stores'] == []
    assert body['message'] == '같은 주소(호수까지)에서 영업 중인 다른 상호가 확인되지 않았습니다.'
    assert body['exclusionReason'] is None


@pytest.mark.parametrize('store_id,reason,message', [
    ('no-unit', 'MISSING_UNIT', '주소에 호수 정보가 없어 같은 공간을 쓰는 상호인지 판단할 수 없습니다.'),
    ('subway', 'MISSING_UNIT', '주소에 호수 정보가 없어 같은 공간을 쓰는 상호인지 판단할 수 없습니다.'),
    ('closed', 'NOT_OPERATING', '영업 중이 아닌 가게는 같은 공간을 쓰는 상호를 판단하지 않습니다.'),
    ('closed-no-unit', 'NOT_OPERATING', '영업 중이 아닌 가게는 같은 공간을 쓰는 상호를 판단하지 않습니다.'),
])
def test_kitchen_without_unit_or_not_open_is_excluded(client, store_id, reason, message):
    body = client.get(f'/store/{store_id}/kitchen').json()

    assert body['status'] == 'excluded'
    assert body['stores'] == []
    assert body['message'] == message
    assert body['exclusionReason'] == reason


def test_kitchen_excluded_and_none_have_different_messages(client):
    none = client.get('/store/solo/kitchen').json()['message']
    excluded = client.get('/store/no-unit/kitchen').json()['message']

    assert none != excluded


@pytest.mark.parametrize('store_id', ['missing', 'outside'])
def test_kitchen_returns_404_for_unknown_or_out_of_service_store(client, store_id):
    response = client.get(f'/store/{store_id}/kitchen')

    assert response.status_code == 404
    assert response.json()['detail'] == '해당 상호가 없습니다.'
