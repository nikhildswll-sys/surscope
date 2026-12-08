(() => {
  const params = new URLSearchParams(location.search);
  const id = params.get('id');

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
      const stories = data.stories;
      const articles = stories.filter((s) => s.kind === 'article');
      const pool = articles.length ? articles : stories;
      const story = stories.find((s) => s.id === id) || pool[0];

      document.title = `${story.title} · SurScope News`;

      const crumb = document.querySelector('#story-crumb');
      if (crumb) {
        crumb.innerHTML = `<a href="news.html">News</a> <span>/</span> <span>${story.scene || 'Music'}</span> <span>/</span> <b>${story.tag || 'Report'}</b>`;
      }

      document.querySelector('#story-title').textContent = story.title;
      document.querySelector('#story-deck').textContent = story.summary || '';
      document.querySelector('#story-byline').textContent = [
        'By SurScope Desk',
        story.scene,
        fmtDate(story.published_at),
        '2 min read',
      ].filter(Boolean).join(' · ');

      const imgWrap = document.querySelector('#story-img-wrap');
      const img = document.querySelector('#story-img');
      if (story.image && img && imgWrap) {
        img.src = story.image;
        img.alt = story.title;
        imgWrap.hidden = false;
      }

      const body = document.querySelector('#story-body');
      const paras = (Array.isArray(story.article_paragraphs) && story.article_paragraphs.length)
        ? story.article_paragraphs
        : [story.summary || ''];
      body.replaceChildren(
        ...paras.map((text) => {
          const p = document.createElement('p');
          p.textContent = text;
          return p;
        })
      );

      const artistBtn = document.querySelector('#story-artist-btn');
      if (story.profile_page && artistBtn) {
        artistBtn.href = story.profile_page;
        artistBtn.textContent = `${story.artist} Profile →`;
        artistBtn.hidden = false;
      }

      const related = document.querySelector('#related-stories');
      const others = pool.filter((s) => s.id !== story.id).slice(0, 6);
      related.replaceChildren(
        ...others.map((o) => {
          const a = document.createElement('a');
          a.className = 'related-row';
          a.href = `story.html?id=${encodeURIComponent(o.id)}`;
          if (o.image) {
            const im = document.createElement('img');
            im.loading = 'lazy';
            im.referrerPolicy = 'no-referrer';
            im.src = o.image;
            im.alt = o.title;
            a.append(im);
          }
          const wrap = document.createElement('div');
          const t = document.createElement('strong');
          t.textContent = o.title;
          const sm = document.createElement('small');
          sm.textContent = [o.scene, fmtDate(o.published_at)].filter(Boolean).join(' · ');
          wrap.append(t, sm);
          a.append(wrap);
          return a;
        })
      );
    })
    .catch(() => {});
})();
