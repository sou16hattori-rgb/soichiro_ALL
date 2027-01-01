"""award-search 共通処理"""
import csv, datetime as dt, glob, json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JST = dt.timezone(dt.timedelta(hours=9))
CFG = json.load(open(os.path.join(ROOT, "config", "config.json"), encoding="utf-8"))
def stop(msg, code=3):
    print("【停止】" + msg); sys.exit(code)
CABIN = {"economy": "エコノミー", "premium": "プレミアムエコノミー", "business": "ビジネス", "first": "ファースト"}
CABIN_R = {v: k for k, v in CABIN.items()}
def now():
    """受入テストだけ AWARD_NOW で時刻を固定する"""
    t = os.environ.get("AWARD_NOW"); return dt.datetime.fromisoformat(t) if t else dt.datetime.now(JST)
def load(p): return json.load(open(p, encoding="utf-8"))
def save(p, o):
    with open(p, "w", encoding="utf-8") as f: json.dump(o, f, ensure_ascii=False, indent=1)
def read_csv(p):
    with open(p, encoding="utf-8-sig", newline="") as f: return list(csv.DictReader(f))
def result_files(d):
    """results内の結果CSVを古い順に返す（日付.csv、日付_2.csv …）"""
    out = []
    for p in glob.glob(os.path.join(d, "*.csv")):
        m = re.fullmatch(r"(\d{4}-\d\d-\d\d)(?:_(\d+))?\.csv", os.path.basename(p))
        if m: out.append((m[1], int(m[2] or 1), p))
    return [p for _, _, p in sorted(out)]
def next_result(d):
    day = now().strftime("%Y-%m-%d"); n = 1
    while True:
        p = os.path.join(d, day + (f"_{n}" if n > 1 else "") + ".csv")
        if not os.path.exists(p): return p
        n += 1
