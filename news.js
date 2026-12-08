(() => {
  const box = document.querySelector('#news');
  if (!box) return;

  const fmtDate = (iso) => {
    if (!iso) return '';
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return '';
    return d.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' });
  };

  fetch('data/news.json')
    .then((r) => (r.ok ? r.json() : null))
    .then((data) => {
      if (!data || !Array.isArray(data.stories) || !data.stories.length) return;
      const heading = box.querySelector('h2') || document.createElement('h2');
      heading.textContent = 'Live radar & drops';

      const cards = data.stories.slice(0, 6).map((s) => {
        const a = document.createElement('a');
        a.className = 'story';
        a.href = s.url || s.profile_page || '#news';
        if (s.url) {
          a.target = '_blank';
          a.rel = 'noopener noreferrer';
        }
        const meta = [s.artist, s.tag, fmtDate(s.published_at)].filter(Boolean).join(' · ');
        const small = document.createElement('small');
        small.textContent = meta;
        a.append(small, document.createTextNode(`${s.title} ↗`));
        return a;
      });

      box.replaceChildren(heading, ...cards);
    })
    .catch(() => {
      // Keep static fallback stories if news.json is unavailable
    });
})();
