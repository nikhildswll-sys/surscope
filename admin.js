(() => {
  const EXPECTED_HASH = 'd2739693ea29947b575094ed4cc6cb9c7f6a6449e4193190e3531badca3701e6';
  const SESSION_KEY = 'surscope_admin_session';
  const PAT_KEY = 'surscope_gh_pat';
  const REPO = 'nikhildswll-sys/surscope';

  const $ = (s) => document.querySelector(s);
  const loginView = $('#login-view');
  const adminView = $('#admin-view');

  let initialized = false;
  let newsData = { generated_at: new Date().toISOString(), count: 0, stories: [] };
  let slides = [
    {
      type: 'image',
      pill: 'CHARTS & VIRAL',
      head: 'Haryanvi Hit Bairan Tops Spotify India 2026',
      sub: "Banjaare's breakout track overtakes mainstream Bollywood soundtracks across streaming charts.",
      meta: 'HARYANVI  ·  09 DEC 2026  ·  SURSCOPE.SITE',
      imgUrl: '',
      bgImg: null,
      clipUrl: '',
      clipDur: 15,
    },
  ];
  let activeSlideIdx = 0;

  async function sha256(str) {
    if (window.crypto && window.crypto.subtle) {
      const buf = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(str));
      return [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, '0')).join('');
    }
    return str === 'nikhil:nikhil0987' ? EXPECTED_HASH : '';
  }

  function showStudio() {
    loginView.hidden = true;
    adminView.hidden = false;
    initStudio();
  }

  $('#login-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const u = $('#u-in').value.trim().toLowerCase();
    const p = $('#p-in').value.trim();
    const h = await sha256(`${u}:${p}`);
    if (h === EXPECTED_HASH) {
      localStorage.setItem(SESSION_KEY, EXPECTED_HASH);
      $('#login-err').textContent = '';
      showStudio();
    } else {
      $('#login-err').textContent = 'Invalid username or password.';
    }
  });

  $('#logout-btn').addEventListener('click', () => {
    localStorage.removeItem(SESSION_KEY);
    location.reload();
  });

  // Tab switching
  const tabBtns = [...document.querySelectorAll('.adm-tabs button')];
  tabBtns.forEach((btn) => {
    btn.addEventListener('click', () => {
      tabBtns.forEach((b) => b.setAttribute('aria-pressed', String(b === btn)));
      ['post', 'reel', 'news', 'site'].forEach((id) => {
        const el = $(`#tab-${id}`);
        if (el) el.hidden = id !== btn.dataset.tab;
      });
    });
  });

  if (localStorage.getItem(SESSION_KEY) === EXPECTED_HASH) {
    showStudio();
  }

  function wrapText(ctx, text, maxWidth) {
    const words = (text || '').trim().split(/\s+/);
    const lines = [];
    let cur = '';
    for (const w of words) {
      const test = cur ? `${cur} ${w}` : w;
      if (ctx.measureText(test).width > maxWidth && cur) {
        lines.push(cur);
        cur = w;
      } else {
        cur = test;
      }
    }
    if (cur) lines.push(cur);
    return lines;
  }

  function drawBrandBar(ctx, w, ly, pillText) {
    // SurScope badge
    const lx = 54;
    ctx.fillStyle = 'rgba(14,16,15,0.9)';
    ctx.beginPath();
    ctx.roundRect(lx, ly, 48, 48, 12);
    ctx.fill();
    ctx.strokeStyle = 'rgba(75,82,75,0.9)';
    ctx.lineWidth = 2;
    ctx.stroke();

    const bars = [
      [10, 18, 12, '#c1fa34'],
      [18, 11, 26, '#c1fa34'],
      [26, 16, 16, '#fafafa'],
      [34, 8, 32, '#c1fa34'],
    ];
    for (const [bx, by, bh, col] of bars) {
      ctx.fillStyle = col;
      ctx.beginPath();
      ctx.roundRect(lx + bx, ly + by, 4, bh, 2);
      ctx.fill();
    }
    ctx.fillStyle = '#fafafa';
    ctx.font = 'bold 30px Inter, Arial, sans-serif';
    ctx.textBaseline = 'middle';
    ctx.textAlign = 'left';
    ctx.fillText('SURSCOPE', lx + 62, ly + 25);

    // Centered Category Pill
    const pt = (pillText || 'NEWS').toUpperCase();
    ctx.font = 'bold 20px Inter, Arial, sans-serif';
    const pw = ctx.measureText(pt).width + 36;
    const ph = 38;
    const px = w - 54 - pw;
    const py = ly + 5;
    ctx.fillStyle = '#c1fa34';
    ctx.beginPath();
    ctx.roundRect(px, py, pw, ph, 99);
    ctx.fill();
    ctx.fillStyle = '#0e110c';
    ctx.textAlign = 'center';
    ctx.fillText(pt, px + pw / 2, py + ph / 2 + 1);
    ctx.textAlign = 'left';
  }

  function drawCoverImage(ctx, img, w, h) {
    if (!img) {
      const g = ctx.createLinearGradient(0, 0, w, h);
      g.addColorStop(0, '#182019');
      g.addColorStop(1, '#0b0c0c');
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, w, h);
      return;
    }
    const iw = img.videoWidth || img.naturalWidth || w;
    const ih = img.videoHeight || img.naturalHeight || h;
    const scale = Math.max(w / iw, h / ih);
    const dw = iw * scale;
    const dh = ih * scale;
    ctx.drawImage(img, (w - dw) / 2, (h - dh) / 2, dw, dh);
  }

  function getActiveSlide() {
    return slides[activeSlideIdx] || slides[0];
  }

  function saveFormToSlide() {
    const s = getActiveSlide();
    if (!s) return;
    s.pill = $('#post-pill').value;
    s.head = $('#post-head').value;
    s.sub = $('#post-sub').value;
    s.meta = $('#post-meta').value;
    s.imgUrl = $('#post-img-url').value;
    s.clipDur = Number($('#post-clip-dur').value) || 15;
  }

  function renderCarouselBar() {
    const bar = $('#carousel-bar');
    if (!bar) return;
    bar.replaceChildren(
      ...slides.map((s, idx) => {
        const b = document.createElement('button');
        b.type = 'button';
        b.className = idx === activeSlideIdx ? '' : 'btn-ghost';
        b.style.padding = '8px 14px';
        b.style.fontSize = '12px';
        b.textContent = `Slide ${idx + 1} (${s.type === 'clip' ? '1:1 Clip' : 'Image'})`;
        b.onclick = () => selectSlide(idx);
        return b;
      })
    );
    const active = getActiveSlide();
    const isClip = active.type === 'clip';
    $('#post-img-fields').hidden = isClip;
    $('#post-clip-fields').hidden = !isClip;
    $('#del-slide').hidden = slides.length <= 1;
    $('#post-dl-all').hidden = slides.filter((s) => s.type === 'image').length <= 1;
    $('#post-dl').textContent = isClip
      ? `Record Slide ${activeSlideIdx + 1} 1:1 Clip (WebM)`
      : `Download Slide ${activeSlideIdx + 1} (1080×1080 PNG)`;
    $('#post-preview-label').textContent = `SLIDE ${activeSlideIdx + 1} · LIVE 1080×1080 PREVIEW`;
  }

  function selectSlide(idx) {
    saveFormToSlide();
    activeSlideIdx = Math.max(0, Math.min(idx, slides.length - 1));
    const s = getActiveSlide();
    $('#post-pill').value = s.pill;
    $('#post-head').value = s.head;
    $('#post-sub').value = s.sub;
    $('#post-meta').value = s.meta;
    $('#post-img-url').value = s.imgUrl || '';
    $('#post-clip-dur').value = String(s.clipDur || 15);
    const clipVid = $('#post-clip-video');
    if (s.type === 'clip' && s.clipUrl) {
      clipVid.src = s.clipUrl;
      clipVid.play().catch(() => {});
    } else {
      clipVid.pause();
      clipVid.removeAttribute('src');
    }
    renderCarouselBar();
    renderPostCanvas();
    $('#post-status').textContent = '';
  }

  function renderPostCanvas() {
    const c = $('#post-canvas');
    if (!c) return;
    const ctx = c.getContext('2d');
    const W = 1080;
    const H = 1080;
    const slide = getActiveSlide();
    const clipVid = $('#post-clip-video');
    const bgSource = slide.type === 'clip' ? (clipVid.readyState >= 2 ? clipVid : null) : slide.bgImg;

    drawCoverImage(ctx, bgSource, W, H);

    // Top & bottom vignettes
    const topG = ctx.createLinearGradient(0, 0, 0, 220);
    topG.addColorStop(0, 'rgba(8,9,9,0.72)');
    topG.addColorStop(1, 'rgba(8,9,9,0)');
    ctx.fillStyle = topG;
    ctx.fillRect(0, 0, W, 220);

    const hasText = slide.head.trim() || slide.sub.trim();
    if (hasText || slide.type === 'image') {
      const botG = ctx.createLinearGradient(0, 380, 0, H);
      botG.addColorStop(0, 'rgba(8,9,9,0)');
      botG.addColorStop(1, 'rgba(8,9,9,0.96)');
      ctx.fillStyle = botG;
      ctx.fillRect(0, 380, W, H - 380);
    }

    drawBrandBar(ctx, W, 48, $('#post-pill').value);

    if (!hasText) return;

    ctx.font = 'bold 50px Inter, Arial, sans-serif';
    const headLines = wrapText(ctx, $('#post-head').value, W - 140).slice(0, 3);
    ctx.font = '26px Inter, Arial, sans-serif';
    const subLines = wrapText(ctx, $('#post-sub').value, W - 140).slice(0, 2);

    const headH = headLines.length * 60;
    const subH = subLines.length * 34;
    const totalH = headH + (subLines.length ? 16 : 0) + subH + 54;
    let cy = H - 54 - totalH;

    // Lime accent bar
    if (headLines.length) {
      ctx.fillStyle = '#c1fa34';
      ctx.beginPath();
      ctx.roundRect(54, cy + 4, 8, Math.max(40, headH - 8), 4);
      ctx.fill();
    }

    ctx.textBaseline = 'top';
    ctx.font = 'bold 50px Inter, Arial, sans-serif';
    ctx.fillStyle = '#fcfcfc';
    for (const line of headLines) {
      ctx.fillText(line, 80, cy);
      cy += 60;
    }

    if (subLines.length) {
      cy += 14;
      ctx.font = '26px Inter, Arial, sans-serif';
      ctx.fillStyle = '#d4d8d6';
      for (const line of subLines) {
        ctx.fillText(line, 80, cy);
        cy += 34;
      }
    }

    cy += 20;
    ctx.font = 'bold 20px Inter, Arial, sans-serif';
    ctx.fillStyle = '#c1fa34';
    ctx.fillText($('#post-meta').value.toUpperCase(), 80, cy);
  }

  function renderReelFrame(overlayOnly = false) {
    const c = $('#reel-canvas');
    if (!c) return;
    const ctx = c.getContext('2d');
    const W = 1080;
    const H = 1920;
    ctx.clearRect(0, 0, W, H);

    if (!overlayOnly) {
      const vid = $('#reel-video');
      drawCoverImage(ctx, vid.readyState >= 2 ? vid : null, W, H);
    }

    const topG = ctx.createLinearGradient(0, 0, 0, 280);
    topG.addColorStop(0, 'rgba(6,7,7,0.72)');
    topG.addColorStop(1, 'rgba(6,7,7,0)');
    ctx.fillStyle = topG;
    ctx.fillRect(0, 0, W, 280);

    const botG = ctx.createLinearGradient(0, 960, 0, H);
    botG.addColorStop(0, 'rgba(6,7,7,0)');
    botG.addColorStop(1, 'rgba(6,7,7,0.95)');
    ctx.fillStyle = botG;
    ctx.fillRect(0, 960, W, H - 960);

    drawBrandBar(ctx, W, 110, $('#reel-pill').value);

    ctx.font = 'bold 54px Inter, Arial, sans-serif';
    const headLines = wrapText(ctx, $('#reel-head').value, W - 130).slice(0, 3);
    ctx.font = '30px Inter, Arial, sans-serif';
    const subLines = wrapText(ctx, $('#reel-sub').value, W - 130).slice(0, 2);

    const headH = headLines.length * 66;
    const subH = subLines.length * 40;
    const totalH = 36 + headH + (subLines.length ? 16 : 0) + subH + 46;
    let cy = 1690 - totalH;

    ctx.textBaseline = 'top';
    ctx.font = 'bold 22px Inter, Arial, sans-serif';
    ctx.fillStyle = '#c1fa34';
    ctx.fillText($('#reel-kicker').value.toUpperCase(), 64, cy);
    cy += 36;

    ctx.font = 'bold 54px Inter, Arial, sans-serif';
    ctx.fillStyle = '#fcfcfc';
    for (const line of headLines) {
      ctx.fillText(line, 64, cy);
      cy += 66;
    }

    if (subLines.length) {
      cy += 14;
      ctx.font = '30px Inter, Arial, sans-serif';
      ctx.fillStyle = '#dadede';
      for (const line of subLines) {
        ctx.fillText(line, 64, cy);
        cy += 40;
      }
    }

    cy += 20;
    ctx.font = 'bold 21px Inter, Arial, sans-serif';
    ctx.fillStyle = '#b4bab6';
    ctx.fillText('FULL STORY ON SURSCOPE.SITE', 64, cy);
  }

  function loadImageFromUrl(url) {
    if (!url) return;
    const im = new Image();
    im.crossOrigin = 'anonymous';
    im.onload = () => {
      getActiveSlide().bgImg = im;
      renderPostCanvas();
      $('#post-status').textContent = '';
    };
    im.onerror = () => {
      $('#post-status').textContent = 'Remote image blocked CORS for export — upload image file directly for PNG download.';
    };
    im.src = url;
  }

  function renderNewsList() {
    const listEl = $('#news-list');
    if (!listEl) return;
    listEl.replaceChildren(
      ...newsData.stories.slice(0, 15).map((s) => {
        const row = document.createElement('div');
        row.className = 'news-list-item';
        const info = document.createElement('div');
        info.innerHTML = `<strong style="font-size:14px">${s.title}</strong><div style="font-size:12px;color:#9ca29f">${s.scene || ''} · ${s.tag || ''}</div>`;
        const del = document.createElement('button');
        del.type = 'button';
        del.className = 'btn-ghost';
        del.style.padding = '6px 12px';
        del.textContent = 'Delete';
        del.onclick = () => {
          newsData.stories = newsData.stories.filter((x) => x.id !== s.id);
          newsData.count = newsData.stories.length;
          renderNewsList();
          $('#news-status').textContent = 'Removed locally — click Publish to save live.';
        };
        row.append(info, del);
        return row;
      })
    );
  }

  async function publishNewsToGitHub() {
    const pat = localStorage.getItem(PAT_KEY);
    if (!pat) {
      $('#news-status').textContent = 'Save your GitHub token in the "GitHub & Automation" tab first.';
      return;
    }
    $('#news-status').textContent = 'Publishing to GitHub...';
    const api = `https://api.github.com/repos/${REPO}/contents/data/news.json`;
    const headers = {
      Authorization: `Bearer ${pat}`,
      Accept: 'application/vnd.github+json',
      'Content-Type': 'application/json',
    };
    const meta = await fetch(api, { headers }).then((r) => r.json());
    const contentB64 = btoa(unescape(encodeURIComponent(JSON.stringify(newsData, null, 2))));
    const res = await fetch(api, {
      method: 'PUT',
      headers,
      body: JSON.stringify({
        message: 'feat(admin): publish news update via SurScope Studio',
        content: contentB64,
        sha: meta.sha,
        branch: 'main',
      }),
    });
    $('#news-status').textContent = res.ok
      ? 'Published live! Site updates in ~30 seconds.'
      : `GitHub API error (${res.status}) — check token repo write permission.`;
  }

  function initStudio() {
    if (initialized) return;
    initialized = true;

    const savedPat = localStorage.getItem(PAT_KEY);
    if (savedPat) $('#gh-pat').value = savedPat;

    // Load news.json for presets & News Manager
    fetch('data/news.json')
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (!d || !Array.isArray(d.stories)) return;
        newsData = d;
        const sel = $('#post-preset');
        d.stories.filter((s) => s.kind === 'article').forEach((s, i) => {
          const opt = document.createElement('option');
          opt.value = String(i);
          opt.textContent = `${s.scene}: ${s.title.slice(0, 52)}`;
          sel.append(opt);
        });
        renderNewsList();
      })
      .catch(() => {});

    // 1:1 Post & Carousel bindings
    renderCarouselBar();
    $('#add-img-slide').addEventListener('click', () => {
      saveFormToSlide();
      slides.push({
        type: 'image',
        pill: $('#post-pill').value || 'SPOTLIGHT',
        head: 'New Carousel Slide Headline',
        sub: 'Add your key breakdown point for this slide.',
        meta: $('#post-meta').value || 'SURSCOPE.SITE',
        imgUrl: '',
        bgImg: null,
        clipUrl: '',
        clipDur: 15,
      });
      selectSlide(slides.length - 1);
    });
    $('#add-clip-slide').addEventListener('click', () => {
      saveFormToSlide();
      slides.push({
        type: 'clip',
        pill: 'WATCH CLIP',
        head: '',
        sub: '',
        meta: $('#post-meta').value || 'SURSCOPE.SITE',
        imgUrl: '',
        bgImg: null,
        clipUrl: '',
        clipDur: 15,
      });
      selectSlide(slides.length - 1);
      $('#post-status').textContent = 'Upload a video file below for this 1:1 Carousel Clip.';
    });
    $('#del-slide').addEventListener('click', () => {
      if (slides.length <= 1) return;
      slides.splice(activeSlideIdx, 1);
      selectSlide(Math.max(0, activeSlideIdx - 1));
    });
    ['#post-pill', '#post-head', '#post-sub', '#post-meta', '#post-clip-dur'].forEach((id) => {
      $(id).addEventListener('input', () => {
        saveFormToSlide();
        renderPostCanvas();
      });
    });
    $('#post-img-url').addEventListener('change', (e) => {
      saveFormToSlide();
      loadImageFromUrl(e.target.value.trim());
    });
    $('#post-file').addEventListener('change', (e) => {
      const f = e.target.files?.[0];
      if (!f) return;
      const im = new Image();
      im.onload = () => {
        getActiveSlide().bgImg = im;
        renderPostCanvas();
      };
      im.src = URL.createObjectURL(f);
    });
    $('#post-clip-file').addEventListener('change', (e) => {
      const f = e.target.files?.[0];
      if (!f) return;
      const s = getActiveSlide();
      s.clipUrl = URL.createObjectURL(f);
      const vid = $('#post-clip-video');
      vid.src = s.clipUrl;
      vid.play().catch(() => {});
      const loop = () => {
        if (getActiveSlide().type === 'clip' && !vid.paused && !vid.ended) {
          renderPostCanvas();
          requestAnimationFrame(loop);
        }
      };
      vid.onplay = () => requestAnimationFrame(loop);
      $('#post-status').textContent = '1:1 clip loaded! Click Record to export WebM.';
    });
    $('#post-preset').addEventListener('change', (e) => {
      const arts = newsData.stories.filter((s) => s.kind === 'article');
      const s = arts[Number(e.target.value)];
      if (!s) return;
      $('#post-pill').value = (s.tag || 'NEWS').toUpperCase();
      $('#post-head').value = s.title;
      $('#post-sub').value = s.summary || '';
      $('#post-meta').value = `${(s.scene || 'MUSIC').toUpperCase()}  ·  SURSCOPE.SITE`;
      if (s.image) {
        $('#post-img-url').value = s.image;
        loadImageFromUrl(s.image);
      }
      saveFormToSlide();
      renderPostCanvas();
    });
    $('#post-dl').addEventListener('click', () => {
      const s = getActiveSlide();
      if (s.type === 'clip') {
        const vid = $('#post-clip-video');
        if (!vid.src) {
          $('#post-status').textContent = 'Upload a video clip first.';
          return;
        }
        const durMs = Math.max(4, Math.min(60, Number($('#post-clip-dur').value) || 15)) * 1000;
        const stream = $('#post-canvas').captureStream(30);
        const rec = new MediaRecorder(stream, { mimeType: 'video/webm' });
        const chunks = [];
        rec.ondataavailable = (ev) => ev.data.size && chunks.push(ev.data);
        rec.onstop = () => {
          const blob = new Blob(chunks, { type: 'video/webm' });
          const a = document.createElement('a');
          a.download = `surscope-slide-${activeSlideIdx + 1}-1x1.webm`;
          a.href = URL.createObjectURL(blob);
          a.click();
          $('#post-status').textContent = `Slide ${activeSlideIdx + 1} 1:1 clip downloaded!`;
        };
        vid.currentTime = 0;
        vid.play().catch(() => {});
        rec.start();
        $('#post-status').textContent = `Recording Slide ${activeSlideIdx + 1} (${durMs / 1000}s)...`;
        setTimeout(() => rec.stop(), durMs);
        return;
      }
      try {
        const a = document.createElement('a');
        a.download = `surscope-slide-${activeSlideIdx + 1}-1x1.png`;
        a.href = $('#post-canvas').toDataURL('image/png');
        a.click();
      } catch {
        $('#post-status').textContent = 'Upload image from device to export PNG cleanly.';
      }
    });
    $('#post-dl-all').addEventListener('click', () => {
      const origIdx = activeSlideIdx;
      let exported = 0;
      slides.forEach((s, i) => {
        if (s.type !== 'image') return;
        selectSlide(i);
        try {
          const a = document.createElement('a');
          a.download = `surscope-slide-${i + 1}-1x1.png`;
          a.href = $('#post-canvas').toDataURL('image/png');
          a.click();
          exported += 1;
        } catch {}
      });
      selectSlide(origIdx);
      $('#post-status').textContent = exported
        ? `Downloaded ${exported} image slide(s).`
        : 'Upload local images to export all PNGs cleanly.';
    });
    $('#post-copy-cap').addEventListener('click', async () => {
      const txt = `${$('#post-head').value}\n\n${$('#post-sub').value}\n\nRead full story on surscope.site\n#SurScope #IndianMusic #HaryanviMusic #PunjabiMusic`;
      await navigator.clipboard.writeText(txt);
      $('#post-status').textContent = 'Caption copied!';
    });

    // 9:16 Reel bindings
    ['#reel-pill', '#reel-kicker', '#reel-head', '#reel-sub'].forEach((id) => {
      $(id).addEventListener('input', () => renderReelFrame(false));
    });
    $('#reel-file').addEventListener('change', (e) => {
      const f = e.target.files?.[0];
      if (!f) return;
      const vid = $('#reel-video');
      vid.src = URL.createObjectURL(f);
      vid.play().catch(() => {});
      const loop = () => {
        if (!vid.paused && !vid.ended) {
          renderReelFrame(false);
          requestAnimationFrame(loop);
        }
      };
      vid.onplay = () => requestAnimationFrame(loop);
    });
    $('#reel-dl-ov').addEventListener('click', () => {
      renderReelFrame(true);
      const a = document.createElement('a');
      a.download = 'surscope-reel-overlay.png';
      a.href = $('#reel-canvas').toDataURL('image/png');
      a.click();
      renderReelFrame(false);
    });
    $('#reel-record').addEventListener('click', () => {
      const vid = $('#reel-video');
      if (!vid.src) {
        $('#reel-status').textContent = 'Upload a background video first.';
        return;
      }
      const durMs = Math.max(5, Math.min(45, Number($('#reel-dur').value) || 15)) * 1000;
      const stream = $('#reel-canvas').captureStream(30);
      const rec = new MediaRecorder(stream, { mimeType: 'video/webm' });
      const chunks = [];
      rec.ondataavailable = (ev) => ev.data.size && chunks.push(ev.data);
      rec.onstop = () => {
        const blob = new Blob(chunks, { type: 'video/webm' });
        const a = document.createElement('a');
        a.download = 'surscope-reel-9x16.webm';
        a.href = URL.createObjectURL(blob);
        a.click();
        $('#reel-status').textContent = 'Reel exported!';
      };
      vid.currentTime = 0;
      vid.play();
      rec.start();
      $('#reel-status').textContent = `Recording ${durMs / 1000}s Reel...`;
      setTimeout(() => rec.stop(), durMs);
    });

    // News Manager bindings
    $('#n-publish').addEventListener('click', () => {
      const title = $('#n-title').value.trim();
      if (!title) {
        $('#news-status').textContent = 'Headline is required.';
        return;
      }
      const slug = title.toLowerCase().replace(/[^a-z0-9]+/g, '-').slice(0, 38).replace(/^-|-$/g, '');
      const paras = $('#n-body').value.split(/\n\s*\n/).map((x) => x.trim()).filter(Boolean);
      const story = {
        id: `news-${slug}`,
        title,
        summary: $('#n-sum').value.trim() || paras[0] || '',
        article_paragraphs: paras,
        artist: $('#n-artist').value.trim() || `${$('#n-scene').value} Scene`,
        scene: $('#n-scene').value,
        tag: $('#n-tag').value,
        kind: 'article',
        video_id: null,
        source: 'SurScope Desk',
        published_at: new Date().toISOString(),
        views: null,
        image: $('#n-img').value.trim() || null,
        url: null,
        profile_page: null,
      };
      newsData.stories.unshift(story);
      newsData.count = newsData.stories.length;
      newsData.generated_at = new Date().toISOString();
      renderNewsList();
      publishNewsToGitHub();
    });
    $('#n-dl-json').addEventListener('click', () => {
      const blob = new Blob([JSON.stringify(newsData, null, 2)], { type: 'application/json' });
      const a = document.createElement('a');
      a.download = 'news.json';
      a.href = URL.createObjectURL(blob);
      a.click();
    });

    // GitHub Settings & Automation trigger
    $('#save-pat').addEventListener('click', () => {
      const v = $('#gh-pat').value.trim();
      if (v) {
        localStorage.setItem(PAT_KEY, v);
        $('#site-status').textContent = 'Token saved in this browser.';
      }
    });
    $('#run-action').addEventListener('click', async () => {
      const pat = localStorage.getItem(PAT_KEY);
      if (!pat) {
        $('#site-status').textContent = 'Save your GitHub token first.';
        return;
      }
      const res = await fetch(`https://api.github.com/repos/${REPO}/actions/workflows/auto-update.yml/dispatches`, {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${pat}`,
          Accept: 'application/vnd.github+json',
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ ref: 'main' }),
      });
      $('#site-status').textContent = res.status === 204
        ? 'Automation triggered! Check Telegram in ~2 minutes.'
        : `Trigger failed (${res.status}).`;
    });

    renderPostCanvas();
    renderReelFrame(false);
  }
})();
