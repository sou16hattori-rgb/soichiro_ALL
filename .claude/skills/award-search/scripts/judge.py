"""判定してCSVに保存し、本文用の表を作る。数値はすべてCSVの値から作る。
使い方: judge.py --pairs pairs.json --fares fares.json --results results --body body.md [--holidays holidays.json] [--unconfirmed unconfirmed.json]
holidays.json: [{"都市":["上海"],"開始":"2027-02-05","終了":"2027-02-13","名称":"春節連休"}]  調べた都市は "調査済み" の行も入れる
unconfirmed.json: CSVの列名を使った行の配列（他社プログラムで見つけた席）"""
import argparse
from common import *
p = argparse.ArgumentParser()
for x in ("--pairs", "--fares", "--results", "--body"): p.add_argument(x, required=True)
p.add_argument("--holidays"); p.add_argument("--unconfirmed"); a = p.parse_args()
J = load(a.pairs); F = load(a.fares); C = J["条件"]; T = now(); P = dt.datetime.fromisoformat
H = load(a.holidays) if a.holidays else []; UN = load(a.unconfirmed) if a.unconfirmed else []
def hol(c, x, y):
    h = [q for q in H if c in q["都市"]]
    if not h: return "不明"
    return "／".join(q["名称"] for q in h if q.get("開始") and q["開始"] <= y and q["終了"] >= x) or "なし"
COLS = "区分,判定,おすすめ,都市,往路出発,復路出発,泊数,有休日数,出発地,便名,往路発着,復路発着,現地滞在時間,現地の祝日,クラス,直行経由,残席,席数,必要マイル往復1名,マイル根拠,残高内1名,残高内2名,諸税燃油推定,関西からの移動費,宿泊費推定,現金総負担額,判定用現金価格,判定用の種類,マイル価値円,参考_関西発直行,参考_直行比の価値円,参考_関西発乗継1回,価格出典,価格確認日時,空席取得_往路,空席取得_復路,空席経過時間,鮮度,前回になし,備考".split(",")
def bal(mi, n):
    if C["残高"] is None: return "不明"
    d = mi * n - C["残高"]; return "可" if d <= 0 else f"不足{d}"
