"""점수 자세히 보기(/score-info)와 가게 상세의 평균 대비 점수 테스트 — 임시 SQLite 사용"""
import sqlite3
from contextlib import closing

import pytest
from fastapi.testclient import TestClient

import db
from api import app


def make_db(path, with_scores=True):
    """'전체' 구(강동구) 가게 3곳 + '영업정지 이상만' 구(마포구) 가게 1곳"""
    with closing(sqlite3.connect(path)) as con:
        con.executescript('''
            CREATE TABLE stores (관리번호 TEXT, 사업장명 TEXT, 업태 TEXT, 구 TEXT, 도로명주소 TEXT,
                지번주소 TEXT, 영업상태 TEXT, lat REAL, lng REAL);
            CREATE TABLE coverage (구 TEXT, 자료범위 TEXT, 설명 TEXT);
            CREATE TABLE violations (관리번호 TEXT, 처분일 TEXT, 처분 TEXT, 소분류 TEXT, 출처 TEXT, 위생 INTEGER);
            INSERT INTO coverage VALUES ('강동구', '전체', ''), ('마포구', '영업정지 이상만', '');
            INSERT INTO stores VALUES
                ('a', '가게A', '한식', '강동구', '', '', '영업/정상', NULL, NULL),
                ('b', '가게B', '한식', '강동구', '', '', '영업/정상', NULL, NULL),
                ('c', '가게C', '한식', '강동구', '', '', '영업/정상', NULL, NULL),
                ('m', '가게M', '한식', '마포구', '', '', '영업/정상', NULL, NULL),
                ('closed', '폐업가게', '한식', '강동구', '', '', '폐업', NULL, NULL);
            INSERT INTO violations VALUES
                ('a', '2025-01-01', '과태료', '폐기물 용기', '테스트', 1),
                ('a', '2025-01-02', '과태료', '위생교육 미이수', '테스트', 1),   -- 점수 제외
                ('b', '2023-12-31', '과태료', '폐기물 용기', '테스트', 1),       -- 2024년 전
                ('c', '2025-03-01', '과태료', '해충·설치류', '테스트', 1),
                ('closed', '2025-03-01', '과태료', '해충·설치류', '테스트', 1);  -- 폐업
        ''')
        if with_scores:
            con.executescript('''
                CREATE TABLE scores (관리번호 TEXT, 점수 REAL, 백분위 REAL);
                INSERT INTO scores VALUES ('a', 4.0, 50.0), ('c', 10.0, 100.0), ('m', 7.0, NULL);
                CREATE TABLE score_evaluated (관리번호 TEXT PRIMARY KEY);
                INSERT INTO score_evaluated VALUES ('a'), ('b'), ('c'), ('m');
            ''')


@pytest.fixture
def client(tmp_path, monkeypatch):
    path = tmp_path / 'info.sqlite'
    make_db(path)
    monkeypatch.setattr(db, 'DB', path)
    with TestClient(app) as test_client:
        yield test_client


def test_score_info_sample_and_stats(client):
    body = client.get('/score-info').json()

    assert body['sample'] == {
        'openStores': 4,          # 폐업 제외
        'recordsUsed': 2,         # a 폐기물, c 해충 (위생교육·2024년 전·폐업은 빠짐)
        'scoredStores': 3,
        'comparedStores': 3,      # 점수가 산출된 모든 가게: a, c, m (14개 구 전부)
    }
    assert body['stats'] == {
        'basis': '서비스 14개 구에서 점수가 산출된 모든 가게', 'storeCount': 3,
        'average': 7.0, 'median': 7.0, 'min': 4.0, 'max': 10.0,
    }   # (4 + 10 + 7) / 3 — 마포(영업정지 이상만) 가게도 평균에 들어감


def test_score_info_weights_come_from_grade(client):
    weights = client.get('/score-info').json()['weights']

    assert len(weights) == 15
    # 선행연구 3개가 5점 → 10점 (같은 점수는 이름순), 설문 최고인 해충·설치류는 그다음
    assert [w['reason'] for w in weights[:4]] == ['부패·변질·보관 온도', '음식 재사용', '이물: 금속·유리 등', '해충·설치류']
    assert weights[0] == {'reason': '부패·변질·보관 온도', 'question': 'A9', 'surveyMean': 4.225,
                          'basis': '선행연구', 'baseScore': 5.0, 'weight': 10.0}
    assert weights[3] == {'reason': '해충·설치류', 'question': 'A11', 'surveyMean': 4.675,
                          'basis': '설문', 'baseScore': 4.675, 'weight': 8.53}
    assert weights[-1] == {'reason': '위생모·마스크·위생복', 'question': 'A15', 'surveyMean': 3.013,
                           'basis': '설문', 'baseScore': 3.013, 'weight': 1.0}
    assert [w['weight'] for w in weights] == sorted((w['weight'] for w in weights), reverse=True)


def test_score_info_has_criteria_and_survey(client):
    body = client.get('/score-info').json()

    assert body['survey']['respondents'] == 80
    assert body['excluded'] == ['시설기준 위반(내용 불명)', '위생교육 미이수']
    assert {c['title'] for c in body['criteria']} >= {'대상 기록', '반복 위반', '가중치', '평균·백분위 비교', '자료 범위 차이'}


def test_score_info_without_scores_table(tmp_path, monkeypatch):
    path = tmp_path / 'noscore.sqlite'
    make_db(path, with_scores=False)
    monkeypatch.setattr(db, 'DB', path)

    with TestClient(app) as test_client:
        body = test_client.get('/score-info').json()

    assert body['stats'] is None
    assert body['sample']['scoredStores'] == 0 and body['sample']['comparedStores'] == 0


def test_store_shows_average_and_diff(client):
    score = client.get('/store/c').json()['score']

    # 점수 산출된 모든 가게 평균 (4 + 10 + 7) / 3 = 7.0, 이 가게 10.0 → 평균보다 +3.0 (나쁜 쪽)
    assert score == {'score': 10.0, 'percentile': 100.0, 'average': 7.0, 'diff': 3.0}
    assert client.get('/store/a').json()['score']['diff'] == -3.0


def test_store_outside_full_coverage_has_average(client):
    # '영업정지 이상만' 구 가게도 평균 대비가 나옴 (서비스 범위와 맞춤). 백분위는 DB(scores) 값 그대로
    score = client.get('/store/m').json()['score']

    assert score == {'score': 7.0, 'percentile': None, 'average': 7.0, 'diff': 0.0}


def test_store_without_score_has_null_score(client):
    assert client.get('/store/b').json()['score'] is None
