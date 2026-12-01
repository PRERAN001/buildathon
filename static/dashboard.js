const menu = document.querySelector('#menu');
function closeMenu() {
  document.body.classList.remove('menu-open');
  menu?.setAttribute('aria-expanded','false');
}
menu?.addEventListener('click', () => {
  const opened = document.body.classList.toggle('menu-open');
  menu.setAttribute('aria-expanded',String(opened));
});
document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && document.body.classList.contains('menu-open')) {
    closeMenu();
    menu.focus();
  }
});
document.addEventListener('click', event => {
  if (!event.target.closest('#sidebar,#menu')) closeMenu();
});
document.querySelector('.chart-switch')?.addEventListener('click', event => {
  const bar = document.querySelector('.trend').classList.toggle('bars');
  event.currentTarget.textContent = bar ? 'Bar ▾' : 'Line ▾';
  event.currentTarget.setAttribute('aria-label',bar ? 'Switch to line chart' : 'Switch to bar chart');
});
const records = document.querySelector('#records');
if (records) {
  const body = records.querySelector('tbody');
  const rows = [...body.rows];
  const search = records.querySelector('#search');
  const filter = records.querySelector('#filter');
  const params = new URLSearchParams(location.search);
  search.value = params.get('q') || '';
  const group = params.get('group');
  if ([...filter.options].some(o=>o.value===group)) filter.value=group;
  function update() {
    const query = search.value.trim().toLocaleLowerCase();
    let visible = 0;
    for (const row of rows) {
      const tags = JSON.parse(row.dataset.tags || "[]");
      row.hidden = Boolean((filter.value && row.dataset.group !== filter.value && !tags.includes(filter.value)) ||
        (query && !tags.some(tag => tag.toLowerCase() === query) && ![...row.cells].some(cell=>cell.textContent.toLocaleLowerCase().includes(query))));
      if (!row.hidden) visible++;
    }
    records.querySelector('#count').textContent = visible === rows.length ? visible+' records' : visible+' of '+rows.length+' records';
    records.querySelector('#no-records').hidden = visible !== 0;
  }
  search.addEventListener('input',update);
  filter.addEventListener('change',update);
  records.querySelectorAll('thead button').forEach(button => button.addEventListener('click', () => {
    const col = Number(button.dataset.col);
    const descending = button.parentElement.getAttribute('aria-sort')==='ascending';
    for (const th of records.querySelectorAll('th')) th.removeAttribute('aria-sort');
    button.parentElement.setAttribute('aria-sort',descending?'descending':'ascending');
    const sorted = [...rows].sort((a,b) => {
      const x=a.cells[col], y=b.cells[col];
      const delta = x.dataset.number!==undefined && y.dataset.number!==undefined ?
        Number(x.dataset.number)-Number(y.dataset.number) :
        x.textContent.localeCompare(y.textContent,'en-IN',{numeric:true});
      return descending ? -delta : delta;
    });
    body.append(...sorted);
  }));
  update();
}

