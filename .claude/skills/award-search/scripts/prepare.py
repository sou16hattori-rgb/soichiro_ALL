"""往復の組を作り、マイル数と諸税で上位15件に絞る（前回のおすすめ・保留を先に入れる）。
使い方: prepare.py --seats seats.json --results results --out pairs.json --from 日付 --to 日付
        [--people 1] [--balance 36000] [--max-leave 2] [--nights 2,3,4]"""
import argparse
from common import *
p = argparse.ArgumentParser()
for x in ("--seats", "--results", "--out", "--from", "--to"): p.add_argument(x, required=True, dest=x.strip("-").replace("from", "frm"))
p.add_argument("--people", type=int, default=1); p.add_argument("--balance", type=int); p.add_argument("--max-leave", type=int, default=2); p.add_argument("--nights", default="2,3,4")
a = p.parse_args(); day = dt.date.fromisoformat; lo, hi = day(a.frm), day(a.to)
if now().date() > day(CFG["燃油"]["有効期限_発券日"]): stop("燃油の表が期限切れ。出典を確認して config.json を更新してから再開する")
HOL = {day(x) for x in CFG["日本の祝日"]}
if not {lo.year, hi.year} <= {x.year for x in HOL}: stop("日本の祝日の表に対象年がない。config.json に追加する")
D, O = CFG["目的地"], CFG["出発空港"]; src = load(a.seats); nights = {int(x) for x in a.nights.split(",")}
P = dt.datetime.fromisoformat; out, back, unknown = {}, {}, set()
for s in src["席"]:
    if s["発地"] in O and s["着地"] in D: out.setdefault((D[s["着地"]]["都市"], O[s["発地"]]["地域"], s["クラス"], P(s["発"]).date()), []).append(s)
    elif s["着地"] in O and s["発地"] in D: back.setdefault((D[s["発地"]]["都市"], O[s["着地"]]["地域"], s["クラス"], P(s["発"]).date()), []).append(s)
    else: unknown.add(s["発地"] + "→" + s["着地"])
def price(x, y):
    d, h = D[x["着地"]], 0
    if O[x["発地"]]["地域"] != "関西": h = (P(x["発"]).hour < CFG["前泊基準_発時"]) + (P(y["着"]).hour >= CFG["後泊基準_着時"])
    tax = None if d["諸税往復円"] is None else 2 * CFG["燃油"]["片道円"][d["燃油区分"]] + d["諸税往復円"]
    mv = [O[x["発地"]]["片道移動費"], O[y["着地"]]["片道移動費"]]; mv = None if None in mv else sum(mv)
    hotel = h * CFG["宿泊費1泊_推定"]; tot = None if tax is None or mv is None else tax + mv + hotel
    return tax, mv, hotel, tot
pairs = {}
for (city, area, cab, d1), xs in out.items():
    for n in nights:
        ys = back.get((city, area, cab, d1 + dt.timedelta(n)))
        if not ys: continue
        for x in xs:
            for y in ys:
                tax, mv, hotel, tot = price(x, y); mi = x["マイル"] + y["マイル"]; end = P(y["着"]).date()
                leave = sum((d1 + dt.timedelta(i)).weekday() < 5 and d1 + dt.timedelta(i) not in HOL for i in range((end - d1).days + 1))
                if d1 < lo or end > hi: continue
                # 指数＝「マイル」判定になるために必要な現金価格。小さいほど有望
                idx = None if tot is None else tot + CFG["判定_円"]["マイル"] * mi
                r = {"都市": city, "地域": area, "クラス": cab, "往路": x, "復路": y, "往路日": str(d1), "復路日": str(P(y["発"]).date()), "泊数": n, "有休": leave, "マイル": mi,
                     "諸税燃油": tax, "移動費": mv, "宿泊費": hotel, "総負担": tot, "指数": idx, "現金検索空港": D[x["着地"]]["現金検索空港"], "人数分あり": min(x["残席"] or 0, y["残席"] or 0) >= a.people}
                k = (city, cab, str(d1), r["復路日"]); rank = lambda q: (not q["人数分あり"], q["指数"] is None, q["指数"] or 0, -min(q["往路"]["残席"], q["復路"]["残席"]))
                if k not in pairs or rank(r) < rank(pairs[k]): pairs[k] = r
