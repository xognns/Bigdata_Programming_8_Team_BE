# ─────────────────────────────────────────────────────────────
# 좋은 기록(위생등급·모범음식점·안심식당) → hygiene.db 의 good_records 표로 연결
#
# 사용 (data 폴더에서): data/good/ 에 CSV·엑셀을 넣고  python ../build/load_good.py
#   - good/ 안의 CSV를 전부 읽어서 good_records 표를 "새로" 만든다 (실행할 때마다 처음부터)
#   - 각 줄을 stores(서울 가게 69만)의 관리번호에 연결한다
#   - 연결 못 한 줄은 good_미연결.csv 로 따로 저장 → 사람이 확인
# CSV 양식은 좋은기록_양식.csv 참고 (필수: 종류, 상호, 주소)
# ─────────────────────────────────────────────────────────────
import csv, glob, os, re, sqlite3
from collections import defaultdict


# ── 주소·상호를 비교하기 좋게 다듬는 함수 (build_db.py 와 같은 규칙) ──
def road_key(a):
    """도로명주소 → '용산구 후암로 95-1' 처럼 '구 + 도로명 + 건물번호'만 남김 (괄호·층·호 제거)"""
    a = re.sub(r'\(.*?\)', '', a or '').split(',')[0]
    m = re.match(r'^(.*?[가-힣0-9]+(?:로|길|대로)\s*\d+(?:-\d+)?)', a)
    s = re.sub(r'\s+', ' ', m.group(1) if m else a).strip()
    return re.sub(r'^서울\S*', '', s).strip()

def jibun_key(a):
    """지번주소 → '용산구 동자동 11-3' 처럼 '구 + 동 + 번지'만 남김"""
    m = re.search(r'(\S+구)\s+(\S+?[동가리])\s+(산?\d+(?:-\d+)?)', a or '')
    return ' '.join(m.groups()) if m else None

def clean_name(s):
    """상호 비교용: 띄어쓰기·괄호·점 등을 지우고 소문자로 ('김밥 천국(본점)' → '김밥천국본점')"""
    return re.sub(r'[\s\(\)\[\]·.,\-_]', '', s or '').lower()

def clean_date(s):
    """'2024.3.5', '20240305', '2024-03-05' → '2024-03-05'"""
    n = re.findall(r'\d+', s or '')
    if len(n) == 1 and len(n[0]) == 8: n = [n[0][:4], n[0][4:6], n[0][6:]]
    return f'{n[0]}-{int(n[1]):02d}-{int(n[2]):02d}' if len(n) >= 3 else None

def expiry(종류, 지정일, 만료일):
    """만료일. 파일에 있으면 그대로, 위생등급인데 없으면 지정일부터 2년 (모범음식점 등은 없으면 None = 계속 유효)"""
    if 만료일 or 종류 != '위생등급' or not 지정일: return 만료일
    if 지정일[5:] == '02-29': return f'{int(지정일[:4]) + 2}-02-28'    # 2년 뒤는 윤년이 아니라 2월 29일이 없음
    return f'{int(지정일[:4]) + 2}{지정일[4:]}'


# ── 1) 주소 → 가게 후보 목록 (색인) 만들기 ──
#   "이 주소에 어떤 가게들이 있나?"를 바로 찾기 위해 dict 에 미리 넣어 둔다
def build_index(con):
    by_addr = defaultdict(list)
    for 관리번호, 상호, 도로명, 지번, 상태 in con.execute(
            'SELECT 관리번호, 사업장명, 도로명주소, 지번주소, 영업상태 FROM stores'):
        store = {'관리번호': 관리번호, '상호': clean_name(상호), '영업중': 상태 == '영업/정상'}
        if 도로명: by_addr[road_key(도로명)].append(store)
        if jibun_key(지번): by_addr[jibun_key(지번)].append(store)
    return by_addr


def match(by_addr, 주소, 상호):
    """같은 주소의 가게 중에서 상호가 같은 가게를 찾는다. 없으면 None.
    좋은 기록은 엉뚱한 가게에 붙으면 안 되므로 '주소만 같은' 경우는 연결하지 않는다."""
    후보 = by_addr.get(road_key(주소)) or by_addr.get(jibun_key(주소)) or []
    n = clean_name(상호)
    같은상호 = [s for s in 후보 if s['상호'] == n] \
        or [s for s in 후보 if len(n) >= 3 and (n in s['상호'] or s['상호'] in n)]   # '김밥천국 후암점' 같은 경우
    if not 같은상호: return None
    같은상호.sort(key=lambda s: not s['영업중'])        # 영업 중인 가게를 먼저
    return 같은상호[0]['관리번호']


