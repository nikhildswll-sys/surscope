(() => {
  const fmtDate = (iso) => {
    if (!iso) return '';
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return '';
    return d.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' });
  };

  const renderHomePreview = (stories) => {
    const box = document.querySelector('#news');
    if (!box || !stories.length) return;
    const heading = document.createElement('div');
    heading.className = 'line';
    heading.innerHTML = '<h2>Live radar &amp; drops</h2><a href="news.html"><b>Full news portal →</b></a>';

    const cards = stories.slice(0, 6).map((s) => {
      const a = document.createElement('a');
      a.className = 'story';
      a.href = 'news.html';
      const meta = [s.artist, s.tag, fmtDate(s.published_at)].filter(Boolean).join(' · ');
      const small = document.createElement('small');
      small.textContent = meta;
      a.append(small, document.createTextNode(`${s.title} ↗`));
      return a;
    });
    box.replaceChildren(heading, ...cards);
  };

  const renderPortal = (stories) => {
    const heroEl = document.querySelector('#news-hero');
    const gridEl = document.querySelector('#news-grid');
    const railEl = document.querySelector('#video-rail');
    if (!heroEl || !gridEl || !railEl || !stories.length) return;

    const modal = document.querySelector('#video-modal');
    const frame = document.querySelector('#video-frame');
    const modalTitle = document.querySelector('#video-modal-title');
    const closeBtn = document.querySelector('#video-modal-close');

    const openVideo = (s) => {
      if (!s.video_id || !modal || !frame) return;
      modalTitle.textContent = s.title;
      frame.src = `https://www.youtube.com/embed/${encodeURIComponent(s.video_id)}?autoplay=1`;
      modal.showModal();
    };

    if (closeBtn && modal && frame) {
      closeBtn.onclick = () => {
        frame.src = '';
        modal.close();
      };
      modal.addEventListener('close', () => {
        frame.src = '';
      });
    }

    const ticker = document.querySelector('#ticker-text');
    if (ticker) {
      ticker.textContent = stories
        .slice(0, 4)
        .map((s) => `${s.artist}: ${s.title}`)
        .join('  •  ');
    }

    // Lead hero story (prefer latest video or latest story)
    const lead = stories[0];
    const leadMeta = [lead.scene, lead.tag, fmtDate(lead.published_at)].filter(Boolean).join(' · ');
    heroEl.innerHTML = '';

    const media = document.createElement('div');
    media.className = 'news-hero-media';
    const img = document.createElement('img');
    img.src = lead.image || '';
    img.alt = lead.title;
    img.referrerPolicy = 'no-referrer';
    media.append(img);
    if (lead.video_id) {
      const play = document.createElement('button');
      play.type = 'button';
      play.className = 'play-pill';
      play.textContent = '▶ Watch Video';
      play.onclick = () => openVideo(lead);
      media.append(play);
    }

    const body = document.createElement('div');
    body.className = 'news-hero-body';
    const badge = document.createElement('span');
    badge.className = 'badge';
    badge.textContent = leadMeta;
    const h1 = document.createElement('h1');
    h1.textContent = lead.title;
    const p = document.createElement('p');
    p.textContent = lead.summary || `${lead.artist} — ${lead.source}`;

    const actions = document.createElement('div');
    actions.className = 'hero-actions';
    if (lead.video_id) {
      const watchBtn = document.createElement('button');
      watchBtn.type = 'button';
      watchBtn.className = 'btn-lime';
      watchBtn.textContent = '▶ Play Video';
      watchBtn.onclick = () => openVideo(lead);
      actions.append(watchBtn);
    } else if (lead.url) {
      const extBtn = document.createElement('a');
      extBtn.className = 'btn-lime';
      extBtn.href = lead.url;
      extBtn.target = '_blank';
      extBtn.rel = 'noopener noreferrer';
      extBtn.textContent = 'Listen / Open ↗';
      actions.append(extBtn);
    }
    if (lead.profile_page) {
      const prof = document.createElement('a');
      prof.className = 'btn-ghost';
      prof.href = lead.profile_page;
      prof.textContent = `${lead.artist} Profile →`;
      actions.append(prof);
    }
    body.append(badge, h1, p, actions);
    heroEl.append(media, body);

    // Video rail sidebar
    const videos = stories.filter((s) => s.video_id).slice(0, 7);
    railEl.replaceChildren(
      ...videos.map((v) => {
        const row = document.createElement('div');
        row.className = 'video-item';

        const thumb = document.createElement('div');
        thumb.className = 'video-thumb';
        thumb.onclick = () => openVideo(v);
        const vim = document.createElement('img');
        vim.loading = 'lazy';
        vim.referrerPolicy = 'no-referrer';
        vim.src = v.image || '';
        vim.alt = v.title;
        const pill = document.createElement('span');
        pill.textContent = '▶ PLAY';
        thumb.append(vim, pill);

        const info = document.createElement('div');
        const h4 = document.createElement('h4');
        h4.textContent = v.title;
        const sm = document.createElement('small');
        sm.textContent = `${v.artist} · ${fmtDate(v.published_at)}`;
        info.append(h4, sm);
        if (v.profile_page) {
          const link = document.createElement('a');
          link.href = v.profile_page;
          link.textContent = 'Artist profile →';
          info.append(link);
        }
        row.append(thumb, info);
        return row;
      })
    );

    // Filterable main news grid
    const tabs = [...document.querySelectorAll('.news-tabs button')];
    const drawGrid = (filter) => {
      const list = stories.filter((s) => {
        if (filter === 'all') return true;
        if (filter === 'article' || filter === 'video' || filter === 'release') return s.kind === filter;
        return s.scene === filter;
      });
      gridEl.replaceChildren(
        ...list.map((s) => {
          const card = document.createElement('article');
          card.className = 'news-card';

          if (s.image) {
            const m = document.createElement('div');
            m.className = 'news-card-media';
            const cim = document.createElement('img');
            cim.loading = 'lazy';
            cim.referrerPolicy = 'no-referrer';
            cim.src = s.image;
            cim.alt = s.title;
            m.append(cim);
            if (s.video_id) {
              const pbtn = document.createElement('button');
              pbtn.type = 'button';
              pbtn.className = 'play-pill';
              pbtn.textContent = '▶ Video';
              pbtn.onclick = () => openVideo(s);
              m.append(pbtn);
            }
            card.append(m);
          }

          const cb = document.createElement('div');
          cb.className = 'news-card-body';
          const b = document.createElement('span');
          b.className = 'badge';
          b.textContent = [s.tag, s.scene, fmtDate(s.published_at)].filter(Boolean).join(' · ');
          const h3 = document.createElement('h3');
          h3.textContent = s.title;
          const desc = document.createElement('p');
          desc.textContent = s.summary || '';

          const foot = document.createElement('div');
          foot.className = 'news-card-foot';
          if (s.profile_page) {
            const pa = document.createElement('a');
            pa.href = s.profile_page;
            pa.textContent = `${s.artist} →`;
            foot.append(pa);
          } else {
            foot.append(document.createElement('span'));
          }
          if (s.url) {
            const src = document.createElement('a');
            src.href = s.url;
            src.target = '_blank';
            src.rel = 'noopener noreferrer';
            src.textContent = `${s.source} ↗`;
            foot.append(src);
          }

          cb.append(b, h3, desc, foot);
          card.append(cb);
          return card;
        })
      );
    };

    tabs.forEach((btn) => {
      btn.onclick = () => {
        tabs.forEach((b) => b.setAttribute('aria-pressed', String(b === btn)));
        drawGrid(btn.dataset.filter);
      };
    });
    drawGrid('all');
  };

  fetch('data/news.json')
    .then((r) => (r.ok ? r.json() : null))
    .then((data) => {
      if (!data || !Array.isArray(data.stories) || !data.stories.length) return;
      renderHomePreview(data.stories);
      renderPortal(data.stories);
    })
    .catch(() => {});
})();
