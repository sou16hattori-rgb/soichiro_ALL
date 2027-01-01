// 関西発の同日程の現金価格（大人1名・エコノミー・燃油諸税込み）をトラベルコの画面から読む。予約画面には進まない。
// 使い方: node fares.js pairs_fares.txt fares.json   行の形式: 空港 往路日 復路日（最大15行）
const {chromium} = require('playwright'); const fs = require('fs');
const [,, list, out] = process.argv;
const q = [...new Set(fs.readFileSync(list, 'utf8').split('\n').filter(Boolean))].map(x => x.split(' '));
if (q.length > 15) { console.log('【停止】価格を調べるのは15件まで'); process.exit(3); }
const num = (t, r) => { const m = t.match(r); return m ? +m[1].replace(/,/g, '') : null; };
const result = {};
async function one(b, [d, o, r]) {
  const p = await b.newPage({locale: 'ja-JP', timezoneId: 'Asia/Tokyo', viewport: {width: 1300, height: 1500}});
  const url = `https://www.tour.ne.jp/w_air/list/?dpt_airport=KIX%7C${d}&dst_airport=${d}%7CKIX&slice_info=air.KIX-air.${d}%7Cair.${d}-air.KIX#dpt_date=${o.replace(/-/g, '')}%7C${r.replace(/-/g, '')}&mode=batch`;
  let v = {状態: '失敗', 直行: null, 乗継1回: null, url};
  try {
    await p.route('**/*.{png,jpg,jpeg,gif,webp,woff2}', x => x.abort());
    await p.goto(url, {waitUntil: 'domcontentloaded', timeout: 40000});
    let t = ''; const s = Date.now();
    while (Date.now() - s < 60000) { await p.waitForTimeout(3000); t = await p.evaluate(() => document.body.innerText); if (Date.now() - s > 11000 && !/検索中/.test(t) && /1名総額/.test(t)) break; }
    const done = !/検索中/.test(t) && /1名総額/.test(t);
    const md = s => `${+s.slice(5, 7)}/${+s.slice(8)}(`;               // 画面の日程が指定どおりか
    const dateOk = t.includes(md(o)) && t.includes(md(r));
    const a = [num(t, /直行便\s*([\d,]+)円/), num(t, /乗継1回\s*([\d,]+)円/), num(t, /乗継2回以上\s*([\d,]+)円/)];
    const top = num(t, /1名総額\s*([\d,]+)円/);
    v = {状態: !done ? '検索未完了' : !dateOk ? '日程不一致' : '完了', 直行: a[0], 乗継1回: a[1], 一覧先頭: top,
         表示一致: top === Math.min(...a.filter(x => x)), 確認: new Date(Date.now() + 9 * 36e5).toISOString().slice(0, 16).replace('T', ' '), url};
  } catch (e) { v.理由 = e.message.slice(0, 100); }
  await p.close(); return v;
}
(async () => {
  const b = await chromium.launch(); const todo = [...q];
  await Promise.all([1, 2, 3, 4, 5].map(async () => { while (todo.length) { const x = todo.shift(); let v = await one(b, x); if (v.状態 !== '完了') v = await one(b, x); result[x.join(' ')] = v; console.log(x.join(' '), v.状態, '直行', v.直行, '乗継1回', v.乗継1回); } }));
  await b.close(); fs.writeFileSync(out, JSON.stringify(result, null, 1));
  if (!Object.values(result).some(v => v.状態 === '完了')) { console.log('【停止】現金価格を1件も取得できない。推測で埋めず報告する'); process.exit(3); }
})();
