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
    const articles = stories.filter((s) => s.kind === 'article');
    const pick = (articles.length ? articles : stories).slice(0, 6);

    const heading = document.createElement('div');
    heading.className = 'line';
    heading.innerHTML = '<h2>Latest Music News</h2><a href="news.html"><b>Open newsroom →</b></a>';

    const cards = pick.map((s) => {
      const a = document.createElement('a');
      a.className = 'story';
      a.href = 'news.html';
      const meta = [s.scene, s.tag, s.source, fmtDate(s.published_at)].filter(Boolean).join(' · ');
      const small = document.createElement('small');
      small.textContent = meta;
      a.append(small, document.createTextNode(`${s.title} ↗`));
      return a;
    });
    box.replaceChildren(heading, ...cards);
  };

  const renderPortal = (stories, generatedAt) => {
    const heroEl = document.querySelector('#news-hero');
    const headlinesEl = document.querySelector('#headlines-list');
    const gridEl = document.querySelector('#news-grid');
    const railEl = document.querySelector('#video-rail');
    if (!heroEl || !headlinesEl || !gridEl || !railEl || !stories.length) return;

    const updatedEl = document.querySelector('#news-updated');
    if (updatedEl && generatedAt) {
      updatedEl.textContent = `Updated ${fmtDate(generatedAt)} · Punjabi & Haryanvi`;
    }

    // Story Reader Modal
    const sModal = document.querySelector('#story-modal');
    const sBadge = document.querySelector('#story-modal-badge');
    const sTitle = document.querySelector('#story-modal-title');
    const sImg = document.querySelector('#story-modal-img');
    const sBody = document.querySelector('#story-modal-body');
    const sProf = document.querySelector('#story-modal-profile');
    const sDone = document.querySelector('#story-modal-done');
    const sClose = document.querySelector('#story-modal-close');

    const openStory = (s) => {
      if (!sModal) return;
      sBadge.textContent = [s.tag, s.scene, s.source || 'SurScope Desk', fmtDate(s.published_at)].filter(Boolean).join(' · ');
      sTitle.textContent = s.title;
      if (s.image) {
        sImg.src = s.image;
        sImg.alt = s.title;
        sImg.hidden = false;
      } else {
        sImg.hidden = true;
      }
      const paras = (Array.isArray(s.article_paragraphs) && s.article_paragraphs.length)
        ? s.article_paragraphs
        : [s.summary || ''];
      sBody.replaceChildren(
        ...paras.map((text) => {
          const p = document.createElement('p');
          p.textContent = text;
          return p;
        })
      );
      if (s.profile_page) {
        sProf.href = s.profile_page;
        sProf.textContent = `${s.artist} Profile →`;
        sProf.hidden = false;
      } else {
        sProf.hidden = true;
      }
      sModal.showModal();
    };
    if (sClose && sModal) {
      sClose.onclick = () => sModal.close();
    }
    if (sDone && sModal) {
      sDone.onclick = () => sModal.close();
    }

    // Video Modal
    const vModal = document.querySelector('#video-modal');
    const frame = document.querySelector('#video-frame');
    const vTitle = document.querySelector('#video-modal-title');
    const vClose = document.querySelector('#video-modal-close');

    const openVideo = (s) => {
      if (!s.video_id || !vModal || !frame) return;
      vTitle.textContent = s.title;
      frame.src = `https://www.youtube.com/embed/${encodeURIComponent(s.video_id)}?autoplay=1`;
      vModal.showModal();
    };
    if (vClose && vModal && frame) {
      vClose.onclick = () => {
        frame.src = '';
        vModal.close();
      };
      vModal.addEventListener('close', () => {
        frame.src = '';
      });
    }

    const articles = stories.filter((s) => s.kind === 'article');
    const leadPool = articles.length ? articles : stories;

    const ticker = document.querySelector('#ticker-text');
    if (ticker) {
      ticker.textContent = leadPool.slice(0, 4).map((s) => s.title).join('   •   ');
    }

    // Lead Story
    const lead = leadPool[0];
    heroEl.innerHTML = '';
    if (lead.image) {
      const media = document.createElement('div');
      media.className = 'news-hero-media';
      const img = document.createElement('img');
      img.src = lead.image;
      img.alt = lead.title;
      img.referrerPolicy = 'no-referrer';
      media.append(img);
      heroEl.append(media);
    }

    const body = document.createElement('div');
    body.className = 'news-hero-body';
    const badge = document.createElement('span');
    badge.className = 'badge';
    badge.textContent = [lead.tag, lead.scene, lead.source, fmtDate(lead.published_at)].filter(Boolean).join(' · ');
    const h2 = document.createElement('h2');
    h2.textContent = lead.title;
    const p = document.createElement('p');
    p.textContent = lead.summary || '';

    const actions = document.createElement('div');
    actions.className = 'hero-actions';
    const readBtn = document.createElement('button');
    readBtn.type = 'button';
    readBtn.className = 'btn-lime';
    readBtn.textContent = 'Read Story';
    readBtn.onclick = () => openStory(lead);
    actions.append(readBtn);
    if (lead.profile_page) {
      const prof = document.createElement('a');
      prof.className = 'btn-ghost';
      prof.href = lead.profile_page;
      prof.textContent = `${lead.artist} Profile →`;
      actions.append(prof);
    }
    body.append(badge, h2, p, actions);
    heroEl.append(body);

    // Top Headlines Rail (next 5 real news stories)
    const topFive = leadPool.slice(1, 6);
    headlinesEl.replaceChildren(
      ...topFive.map((s, idx) => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'headline-row';
        btn.onclick = () => openStory(s);

        const num = document.createElement('b');
        num.textContent = String(idx + 1).padStart(2, '0');
        const wrap = document.createElement('div');
        const st = document.createElement('strong');
        st.textContent = s.title;
        const sm = document.createElement('small');
        sm.textContent = [s.scene, s.source, fmtDate(s.published_at)].filter(Boolean).join(' · ');
        wrap.append(st, sm);
        btn.append(num, wrap);
        return btn;
      })
    );

    // Separate Music Videos & Teasers grid
    const videos = stories.filter((s) => s.video_id).slice(0, 8);
    railEl.replaceChildren(
      ...videos.map((v) => {
        const card = document.createElement('div');
        card.className = 'video-card';
        const thumb = document.createElement('div');
        thumb.className = 'video-thumb';
        thumb.onclick = () => openVideo(v);
        const vim = document.createElement('img');
        vim.loading = 'lazy';
        vim.referrerPolicy = 'no-referrer';
        vim.src = v.image || '';
        vim.alt = v.title;
        const pill = document.createElement('span');
        pill.textContent = '▶ WATCH';
        thumb.append(vim, pill);

        const vb = document.createElement('div');
        vb.className = 'video-card-body';
        const h4 = document.createElement('h4');
        h4.textContent = v.title;
        const sm = document.createElement('small');
        sm.textContent = [v.artist, fmtDate(v.published_at)].filter(Boolean).join(' · ');
        vb.append(h4, sm);
        card.append(thumb, vb);
        return card;
      })
    );

    // Filterable Main News Grid (prioritize written news articles)
    const tabs = [...document.querySelectorAll('.news-tabs button')];
    const drawGrid = (filter) => {
      const list = stories.filter((s) => {
        if (filter === 'article') return s.kind === 'article';
        if (filter === 'release') return s.kind === 'release';
        if (filter === 'Haryanvi' || filter === 'Punjabi') return s.kind === 'article' && s.scene === filter;
        return s.tag === filter;
      });
      const display = list.length ? list : leadPool;
      gridEl.replaceChildren(
        ...display.map((s) => {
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
            cim.style.cursor = 'pointer';
            cim.onclick = () => openStory(s);
            m.append(cim);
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
          const readLink = document.createElement('button');
          readLink.type = 'button';
          readLink.textContent = 'Read full story →';
          readLink.onclick = () => openStory(s);
          foot.append(readLink);

          if (s.profile_page) {
            const prof = document.createElement('a');
            prof.href = s.profile_page;
            prof.textContent = `${s.artist} →`;
            foot.append(prof);
          } else {
            const desk = document.createElement('span');
            desk.style.color = '#9ca29f';
            desk.textContent = s.source || 'SurScope Desk';
            foot.append(desk);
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
    drawGrid('article');
  };

  fetch('data/news.json')
    .then((r) => (r.ok ? r.json() : null))
    .then((data) => {
      if (!data || !Array.isArray(data.stories) || !data.stories.length) return;
      renderHomePreview(data.stories);
      renderPortal(data.stories, data.generated_at);
    })
    .catch(() => {});
})();