# ── 2) good/ 폴더의 파일 읽기 (CSV 또는 엑셀) ──
# 기관마다 열 이름이 달라서, 여러 이름을 우리 이름 하나로 맞춘다
ALIAS = {'상호': ['상호', '업소명'], '주소': ['주소', '소재지'], '등급': ['등급', '지정등급'],
         '지정일': ['지정일', '지정일자'], '만료일': ['만료일'], '종류': ['종류']}

def read_csv(path):
    for enc in ('utf-8-sig', 'cp949'):                 # 엑셀 저장 CSV는 cp949인 경우가 많음
        try:
            with open(path, encoding=enc) as f: return list(csv.DictReader(f))
        except UnicodeDecodeError: pass
    raise ValueError(f'{path}: 인코딩을 못 읽음')

def read_xlsx(path):
    """엑셀 원본 그대로 읽기. 위에 제목 줄이 있어도 '업소명'/'상호'가 있는 줄을 열 이름 줄로 찾는다"""
    import openpyxl                                    # 엑셀 읽는 라이브러리 (.venv에 설치됨)
    rows = list(openpyxl.load_workbook(path, read_only=True).active.iter_rows(values_only=True))
    h = next(i for i, r in enumerate(rows[:10]) if '업소명' in r or '상호' in r)
    head = [str(c or '').strip() for c in rows[h]]
    return [dict(zip(head, r)) for r in rows[h + 1:]]

def standardize(r, path):
    """한 줄을 {상호, 주소, 등급, 지정일, 만료일, 종류} 로 맞추기"""
    r = {k.strip(): str(v).strip() for k, v in r.items() if k and v is not None}
    out = {std: next((r[a] for a in names if r.get(a)), '') for std, names in ALIAS.items()}
    if not out['종류']:                                 # 종류 열이 없으면 파일 이름으로 판단
        name = os.path.basename(path)
        out['종류'] = '위생등급' if '위생등급' in name else '모범음식점' if '모범' in name \
            else '안심식당' if '안심' in name else '기타'
    return out

def load(con, paths):
    """paths 의 파일을 읽어 con 의 good_records 표를 새로 만든다. 연결 못 한 줄 목록을 돌려준다."""
    con.executescript('''
    DROP TABLE IF EXISTS good_records;
    CREATE TABLE good_records(
      id INTEGER PRIMARY KEY, 관리번호 TEXT,          -- 연결된 가게 (못 찾으면 NULL)
      종류 TEXT, 등급 TEXT, 지정일 TEXT, 만료일 TEXT,  -- 위생등급/모범음식점/안심식당, 매우우수 등
      원본상호 TEXT, 원본주소 TEXT, 출처 TEXT);       -- 원래 CSV 값 (확인용)
    ''')
    by_addr = build_index(con)
    rows, 미연결 = [], []
    for path in paths:
        for r in (read_xlsx(path) if path.endswith('.xlsx') else read_csv(path)):
            r = standardize(r, path)
            if not r['주소'].startswith('서울'): continue    # 서울만 (위생등급 파일은 전국)
            지정일 = clean_date(r['지정일'])
            만료일 = expiry(r['종류'], 지정일, clean_date(r['만료일']))
            관리번호 = match(by_addr, r['주소'], r['상호'])
            rows.append((관리번호, r['종류'], r['등급'] or None, 지정일, 만료일,
                         r['상호'], r['주소'], os.path.basename(path)))
            if not 관리번호: 미연결.append(r)

    con.executemany('INSERT INTO good_records(관리번호,종류,등급,지정일,만료일,원본상호,원본주소,출처) '
                    'VALUES (?,?,?,?,?,?,?,?)', rows)
    con.execute('CREATE INDEX g_store ON good_records(관리번호)')   # 가게별 조회를 빠르게
    con.commit()
    return 미연결


if __name__ == '__main__':
    con = sqlite3.connect('hygiene.db')
    미연결 = load(con, sorted(glob.glob('good/*.csv') + glob.glob('good/*.xlsx')))

    # ── 3) 결과 보고 ──
    for 종류, 전체, 연결 in con.execute(
            'SELECT 종류, COUNT(*), COUNT(관리번호) FROM good_records GROUP BY 종류'):
        print(f'{종류}: {전체}건 중 {연결}건 연결')
    if 미연결:
        with open('good_미연결.csv', 'w', newline='', encoding='utf-8-sig') as f:
            w = csv.DictWriter(f, fieldnames=list(미연결[0])); w.writeheader(); w.writerows(미연결)
        print(f'연결 못 한 {len(미연결)}건 → good_미연결.csv 확인')
