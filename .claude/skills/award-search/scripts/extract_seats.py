"""seats.aero の検索結果を、会話ログから書き写さずに取り出す。
使い方: extract_seats.py --since 2027-01-01T12:00+09:00 --out seats.json [--log 会話ログ.jsonl]
--since には今回の検索を始める直前の時刻を入れる。終了コード3は「停止」。"""
import argparse
from common import *
a = argparse.ArgumentParser(); a.add_argument("--since", required=True); a.add_argument("--out", required=True); a.add_argument("--log")
a = a.parse_args(); since = dt.datetime.fromisoformat(a.since)
if since.tzinfo is None: since = since.replace(tzinfo=JST)
if not a.log:
    logs = sorted(glob.glob(os.path.expanduser("~/.claude/projects/*/*.jsonl")), key=os.path.getmtime)
    if not logs: stop("会話ログが見つからない。--log で指定する")
    a.log = logs[-1]
calls, seats, cover, errors = {}, {}, [], []
def text(c):
    if isinstance(c, str): return c
    return "".join(x.get("text", "") for x in c if isinstance(x, dict)) if isinstance(c, list) else ""
for line in open(a.log, encoding="utf-8"):
    if "tool_use" not in line and "tool_result" not in line: continue
    try: o = json.loads(line)
    except ValueError: continue
    c = o.get("message", {}).get("content") if isinstance(o.get("message"), dict) else None
    if not isinstance(c, list) or not o.get("timestamp"): continue
    ts = dt.datetime.fromisoformat(o["timestamp"].replace("Z", "+00:00")).astimezone(JST)
    for x in c:
        if not isinstance(x, dict): continue
        if x.get("type") == "tool_use" and x.get("name", "").endswith("get_flights"): calls[x["id"]] = x["input"]
        if x.get("type") != "tool_result" or x.get("tool_use_id") not in calls or ts < since: continue
        q = calls[x["tool_use_id"]]
        if (q.get("programs") or []) != ["jal"]: continue   # 他社プログラムは別表用。ここには入れない
        t = text(x.get("content"))
        m = re.search(r"saved to:\s*(\S+)", t)
        if m and os.path.exists(m[1]): t = open(m[1], encoding="utf-8").read()
        try: d = json.loads(t[t.index("{"):t.rindex("}") + 1]); d["flights"]
        except (ValueError, KeyError, TypeError): errors.append(t[:200] or "空の応答"); continue
        cover.append({k: q.get(k) for k in ("origins", "destinations", "start_date", "end_date", "max_points", "cabin")} | {"続きあり": bool(d.get("has_more"))})
        for f in d["flights"] or []:
            if f.get("mileage_program") != "jal" or f.get("stops"): continue
            at = ts - dt.timedelta(minutes=f["minutes_old"])
            k = "|".join((f["flights"], f["departs_at"], f["cabin"]))
            if k not in seats or at.isoformat() > seats[k]["取得"]:
                seats[k] = {"便": f["flights"], "発地": f["origin"], "着地": f["destination"], "クラス": f["cabin"], "発": f["departs_at"], "着": f["arrives_at"],
                            "マイル": f["miles_price"], "残席": f.get("remaining_seats"), "取得": at.isoformat()}
if errors: print("検索エラー", len(errors), "件:", errors[0])
if not cover: stop("seats.aero(jal)の正常な検索結果が1件もない。接続できないか未検索。推測で埋めず報告して終了する")
if errors: stop("失敗した検索がある。同じ検索をやり直し、だめなら報告して終了する")
if not seats: stop("seats.aero(jal)の空席が0件。推測で埋めず報告して終了する")
save(a.out, {"席": list(seats.values()), "検索範囲": cover})
print(f"席 {len(seats)}件、検索 {len(cover)}回 → {a.out}")
n = sum(c["続きあり"] for c in cover)
if n: print(f"注意: 続きのページがある検索が{n}回。offsetで残りを取得したか確認する")
