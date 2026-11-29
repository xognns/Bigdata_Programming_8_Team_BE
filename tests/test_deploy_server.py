"""배포용 서버(deploy/server.py) 테스트 — /api 로 백엔드, 나머지는 프론트 파일"""
import importlib
import sqlite3
from contextlib import closing

import pytest
from fastapi.testclient import TestClient

import db


@pytest.fixture
def server(tmp_path, monkeypatch):
    """임시 DB + 임시 프론트 빌드 폴더로 deploy.server 를 새로 불러옴"""
    test_db = tmp_path / 'test.sqlite'
    with closing(sqlite3.connect(test_db)) as con:
        con.executescript('''
            CREATE TABLE coverage (구 TEXT, 자료범위 TEXT, 설명 TEXT, 시작 TEXT, 끝 TEXT);
            INSERT INTO coverage VALUES ('강동구', '전체', '', '2024-01-01', '2026-11-01');
        ''')
    monkeypatch.setattr(db, 'DB', test_db)

    dist = tmp_path / 'dist'
    (dist / 'assets').mkdir(parents=True)
    (dist / 'index.html').write_text('<html>front</html>', encoding='utf-8')
    (dist / 'assets' / 'app.js').write_text('console.log(1)', encoding='utf-8')
    (tmp_path / 'secret.txt').write_text('secret', encoding='utf-8')

    def load(password=''):
        monkeypatch.setenv('FRONTEND_DIR', str(dist))
        monkeypatch.setenv('DEMO_PASSWORD', password)
        import deploy.server
        return importlib.reload(deploy.server).app
    return load


def test_api_is_under_api_prefix(server):
    with TestClient(server()) as client:
        response = client.get('/api/about')

    assert response.status_code == 200
    assert response.json()['coverage'][0]['gu'] == '강동구'


def test_frontend_files_and_spa_fallback(server):
    with TestClient(server()) as client:
        assert client.get('/').text == '<html>front</html>'
        assert client.get('/assets/app.js').text == 'console.log(1)'
        # 프론트 화면 주소(예: /store/abc)는 index.html 로 → 프론트 라우터가 처리
        assert client.get('/store/abc').text == '<html>front</html>'


def test_files_outside_frontend_dir_are_not_served(server):
    with TestClient(server()) as client:
        response = client.get('/../secret.txt')

    assert 'secret' not in response.text


def test_password_protects_everything(server):
    with TestClient(server('pw1234')) as client:
        assert client.get('/').status_code == 401
        assert client.get('/api/about').status_code == 401
        assert client.get('/', auth=('team8', 'wrong')).status_code == 401
        assert client.get('/', auth=('team8', 'pw1234')).status_code == 200
        assert client.get('/api/about', auth=('아무나', 'pw1234')).status_code == 200


def test_without_frontend_build_shows_guide(server, tmp_path, monkeypatch):
    app = server()
    monkeypatch.setattr('deploy.server.FRONTEND_DIR', tmp_path / 'empty')
    with TestClient(app) as client:
        response = client.get('/')

    assert response.status_code == 503
    assert 'npm run build' in response.text
