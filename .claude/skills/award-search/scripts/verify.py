"""本文の数値がCSVと一致するか調べる。不一致があれば終了コード1（出力してはいけない）。
使い方: verify.py --csv results/日付.csv --body body.md
「都市 M/D〜M/D」がある行は、CSVの同じ都市・日程の値だけと照合する。それ以外の行はCSV全体と照合する。"""
import argparse
from common import *
p = argparse.ArgumentParser(); p.add_argument("--csv", required=True); p.add_argument("--body", required=True); a = p.parse_args()
rows = read_csv(a.csv); md = lambda d: f"{int(d[5:7])}/{int(d[8:])}" if d else ""
NUM = re.compile(r"(?<![\d:/.])[-−]?\d[\d,]*(?:\.\d+)?(?=\s*(?:円|マイル|時間|\s*\|))|(?<![\d:/.])\d{1,3}(?:,\d{3})+")
norm = lambda s: f'{float(s.replace(",", "").replace("−", "-")):g}'
def vals(rs):
    v, tx = set(), ""
    for r in rs:
        tx += " " + " ".join(x for k, x in r.items() if x and k != "価格出典")
        try: v.add(norm(str(int(r["関西からの移動費"]) + int(r["宿泊費推定"]))))   # 表で合算して見せる唯一の値
        except (ValueError, KeyError): pass
    for m in re.findall(r"-?\d[\d,]*(?:\.\d+)?", tx): v.add(norm(m.strip(",")))
    return v, tx
allv = vals(rows); bad = []; n = 0
for i, line in enumerate(open(a.body, encoding="utf-8"), 1):
    plain = re.sub(r"\]\([^)]*\)|https?://\S+", "", line)
    keys = re.findall(r"(\d{1,2}/\d{1,2})(?:\([^)]*\))?〜(\d{1,2}/\d{1,2})", plain)
    hit = [r for r in rows if r["往路出発"] and r["都市"] in plain and (md(r["往路出発"]), md(r["復路出発"])) in keys]
    if keys and not hit and any(r["都市"] and r["都市"] in plain for r in rows): bad.append((i, "CSVにない日程", " ".join("〜".join(k) for k in keys)))
    priced = [r for r in hit if r["区分"] != "価格未取得"]; hit = priced or hit   # 別クラスの同日程の値で誤って一致させない
    v, tx = vals(hit) if hit else allv
    for m in NUM.findall(plain):
        n += 1
        if norm(m) not in v and not re.search(r"1マイル" if m == "1" else r"(?!)", plain): bad.append((i, "数値", m))
    for t in re.findall(r"\b\d\d:\d\d\b", plain) + re.findall(r"\b\d/\d(?=\()", plain if hit else ""):
        n += 1
        if t not in tx: bad.append((i, "時刻・残席", t))
    main = [r for r in hit if r["判定"]]
    if len(main) == 1:
        j = re.match(r"\|\s*(マイル|保留|現金|判定不可)\s*\|", plain)
        if j: n += 1; j[1] == main[0]["判定"] or bad.append((i, "判定", j[1]))
for b in bad: print("不一致 %d行目 %s: %s" % b)
print(f"照合 {n}個、不一致 {len(bad)}個"); sys.exit(bool(bad))