if not pairs: stop("往復の空席がそろう組が0件。推測で埋めず報告して終了する")
def covered(r, legs, miles):
    """前回の組が今回の検索範囲に入っていたか"""
    codes = {c for c, v in D.items() if v["都市"] == r["都市"]}; org = {"関西": ["KIX", "ITM"], "東京": ["HND", "NRT"]}
    ok = []
    for date, leg, mi in zip((r["往路出発"], r["復路出発"]), legs, miles):
        hit = False
        for c in src["検索範囲"]:
            f, t = (c["origins"], c["destinations"]) if leg == "往" else (c["destinations"], c["origins"])
            area = next((v for v in org.values() if r["出発地"].split("/")[0] in v), [])
            if set(f) & set(area) and set(t) & codes and c["start_date"] <= date <= c["end_date"] and not c["続きあり"] and (not c["max_points"] or c["max_points"] >= mi) and c["cabin"] in (None, CABIN_R.get(r["クラス"])): hit = True
        ok.append(hit)
    return all(ok)
files = result_files(a.results); prev = read_csv(files[-1]) if files else []; follow, gone = [], []
for r in prev:
    if not r.get("往路出発") or r.get("判定") not in ("マイル", "保留", "現金", "判定不可", "価格未取得"): continue
    k = (r["都市"], CABIN_R.get(r.get("クラス")), r["往路出発"], r["復路出発"]); q = pairs.get(k)
    hold = r["判定"] == "保留" or r.get("おすすめ") == "○"
    if q: st = "空席あり" if q["人数分あり"] else "残席が人数に足りない"
    elif day(r["往路出発"]) < now().date(): st = "出発日を過ぎた"
    elif covered(r, ("往", "復"), (int(r["必要マイル往復1名"] or 0),) * 2): st = "空席なし（消えた）"
    else: st = "今回の検索範囲外（空席は不明）"
    if hold: follow.append({"前回": r, "状態": st, "キー": list(k)})
    if not q and st == "空席なし（消えた）": gone.append({"前回": r})
old = {(r.get("都市"), CABIN_R.get(r.get("クラス")), r.get("往路出発"), r.get("復路出発")) for r in prev}
def fits(r): return r["クラス"] == "economy" and r["人数分あり"] and r["指数"] is not None and r["有休"] <= a.max_leave
LIM = CFG["現金価格の上限件数"]; pick = []
for f in follow:
    q = pairs.get(tuple(f["キー"]))
    if q and q["クラス"] == "economy" and q["人数分あり"] and q["指数"] is not None and len(pick) < LIM: pick.append(tuple(f["キー"]))
ranked = sorted((k for k in pairs if fits(pairs[k])), key=lambda k: (pairs[k]["指数"], pairs[k]["有休"], abs(pairs[k]["泊数"] - 3), k[2]))
for cap in (2, 99):   # まず1都市2件まで。余れば順位どおりに埋める
    for k in ranked:
        if len(pick) >= LIM: break
        if k not in pick and sum(q[0] == k[0] for q in pick) < cap: pick.append(k)
rows = [dict(v, 価格対象=k in pick, 前回になし=bool(prev) and k not in old) for k, v in pairs.items()]
save(a.out, {"条件": {"人数": a.people, "残高": a.balance, "有休上限": a.max_leave, "開始": a.frm, "終了": a.to, "泊数": sorted(nights)}, "前回ファイル": files[-1] if files else None,
             "組": rows, "前回フォロー": follow, "消えた席": gone, "検索範囲": src["検索範囲"],
             "席のあった区間": sorted({s["発地"] + ">" + s["着地"] for s in src["席"]})})
with open(os.path.splitext(a.out)[0] + "_fares.txt", "w") as f:
    for k in pick: q = pairs[k]; f.write(f'{q["現金検索空港"]} {q["往路日"]} {q["復路日"]}\n')
print(f"往復の組 {len(rows)}件 → 価格を調べる {len(pick)}件（うち前回のおすすめ・保留 {sum(tuple(f['キー']) in pick for f in follow)}件）")
for k in pick: q = pairs[k]; print(" ", k[0], k[2], k[3], f'{q["マイル"]}マイル 総負担{q["総負担"]}円 有休{q["有休"]}')
if unknown: print("configにない路線（対象外にした）:", ", ".join(sorted(unknown)))
