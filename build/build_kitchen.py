# ─────────────────────────────────────────────────────────────
# 샵인샵(같은 주방) 찾기 → stores 표에 '주방키' 열을 채운다
#
# 규칙 (앞서 은평·금천 분석에서 쓴 기준과 같음)
#   1. 도로명주소에 '○○호'까지 있는 가게만 본다 (호수가 없으면 건물 전체라서 같은 주방인지 모름)
#      지하철 '2호선', 건물 '1호관'·'3호동'은 호수로 보지 않는다
#   2. 주소가 글자 그대로 같으면(띄어쓰기 무시) 같은 공간 = 같은 주방 후보
#   3. 그중 지금 영업 중이고, 상호가 서로 '다른 브랜드'인 가게가 2곳 이상이면 샵인샵
#      (이름이 비슷하면 같은 브랜드로 봄: '김밥천국'과 '김밥천국 후암점' → 같은 브랜드, 샵인샵 아님)
#
# 사용 (data 폴더에서): python ../build/build_kitchen.py   (build_db.py 로 DB를 새로 만들었으면 다시 실행)
# ─────────────────────────────────────────────────────────────
import re, sqlite3, difflib
from collections import defaultdict

con = sqlite3.connect('hygiene.db')


def kitchen_key(addr):
    """'서울특별시 마포구 ○○로 12, 1층 101호 (합정동)' → 띄어쓰기 없앤 주소. 호수가 없으면 None"""
    if not addr or not re.search(r'\d+호(?![선관동])', addr): return None   # '2호선'·'1호관'·'3호동'은 호수 아님 (routers/kitchen.py 와 같은 규칙)
    return re.sub(r'\s+', '', addr)

def clean_name(s):
    """상호 비교용: 괄호 안(지점명 등)·띄어쓰기·기호를 지운다"""
    return re.sub(r'[\s\[\]·.,\-_]', '', re.sub(r'\(.*?\)', '', s or '')).lower()

def same_brand(a, b):
    """두 상호가 같은 브랜드인가? 같거나, 한쪽이 다른 쪽을 포함하거나, 60% 이상 비슷하면 같음"""
    a, b = clean_name(a), clean_name(b)
    return a == b or (min(len(a), len(b)) >= 2 and (a in b or b in a)) \
        or difflib.SequenceMatcher(None, a, b).ratio() >= 0.6


# 1) 지금 영업 중인 가게를 '주소(호수까지)'별로 묶기
groups = defaultdict(list)
for 관리번호, 상호, 주소 in con.execute(
        "SELECT 관리번호, 사업장명, 도로명주소 FROM stores WHERE 영업상태 = '영업/정상'"):
    k = kitchen_key(주소)
    if k: groups[k].append((관리번호, 상호))

# 2) 묶음 안에서 브랜드 수 세기 → 2개 이상이면 샵인샵
updates = []
for k, stores in groups.items():
    brands = []                                    # 브랜드 대표 상호 목록
    for _, 상호 in stores:
        if not any(same_brand(상호, b) for b in brands): brands.append(상호)
    if len(brands) >= 2:
        updates += [(k, 관리번호) for 관리번호, _ in stores]

# 3) stores 표에 주방키 저장 (샵인샵이 아니면 NULL)
cols = [r[1] for r in con.execute('PRAGMA table_info(stores)')]
if '주방키' not in cols: con.execute('ALTER TABLE stores ADD COLUMN 주방키 TEXT')   # 처음 한 번만 열 추가
con.execute('UPDATE stores SET 주방키 = NULL')
con.executemany('UPDATE stores SET 주방키 = ? WHERE 관리번호 = ?', updates)
con.execute('CREATE INDEX IF NOT EXISTS s_kitchen ON stores(주방키)')
con.commit()

n_kitchen = len({k for k, _ in updates})
print(f'샵인샵 주방 {n_kitchen}곳, 해당 가게 {len(updates)}곳')
# 이 주방들 중 위생 기록이 있는 곳
print('위생 기록 있는 샵인샵 주방', con.execute('''
    SELECT COUNT(DISTINCT s.주방키) FROM stores s JOIN violations v USING(관리번호)
    WHERE s.주방키 IS NOT NULL AND v.위생 = 1''').fetchone()[0], '곳')
