const cp = document.getElementById('copy');
if (cp) cp.addEventListener('click', () => {
  navigator.clipboard.writeText(document.getElementById('key').textContent).then(() => { cp.textContent = 'Copied'; setTimeout(() => cp.textContent = 'Copy', 1500); });
});
fetch('/api/stats').then(r => r.json()).then(d => {
  if (typeof Chart === 'undefined') return;
  if (!d.categories.length) document.getElementById('cat-empty').hidden = false;
  else new Chart(document.getElementById('cat'), {
    type: 'bar',
    data: { labels: d.categories.map(c => c.category), datasets: [{ label: 'Findings', data: d.categories.map(c => c.n), backgroundColor: '#0b4da8', borderRadius: 6 }] },
    options: { indexAxis: 'y', plugins: { legend: { display: false } } }
  });
  new Chart(document.getElementById('trend'), {
    type: 'line',
    data: { labels: d.trend.map(t => t.day), datasets: [{ label: 'Avg Trust Score', data: d.trend.map(t => t.avg_score), borderColor: '#0e7490', backgroundColor: 'rgba(14,116,144,.15)', fill: true, tension: .3, pointRadius: 4 }] },
    options: { scales: { y: { min: 0, max: 100 } } }
  });
});