R = []
for q in J["組"]:
    x, y, mi, tot = q["往路"], q["復路"], q["マイル"], q["総負担"]; note = []
    f = F.get(f'{q["現金検索空港"]} {q["往路日"]} {q["復路日"]}') if q["価格対象"] else None
    ok = f and f["状態"] == "完了"; dr, v1 = (f["直行"], f["乗継1回"]) if ok else (None, None)
    c = min([(z, n) for z, n in ((dr, "直行"), (v1, "乗継1回")) if z], default=(None, ""))
    val = round((c[0] - tot) / mi, 2) if c[0] and tot is not None else None
    if val is not None: val += 0.0; j = next((n for n in ("マイル", "保留") if val >= CFG["判定_円"][n]), "現金")
    elif q["価格対象"] or tot is None: j = "判定不可"
    else: j = "価格未取得"
    if tot is None: note.append("諸税または移動費が不明")
    if f and not ok: note.append("現金価格は" + f["状態"])
    if ok and not f["表示一致"]: note.append("現金の最安表示と商品一覧の先頭価格が不一致のため要確認")
    if q["都市"] == "ホノルル": note.append("諸税は値上げ前データからの推定で下限")
    if not q["人数分あり"]: note.append("残席が人数に足りない")
    age = (T - min(P(x["取得"]), P(y["取得"]))).total_seconds() / 3600; st = P(y["発"]) - P(x["着"]); m = int(st.total_seconds() // 60)
    fresh = age <= CFG["鮮度上限_時間"]; seats = [x["残席"], y["残席"]]
    rec = j == "マイル" and fresh and C["残高"] is not None and mi * C["人数"] <= C["残高"] and f["表示一致"]
    R.append(dict(zip(COLS, ["評価済み" if f else "価格未取得", j, "○" if rec else "", q["都市"], q["往路日"], q["復路日"], q["泊数"], q["有休"], x["発地"] if x["発地"] == y["着地"] else x["発地"] + "/" + y["着地"],
        x["便"] + "／" + y["便"], x["発"][5:] + "→" + x["着"][5:], y["発"][5:] + "→" + y["着"][5:], f"{m // 60}時間{m % 60}分", hol(q["都市"], q["往路日"], q["復路日"]),
        CABIN.get(q["クラス"], q["クラス"]), "直行", f"{seats[0]}/{seats[1]}", "2席以上" if min(seats) > 1 else "1席のみ", mi, "seats.aero(jal)・JAL公式は要確認", bal(mi, 1), bal(mi, 2),
        "不明" if q["諸税燃油"] is None else q["諸税燃油"], "不明" if q["移動費"] is None else q["移動費"], q["宿泊費"], "不明" if tot is None else tot,
        c[0] or "", c[1], "" if val is None else val, dr or "", round((dr - tot) / mi, 2) + 0.0 if dr and tot is not None else "", v1 or "", "トラベルコ(大人1名・燃油諸税手数料込) " + f["url"] if ok else "", f["確認"] if ok else "",
        P(x["取得"]).strftime("%Y-%m-%d %H:%M"), P(y["取得"]).strftime("%Y-%m-%d %H:%M"), f"{age:.0f}時間", "24時間以内" if fresh else "要再検索", "○" if q["前回になし"] else "", "。".join(note)])))
ORD = {"マイル": 0, "保留": 1, "現金": 2, "判定不可": 3, "価格未取得": 4}
key = lambda r: (ORD[r["判定"]], -(r["マイル価値円"] if r["マイル価値円"] != "" else 0), r["往路出発"]); R.sort(key=key)
n = {}; top = []
for r in R:
    if r["区分"] == "評価済み" and len(top) < CFG["比較表の上限"] and n.get(r["都市"], 0) < CFG["比較表の1都市上限"]: n[r["都市"]] = n.get(r["都市"], 0) + 1; r["区分"] = "比較表"; top.append(r)
R.sort(key=lambda r: (r["区分"] != "比較表", key(r)))
blank = lambda k, c, b, **kw: dict(dict.fromkeys(COLS, ""), 区分=k, 都市=c, 備考=b, **kw)
idx = {(r["都市"], CABIN_R.get(r["クラス"]), r["往路出発"], r["復路出発"]): r for r in R}
md = lambda d: f"{int(d[5:7])}/{int(d[8:])}"; yen = lambda v: f"{v:,}円" if isinstance(v, int) else (str(v) or "不明")
name = lambda r: f'{r["都市"]} {md(r["往路出発"])}〜{md(r["復路出発"])}' + ("" if r.get("クラス") == "エコノミー" else f'（{r.get("クラス")}）')
def short(x, n=10):
    """本文には10件まで。全件はCSVにある"""
    return x[:n] + ([f"  - ほか{len(x) - n}件はCSVに記載"] if len(x) > n else [])
E_, fl = [], []
for f in J["前回フォロー"]:
    o = f["前回"]; r = idx.get(tuple(f["キー"])); w = "おすすめ" if o.get("おすすめ") == "○" else "保留"
    was = f'前回{w}({o["マイル価値円"]}円)'
    if r and f["状態"] == "空席あり": s = f'{was}→{r["判定"]}' + (f'({r["マイル価値円"]}円)' if r["マイル価値円"] != "" else "") + f'、{r["必要マイル往復1名"]:,}マイル、特典の現金総負担{yen(r["現金総負担額"])}、判定用の現金価格{yen(r["判定用現金価格"])}({r["判定用の種類"] or "なし"})、残席{r["残席"]}'
    else: s = f'{was}→{f["状態"]}'
    fl.append(f"- {name(o)}：{s}"); E_.append(blank("前回のおすすめ・保留", o["都市"], s, 往路出発=o["往路出発"], 復路出発=o["復路出発"]))
df = []
def num(v):
    try: return int(float(v))
    except (TypeError, ValueError): return None
if J["前回ファイル"]:
    new = [r for r in R if r["前回になし"]]; df.append(f"- 前回の記録になかった往復：{len(new)}件" + (f'（{"、".join(dict.fromkeys(r["都市"] for r in new))}）' if new else ""))
    df.append(f'- 消えた往復：{len(J["消えた席"])}件'); ch = []
    for g in J["消えた席"]: E_.append(blank("消えた席", g["前回"]["都市"], "前回あり・今回の検索範囲で空席なし", 往路出発=g["前回"]["往路出発"], 復路出発=g["前回"]["復路出発"]))
    df += short([f'  - {name(g["前回"])}' for g in J["消えた席"]])
    for o in read_csv(J["前回ファイル"]):
        r = idx.get((o.get("都市"), CABIN_R.get(o.get("クラス")), o.get("往路出発"), o.get("復路出発")))
        if not r or o.get("判定") not in ORD: continue
        for lab, k, u in (("マイル", "必要マイル往復1名", "マイル"), ("諸税・燃油", "諸税燃油推定", "円")):
            v, w = num(o.get(k)), num(r[k])
            if v is not None and w is not None and v != w: ch.append(f"{name(r)}の{lab}：{v:,}{u}→{w:,}{u}")
    df.append(f"- マイル・諸税の変化：{len(ch)}件"); df += short(["  - " + c for c in ch])
    for c in ch: E_.append(blank("前回差分", "", c))
else: df.append("- 前回の結果なし（初回）")
D, O = CFG["目的地"], CFG["出発空港"]; yes = {r["都市"] for r in R}
looked = {D[c]["都市"] for s in J["検索範囲"] for c in s["origins"] + s["destinations"] if c in D}; no = sorted(looked - yes)
for c in sorted(yes): E_.append(blank("空席あり都市", c, "往復の空席あり"))
for c in no: E_.append(blank("往復そろわず都市", c, "検索範囲内で往復の空席がそろわない"))
for u in UN: E_.append(dict(dict.fromkeys(COLS, ""), **{k: v for k, v in u.items() if k in COLS}, 区分="JALで取れるか未確認", 必要マイル往復1名="不明"))
dst = next_result(a.results)
with open(dst, "x", encoding="utf-8-sig", newline="") as f: w = csv.DictWriter(f, COLS); w.writeheader(); w.writerows(R + E_)
L = ["## 前回からの変化", *df, "", "### 前回のおすすめ・保留の現在", *(fl or ["- 該当なし"]), "", "## おすすめ"]
rec = [r for r in R if r["おすすめ"] == "○" and r["区分"] == "比較表"][:3]
L += [f'- {name(r)}：1マイル{r["マイル価値円"]}円、{r["必要マイル往復1名"]:,}マイル、特典の現金総負担{yen(r["現金総負担額"])}' for r in rec] or ["- 0件（「マイル」判定、残高内、24時間以内の空席、同日程の価格確認済みをすべて満たすものがない）"]
L += ["", "## 比較表", "| 判定 | 1マイルの価値 | 都市・日程 | 有休 | 必要マイル(往復1名・要確認) | 残高(1名/2名) | 諸税・燃油(推定) | 移動・宿泊費 | 特典の現金総負担 | 判定用の現金価格 | 参考：直行 | 参考：直行比の価値 |", "|" + "---|" * 12]
for r in top:
    mv = "不明" if r["関西からの移動費"] == "不明" else yen(r["関西からの移動費"] + r["宿泊費推定"]); v = lambda k: f"{r[k]}円" if r[k] != "" else "−"
    L.append(f'| {r["判定"]} | {v("マイル価値円")} | {name(r)} | {r["有休日数"]}日 | {r["必要マイル往復1名"]:,} | {r["残高内1名"]}/{r["残高内2名"]} | {yen(r["諸税燃油推定"])} | {mv} | {yen(r["現金総負担額"])} | {yen(r["判定用現金価格"]) if r["判定用現金価格"] else "取得不可"}{"(" + r["判定用の種類"] + ")" if r["判定用の種類"] else ""} | {yen(r["参考_関西発直行"]) if r["参考_関西発直行"] else "なし"} | {v("参考_直行比の価値円")} |')
L += ["", "| 都市・日程 | 出発地・便 | 往路(現地時刻) | 復路(現地時刻) | 滞在時間 | 残席(往/復) | 現地の祝日 | データ経過 | 備考 |", "|" + "---|" * 9]
for r in top: L.append(f'| {name(r)} | {r["出発地"]} {r["便名"]} | {r["往路発着"]} | {r["復路発着"]} | {r["現地滞在時間"]} | {r["残席"]}({r["席数"]}) | {r["現地の祝日"]} | {r["空席経過時間"]}{"・**要再検索**" if r["鮮度"] == "要再検索" else ""} | {r["備考"] or "−"} |')
alt = []
for c in dict.fromkeys(r["都市"] for r in R):
    g = [r for r in R if r["都市"] == c and r["マイル価値円"] != ""]; t3 = [r for r in g if r["泊数"] == 3]; ot = [r for r in g if r["泊数"] != 3]
    if t3 and ot and ot[0]["判定"] in ("マイル", "保留") and ot[0]["マイル価値円"] > t3[0]["マイル価値円"]: alt.append(f'- {name(ot[0])}（{ot[0]["泊数"]}泊）は1マイル{ot[0]["マイル価値円"]}円。3泊の最上位{name(t3[0])}は{t3[0]["マイル価値円"]}円')
L += ["", "## 泊数を変えたほうが得な都市（価格を調べた範囲）", *(alt or ["- なし"])]
L += ["", "## 空席の有無", "- 往復の空席があった都市：" + "、".join(sorted(yes)), "- 往復がそろわなかった都市：" + ("、".join(no) or "なし")]
if UN: L += ["", "## JALで取れるか未確認", *(f'- {u.get("都市")} {md(u["往路出発"])}〜{md(u["復路出発"])}：{u.get("便名", "")}、残席{u.get("残席", "不明")}、{u.get("鮮度", "")}' for u in UN)]
with open(a.body, "w", encoding="utf-8") as f: f.write("\n".join(L) + "\n")
print(f"CSV: {dst}\n本文の下書き: {a.body}\n判定:", {k: sum(r["判定"] == k for r in R) for k in ORD}, "おすすめ", len(rec))
