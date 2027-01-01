"""受入テスト。スキルを修正したら必ず流す（通信なし・数秒）: python3 tests/run_tests.py"""
import json, os, re, shutil, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); S = os.path.join(H, "..", "scripts"); FX = os.path.join(H, "fixture")
sys.path.insert(0, S); from common import read_csv
ENV = dict(os.environ, AWARD_NOW="2027-01-01T13:30:00+09:00"); T = tempfile.mkdtemp(); ng = 0
def run(f, *a): r = subprocess.run([sys.executable, os.path.join(S, f), *a], capture_output=True, text=True, env=ENV, cwd=T); return r.returncode, r.stdout + r.stderr
def ck(name, ok, info=""):
    global ng; ng += not ok; print("OK " if ok else "NG ", name, "" if ok else info)
def flow(tag, seats, *opt, prev=True):
    d = os.path.join(T, tag); os.makedirs(d + "/results")
    if prev: shutil.copy(FX + "/2027-01-01.csv", d + "/results/")
    json.dump(seats, open(d + "/s.json", "w"))
    c, o = run("prepare.py", "--seats", d + "/s.json", "--results", d + "/results", "--out", d + "/p.json", "--from", "2027-01-02", "--to", "2027-03-02", *opt)
    if c: return d, c, o, None, ""
    c, o2 = run("judge.py", "--pairs", d + "/p.json", "--fares", FX + "/fares.json", "--results", d + "/results", "--body", d + "/b.md")
    csvp = re.search(r"CSV: (.*)", o2); return d, c, o + o2, csvp and csvp[1], open(d + "/b.md").read() if os.path.exists(d + "/b.md") else ""
base = json.load(open(FX + "/seats.json")); before = open(FX + "/2027-01-01.csv", "rb").read()
d, c, o, p, b = flow("a", base, "--balance", "36000"); R = read_csv(p) if p else []
get = lambda R, *k: next((r for r in R if (r["都市"], r["往路出発"], r["復路出発"]) == k and r["クラス"] == "エコノミー" and r["判定"]), {})
r = get(R, "上海", "2027-02-12", "2027-02-15"); ck("A1 上海2/12-2/15は乗継94,010円で判定し1.34円=保留", (r.get("判定"), r.get("マイル価値円"), r.get("判定用の種類")) == ("保留", "1.34", "乗継1回"), str(r) + o)
r = get(R, "広州", "2027-01-09", "2027-01-12"); ck("A2 広州1/9-1/12は直行だと3.04円でも判定は現金", (r.get("判定"), r.get("参考_直行比の価値円")) == ("現金", "3.04"), str(r))
ck("A3 前回の保留4件が1行ずつ出る", b.count("：前回保留(") == 4, b[:600]); ck("A4 価格を調べるのは15件以内", len(open(d + "/p_fares.txt").readlines()) <= 15)
ck("A5 既存のCSVを上書きしない", p.endswith("2027-01-01_2.csv") and open(d + "/results/2027-01-01.csv", "rb").read() == before)
ck("A6 香港2/22-2/24の往復を見落とさない", bool(get(R, "香港", "2027-02-22", "2027-02-24")))
c, o = run("verify.py", "--csv", p, "--body", d + "/b.md"); ck("B1 本文とCSVが一致", c == 0, o)
for n, x, y in (("価値", "1.34円", "3.14円"), ("時刻", "10:15", "10:45"), ("判定", "| 保留 |", "| マイル |"), ("金額", "94,010円", "95,010円"), ("日程", "上海 2/12〜2/15", "上海 2/11〜2/19")):
    open(d + "/t.md", "w").write(b.replace(x, y)); c, o = run("verify.py", "--csv", p, "--body", d + "/t.md"); ck(f"B2 {n}の書き換えを検知", x in b and c == 1, o)
def log(txt):
    f = os.path.join(T, "l.jsonl"); i = {"origins": ["KIX"], "destinations": ["PVG"], "start_date": "2027-01-08", "end_date": "2027-01-10", "programs": ["jal"]}
    rows = [{"timestamp": "2027-01-01T03:00:00Z", "message": {"content": [{"type": "tool_use", "id": "a", "name": "mcp__seats_aero__get_flights", "input": i}]}}, {"timestamp": "2027-01-01T03:00:01Z", "message": {"content": [{"type": "tool_result", "tool_use_id": "a", "content": txt}]}}]
    open(f, "w").write("\n".join(map(json.dumps, rows))); return run("extract_seats.py", "--since", "2027-01-01T11:00", "--out", "x.json", "--log", f)
c, o = log('{"flights":[],"has_more":false}'); ck("C1 0件で停止", c == 3 and "0件" in o, o)
c, o = log("Connection error"); ck("C2 接続エラーで停止", c == 3 and "【停止】" in o, o)
s = dict(base, 席=[x for x in base["席"] if not (x["便"] == "JL894" and x["発"].startswith("2027-02-15"))]); d, c, o, p, b = flow("c", s)
ck("C3 消えた保留も1行で報告", "上海 2/12〜2/15：前回保留(1.53円)→空席なし（消えた）" in b, b[:500] + o); ck("C4 残高が不明ならおすすめなし", "- 0件" in b and "不明/不明" in b)
s = dict(base, 席=[dict(x, 残席=1) for x in base["席"]]); d, c, o, p, b = flow("d", s, "--people", "2")
ck("C5 2名で残席1は「足りない」と出し、消えた扱いにしない", "残席が人数に足りない" in b and "消えた往復：0件" in b, b[:500] + o)
ENV["AWARD_NOW"] = "2027-03-01T00:00:00+09:00"; d, c, o, p, b = flow("e", base); ck("C6 燃油表の期限切れで停止", c == 3 and "期限切れ" in o, o)
shutil.rmtree(T); print("全件合格" if not ng else f"不合格 {ng}件"); sys.exit(bool(ng))
