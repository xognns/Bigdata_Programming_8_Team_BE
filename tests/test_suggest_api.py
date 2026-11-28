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
        # /search 가 지도 좌표 칸(lat·lng)을 읽으므로 같이 만들어 둠 (build_coords.py 가 채우는 칸)
        con.executescript("ALTER TABLE stores ADD COLUMN lat REAL; ALTER TABLE stores ADD COLUMN lng REAL;")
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


def test_korean_names_come_first_then_english_then_others(tmp_path, monkeypatch):
    test_db = tmp_path / "order.sqlite"
    make_db(test_db, extra_stores=[
        ("o1", "119 우동"), ("o2", "(주)우동나라"), ("o3", "bob우동"), ("o4", "Apple우동"),
        ("o5", "하늘우동"), ("o6", "가람우동"), ("o7", "나루 우동"), ("o8", "ㄱ우동"),
    ])
    monkeypatch.setattr(db, "DB", test_db)

    with TestClient(app) as test_client:
        names = suggest(test_client, "강동구", "우동").json()

    assert names == [
        "ㄱ우동", "가람우동", "나루 우동", "하늘우동",   # 한글: ㄱㄴㄷ순
        "Apple우동", "bob우동",                          # 영어: ABC순 (대소문자 구분 없음)
        "(주)우동나라", "119 우동",                      # 숫자·기호
    ]


def test_korean_names_are_not_pushed_out_by_numbers(tmp_path, monkeypatch):
    # 숫자로 시작하는 상호가 10개 넘게 있어도 한글 상호가 먼저 추천됨
    test_db = tmp_path / "numbers.sqlite"
    make_db(test_db, extra_stores=[(f"n{i}", f"{i}번 만두") for i in range(12)] + [("k1", "고향만두")])
    monkeypatch.setattr(db, "DB", test_db)

    with TestClient(app) as test_client:
        names = suggest(test_client, "강동구", "만두").json()

    assert len(names) == 10
    assert names[0] == "고향만두"


def test_query_is_trimmed(client):
    assert suggest(client, "강동구", "  떡볶이  ").json() == ["떡볶이"]


@pytest.mark.parametrize("q", ["가나 김밥", "엄마손", "손칼국수"])
def test_different_inner_spacing_is_not_suggested(client, q):
    # /search 와 같은 규칙: 가운데 띄어쓰기가 상호와 다르면 추천하지 않음
    assert suggest(client, "강동구", q).json() == []


@pytest.mark.parametrize("q", ["엄마 손", "손 칼국수", " 엄마 손 칼국수 "])
def test_same_inner_spacing_is_suggested(client, q):
    assert suggest(client, "강동구", q).json() == ["엄마 손 칼국수"]


def test_every_suggestion_is_found_by_search(client):
    # 추천에 뜬 상호를 그대로 검색하면 반드시 결과가 있어야 함
    for name in suggest(client, "강동구", "김밥").json():
        found = client.get("/search", params={"gu": "강동구", "q": name}).json()
        assert name in [store["name"] for store in found]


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
