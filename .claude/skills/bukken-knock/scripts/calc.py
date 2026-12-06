#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
物件ノック（bukken-knock）計算スクリプト v1
最終更新：2026-12-06

ステップ2（基礎指標）・3（積算評価）・4（キャッシュフロー）と、
購入基準チェックのうち機械的に判定できる項目をまとめて計算する。

金額の単位は「万円」、路線価のみ「円/㎡」。
必須の引数が欠けていればエラー終了（終了コード2）する。暗算で代用しないこと。
"""
import argparse
import datetime as dt
import math
import sys

# 法定耐用年数（年）
LEGAL_LIFE = {
    "wood": 22,   # 木造
    "lgs3": 19,   # 軽量鉄骨（骨格材3mm以下）
    "lgs4": 27,   # 軽量鉄骨（骨格材3mm超4mm以下）
    "hs": 34,     # 重量鉄骨（骨格材4mm超）
    "rc": 47,     # RC
    "src": 47,    # SRC
}
STRUCT_LABEL = {
    "wood": "木造",
    "lgs3": "軽量鉄骨（3mm以下）",
    "lgs4": "軽量鉄骨（3mm超4mm以下）",
    "hs": "重量鉄骨",
    "rc": "RC",
    "src": "SRC",
}
# 建物の再調達単価（万円/㎡）
UNIT_COST = {"wood": 15.0, "lgs3": 18.0, "lgs4": 18.0, "hs": 18.0, "rc": 20.0, "src": 20.0}


def parse_list(s):
    return [float(x) for x in s.split(",") if x.strip() != ""]


def annual_debt_service(principal, rate_pct, years):
    """元利均等・月払いの年間返済額（万円）"""
    n = int(years * 12)
    r = rate_pct / 100.0 / 12.0
    if n <= 0:
        raise ValueError("借入期間が0以下です")
    if r == 0:
        monthly = principal / n
    else:
        monthly = principal * r * (1 + r) ** n / ((1 + r) ** n - 1)
    return monthly * 12


def fmt(x, nd=1):
    return f"{x:,.{nd}f}"


def main():
    p = argparse.ArgumentParser(description="物件ノック 計算スクリプト")
    # 必須
    p.add_argument("--price", type=float, required=True, help="物件価格（万円）")
    p.add_argument("--yield", dest="gross_yield", type=float, required=True, help="表面利回り（%%）")
    p.add_argument("--yield-type", choices=["full", "current"], required=True,
                   help="full=満室想定 / current=現況")
    p.add_argument("--structure", choices=list(LEGAL_LIFE.keys()), required=True,
                   help="wood / lgs3 / lgs4 / hs / rc / src")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--built", help="築年月 YYYY-MM")
    g.add_argument("--age-years", type=float, help="築年数（築年月が不明な場合）")
    p.add_argument("--walk", type=float, required=True, help="駅徒歩分数")
    p.add_argument("--units", type=int, required=True, help="戸数")
    # 推奨・任意
    p.add_argument("--land-area", type=float, help="土地面積（㎡）")
    p.add_argument("--floor-area", type=float, help="建物延床面積（㎡）")
    p.add_argument("--route-price", type=float, help="路線価（円/㎡）")
    p.add_argument("--current-annual-rent", type=float, help="現況の年間家賃（万円）")
    # 仮定値
    p.add_argument("--asof", help="基準日 YYYY-MM-DD（既定：今日）")
    p.add_argument("--equity-ratio", type=float, default=20.0, help="自己資金比率（%%）既定20")
    p.add_argument("--rates", default="2.5,3.5,4.5", help="金利パターン（%%, カンマ区切り）")
    p.add_argument("--vacancies", default="0,20", help="空室率パターン（%%, カンマ区切り）")
    p.add_argument("--expense-ratio", type=float, default=25.0, help="経費率（%%）既定25")
    p.add_argument("--max-loan-years", type=int, default=25, help="借入期間の上限（年）既定25")
    p.add_argument("--min-loan-years", type=int, default=10, help="試算上の最短借入期間（年）既定10")
    p.add_argument("--loan-years", type=int, help="借入期間を直接指定（既定ルールを上書き）")
    p.add_argument("--unit-cost", type=float, help="再調達単価を上書き（万円/㎡）")
    a = p.parse_args()

    if a.price <= 0 or a.gross_yield <= 0:
        p.error("価格・利回りは正の値で指定してください")

    asof = dt.date.fromisoformat(a.asof) if a.asof else dt.date.today()
    rates = parse_list(a.rates)
    vacs = parse_list(a.vacancies)
    warnings = []

    # ---- ステップ2：基礎指標 ----
    if a.built:
        y, m = [int(x) for x in a.built.split("-")[:2]]
        months = (asof.year - y) * 12 + (asof.month - m)
        age = months / 12.0
        age_note = f"{a.built} 築（基準日 {asof} 時点で {fmt(age)} 年）"
    else:
        age = a.age_years
        age_note = f"築 {fmt(age)} 年（築年月は不明。月単位の精度は要確認）"
    legal = LEGAL_LIFE[a.structure]
    remaining = legal - age
    remaining_floor = max(0, math.floor(remaining))

    annual_rent = a.price * a.gross_yield / 100.0  # 万円

    if a.loan_years:
        loan_years = a.loan_years
        loan_rule = f"引数で直接指定（{loan_years}年）"
        raw_term = loan_years
    else:
        raw_term = min(a.max_loan_years, remaining_floor)
        if raw_term < a.min_loan_years:
            loan_years = a.min_loan_years
            loan_rule = (f"min({a.max_loan_years}年, 残り{remaining_floor}年) = {raw_term}年 が"
                         f"{a.min_loan_years}年未満のため {a.min_loan_years}年で試算")
            warnings.append(f"法定耐用年数の残りが{a.min_loan_years}年未満（残り{fmt(remaining)}年）。"
                            f"通常の融資はつきにくい。{a.min_loan_years}年融資は仮の試算。")
        else:
            loan_years = raw_term
            loan_rule = f"min({a.max_loan_years}年, 残り{remaining_floor}年) = {loan_years}年"
    if remaining <= 0:
        warnings.append("法定耐用年数を既に超過している。")

    equity = a.price * a.equity_ratio / 100.0
    loan = a.price - equity

    # ---- ステップ3：積算評価 ----
    unit_cost = a.unit_cost if a.unit_cost else UNIT_COST[a.structure]
    bldg_val = None
    if a.floor_area:
        bldg_val = unit_cost * a.floor_area * max(0.0, remaining) / legal
    land_val = None
    if a.land_area and a.route_price:
        land_val = a.route_price * a.land_area / 10000.0  # 円→万円
    total_val = (land_val + bldg_val) if (land_val is not None and bldg_val is not None) else None

    # ---- ステップ4：CF ----
    expenses = annual_rent * a.expense_ratio / 100.0  # 満室家賃ベース
    cf = {}
    dscr = {}
    ads = {}
    for r in rates:
        ads[r] = annual_debt_service(loan, r, loan_years)
        for v in vacs:
            eff = annual_rent * (1 - v / 100.0)
            noi = eff - expenses
            cf[(r, v)] = noi - ads[r]
            dscr[(r, v)] = noi / ads[r]

    # ---- 出力 ----
    out = []
    out.append("## 計算結果（scripts/calc.py v1）")
    out.append("")
    out.append("### 主要指標")
    out.append("| 指標 | 値 |")
    out.append("|---|---|")
    out.append(f"| 年間家賃（{'満室想定' if a.yield_type == 'full' else '現況'}） | {fmt(annual_rent)} 万円 |")
    if a.current_annual_rent:
        cy = a.current_annual_rent / a.price * 100
        out.append(f"| 現況年間家賃 / 現況利回り | {fmt(a.current_annual_rent)} 万円 / {fmt(cy, 2)} % |")
    out.append(f"| 1戸あたり月額家賃（平均） | {fmt(annual_rent / a.units / 12, 2)} 万円 |")
    out.append(f"| 構造 / 法定耐用年数 | {STRUCT_LABEL[a.structure]} / {legal} 年 |")
    out.append(f"| 築年 | {age_note} |")
    out.append(f"| 法定耐用年数の残り | {fmt(remaining)} 年 |")
    out.append(f"| 想定融資期間 | {loan_years} 年（{loan_rule}） |")
    out.append(f"| 自己資金 / 借入額 | {fmt(equity)} 万円 / {fmt(loan)} 万円 |")
    if total_val is not None:
        out.append(f"| 積算評価（土地＋建物） | {fmt(land_val)} ＋ {fmt(bldg_val)} ＝ {fmt(total_val)} 万円 |")
        out.append(f"| 積算評価 / 価格 | {fmt(total_val / a.price * 100)} % |")
    else:
        land_s = fmt(land_val) + " 万円" if land_val is not None else "要確認（路線価または土地面積が不明）"
        bldg_s = fmt(bldg_val) + " 万円" if bldg_val is not None else "要確認（延床面積が不明）"
        out.append(f"| 土地評価 | {land_s} |")
        out.append(f"| 建物評価 | {bldg_s} |")
        out.append("| 積算評価 / 価格 | 要確認 |")
        if bldg_val is not None:
            out.append(f"| （参考）建物評価のみ / 価格 | {fmt(bldg_val / a.price * 100)} %（土地分を含まない下限） |")
    out.append("")

    out.append("### キャッシュフロー表（年間・税引前、万円）")
    out.append("| 金利 \\ 空室率 | " + " | ".join(f"{fmt(v, 0)}%" for v in vacs) + " | 年間返済額 |")
    out.append("|---|" + "---|" * (len(vacs) + 1))
    for r in rates:
        out.append(f"| {r}% | " + " | ".join(fmt(cf[(r, v)]) for v in vacs) + f" | {fmt(ads[r])} |")
    out.append("")
    out.append("### DSCR（（家賃×(1−空室率) − 経費）÷ 年間返済額）")
    out.append("| 金利 \\ 空室率 | " + " | ".join(f"{fmt(v, 0)}%" for v in vacs) + " |")
    out.append("|---|" + "---|" * len(vacs))
    for r in rates:
        out.append(f"| {r}% | " + " | ".join(fmt(dscr[(r, v)], 2) for v in vacs) + " |")
    out.append("")

    # 購入基準のうち機械判定できる項目
    rmin, rmax = min(rates), max(rates)
    vmin, vmax = min(vacs), max(vacs)
    checks = []
    y = a.gross_yield
    ysym = "○" if y >= 9.0 else ("△" if y >= 8.5 else "×")
    ynote = f"表面 {y}%（{'満室想定' if a.yield_type == 'full' else '現況'}）"
    if a.yield_type == "full":
        if a.current_annual_rent:
            ynote += f"、現況 {fmt(a.current_annual_rent / a.price * 100, 2)}%"
        else:
            ynote += "、現況利回りは要確認"
            if ysym == "○":
                ysym = "△"
    checks.append(("表面利回りが9%前後以上", ysym, ynote))
    c = cf[(rmax, vmax)]
    checks.append((f"金利{rmax}%・空室{fmt(vmax, 0)}%でも年間CF≧0", "○" if c >= 0 else "×", f"{fmt(c)} 万円"))
    d = dscr[(rmin, vmin)]
    checks.append((f"DSCR≧1.3（金利{rmin}%・空室{fmt(vmin, 0)}%）", "○" if d >= 1.3 else "×", fmt(d, 2)))
    checks.append(("駅徒歩10分以内", "○" if a.walk <= 10 else "×", f"徒歩{fmt(a.walk, 0)}分"))
    if total_val is not None:
        ratio = total_val / a.price * 100
        checks.append(("積算評価が価格の7割以上", "○" if ratio >= 70 else "×", f"{fmt(ratio)}%"))
    elif bldg_val is not None and bldg_val / a.price * 100 >= 70:
        checks.append(("積算評価が価格の7割以上", "○", "建物のみで7割以上"))
    else:
        checks.append(("積算評価が価格の7割以上", "△", "要確認（路線価不明）"))
    checks.append(("想定融資期間が15年以上", "○" if raw_term >= 15 else "×",
                   f"既定ルールでの期間 {raw_term}年"))
    out.append("### 購入基準（機械判定分）")
    out.append("| 基準 | 判定 | 根拠 |")
    out.append("|---|---|---|")
    for name, sym, note in checks:
        out.append(f"| {name} | {sym} | {note} |")
    out.append("")

    out.append("### 警告")
    out.extend([f"- ⚠ {w}" for w in warnings] or ["- なし"])
    out.append("")

    out.append("### 使った仮定値")
    out.append(f"- 基準日：{asof}")
    out.append(f"- 自己資金：物件価格の{fmt(a.equity_ratio, 0)}%（諸費用は含めず、借入額＝価格−自己資金）")
    out.append(f"- 借入期間：{loan_rule}")
    out.append("- 返済方式：元利均等・月払い")
    out.append(f"- 金利：{' / '.join(str(r) + '%' for r in rates)}")
    out.append(f"- 経費率：満室想定家賃の{fmt(a.expense_ratio, 0)}%（空室時も経費は減らない保守的な扱い）")
    out.append(f"- 空室率：{' / '.join(fmt(v, 0) + '%' for v in vacs)}")
    out.append(f"- 法定耐用年数：{STRUCT_LABEL[a.structure]} {legal}年")
    out.append(f"- 建物の再調達単価：{fmt(unit_cost)} 万円/㎡、建物評価＝単価×延床×残存年数÷法定耐用年数")
    out.append("- 土地評価：路線価×土地面積（形状・接道による補正なし）")
    out.append("- CFは税引前。固定資産税等は経費率に含む扱い")

    print("\n".join(out))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # 計算失敗は停止条件
        print(f"[calc.py エラー] {e}", file=sys.stderr)
        sys.exit(1)
