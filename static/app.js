const language = document.querySelector('#language');
if (language) {
  const titles = {en:'Welcome', hi:'स्वागत है', kn:'ಸ್ವಾಗತ'};
  language.addEventListener('change', () => {
    const heading = document.querySelector('#welcome-title');
    heading.textContent = titles[language.value];
    heading.lang = language.value;
  });
}
const slider = document.querySelector('#income');
if (slider) {
  const money = value => '₹'+Math.round(value).toLocaleString('en-IN');
  let latest = 0;
  slider.addEventListener('input', async () => {
    const id = ++latest;
    document.querySelector('#earn').textContent = money(slider.value);
    try {
      const response = await fetch('/preview?income='+encodeURIComponent(slider.value));
      if (!response.ok) throw Error();
      const data = await response.json();
      if (latest !== id) return;
      document.querySelector('#earn').textContent = data.display.income;
      const amounts = document.querySelectorAll('[aria-live] .metric strong');
      amounts[0].textContent = data.display.pay;
      amounts[1].textContent = data.display.short;
      const week=data.weeks[0];
      document.querySelector('.paymix i').style.width=(100*week.pay/(week.pay+week.short))+'%';
      document.querySelector('#effect').textContent = data.restructure ? 'Lender manual restructure' : 'Extra weeks at normal payments: '+data.extension;
    } catch {
      if (id === latest) {
        document.querySelectorAll('[aria-live] .metric strong').forEach(el => el.textContent='—');
        document.querySelector('.paymix i').style.width='0';
        document.querySelector('#effect').textContent='Preview unavailable. Reload to check consent and try again.';
      }
    }
  });
}

