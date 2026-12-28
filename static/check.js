/* その値段、安い？ 入力はこの画面の中だけで計算し、どこにも送らない */
(() => {
  const box = document.querySelector('.chk'), data = JSON.parse(document.getElementById('chk-data').textContent);
  const $ = (n) => box.querySelector(`[name=${n}]`), out = box.querySelector('.chk-out'), up = box.dataset.up;
  const num = (el) => parseFloat(el.value.normalize('NFKC').replace(/[^\d.]/g, ''));
  const yen = (v) => Math.round(v).toLocaleString('ja-JP');
  // kg・L は合計の量、ロールや箱は「75m×48ロール」の形で見せる
  const size = (d, total, amount, count) => {
    if (d.w) return `${amount}${d.k[0][0]}×${count}${d.w}`;
    const [u, f] = total >= 1000 ? d.k[0] : d.k[1];
    return `${+(total / f).toFixed(2)}${u}`;
  };
  let slug;
  const pick = () => {
    if (slug) box.classList.remove(`cat-${slug}`);
    slug = $('cat') ? $('cat').value : Object.keys(data)[0];
    box.classList.add(`cat-${slug}`);
    const d = data[slug], small = d.k.length > 1 && d.d[0] < 1000;
    $('unit').innerHTML = d.k.map(([u]) => `<option>${u}</option>`).join('');
    $('unit').selectedIndex = small ? 1 : 0;
    box.querySelector('.l1').textContent = d.l[0]; box.querySelector('.l2').textContent = d.l[1];
    $('amount').value = d.w || small ? d.d[0] : d.d[0] / 1000; $('count').value = d.d[1]; $('price').value = '';
    show();
  };
  const show = () => {
    const d = data[slug], p = d.p, n = p.length, amount = num($('amount')), count = num($('count')), price = num($('price'));
    const total = amount * count * d.k[$('unit').selectedIndex][1];
    const q1 = p[Math.floor(n / 4) - 1], mid = n % 2 ? p[(n - 1) / 2] : (p[n / 2 - 1] + p[n / 2]) / 2, q3 = p[Math.floor(n * 3 / 4)];
    const link = box.dataset.self ? '' : `<a class="chk-go" href="${up}${slug}/">${d.n}の安い順を見る</a>`;
    out.className = 'chk-out';
    if (!(total > 0)) { out.innerHTML = '<p>量と個数を数字で入れてください。</p>'; return; }
    if (!(price > 0)) {
      out.innerHTML = `<p>${size(d, total, amount, count)}なら、<b>${yen(Math.floor(q1 * total / 1e4) * 10)}円</b>までが安い目安です。</p>${link}`;
      return;
    }
    const v = price / total * 1000, less = p.filter((x) => x < v).length;
    if (v < p[0] / 4 || v > p[n - 1] * 4) {
      out.innerHTML = `<p>${d.per}${yen(v)}円になります。量か値段の入力を確かめてください。</p>`; return;
    }
    const [k, word] = v <= q1 ? ['good', '安い'] : v <= mid ? ['good', 'やや安い'] : v < q3 ? ['high', 'やや高い'] : ['high', '高い'];
    const place = less === 0 ? `${n}商品のどれよりも安い、または同じ値段です。`
      : less === n ? `${n}商品のどれよりも高い値段です。` : `${n}商品とくらべて、安いほうから${less + 1}番目です。`;
    out.classList.add(k);
    // もっと安い商品があるときは、同じ量に直した値段を見せて、その商品がある一覧へつなぐ
    const best = p[0] * total / 1000;
    const next = v > p[0] * 1.005 ? `<p>いちばん安い商品${d.a ? '（訳あり品）' : ''}は${d.per}<b>${yen(p[0])}円</b>。${size(d, total, amount, count)}に直すと約${yen(best)}円です。</p>` : '';
    out.innerHTML = `<p class="chk-ans"><b>${word}</b><span>${d.per} <i>${yen(v)}</i>円</span></p>`
      + `<div class="chk-bar" style="--p:${(less / n * 100).toFixed(1)}%" aria-hidden="true"><i></i></div>`
      + `<p class="chk-ends" aria-hidden="true"><span>安い ${yen(p[0])}円</span><span>中央値 ${yen(mid)}円</span><span>高い ${yen(p[n - 1])}円</span></p>`
      + `<p>${place}</p>${next}${link}`;
  };
  box.addEventListener('submit', (ev) => { ev.preventDefault(); document.activeElement.blur(); });
  box.addEventListener('input', (ev) => (ev.target.name === 'cat' ? pick() : show()));
  box.hidden = false;
  pick();
})();
