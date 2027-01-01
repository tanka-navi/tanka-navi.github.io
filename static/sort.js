/* ランキングの並べ替え。載っている商品の中で、支払い額の少ない順にも並べられる */
(() => {
  const box = document.querySelector('.sort'), list = document.querySelector('.items');
  const rows = [...list.children], head = document.querySelector('.list-head');
  const pay = [...rows].sort((a, b) => a.dataset.pay - b.dataset.pay); // 同じ額なら単価の安いほうが先
  const title = head.firstChild, note = head.querySelector('span'), words = [title.data, note.textContent];
  box.addEventListener('click', (ev) => {
    const b = ev.target.closest('button');
    if (!b) return;
    const by = b.dataset.by === 'pay';
    box.querySelectorAll('button').forEach((x) => x.setAttribute('aria-pressed', x === b));
    list.append(...(by ? pay : rows));
    [...list.children].forEach((li, i) => { li.querySelector('.rank').textContent = i + 1; });
    title.data = by ? '支払いの少ない順' : words[0];
    note.textContent = by ? `単価の安い${rows.length}商品の中で` : words[1];
  });
  box.hidden = false;
})();
