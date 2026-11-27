"""검색어 추천 API(/suggest) 테스트 — 진짜 DB 대신 가게 몇 개만 넣은 임시 SQLite 를 쓴다."""
import sqlite3
from contextlib import closing

import pytest
from fastapi.testclient import TestClient

import db
from api import app


def make_db(path, extra_stores=()):
    """테스트용 임시 DB: 강동구 가게 여러 곳 + 다른 구 1곳"""
    with closing(sqlite3.connect(path)) as con:
        con.executescript(
            """
            CREATE TABLE stores (관리번호 TEXT, 사업장명 TEXT, 구 TEXT, 도로명주소 TEXT, 영업상태 TEXT);
            CREATE TABLE coverage (구 TEXT);
            INSERT INTO coverage VALUES ('강동구'), ('광진구');
            INSERT INTO stores VALUES
                ('s1', '하나김밥',   '강동구', '주소1', '영업/정상'),
                ('s2', '김밥',       '강동구', '주소2', '영업/정상'),
                ('s3', '가나김밥',   '강동구', '주소3', '영업/정상'),
                ('s4', '김밥천국',   '강동구', '주소4', '폐업'),
                ('s5', '떡볶이',     '강동구', '주소5', '영업/정상'),
                ('s6', '김밥나라',   '광진구', '주소6', '영업/정상'),
                ('s7', '가나김밥',   '강동구', '주소7', '영업/정상'),
                ('s8', 'BBQ치킨',    '강동구', '주소8', '영업/정상'),
                ('s9', '100%한우',   '강동구', '주소9', '영업/정상'),
                ('s10', '엄마 손 칼국수', '강동구', '주소10', '영업/정상');
            """
        )
        con.executemany("INSERT INTO stores VALUES (?, ?, '강동구', '주소', '영업/정상')", extra_stores)
        con.commit()


@pytest.fixture
def client(tmp_path, monkeypatch):
    test_db = tmp_path / "test.sqlite"
    make_db(test_db)
    monkeypatch.setattr(db, "DB", test_db)
    with TestClient(app) as test_client:
        yield test_client


def suggest(client, gu, q):
    return client.get("/suggest", params={"gu": gu, "q": q})


def test_names_containing_query_in_alphabetical_order(client):
    response = suggest(client, "강동구", "김밥")

    assert response.status_code == 200
    # 가나다순. 폐업한 '김밥천국', 다른 구의 '김밥나라', 검색어가 없는 '떡볶이' 는 빠짐
    # '가나김밥' 은 두 곳이지만 한 번만 나옴
    assert response.json() == ["가나김밥", "김밥", "하나김밥"]


def test_suggestions_follow_selected_gu(client):
    assert suggest(client, "광진구", "김밥").json() == ["김밥나라"]


def test_at_most_ten_suggestions(tmp_path, monkeypatch):
    test_db = tmp_path / "many.sqlite"
    make_db(test_db, extra_stores=[(f"m{i}", f"만두{i:02d}호점") for i in range(15)])
    monkeypatch.setattr(db, "DB", test_db)

    with TestClient(app) as test_client:
        names = suggest(test_client, "강동구", "만두").json()

    assert names == [f"만두{i:02d}호점" for i in range(10)]


def test_query_is_trimmed(client):
    assert suggest(client, "강동구", "  떡볶이  ").json() == ["떡볶이"]


def test_spaces_in_query_are_ignored(client):
    # 띄어 써서 입력해도 붙여 쓴 상호가 추천됨
    assert suggest(client, "강동구", "가나 김밥").json() == ["가나김밥"]


@pytest.mark.parametrize("q", ["엄마손", "엄마 손", "손칼국수", "엄마 손 칼국수"])
def test_spaces_in_store_name_are_ignored(client, q):
    # 붙여 써서 입력해도 띄어 쓴 상호가 추천되고, 상호명은 DB 에 있는 그대로 나감
    assert suggest(client, "강동구", q).json() == ["엄마 손 칼국수"]


@pytest.mark.parametrize("q", ["", "   "])
def test_blank_query_returns_empty_list(client, q):
    response = suggest(client, "강동구", q)

    assert response.status_code == 200
    assert response.json() == []


def test_no_result_returns_empty_list(client):
    response = suggest(client, "강동구", "없는가게")

    assert response.status_code == 200
    assert response.json() == []


def test_english_query_ignores_case(client):
    assert suggest(client, "강동구", "bbq").json() == ["BBQ치킨"]


@pytest.mark.parametrize("q", ["%", "_"])
def test_like_special_characters_are_plain_text(client, q):
    # '%' 는 SQL 에서 '아무 글자'라는 뜻이지만, 여기서는 글자 그대로 찾아야 함
    expected = ["100%한우"] if q == "%" else []
    assert suggest(client, "강동구", q).json() == expected


def test_sql_like_query_does_not_break_db(client):
    response = suggest(client, "강동구", "'; DROP TABLE stores; --")

    assert response.status_code == 200
    assert response.json() == []
    assert suggest(client, "강동구", "떡볶이").json() == ["떡볶이"]


def test_non_service_gu_returns_400(client):
    response = suggest(client, "강남구", "김밥")

    assert response.status_code == 400
    assert response.json()["detail"] == "서비스 지역이 아닙니다."


@pytest.mark.parametrize("params", [{}, {"gu": "강동구"}, {"q": "김밥"}])
def test_missing_parameters_return_422(client, params):
    assert client.get("/suggest", params=params).status_code == 422
