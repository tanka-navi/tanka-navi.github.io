/* その値段、安い？ 入力はこの画面の中だけで計算し、どこにも送らない */
(() => {
  const box = document.querySelector('.chk'), data = JSON.parse(document.getElementById('chk-data').textContent);
  const $ = (n) => box.querySelector(`[name=${n}]`), out = box.querySelector('.chk-out'), up = box.dataset.up;
  const num = (el) => parseFloat(el.value.normalize('NFKC').replace(/[^\d.]/g, ''));
  const yen = (v) => Math.round(v).toLocaleString('ja-JP');
  const size = (g, big) => (g >= 1000 ? `${+(g / 1000).toFixed(2)}${big}` : `${+g.toFixed(1)}${big === 'kg' ? 'g' : 'ml'}`);
  let slug;
  const pick = () => {
    if (slug) box.classList.remove(`cat-${slug}`);
    slug = $('cat') ? $('cat').value : Object.keys(data)[0];
    box.classList.add(`cat-${slug}`);
    const d = data[slug], big = d.u;
    $('unit').innerHTML = [big, big === 'kg' ? 'g' : 'ml'].map((u) => `<option>${u}</option>`).join('');
    const small = d.d < 1000;
    $('unit').selectedIndex = small ? 1 : 0;
    $('amount').value = small ? d.d : d.d / 1000; $('count').value = d.c; $('price').value = '';
    show();
  };
  const show = () => {
    const d = data[slug], p = d.p, n = p.length, amount = num($('amount')), count = num($('count')), price = num($('price'));
    const total = amount * count * ($('unit').value === d.u ? 1000 : 1);
    const q1 = p[Math.floor(n / 4) - 1], mid = n % 2 ? p[(n - 1) / 2] : (p[n / 2 - 1] + p[n / 2]) / 2, q3 = p[Math.floor(n * 3 / 4)];
    const link = box.dataset.self ? '' : `<a class="chk-go" href="${up}${slug}/">${d.n}の安い順を見る</a>`;
    out.className = 'chk-out';
    if (!(total > 0)) { out.innerHTML = '<p>量と個数を数字で入れてください。</p>'; return; }
    if (!(price > 0)) {
      out.innerHTML = `<p>${size(total, d.u)}なら、<b>${yen(Math.floor(q1 * total / 1e4) * 10)}円</b>までが安い目安です。</p>${link}`;
      return;
    }
    const v = price / total * 1000, less = p.filter((x) => x < v).length;
    if (v < p[0] / 4 || v > p[n - 1] * 4) {
      out.innerHTML = `<p>1${d.u}あたり${yen(v)}円になります。量か値段の入力を確かめてください。</p>`; return;
    }
    const [k, word] = v <= q1 ? ['good', '安い'] : v <= mid ? ['good', 'やや安い'] : v < q3 ? ['high', 'やや高い'] : ['high', '高い'];
    const place = less === 0 ? `${n}商品のどれよりも安い、または同じ値段です。`
      : less === n ? `${n}商品のどれよりも高い値段です。` : `${n}商品とくらべて、安いほうから${less + 1}番目です。`;
    out.classList.add(k);
    out.innerHTML = `<p class="chk-ans"><b>${word}</b><span>1${d.u}あたり <i>${yen(v)}</i>円</span></p>`
      + `<div class="chk-bar" style="--p:${(less / n * 100).toFixed(1)}%" aria-hidden="true"><i></i></div>`
      + `<p class="chk-ends" aria-hidden="true"><span>安い ${yen(p[0])}円</span><span>中央値 ${yen(mid)}円</span><span>高い ${yen(p[n - 1])}円</span></p>`
      + `<p>${place}</p>${link}`;
  };
  box.addEventListener('submit', (ev) => { ev.preventDefault(); document.activeElement.blur(); });
  box.addEventListener('input', (ev) => (ev.target.name === 'cat' ? pick() : show()));
  box.hidden = false;
  pick();
})();
