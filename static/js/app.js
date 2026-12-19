/**
 * Furry Friend — 3D Botanical Spatial Glass Frontend Controller
 */
(() => {
  'use strict';

  const state = {
    catalog: {},
    vaccineTemplates: {},
    trainingPlans: [],
    postVisitProtocols: [],
    knowledgeBase: [],
    toxicSubstances: [],
    emergencyDirectory: { hotlines: [], regional_hospitals: [] },
    consent: { accepted: false, version: '2026-v1', accepted_at: '' },
    user: null,
    bootId: '',
    dbEphemeralHint: false,
    pets: [],
    petData: {},
    settings: {},
    networkUrls: [],
    imageEngine: '',
    activePetId: null,
    activeTab: 'chat',
    dirtyTabs: { chat: true, profiles: true, wellness: true, behavior: true, safety: true },
    _nutritionLoadedForPet: null,
    explorerSpecies: 'dog',
    formSpecies: 'dog',
    formBreed: 'golden_retriever',
    pendingImageDataUrl: '',
  };

  const $ = (sel) => document.querySelector(sel);
  const $$ = (sel) => Array.from(document.querySelectorAll(sel));
  const debounce = (fn, delay = 140) => {
    let t;
    return (...args) => {
      clearTimeout(t);
      t = setTimeout(() => fn(...args), delay);
    };
  };

  // Crisp inline vector icons replacing noisy UI emojis
  const svgIco = (paths, stroke = 'currentColor') =>
    `<svg class="ui-ico" viewBox="0 0 24 24" fill="none" stroke="${stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${paths}</svg>`;

  const ICO = {
    cake: svgIco('<circle cx="12" cy="12" r="9"/><polyline points="12 7 12 12 15.5 14"/>'),
    scale: svgIco('<path d="M6 19h12l-1.5-10h-9z"/><circle cx="12" cy="6" r="2"/>'),
    alert: svgIco('<path d="M10.3 3.9L1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>'),
    pill: svgIco('<path d="m10.5 20.5 10-10a4.95 4.95 0 1 0-7-7l-10 10a4.95 4.95 0 1 0 7 7Z"/><path d="m8.5 8.5 7 7"/>'),
    book: svgIco('<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/>'),
    volume: svgIco('<polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path d="M15.5 8.5a5 5 0 0 1 0 7"/><path d="M19 5a10 10 0 0 1 0 14"/>'),
    stop: svgIco('<rect x="6" y="6" width="12" height="12" rx="2"/>'),
    bolt: svgIco('<polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>'),
    spark: svgIco('<path d="M12 2l2.2 6.5L21 10l-6.8 1.5L12 18l-2.2-6.5L3 10l6.8-1.5z"/>'),
    clock: svgIco('<circle cx="12" cy="12" r="9"/><polyline points="12 7 12 12 15 15"/>'),
    eye: svgIco('<path d="M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6-10-6-10-6z"/><circle cx="12" cy="12" r="2.5"/>'),
    phone: svgIco('<path d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1 1 .4 2 .7 2.9a2 2 0 0 1-.4 2.1L8.1 9.9a16 16 0 0 0 6 6l1.2-1.2a2 2 0 0 1 2.1-.4c.9.3 1.9.6 2.9.7a2 2 0 0 1 1.7 1.9z"/>'),
    clinic: svgIco('<path d="M3 21h18"/><path d="M5 21V7l7-4 7 4v14"/><path d="M9 21v-5h6v5"/><path d="M12 7v5"/><path d="M9.5 9.5h5"/>'),
    clip: svgIco('<path d="m21.4 11.1-9.2 9.2a6 6 0 0 1-8.5-8.5l9.2-9.2a4 4 0 0 1 5.7 5.7l-9.2 9.1a2 2 0 0 1-2.8-2.8l8.5-8.5"/>'),
    check: svgIco('<polyline points="20 6 9 17 4 12"/>'),
    thumbUp: svgIco('<path d="M7 10v12"/><path d="M15 5.88 14 10h5.83a2 2 0 0 1 1.92 2.56l-2.33 8A2 2 0 0 1 17.5 22H4a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2h2.76a2 2 0 0 0 1.79-1.11L12 2a3.13 3.13 0 0 1 3 3.88Z"/>'),
    thumbDown: svgIco('<path d="M17 14V2"/><path d="M9 18.12 10 14H4.17a2 2 0 0 1-1.92-2.56l2.33-8A2 2 0 0 1 6.5 2H20a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-2.76a2 2 0 0 0-1.79 1.11L12 22a3.13 3.13 0 0 1-3-3.88Z"/>'),
  };

  function applyTheme(theme, persist = true) {
    const next = theme === 'dark' ? 'dark' : 'light';
    document.documentElement.dataset.theme = next;
    const meta = $('#themeColorMeta');
    if (meta) meta.content = next === 'dark' ? '#09130e' : '#f6f3e8';
    const btn = $('#btnThemeToggle');
    const lbl = $('#themeToggleLabel');
    if (btn) btn.setAttribute('aria-pressed', String(next === 'dark'));
    if (lbl) lbl.textContent = next === 'dark' ? 'Light' : 'Dark';
    if (persist) {
      try { localStorage.setItem('furry_friend_theme', next); } catch (_) {}
    }
    window.Pet3DEngine?.setTheme(next === 'dark');
  }

  function initTheme() {
    let saved = '';
    try { saved = localStorage.getItem('furry_friend_theme') || ''; } catch (_) {}
    if (!saved && document.documentElement.dataset.theme === 'dark') saved = 'dark';
    if (!saved && window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) saved = 'dark';
    applyTheme(saved || 'light', false);
    $('#btnThemeToggle')?.addEventListener('click', () => {
      const current = document.documentElement.dataset.theme === 'dark' ? 'dark' : 'light';
      applyTheme(current === 'dark' ? 'light' : 'dark', true);
    });
  }

  const PET_PALETTES = {
    dog:          { accent: '#52796f', leaves: ['#6f9a68', '#a3b86c', '#d4a24c'] },
    cat:          { accent: '#b4693a', leaves: ['#c9843f', '#d9a15c', '#a65e2e'] },
    rabbit:       { accent: '#a05a78', leaves: ['#c98aa5', '#9bb88a', '#e3b7c8'] },
    small_mammal: { accent: '#a05a78', leaves: ['#c98aa5', '#9bb88a', '#e3b7c8'] },
    fish:         { accent: '#2f7f86', leaves: ['#4a9aa0', '#7fb7a2', '#8bb6d6'] },
    bird:         { accent: '#2f7f86', leaves: ['#4a9aa0', '#7fb7a2', '#8bb6d6'] },
    reptile:      { accent: '#2f7f86', leaves: ['#4a9aa0', '#7fb7a2', '#8bb6d6'] },
  };

  function applyPetPalette(species) {
    const pal = PET_PALETTES[species] || PET_PALETTES.dog;
    const root = document.documentElement.style;
    root.setProperty('--accent', pal.accent);
    root.setProperty('--leaf-1', pal.leaves[0]);
    root.setProperty('--leaf-2', pal.leaves[1]);
    root.setProperty('--leaf-3', pal.leaves[2]);
    window.Pet3DEngine?.setSpecies(species);
  }

  function initSpatial3DStudio() {
    const engine = window.Pet3DEngine;
    if (engine) {
      engine.init('pet3dCanvas', 'hero3dStage', 'hero3dViewportWindow');
      engine.setTheme(document.documentElement.dataset.theme === 'dark');
      const curPet = getActivePet();
      if (curPet) engine.setPet(curPet.species, curPet.breed);
    }

    const spinBtn = $('#btn3dSpin');
    const resetBtn = $('#btn3dReset');
    const zoneLabel = $('#studioZoneLabel');

    spinBtn?.addEventListener('click', () => {
      const active = engine?.toggleSpin();
      spinBtn.textContent = active ? '↻ Spin' : '❚❚ Paused';
    });

    const activateHotspot = (zone, labelTxt) => {
      $$('#studioHotspots .hotspot-pill').forEach((b) => b.classList.toggle('active', b.dataset.zone === zone));
      if (zoneLabel) {
        zoneLabel.textContent = zone === 'reset' ? '3D Care Studio • Drag to Orbit' : `Inspecting: ${labelTxt}`;
      }
      engine?.focusZone(zone);
      if (zone !== 'reset') {
        const bodySel = $('#photoBodyArea');
        if (bodySel && Array.from(bodySel.options).some((o) => o.value === zone)) {
          bodySel.value = zone;
        }
        const chatInp = $('#chatInput');
        const petName = getActivePet()?.name || 'your pet';
        if (chatInp) {
          chatInp.placeholder = `Ask about ${petName}'s ${labelTxt.toLowerCase()} or upload a photo...`;
        }
      } else {
        const chatInp = $('#chatInput');
        if (chatInp) chatInp.placeholder = 'Ask about symptoms, diet, meds, or attach a photo...';
      }
    };

    resetBtn?.addEventListener('click', () => {
      activateHotspot('reset', 'Full Body');
      if (spinBtn) spinBtn.textContent = '↻ Spin';
    });

    $('#studioHotspots')?.addEventListener('click', (e) => {
      const pill = e.target.closest('.hotspot-pill');
      if (!pill) return;
      const zone = pill.dataset.zone || 'reset';
      activateHotspot(zone, pill.textContent.trim());
    });

    // Subtle pointer-driven CSS 3D depth tilt on desktop spatial cards
    const canHover = window.matchMedia && window.matchMedia('(hover: hover)').matches;
    const reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (canHover && !reduced) {
      document.addEventListener('pointermove', (e) => {
        const card = e.target.closest('.spatial-card');
        if (!card || card.classList.contains('chat-box')) return;
        const r = card.getBoundingClientRect();
        if (!r.width || !r.height) return;
        const px = (e.clientX - r.left) / r.width - 0.5;
        const py = (e.clientY - r.top) / r.height - 0.5;
        card.style.setProperty('--ry', `${(px * 4.5).toFixed(2)}deg`);
        card.style.setProperty('--rx', `${(-py * 4.5).toFixed(2)}deg`);
      }, { passive: true });
      document.addEventListener('pointerout', (e) => {
        const card = e.target.closest('.spatial-card');
        if (card && !card.contains(e.relatedTarget)) {
          card.style.setProperty('--rx', '0deg');
          card.style.setProperty('--ry', '0deg');
        }
      });
    }
  }

  function initNatureParticles() {
    if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const leafLayer = $('#leafLayer');
    const fireflyLayer = $('#fireflyLayer');
    const leafShapes = [
      '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M19 4C11 4 5 9 5 17c0 1 .2 2 .5 2.8.8.3 1.8.5 2.8.5 8 0 13-6 13-14 0-.7-.1-1.5-.3-2.3-.7-.1-1.3 0-2 0z"/></svg>',
      '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 2C7.5 6.5 6 11.5 6 15.5A6 6 0 0 0 12 21.5 6 6 0 0 0 18 15.5C18 11.5 16.5 6.5 12 2z"/></svg>',
    ];
    if (leafLayer && !leafLayer.childElementCount) {
      const frag = document.createDocumentFragment();
      for (let i = 0; i < 14; i++) {
        const el = document.createElement('div');
        el.className = 'falling-leaf';
        el.innerHTML = leafShapes[i % 2];
        const sz = 14 + Math.round(Math.random() * 12);
        const dur = (16 + Math.random() * 16).toFixed(1);
        const delay = (-Math.random() * 24).toFixed(1);
        const x = (Math.random() * 96).toFixed(1);
        const sway = ((Math.random() > 0.5 ? 1 : -1) * (24 + Math.random() * 38)).toFixed(0);
        const rot = ((Math.random() > 0.5 ? 1 : -1) * (220 + Math.random() * 220)).toFixed(0);
        const op = (0.42 + Math.random() * 0.34).toFixed(2);
        el.style.cssText = `--x:${x}%;--sz:${sz}px;--dur:${dur}s;--delay:${delay}s;--sway:${sway}px;--rot:${rot}deg;--op:${op};--leaf-col:var(--leaf-${(i % 3) + 1});`;
        frag.appendChild(el);
      }
      leafLayer.appendChild(frag);
    }
    if (fireflyLayer && !fireflyLayer.childElementCount) {
      const frag = document.createDocumentFragment();
      for (let i = 0; i < 18; i++) {
        const dot = document.createElement('span');
        dot.className = 'firefly';
        const fx = (4 + Math.random() * 92).toFixed(1);
        const fy = (12 + Math.random() * 80).toFixed(1);
        const fsz = (4 + Math.random() * 4).toFixed(1);
        const fdur = (9 + Math.random() * 10).toFixed(1);
        const fdelay = (-Math.random() * 12).toFixed(1);
        const fdx = ((Math.random() > 0.5 ? 1 : -1) * (14 + Math.random() * 28)).toFixed(0);
        const fdy = ((Math.random() > 0.5 ? 1 : -1) * (14 + Math.random() * 28)).toFixed(0);
        dot.style.cssText = `--fx:${fx}%;--fy:${fy}%;--fsz:${fsz}px;--fdur:${fdur}s;--fdelay:${fdelay}s;--fdx:${fdx}px;--fdy:${fdy}px;`;
        frag.appendChild(dot);
      }
      fireflyLayer.appendChild(frag);
    }
  }

  function animateCountUp(el, targetNum, prefix = '$', decimals = 2) {
    if (!el) return;
    const end = Number(targetNum || 0);
    if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      el.textContent = `${prefix}${end.toFixed(decimals)}`;
      return;
    }
    const dur = 520;
    const start = performance.now();
    const tick = (now) => {
      const p = Math.min(1, (now - start) / dur);
      const eased = 1 - Math.pow(1 - p, 3);
      el.textContent = `${prefix}${(end * eased).toFixed(decimals)}`;
      if (p < 1) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  }

  function showToast(msg) {
    const el = $('#toast');
    el.textContent = msg;
    el.classList.add('show');
    clearTimeout(showToast._t);
    showToast._t = setTimeout(() => el.classList.remove('show'), 2800);
  }

  function escapeHtml(str) {
    return String(str || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function inlineMd(s) {
    return s
      .replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>')
      .replace(/`([^`]+)`/g, '<code>$1</code>')
      .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
      .replace(/\*(.+?)\*/g, '<em>$1</em>');
  }

  function formatMarkdown(md) {
    const lines = escapeHtml(md || '').split('\n');
    let html = '';
    let listTag = '';

    const closeList = () => {
      if (listTag) {
        html += `</${listTag}>`;
        listTag = '';
      }
    };

    for (const raw of lines) {
      const line = raw.trim();
      if (!line) {
        closeList();
        continue;
      }
      if (/^[-*_]{3,}$/.test(line)) {
        closeList();
        html += '<hr class="msg-divider" />';
      } else if (line.startsWith('#### ')) {
        closeList();
        html += `<h4>${inlineMd(line.slice(5))}</h4>`;
      } else if (line.startsWith('### ')) {
        closeList();
        html += `<h3>${inlineMd(line.slice(4))}</h3>`;
      } else if (line.startsWith('## ')) {
        closeList();
        html += `<h3>${inlineMd(line.slice(3))}</h3>`;
      } else if (line.startsWith('- ') || line.startsWith('* ') || line.startsWith('• ')) {
        if (listTag !== 'ul') { closeList(); html += '<ul>'; listTag = 'ul'; }
        html += `<li>${inlineMd(line.slice(2))}</li>`;
      } else if (/^\d+\.\s+/.test(line)) {
        if (listTag !== 'ol') { closeList(); html += '<ol>'; listTag = 'ol'; }
        html += `<li>${inlineMd(line.replace(/^\d+\.\s+/, ''))}</li>`;
      } else if (line.startsWith('&gt; ')) {
        closeList();
        html += `<blockquote>${inlineMd(line.slice(5))}</blockquote>`;
      } else {
        closeList();
        html += `<p>${inlineMd(line)}</p>`;
      }
    }
    closeList();
    return html;
  }

  async function api(url, options = {}) {
    const res = await fetch(url, {
      headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
      ...options,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data.error || `Request failed (${res.status})`);
    }
    return data;
  }

  function getActivePet() {
    return state.pets.find((p) => p.id === state.activePetId) || state.pets[0] || null;
  }

  function getActivePetBucket() {
    const pet = getActivePet();
    if (!pet) return { messages: [], records: [], reminders: [], habits: [], behaviors: [], handoffs: [] };
    if (!state.petData[String(pet.id)]) {
      state.petData[String(pet.id)] = { messages: [], records: [], reminders: [], habits: [], behaviors: [], handoffs: [] };
    }
    return state.petData[String(pet.id)];
  }

  function getBreedObj(species, breedId) {
    const sp = state.catalog[species];
    if (!sp) return { name: breedId, energy: 'Moderate', grooming: 'Standard', size: 'Standard', watchouts: '' };
    return sp.breeds.find((b) => b.id === breedId) || { name: breedId, energy: 'Moderate', grooming: 'Standard', size: 'Standard', watchouts: '' };
  }

  function switchMainTab(tabName) {
    state.activeTab = tabName;
    $$('.nav-item').forEach((b) => b.classList.toggle('active', b.dataset.tab === tabName));
    $$('.tab-view').forEach((v) => v.classList.toggle('active', v.id === `tab-${tabName}`));
    if (tabName !== 'profiles') {
      const active = getActivePet();
      if (active) window.Pet3DEngine?.setPet(active.species, active.breed);
    }
    if (state.dirtyTabs[tabName]) {
      renderTab(tabName);
    }
    requestAnimationFrame(() => window.Pet3DEngine?.updateFraming());
  }

  function switchSubTab(barSel, tabViewSel, subtabId) {
    $$(`${barSel} .subtab-btn`).forEach((b) => b.classList.toggle('active', b.dataset.subtab === subtabId));
    $$(`${tabViewSel} .subtab-panel`).forEach((p) => { p.style.display = p.id === subtabId ? 'block' : 'none'; });
    if (subtabId === 'w-nutrition') {
      const pet = getActivePet();
      if (pet && state._nutritionLoadedForPet !== pet.id) {
        loadNutritionForActivePet(pet);
      }
    } else if (subtabId === 'p-gallery' && state._galleryNeedsRender) {
      renderBreedExplorer();
    }
  }

  // ---------- Bootstrap, Offline Mirror & Global Render ----------
  function saveOfflineSnapshot(data) {
    try {
      const compact = {
        ...data,
        saved_at: new Date().toISOString(),
      };
      localStorage.setItem('furry_friend_offline_snapshot', JSON.stringify(compact));
    } catch (_) {
      try {
        // Fallback: strip large base64 attachments if localStorage quota is tight
        const slimPetData = {};
        for (const [pid, b] of Object.entries(data.pet_data || {})) {
          slimPetData[pid] = {
            ...b,
            messages: (b.messages || []).map((m) => ({ ...m, image_preview: '' })),
            records: (b.records || []).map((r) => ({ ...r, attachment_data: '' })),
          };
        }
        localStorage.setItem('furry_friend_offline_snapshot', JSON.stringify({ ...data, pet_data: slimPetData, saved_at: new Date().toISOString() }));
      } catch (__) {}
    }
  }

  function applyBootstrapData(data, preservePetId = true) {
    state.catalog = data.species_catalog;
    state.vaccineTemplates = data.vaccine_templates;
    state.trainingPlans = data.training_plans;
    state.postVisitProtocols = data.post_visit_protocols;
    state.knowledgeBase = data.knowledge_base;
    state.toxicSubstances = data.toxic_substances || [];
    state.emergencyDirectory = data.emergency_directory;
    state.consent = data.consent || { accepted: false, version: '2026-v1', accepted_at: '' };
    state.user = data.user || null;
    state.bootId = data.boot_id || '';
    state.dbEphemeralHint = Boolean(data.db_ephemeral_hint);
    state.pets = data.pets || [];
    state.petData = data.pet_data || {};
    state.settings = data.settings || {};
    state.networkUrls = data.network_urls || [];
    state.imageEngine = data.image_engine || '';

    if (!preservePetId || !state.pets.some((p) => p.id === state.activePetId)) {
      state.activePetId = state.pets[0]?.id || null;
    }
    enforceConsentGate();
    renderAll();
  }

  async function loadBootstrap(preservePetId = true) {
    const data = await api('/api/bootstrap');
    saveOfflineSnapshot(data);
    applyBootstrapData(data, preservePetId);
  }

  function enforceConsentGate() {
    const modal = $('#consentModal');
    if (!modal) return;
    if (state.consent && state.consent.accepted) {
      modal.classList.remove('open');
    } else {
      modal.classList.add('open');
    }
  }

  function renderAuthStatus() {
    const lbl = $('#authStatusLabel');
    const outBox = $('#authLoggedOutBox');
    const inBox = $('#authLoggedInBox');
    if (state.user) {
      if (lbl) lbl.textContent = `Sync: ${state.user.display_name}`;
      if (outBox) outBox.style.display = 'none';
      if (inBox) inBox.style.display = 'block';
      const prof = $('#authProfileSummary');
      if (prof) {
        prof.innerHTML = `
          <div><strong>${escapeHtml(state.user.display_name)}</strong> (${escapeHtml(state.user.email)})</div>
          <div>Household: <strong>${escapeHtml(state.user.household_name)}</strong></div>
        `;
      }
      const codeEl = $('#householdInviteCode');
      if (codeEl) codeEl.textContent = state.user.invite_code || '—';
      const memEl = $('#householdMembersList');
      if (memEl) {
        const members = state.user.members || [];
        memEl.innerHTML = `<strong>Members (${members.length}):</strong> ${members.map((m) => escapeHtml(m.display_name)).join(', ')}`;
      }
      const mirrorEl = $('#syncMirrorStatus');
      if (mirrorEl) {
        let mirrorNote = 'No local mirror saved yet.';
        try {
          const raw = localStorage.getItem('furry_friend_vault_mirror');
          if (raw) {
            const parsed = JSON.parse(raw);
            mirrorNote = `Last browser mirror: ${(parsed.exported_at || '').slice(0, 19).replace('T', ' ')} (${parsed.pets?.length || 0} pets).`;
          }
        } catch (_) {}
        mirrorEl.textContent = state.dbEphemeralHint
          ? `${mirrorNote} (Render free tier resets disk on sleep — save a browser mirror or encrypted backup!)`
          : mirrorNote;
      }
    } else {
      if (lbl) lbl.textContent = 'Account / Sync';
      if (outBox) outBox.style.display = 'block';
      if (inBox) inBox.style.display = 'none';
    }
  }

  function renderDashboardStrip() {
    const strip = $('#dashboardHomeStrip');
    if (!strip) return;
    const pet = getActivePet();
    if (!pet) {
      $('#dashNextDueTitle').textContent = 'No pet selected';
      $('#dashNextDueMeta').textContent = 'Create a pet profile first';
      $('#dashWeightVal').textContent = '—';
      $('#dashWeightSpark').innerHTML = '';
      $('#dashWeightSub').textContent = 'Weight history';
      $('#dashHabitTitle').textContent = '—';
      $('#dashHabitSub').textContent = 'Daily logs';
      return;
    }
    const bucket = getActivePetBucket();
    const todayIso = new Date().toISOString().slice(0, 10);

    // 1. Next Vaccine / Med Due
    const activeRems = (bucket.reminders || [])
      .filter((r) => r.status === 'active' && r.next_due)
      .slice()
      .sort((a, b) => String(a.next_due).localeCompare(String(b.next_due)));
    if (activeRems.length) {
      const nextR = activeRems[0];
      const isOverdue = nextR.next_due < todayIso;
      const isToday = nextR.next_due === todayIso;
      $('#dashNextDueTitle').textContent = nextR.title;
      $('#dashNextDueMeta').textContent = isOverdue
        ? `Overdue (${nextR.next_due})`
        : (isToday ? 'Due today' : `Due ${nextR.next_due}`);
      $('#dashNextDueMeta').style.color = isOverdue ? '#a65e2e' : 'var(--ink-muted)';
    } else {
      $('#dashNextDueTitle').textContent = 'None scheduled';
      $('#dashNextDueMeta').textContent = 'Tap to add vaccine or med';
      $('#dashNextDueMeta').style.color = 'var(--ink-muted)';
    }

    // 2. Weight Sparkline
    const wtPts = (bucket.records || [])
      .filter((r) => r.weight_kg && Number(r.weight_kg) > 0)
      .slice()
      .reverse()
      .map((r) => Number(r.weight_kg));
    if (!wtPts.length && pet.weight_kg) wtPts.push(Number(pet.weight_kg));
    $('#dashWeightVal').textContent = `${pet.weight_kg} kg`;
    if (wtPts.length >= 2) {
      const diff = Number((wtPts[wtPts.length - 1] - wtPts[wtPts.length - 2]).toFixed(2));
      $('#dashWeightSub').textContent = `${diff >= 0 ? '+' : ''}${diff} kg vs prior check`;
      const sw = 84, sh = 24, pad = 3;
      const minV = Math.min(...wtPts);
      const maxV = Math.max(...wtPts);
      const span = Math.max(0.05, maxV - minV);
      const pts = wtPts.map((v, i) => {
        const x = pad + (i / (wtPts.length - 1)) * (sw - pad * 2);
        const y = sh - pad - ((v - minV) / span) * (sh - pad * 2);
        return `${x.toFixed(1)},${y.toFixed(1)}`;
      }).join(' ');
      $('#dashWeightSpark').innerHTML = `
        <svg width="${sw}" height="${sh}" viewBox="0 0 ${sw} ${sh}" aria-hidden="true">
          <polyline fill="none" stroke="var(--accent)" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" points="${pts}"/>
        </svg>`;
    } else {
      $('#dashWeightSub').textContent = 'Baseline • tap to log check';
      $('#dashWeightSpark').innerHTML = `
        <svg width="68" height="22" viewBox="0 0 68 22" aria-hidden="true">
          <line x1="4" y1="12" x2="64" y2="12" stroke="var(--accent)" stroke-width="2" stroke-dasharray="4 3" stroke-linecap="round"/>
          <circle cx="34" cy="12" r="3" fill="var(--leaf-3)"/>
        </svg>`;
    }

    // 3. Today's Habit Log Summary
    const todayHabits = (bucket.habits || []).filter((h) => (h.logged_at || '').slice(0, 10) === todayIso);
    if (todayHabits.length) {
      const latest = todayHabits[0];
      $('#dashHabitTitle').textContent = `${todayHabits.length} ${todayHabits.length === 1 ? 'log' : 'logs'} today`;
      $('#dashHabitSub').textContent = `${latest.mood} • ${latest.appetite_score}`;
    } else if ((bucket.habits || []).length) {
      const last = bucket.habits[0];
      $('#dashHabitTitle').textContent = 'No log today';
      $('#dashHabitSub').textContent = `Last: ${(last.logged_at || '').slice(0, 10)} (${last.mood})`;
    } else {
      $('#dashHabitTitle').textContent = 'No log today';
      $('#dashHabitSub').textContent = 'Tap to log meals, mood & stool';
    }
  }

  function renderTab(tabName) {
    if (tabName === 'chat') renderChat();
    else if (tabName === 'profiles') renderProfilesTab();
    else if (tabName === 'wellness') renderWellnessTab();
    else if (tabName === 'behavior') renderBehaviorTab();
    else if (tabName === 'safety') renderSafetyTab();
    state.dirtyTabs[tabName] = false;
  }

  function renderAll() {
    renderAuthStatus();
    renderSidebarPets();
    renderTopbar();
    renderDashboardStrip();
    renderLlmStatus();
    state.dirtyTabs = { chat: true, profiles: true, wellness: true, behavior: true, safety: true };
    state._nutritionLoadedForPet = null;
    state._galleryNeedsRender = true;
    renderTab(state.activeTab || 'chat');
  }

  // ---------- Top Dock & Active Pet Hero ----------
  function renderSidebarPets() {
    const list = $('#sidebarPetList');
    const mobileSel = $('#mobilePetSelect');
    if (!state.pets.length) {
      list.innerHTML = `<div style="font-size:0.78rem; color:var(--ink-muted); padding:4px 8px;">No pets yet</div>`;
      if (mobileSel) mobileSel.innerHTML = `<option value="">No pets</option>`;
      return;
    }
    if (mobileSel) {
      mobileSel.innerHTML = state.pets
        .map((p) => `<option value="${p.id}" ${p.id === state.activePetId ? 'selected' : ''}>${escapeHtml(p.name)}</option>`)
        .join('');
    }
    list.innerHTML = state.pets.map((p) => {
      const spLabel = state.catalog[p.species]?.label || p.species;
      const br = getBreedObj(p.species, p.breed);
      return `
        <button class="pet-pill ${p.id === state.activePetId ? 'active' : ''}" data-pet-id="${p.id}">
          ${PetIcons.render(p.species, p.breed, 34)}
          <div class="pet-pill-meta">
            <div class="pet-pill-name">${escapeHtml(p.name)}</div>
            <div class="pet-pill-sub">${escapeHtml(br.name)} • ${escapeHtml(spLabel)}</div>
          </div>
        </button>
      `;
    }).join('');
  }

  function computePetHealthStatus(pet, bucket) {
    if (!pet) return { cls: 'health-good', label: 'Good', title: 'No active pet selected', mode: 'wellness' };
    const msgs = bucket?.messages || [];
    const recentUrgent = msgs.slice(-4).find((m) => m.role === 'assistant' && m.urgency === 'Now');
    if (recentUrgent) {
      return { cls: 'health-vet', label: 'See Vet', title: 'Recent urgent (NOW) triage flag logged', mode: 'triage' };
    }
    const todayIso = new Date().toISOString().slice(0, 10);
    const overdue = (bucket?.reminders || []).some((r) => r.status === 'active' && r.next_due && r.next_due < todayIso);
    const recentSoon = msgs.slice(-4).find((m) => m.role === 'assistant' && m.urgency === 'Soon');
    const latestHabit = (bucket?.habits || [])[0];
    const habitWarn = latestHabit && (
      /refused/i.test(latestHabit.appetite_score || '') ||
      /diarrhea/i.test(latestHabit.stool_quality || '') ||
      /pain|irritable/i.test(latestHabit.mood || '')
    );
    if (overdue || recentSoon || habitWarn || (pet.conditions || '').trim()) {
      const reason = overdue ? 'Overdue vaccine/med reminder' : (recentSoon ? 'Recent Soon triage item' : (habitWarn ? 'Recent symptom/habit alert' : 'Managed condition on file'));
      return { cls: 'health-watch', label: 'Watch', title: reason, mode: 'wellness' };
    }
    return { cls: 'health-good', label: 'Good', title: 'Baseline vitals & schedule on track', mode: 'wellness' };
  }

  function renderTopbar() {
    const pet = getActivePet();
    const healthChip = $('#topbarHealthChip');
    const healthTxt = $('#topbarHealthText');
    if (!pet) {
      applyPetPalette('dog');
      window.Pet3DEngine?.setPet('dog', 'golden_retriever');
      $('#topbarPetIcon').innerHTML = PetIcons.render('dog', 'golden_retriever', 52);
      $('#topbarPetName').textContent = 'Create Your First Pet';
      $('#topbarPetBadge').textContent = 'No Pet Selected';
      $('#topbarPetMeta').innerHTML = `<span class="meta-chip">Open Pets &amp; Breeds to create a profile</span>`;
      if (healthChip) healthChip.style.display = 'none';
      return;
    }
    applyPetPalette(pet.species);
    window.Pet3DEngine?.setPet(pet.species, pet.breed);
    const bucket = getActivePetBucket();
    const hs = computePetHealthStatus(pet, bucket);
    if (healthChip && healthTxt) {
      healthChip.style.display = 'inline-flex';
      healthChip.className = `health-status-chip ${hs.cls}`;
      healthChip.title = hs.title;
      healthChip.dataset.mode = hs.mode;
      healthTxt.textContent = hs.label;
    }
    window.Pet3DEngine?.setMood(hs.mode);
    const spLabel = state.catalog[pet.species]?.label || pet.species;
    const br = getBreedObj(pet.species, pet.breed);
    $('#topbarPetIcon').innerHTML = PetIcons.render(pet.species, pet.breed, 54);
    $('#topbarPetName').textContent = pet.name;
    $('#topbarPetBadge').textContent = `${spLabel} • ${br.name}`;
    $('#topbarPetMeta').innerHTML = `
      <span class="meta-chip">${ICO.cake} ${pet.age_years} yrs (${escapeHtml(pet.age_stage)})</span>
      <span class="meta-chip">${ICO.scale} ${pet.weight_kg} kg</span>
      <span class="meta-chip">${ICO.alert} Allergies: ${escapeHtml(pet.allergies || 'None')}</span>
      <span class="meta-chip">${ICO.pill} Meds: ${escapeHtml(pet.medications || 'None')}</span>
    `;
  }

  function renderLlmStatus() {
    const prov = state.settings.llm_provider || 'internet_ai';
    const labels = {
      internet_ai: 'LLM: Active AI',
      builtin: 'LLM: Built-in Engine',
      gemini: `LLM: Gemini (${state.settings.llm_model || 'gemini-2.5-flash'})`,
      openai: `LLM: OpenAI (${state.settings.llm_model || 'gpt-4o-mini'})`,
      anthropic: `LLM: Claude (${state.settings.llm_model || 'claude-3-5-sonnet'})`,
      ollama: `LLM: Ollama (${state.settings.llm_model || 'llama3.2'})`,
      openai_compatible: `LLM: Custom (${state.settings.llm_model || 'custom-llm'})`,
    };
    $('#llmStatusLabel').textContent = labels[prov] || labels.internet_ai;
    $('#llmProvider').value = prov;
    $('#llmModel').value = state.settings.llm_model || '';
    $('#llmOllamaUrl').value = state.settings.ollama_url || 'http://localhost:11434/api/chat';
    const webChk = $('#llmInternetSearch');
    if (webChk) webChk.checked = state.settings.internet_search_enabled !== 'false';

    const webBadge = $('#webGroundedBadge');
    if (webBadge) {
      webBadge.innerHTML = prov === 'builtin' ? `${ICO.book} Offline Engine` : `${ICO.spark} Active AI`;
      webBadge.className = `tag ${prov === 'builtin' ? 'tag-amber' : 'tag-mint'}`;
    }

    const legacyRow = $('#legacyDbKeyRow');
    if (legacyRow) legacyRow.style.display = state.settings.has_legacy_db_key ? 'block' : 'none';

    const keyGroup = $('#llmKeyFieldGroup');
    if (keyGroup) keyGroup.style.display = state.settings.client_key_input_enabled ? 'block' : 'none';

    const statusDetail = $('#serverKeyStatusDetail');
    if (statusDetail) {
      const envProvs = state.settings.configured_env_providers || [];
      if (envProvs.length) {
        statusDetail.innerHTML = `Server environment keys active: <strong>${escapeHtml(envProvs.join(', '))}</strong>. Keys stay strictly on the server and are never sent to the browser.`;
      } else {
        statusDetail.innerHTML = `No server environment API keys detected yet. Set <code>GEMINI_API_KEY</code>, <code>GROQ_API_KEY</code>, <code>OPENAI_API_KEY</code>, or <code>ANTHROPIC_API_KEY</code> in your server environment (or Render dashboard).`;
      }
      if (state.settings.has_legacy_db_key && !state.settings.client_key_input_enabled) {
        statusDetail.innerHTML += `<div style="margin-top:4px; color:#be123c;">A legacy key was previously stored in SQLite (currently ignored by server policy). You can purge it below.</div>`;
      }
    }

    const keyHint = $('#llmKeyHint');
    if (keyHint) {
      keyHint.textContent = state.settings.llm_api_key_masked
        ? `Active key: ${state.settings.llm_api_key_masked}`
        : 'Set server env vars or save a local dev key.';
    }

    const lanBox = $('#lanUrlsBox');
    if (lanBox) {
      lanBox.innerHTML = state.networkUrls.length
        ? state.networkUrls.map((u) => `<div><code>${escapeHtml(u)}</code></div>`).join('') +
          `<div style="margin-top:4px; font-size:0.74rem; color:var(--ink-muted);">Image Analyzer: ${escapeHtml(state.imageEngine || 'Built-in')}</div>`
        : '<code>http://127.0.0.1:8080</code>';
    }
  }

  // ---------- Chat & Triage ----------
  function splitReplySummary(md) {
    const blocks = String(md || '').trim().split(/\n\n+/);
    if (blocks.length <= 1 && (md || '').length <= 340) {
      return { main: md || '', extra: '' };
    }
    if (blocks.length >= 2) {
      const firstLines = blocks[1].split('\n');
      if (blocks.length === 2 && firstLines.length <= 2 && (md || '').length <= 360) {
        return { main: md || '', extra: '' };
      }
      if (blocks.length === 2 && firstLines.length > 2) {
        return {
          main: `${blocks[0]}\n\n${firstLines.slice(0, 2).join('\n')}`,
          extra: firstLines.slice(2).join('\n'),
        };
      }
      return {
        main: `${blocks[0]}\n\n${blocks[1]}`,
        extra: blocks.slice(2).join('\n\n'),
      };
    }
    return { main: md || '', extra: '' };
  }

  function renderChat(streamLast = false) {
    const pet = getActivePet();
    const bucket = getActivePetBucket();
    const box = $('#chatMessages');
    const ctxCard = $('#chatPetContextCard');
    const personalizeOn = state.settings.privacy_personalization !== 'false';

    $('#memoryStateTag').textContent = personalizeOn ? 'Personalized' : 'Paused';
    $('#memoryStateTag').className = `tag ${personalizeOn ? 'tag-mint' : 'tag-amber'}`;

    if (pet) {
      const chips = [];
      const foodLow = (pet.food || '').toLowerCase();
      const isHerb = pet.species === 'rabbit' || ['guinea_pig', 'chinchilla'].includes(pet.breed);
      const dietMismatch = foodLow && (
        (isHerb && /(dog|cat|meat|chicken|kibble|fish)/.test(foodLow)) ||
        (pet.species === 'cat' && /dog food|dog kibble/.test(foodLow)) ||
        (pet.species === 'dog' && /cat food|cat kibble/.test(foodLow)) ||
        (pet.species === 'fish' && /(dog|cat|bread|milk)/.test(foodLow))
      );
      if (pet.allergies) chips.push(`<span class="tag tag-rose" title="Allergies">Allergy: ${escapeHtml(pet.allergies)}</span>`);
      if (pet.conditions) chips.push(`<span class="tag tag-amber" title="Conditions">${escapeHtml(pet.conditions)}</span>`);
      if (pet.medications) chips.push(`<span class="tag" title="Active Medications">Meds: ${escapeHtml(pet.medications)}</span>`);
      if (pet.food) {
        chips.push(dietMismatch
          ? `<span class="tag tag-rose" title="Diet mismatch detected for ${escapeHtml(pet.species)}">${ICO.alert} Diet Alert: ${escapeHtml(pet.food)}</span>`
          : `<span class="tag" title="Diet">${escapeHtml(pet.food)}</span>`);
      }
      if (!chips.length) chips.push(`<span class="tag tag-mint">Healthy baseline</span>`);
      ctxCard.innerHTML = chips.join('');

      const spPrompts = {
        rabbit: [
          ['Safe hay & greens', `What is the right daily diet and hay portion for ${pet.name}?`],
          ['Poop / GI check', `${pet.name} hasn't eaten hay or pooped much today. What should I check?`],
          ['Safe treats', `Which veggies and fruits can ${pet.name} safely eat as treats?`],
          ['Ear & head check', `${pet.name} is shaking their head or scratching ears. Is it serious?`],
          ['Wellness summary', `Give me a quick care summary for ${pet.name}`],
        ],
        fish: [
          ['Water parameters', `What water temperature and ammonia levels should ${pet.name} have?`],
          ['Feeding amount', `How much and how often should I feed ${pet.name}?`],
          ['Swimming / fins', `${pet.name} looks lethargic or has frayed fins. What should I check?`],
          ['Tank summary', `Give me a quick care summary for ${pet.name}`],
        ],
        bird: [
          ['Pellets & veggies', `What is the healthiest daily diet for ${pet.name}?`],
          ['Toxic foods check', `Which household foods and fumes are dangerous for ${pet.name}?`],
          ['Feathers & breathing', `${pet.name} seems fluffed up and sleepy. What should I check?`],
          ['Biting / behavior', `How do I calmly train and enrich ${pet.name}?`],
        ],
        reptile: [
          ['Heat & UVB check', `What basking temperature and UVB setup does ${pet.name} need?`],
          ['Safe diet & calcium', `What should ${pet.name} eat and how often?`],
          ['Shedding / appetite', `${pet.name} isn't eating well lately. What should I check?`],
          ['Habitat summary', `Give me a quick care summary for ${pet.name}`],
        ],
      };
      const defaultChips = [
        ['Not eating', `${pet.name} hasn't eaten breakfast today and seems sleepy. What should I check?`],
        ['Diet & portion', `What is the right daily food portion and safe treats for ${pet.name}?`],
        ['Ear itch', `${pet.name} is scratching their ears and shaking their head.`],
        ['Post-vaccine', `How should I care for ${pet.name} for 48 hours after vaccinations?`],
        ['Pain vs behavior', `Is sudden biting or hiding a sign of pain or normal behavior for ${pet.name}?`],
      ];
      const qpBox = $('#quickPrompts');
      if (qpBox) {
        const activeSet = spPrompts[pet.species] || defaultChips;
        qpBox.innerHTML = activeSet.map(([lbl, pr]) =>
          `<button class="quick-chip" data-prompt="${escapeHtml(pr)}">${ICO.spark}<span>${escapeHtml(lbl)}</span></button>`
        ).join('');
        qpBox.querySelectorAll('.quick-chip').forEach((c) => c.addEventListener('click', () => sendChatMessage(c.dataset.prompt)));
      }
    }

    if (!bucket.messages.length) {
      box.innerHTML = `
        <div class="chat-empty-state">
          ${pet ? PetIcons.render(pet.species, pet.breed, 60) : ''}
          <div style="font-weight:700; color:var(--ink-primary); font-size:0.98rem;">
            Ready to help care for ${escapeHtml(pet?.name || 'your pet')}
          </div>
          <div style="font-size:0.84rem; max-width:440px;">
            Ask about symptoms, portions, medications, behavior, or attach a photo for instant quality and color pre-screening.
          </div>
        </div>`;
      return;
    }

    box.innerHTML = bucket.messages.map((m, idx) => {
      const isUser = m.role === 'user';
      const urgIcon = m.urgency === 'Now' ? ICO.alert : (m.urgency === 'Soon' ? ICO.clock : ICO.eye);
      const urgencyHtml = !isUser && m.urgency
        ? `<span class="urgency-pill urgency-${escapeHtml(m.urgency)}">${urgIcon} ${escapeHtml(m.urgency)}</span>`
        : '';
      const srcList = !isUser && Array.isArray(m.sources) ? m.sources : [];
      const redFlagsList = !isUser && Array.isArray(m.red_flags) ? m.red_flags : [];
      const hasReasoning = !isUser && (m.urgency || m.urgency_reason || srcList.length || redFlagsList.length);
      const whyBtnHtml = !isUser && m.urgency
        ? `<button type="button" class="source-badge why-urgency-btn" data-why-idx="${idx}" aria-expanded="false" title="View reasoning and sources for this urgency">${ICO.eye} Why this urgency?</button>`
        : '';
      const sourcesHtml = srcList.length
        ? `<button type="button" class="source-badge source-toggle-btn" data-why-idx="${idx}" title="${escapeHtml(srcList.map((s) => `${s.source_type}: ${s.source_title}`).join('\n'))}">${ICO.book} ${srcList.length} Vet ${srcList.length === 1 ? 'Guide' : 'Guides'}</button>`
        : '';
      const speakHtml = !isUser && ('speechSynthesis' in window)
        ? `<button type="button" class="source-badge speak-btn" data-speak-idx="${idx}" title="Read answer aloud">${ICO.volume} Listen</button>`
        : '';
      const hasSavedKey = Boolean(state.settings.llm_api_key_masked);
      const imgHtml = m.image_preview
        ? `<div style="margin-bottom:8px;"><img src="${m.image_preview}" alt="Uploaded check" loading="lazy" decoding="async" style="max-width:210px; border-radius:12px; border:1.5px solid rgba(255,255,255,0.85);" /><div style="font-size:0.72rem; opacity:0.85; margin-top:2px;">Area: ${escapeHtml(m.body_area || 'general')}</div></div>`
        : '';
      const brName = pet ? getBreedObj(pet.species, pet.breed).name : '';
      const personaHtml = !isUser && pet
        ? `<div class="personalization-chip">${personalizeOn ? `Based on ${escapeHtml(pet.name)} • ${pet.age_years}y ${escapeHtml(brName)} (${pet.weight_kg} kg)` : 'General guidance (history paused)'}</div>`
        : '';
      const isEmergencyMsg = !isUser && (m.urgency === 'Now' || redFlagsList.length > 0);
      const erCardHtml = isEmergencyMsg
        ? `<div class="er-inline-card" role="alert">
            <div class="er-inline-title">${ICO.alert} Immediate 24-Hour Emergency Escalation</div>
            <div class="er-inline-actions">
              <a class="btn-danger btn-sm" href="tel:8884264435">Call ASPCA Poison: (888) 426-4435</a>
              <button type="button" class="btn-glass btn-sm" data-er-locate-inline="1">Locate Nearby 24h ER</button>
            </div>
          </div>`
        : '';
      const engineBadgeHtml = !isUser && m.engine_used
        ? (m.engine_used === 'Online LLM'
          ? `<span class="source-badge" title="Answered by active online AI model">${ICO.spark} Online LLM</span>`
          : `<span class="source-badge engine-badge-offline" title="Answered by built-in offline clinical engine">${ICO.bolt} Offline Clinical Engine</span>`)
        : '';
      const saveLogHtml = !isUser && m.urgency
        ? `<button type="button" class="source-badge speak-btn" data-save-log-idx="${idx}" title="Save summary to Daily Habit Log">+ Save to Log</button>`
        : '';
      const sendVetHtml = !isUser && m.urgency
        ? `<button type="button" class="source-badge speak-btn" data-send-vet-idx="${idx}" title="Send this summary to Human Vet Handoff">Send to Vet</button>`
        : '';
      const fbHtml = !isUser && m.id
        ? `<div class="feedback-group" role="group" aria-label="Was this helpful?">
            <span class="feedback-label">Helpful?</span>
            <button type="button" class="feedback-btn ${m.feedback === 'up' ? 'active-up' : ''}" data-fb-idx="${idx}" data-fb-val="up" aria-pressed="${m.feedback === 'up'}" title="Helpful answer">${ICO.thumbUp}<span>Yes</span></button>
            <button type="button" class="feedback-btn ${m.feedback === 'down' ? 'active-down' : ''}" data-fb-idx="${idx}" data-fb-val="down" aria-pressed="${m.feedback === 'down'}" title="Needs improvement">${ICO.thumbDown}<span>No</span></button>
          </div>`
        : '';

      const enrichedSources = srcList.map((s) => {
        if (s.summary && s.url) return s;
        const kbMatch = state.knowledgeBase.find((k) => k.source_title === s.source_title);
        return {
          ...s,
          summary: s.summary || (kbMatch ? kbMatch.summary : ''),
          url: s.url || '',
        };
      });
      const fallbackReason = m.urgency_reason || (
        m.urgency === 'Now'
          ? 'Classified as NOW due to urgent red-flag signs requiring immediate 24-hour veterinary care.'
          : (m.urgency === 'Soon'
            ? 'Classified as Soon (within 24–48h) based on reported symptoms that merit timely vet review.'
            : 'Classified as Monitor because no acute red-flag warning signs were detected.')
      );
      const drawerHtml = hasReasoning
        ? `<div class="why-urgency-drawer" id="whyDrawer-${idx}" hidden>
            <div class="why-urgency-title">Why this urgency (${escapeHtml(m.urgency || 'Guidance')})?</div>
            <div>${escapeHtml(fallbackReason)}</div>
            ${redFlagsList.length ? `<div style="margin-top:5px;"><strong>Detected Red Flags:</strong> ${escapeHtml(redFlagsList.map((r) => r.category).join(', '))}</div>` : ''}
            ${enrichedSources.length ? enrichedSources.map((s) => `
              <div class="why-source-item">
                <strong>${escapeHtml(s.source_type || 'Source')}:</strong>
                ${s.url ? `<a href="${escapeHtml(s.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(s.source_title || 'Reference')} ↗</a>` : escapeHtml(s.source_title || '')}
                ${s.summary ? `<div style="color:var(--ink-secondary); margin-top:2px;">${escapeHtml(s.summary)}</div>` : ''}
              </div>
            `).join('') : ''}
          </div>`
        : '';

      const parts = !isUser ? splitReplySummary(m.content) : { main: m.content, extra: '' };
      const moreHtml = !isUser && parts.extra
        ? `<div class="msg-more-body" id="moreBody-${idx}" hidden>${formatMarkdown(parts.extra)}</div>
           <button type="button" class="more-details-btn" data-more-idx="${idx}" aria-expanded="false">More details ▾</button>`
        : '';
      const isLastMsg = idx === bucket.messages.length - 1;
      const followUps = !isUser && isLastMsg && Array.isArray(m.follow_ups) ? m.follow_ups : [];
      const followUpsHtml = followUps.length
        ? `<div class="followup-chips-row">${followUps.map((fq) => `<button type="button" class="followup-chip" data-followup="${escapeHtml(fq)}">${escapeHtml(fq)}</button>`).join('')}</div>`
        : '';
      const disclaimerHtml = !isUser
        ? `<div class="msg-disclaimer-note">Educational triage guide only — cannot diagnose or prescribe.</div>`
        : '';

      return `
        <div class="msg-row ${isUser ? 'user' : 'assistant'}">
          ${!isUser && pet ? PetIcons.render(pet.species, pet.breed, 36) : ''}
          <div class="msg-bubble">
            ${personaHtml}
            ${erCardHtml}
            ${imgHtml}
            <div class="msg-primary-body" data-msg-body="${idx}">${isUser ? `<p>${escapeHtml(m.content)}</p>` : formatMarkdown(parts.main)}</div>
            ${moreHtml}
            ${(urgencyHtml || whyBtnHtml || engineBadgeHtml || sourcesHtml || saveLogHtml || sendVetHtml || speakHtml || fbHtml) ? `<div class="msg-meta">${urgencyHtml}${whyBtnHtml}${engineBadgeHtml}${sourcesHtml}${saveLogHtml}${sendVetHtml}${speakHtml}${fbHtml}</div>` : ''}
            ${drawerHtml}
            ${followUpsHtml}
            ${disclaimerHtml}
          </div>
        </div>
      `;
    }).join('');

    // Smooth word-by-word reveal on freshly arrived assistant replies
    if (streamLast && bucket.messages.length) {
      const lastIdx = bucket.messages.length - 1;
      const lastMsg = bucket.messages[lastIdx];
      const reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      const bodyEl = box.querySelector(`[data-msg-body="${lastIdx}"]`);
      if (lastMsg && lastMsg.role === 'assistant' && bodyEl && !reduceMotion) {
        const parts = splitReplySummary(lastMsg.content);
        const plainWords = parts.main.replace(/[#*_`>]/g, '').trim().split(/\s+/);
        if (plainWords.length > 3) {
          let wIdx = 0;
          bodyEl.textContent = '';
          clearInterval(renderChat._streamInt);
          renderChat._streamInt = setInterval(() => {
            wIdx = Math.min(plainWords.length, wIdx + 3);
            bodyEl.textContent = plainWords.slice(0, wIdx).join(' ');
            box.scrollTop = box.scrollHeight;
            if (wIdx >= plainWords.length) {
              clearInterval(renderChat._streamInt);
              bodyEl.innerHTML = formatMarkdown(parts.main);
            }
          }, 28);
        }
      }
    }

    box.querySelectorAll('[data-more-idx]').forEach((btn) => btn.addEventListener('click', () => {
      const idx = btn.dataset.moreIdx;
      const extraEl = $(`#moreBody-${idx}`);
      if (!extraEl) return;
      const willOpen = extraEl.hasAttribute('hidden');
      if (willOpen) extraEl.removeAttribute('hidden');
      else extraEl.setAttribute('hidden', '');
      btn.setAttribute('aria-expanded', String(willOpen));
      btn.textContent = willOpen ? 'Less details ▴' : 'More details ▾';
    }));

    box.querySelectorAll('[data-followup]').forEach((btn) => btn.addEventListener('click', () => {
      sendChatMessage(btn.dataset.followup);
    }));

    box.querySelectorAll('[data-er-locate-inline]').forEach((btn) => btn.addEventListener('click', () => {
      triggerEmergencyBanner([{ category: 'Emergency Care Requested' }], 'Locating nearby 24-hour veterinary clinics...');
      findNearbyErClinics({ useGps: true, targetSel: '#bannerErResults', statusSel: '#emergencyBannerDetail' });
    }));

    box.querySelectorAll('[data-save-log-idx]').forEach((btn) => btn.addEventListener('click', async () => {
      const m = bucket.messages[Number(btn.dataset.saveLogIdx)];
      if (!m || !pet) return;
      try {
        await api('/api/habits', {
          method: 'POST',
          body: JSON.stringify({
            pet_id: pet.id,
            category: 'AI Care Check',
            summary: (m.content || '').replace(/[#*_`>]/g, '').slice(0, 180),
            mood: m.urgency === 'Now' ? 'Irritable / Pain Guarding' : 'Calm',
            appetite_score: 'Normal',
            stool_quality: 'Normal',
          }),
        });
        await loadBootstrap();
        showToast(`Saved chat note to ${pet.name}'s habit log`);
      } catch (err) {
        showToast(err.message);
      }
    }));

    box.querySelectorAll('[data-send-vet-idx]').forEach((btn) => btn.addEventListener('click', () => {
      const m = bucket.messages[Number(btn.dataset.sendVetIdx)];
      if (!m) return;
      if ($('#hoUrgency') && m.urgency) $('#hoUrgency').value = m.urgency;
      if ($('#hoReason')) $('#hoReason').value = (m.content || '').replace(/[#*_`>]/g, '').slice(0, 140);
      $('#handoffModal')?.classList.add('open');
    }));

    box.querySelectorAll('[data-why-idx]').forEach((btn) => btn.addEventListener('click', () => {
      const idx = btn.dataset.whyIdx;
      const drawer = $(`#whyDrawer-${idx}`);
      if (!drawer) return;
      const willOpen = drawer.hasAttribute('hidden');
      if (willOpen) drawer.removeAttribute('hidden');
      else drawer.setAttribute('hidden', '');
      box.querySelectorAll(`[data-why-idx="${idx}"]`).forEach((b) => b.setAttribute('aria-expanded', String(willOpen)));
    }));

    box.querySelectorAll('[data-fb-idx]').forEach((btn) => btn.addEventListener('click', async () => {
      const idx = Number(btn.dataset.fbIdx);
      const val = btn.dataset.fbVal;
      const m = bucket.messages[idx];
      if (!m || !m.id) return;
      const nextVal = m.feedback === val ? '' : val;
      try {
        await api(`/api/chat/${m.id}/feedback`, {
          method: 'POST',
          body: JSON.stringify({ feedback: nextVal }),
        });
        m.feedback = nextVal;
        const grp = btn.closest('.feedback-group');
        if (grp) {
          grp.querySelectorAll('[data-fb-idx]').forEach((b) => {
            const bVal = b.dataset.fbVal;
            const active = nextVal === bVal;
            b.classList.toggle('active-up', active && bVal === 'up');
            b.classList.toggle('active-down', active && bVal === 'down');
            b.setAttribute('aria-pressed', String(active));
          });
        }
        if (nextVal === 'up') showToast('Thanks — marked helpful!');
        else if (nextVal === 'down') showToast('Feedback saved — thanks for helping improve answers.');
        else showToast('Feedback cleared');
      } catch (err) {
        showToast(err.message);
      }
    }));

    box.querySelectorAll('[data-speak-idx]').forEach((btn) => btn.addEventListener('click', () => {
      const m = bucket.messages[Number(btn.dataset.speakIdx)];
      if (!m || !('speechSynthesis' in window)) return;
      if (btn.classList.contains('speaking')) {
        window.speechSynthesis.cancel();
        btn.classList.remove('speaking');
        btn.innerHTML = `${ICO.volume} Listen`;
        return;
      }
      window.speechSynthesis.cancel();
      box.querySelectorAll('.speak-btn').forEach((b) => { b.classList.remove('speaking'); b.innerHTML = `${ICO.volume} Listen`; });
      const clean = (m.content || '').replace(/[#>*_`]/g, ' ').replace(/\s+/g, ' ').trim();
      const utt = new SpeechSynthesisUtterance(clean);
      utt.rate = 1.02;
      utt.onend = () => { btn.classList.remove('speaking'); btn.innerHTML = `${ICO.volume} Listen`; };
      utt.onerror = () => { btn.classList.remove('speaking'); btn.innerHTML = `${ICO.volume} Listen`; };
      btn.classList.add('speaking');
      btn.innerHTML = `${ICO.stop} Stop`;
      window.speechSynthesis.speak(utt);
    }));

    box.querySelectorAll('.open-llm-btn').forEach((b) => b.addEventListener('click', () => $('#btnOpenLlmModal')?.click()));
    box.scrollTop = box.scrollHeight;
  }

  function triggerEmergencyBanner(redFlags = [], detailText = '') {
    const banner = $('#emergencyBanner');
    const names = redFlags.map((r) => r.category).join(', ');
    $('#emergencyBannerDetail').textContent = detailText ||
      `Detected urgent warning signs (${names || 'Emergency Triage: NOW'}). Please contact a 24-hour veterinary emergency hospital immediately.`;
    const hotlines = state.emergencyDirectory.hotlines || [];
    $('#emergencyHotlinesInline').innerHTML = hotlines.map((h) => `
      <div class="glass-card" style="padding:7px 12px; font-size:0.78rem;">
        <strong>${escapeHtml(h.name)}:</strong> <span style="color:#be123c; font-weight:700;">${escapeHtml(h.phone)}</span>
      </div>
    `).join('');
    banner.classList.add('visible');
  }

  async function sendChatMessage(overrideText = null) {
    const pet = getActivePet();
    if (!pet) return showToast('Please create a pet profile first.');
    const input = $('#chatInput');
    const text = (overrideText !== null ? overrideText : input.value).trim();
    const imgData = state.pendingImageDataUrl;
    const bodyArea = imgData ? $('#photoBodyArea').value : '';
    if (!text && !imgData) return;

    if (overrideText === null) input.value = '';
    clearPendingPhoto();

    const bucket = getActivePetBucket();
    bucket.messages.push({
      role: 'user',
      content: text || `[Photo Check: ${bodyArea}]`,
      body_area: bodyArea,
      image_preview: imgData,
    });
    renderChat();

    const box = $('#chatMessages');
    const typingEl = document.createElement('div');
    typingEl.className = 'msg-row assistant';
    typingEl.innerHTML = `${PetIcons.render(pet.species, pet.breed, 36)}<div class="msg-bubble"><div class="typing-dots"><span></span><span></span><span></span></div></div>`;
    box.appendChild(typingEl);
    box.scrollTop = box.scrollHeight;

    try {
      const res = await api('/api/chat', {
        method: 'POST',
        body: JSON.stringify({
          pet_id: pet.id,
          message: text,
          body_area: bodyArea,
          image_data_url: imgData,
        }),
      });
      typingEl.remove();
      bucket.messages.push({
        id: res.assistant_message_id || null,
        role: 'assistant',
        content: res.reply,
        urgency: res.urgency,
        urgency_reason: res.urgency_reason || '',
        engine_used: res.engine_used || '',
        sources: res.sources || [],
        red_flags: res.red_flags || [],
        follow_ups: res.follow_ups || [],
        feedback: '',
      });
      renderChat(true);

      if (res.emergency) {
        triggerEmergencyBanner(res.red_flags || []);
      }
    } catch (err) {
      typingEl.remove();
      showToast(err.message);
    }
  }

  function clearPendingPhoto() {
    state.pendingImageDataUrl = '';
    $('#chatPhotoInput').value = '';
    $('#photoPreviewBar').classList.remove('visible');
  }

  function handlePhotoSelect(file) {
    if (!file || !file.type.startsWith('image/')) return;
    const reader = new FileReader();
    reader.onload = (e) => {
      const img = new Image();
      img.onload = () => {
        const maxDim = 1024;
        let { width, height } = img;
        if (width > maxDim || height > maxDim) {
          const scale = maxDim / Math.max(width, height);
          width = Math.round(width * scale);
          height = Math.round(height * scale);
        }
        const canvas = document.createElement('canvas');
        canvas.width = width;
        canvas.height = height;
        canvas.getContext('2d').drawImage(img, 0, 0, width, height);
        state.pendingImageDataUrl = canvas.toDataURL('image/jpeg', 0.88);
        const kbSize = Math.max(1, Math.round((state.pendingImageDataUrl.length * 0.75) / 1024));
        $('#photoPreviewImg').src = state.pendingImageDataUrl;
        const metaEl = $('#photoPreviewMeta');
        if (metaEl) metaEl.textContent = `${width}×${height} • ${kbSize} KB`;
        $('#photoPreviewBar').classList.add('visible');
      };
      img.src = e.target.result;
    };
    reader.readAsDataURL(file);
  }

  // ---------- Tab 2: Pet Profiles & All 60 Breed Icons ----------
  function renderSpeciesGrid(containerSel, selectedSpecies, onSelect) {
    const grid = $(containerSel);
    grid.innerHTML = Object.entries(state.catalog).map(([key, sp]) => `
      <button type="button" class="species-tile ${key === selectedSpecies ? 'selected' : ''}" data-sp="${key}">
        ${PetIcons.render(key, sp.breeds[0]?.id || key, 44)}
        <span class="tile-label">${escapeHtml(sp.label)}</span>
        <span class="tile-sub">${sp.breeds.length} breeds</span>
      </button>
    `).join('');
    grid.querySelectorAll('.species-tile').forEach((btn) => {
      btn.addEventListener('click', () => onSelect(btn.dataset.sp));
    });
  }

  function renderBreedGrid(containerSel, species, selectedBreed, onSelect) {
    const breeds = state.catalog[species]?.breeds || [];
    const grid = $(containerSel);
    grid.innerHTML = breeds.map((b) => `
      <button type="button" class="breed-tile ${b.id === selectedBreed ? 'selected' : ''}" data-br="${b.id}">
        ${PetIcons.render(species, b.id, 46)}
        <span class="tile-label">${escapeHtml(b.name)}</span>
        <span class="tile-sub">${escapeHtml(b.energy)}</span>
      </button>
    `).join('');
    grid.querySelectorAll('.breed-tile').forEach((btn) => {
      btn.addEventListener('click', () => onSelect(btn.dataset.br));
    });
  }

  function renderProfilesTab() {
    const cardsEl = $('#savedPetsCards');
    cardsEl.innerHTML = state.pets.map((p) => {
      const sp = state.catalog[p.species]?.label || p.species;
      const br = getBreedObj(p.species, p.breed);
      const isActive = p.id === state.activePetId;
      return `
        <div class="timeline-item" style="${isActive ? 'border-color:rgba(13,148,136,0.55); background:rgba(255,255,255,0.92);' : ''}">
          <div style="display:flex; gap:12px; align-items:center;">
            ${PetIcons.render(p.species, p.breed, 46)}
            <div>
              <strong>${escapeHtml(p.name)}</strong> <span class="tag">${escapeHtml(sp)} • ${escapeHtml(br.name)}</span>
              <div style="font-size:0.78rem; color:var(--ink-muted); margin-top:2px;">
                ${p.age_years} yrs (${p.age_stage}) • ${p.weight_kg} kg • ${escapeHtml(p.activity_level)} activity
              </div>
            </div>
          </div>
          <div style="display:flex; gap:6px;">
            <button class="btn-soft btn-sm" data-select-pet="${p.id}">${isActive ? 'Active' : 'Select'}</button>
            <button class="btn-glass btn-sm" data-edit-pet="${p.id}">Edit</button>
          </div>
        </div>
      `;
    }).join('');

    cardsEl.querySelectorAll('[data-select-pet]').forEach((b) => b.addEventListener('click', () => {
      state.activePetId = Number(b.dataset.selectPet);
      renderAll();
      showToast(`Active pet: ${getActivePet()?.name}`);
    }));
    cardsEl.querySelectorAll('[data-edit-pet]').forEach((b) => b.addEventListener('click', () => {
      const pet = state.pets.find((x) => x.id === Number(b.dataset.editPet));
      if (pet) populatePetForm(pet);
    }));

    const galOpen = $('#p-gallery')?.style.display === 'block';
    if (galOpen) {
      renderBreedExplorer();
    } else {
      state._galleryNeedsRender = true;
    }

    renderSpeciesGrid('#formSpeciesGrid', state.formSpecies, (sp) => {
      state.formSpecies = sp;
      state.formBreed = state.catalog[sp]?.breeds[0]?.id || '';
      window.Pet3DEngine?.setPet(state.formSpecies, state.formBreed);
      renderProfilesTab();
    });
    renderBreedGrid('#formBreedGrid', state.formSpecies, state.formBreed, (brId) => {
      state.formBreed = brId;
      window.Pet3DEngine?.setPet(state.formSpecies, state.formBreed);
      renderProfilesTab();
    });
    updateWeightSanityHint();
    updateWizardSummaries();
  }

  function renderBreedExplorer() {
    state._galleryNeedsRender = false;
    renderSpeciesGrid('#explorerSpeciesGrid', state.explorerSpecies, (sp) => {
      state.explorerSpecies = sp;
      renderBreedExplorer();
    });
    const exBreeds = state.catalog[state.explorerSpecies]?.breeds || [];
    if (!exBreeds.some((b) => b.id === state._explorerBreed)) {
      state._explorerBreed = exBreeds[0]?.id || '';
    }
    window.Pet3DEngine?.setPet(state.explorerSpecies, state._explorerBreed);
    renderBreedGrid('#explorerBreedGrid', state.explorerSpecies, state._explorerBreed, (brId) => {
      state._explorerBreed = brId;
      renderBreedExplorer();
    });
    const exBr = getBreedObj(state.explorerSpecies, state._explorerBreed);
    $('#explorerBreedDetail').innerHTML = `
      <div style="display:flex; gap:12px; align-items:center;">
        ${PetIcons.render(state.explorerSpecies, state._explorerBreed, 52)}
        <div>
          <strong>${escapeHtml(exBr.name)}</strong> (${escapeHtml(state.catalog[state.explorerSpecies]?.label || '')})<br/>
          <span style="color:var(--ink-secondary);">Size: ${escapeHtml(exBr.size)} • Energy: ${escapeHtml(exBr.energy)} • Grooming: ${escapeHtml(exBr.grooming)}</span><br/>
          <span style="color:var(--ink-muted);">Key Watchouts: ${escapeHtml(exBr.watchouts)}</span>
        </div>
      </div>
    `;
  }

  function updateWizardSummaries() {
    const spLabel = state.catalog[state.formSpecies]?.label || state.formSpecies;
    const br = getBreedObj(state.formSpecies, state.formBreed);
    const s1 = $('#wizStep1Summary');
    if (s1) s1.textContent = `Selected: ${spLabel} • ${br.name}`;
    const s3 = $('#wizStep3Preview');
    if (s3) {
      const nm = ($('#petName')?.value || '').trim() || 'Your pet';
      const age = $('#petAge')?.value || '—';
      const wt = $('#petWeight')?.value || '—';
      const unit = $('#petWeightUnit')?.value || 'kg';
      s3.innerHTML = `<strong>${escapeHtml(nm)}</strong> • ${escapeHtml(spLabel)} (${escapeHtml(br.name)}) • ${escapeHtml(age)} yrs • ${escapeHtml(wt)} ${escapeHtml(unit)}`;
    }
    renderBreedRiskChips(br);
  }

  function getBreedRiskList(breedObj) {
    return String(breedObj?.watchouts || '')
      .split(/,|;/)
      .map((s) => s.trim())
      .filter(Boolean);
  }

  function renderBreedRiskChips(breedObj) {
    const titleEl = $('#wizBreedRiskTitle');
    const box = $('#wizBreedRiskChips');
    if (!box) return;
    const br = breedObj || getBreedObj(state.formSpecies, state.formBreed);
    if (titleEl) titleEl.textContent = `Pre-Filled Breed Health Risks (${br.name})`;
    const risks = getBreedRiskList(br);
    const currentLow = ($('#petConditions')?.value || '').toLowerCase();
    box.innerHTML = risks.length
      ? risks.map((risk) => {
          const isAdded = currentLow.includes(risk.toLowerCase());
          return `<button type="button" class="breed-risk-chip ${isAdded ? 'added' : ''}" data-breed-risk="${escapeHtml(risk)}">${isAdded ? '✓' : '+'} ${escapeHtml(risk)}</button>`;
        }).join('')
      : `<span style="font-size:0.78rem; color:var(--ink-muted);">No specific genetic watchouts listed.</span>`;

    box.querySelectorAll('[data-breed-risk]').forEach((btn) => btn.addEventListener('click', () => {
      const risk = btn.dataset.breedRisk;
      const inp = $('#petConditions');
      if (!inp) return;
      const parts = inp.value.split(',').map((s) => s.trim()).filter(Boolean);
      const existsIdx = parts.findIndex((p) => p.toLowerCase() === risk.toLowerCase());
      if (existsIdx >= 0) parts.splice(existsIdx, 1);
      else parts.push(risk);
      inp.value = parts.join(', ');
      renderBreedRiskChips(br);
    }));
  }

  function setPetWizardStep(step) {
    const next = Math.max(1, Math.min(3, Number(step) || 1));
    state.petWizardStep = next;
    $$('[data-wiz-panel]').forEach((p) => {
      const isMatch = Number(p.dataset.wizPanel) === next;
      p.style.display = isMatch ? 'block' : 'none';
      p.classList.toggle('active', isMatch);
    });
    $$('[data-wiz-goto]').forEach((btn) => {
      const n = Number(btn.dataset.wizGoto);
      btn.classList.toggle('active', n === next);
      btn.classList.toggle('done', n < next);
      btn.setAttribute('aria-selected', String(n === next));
    });
    const fill = $('#petWizardFill');
    if (fill) fill.style.width = `${(next / 3) * 100}%`;
    updateWizardSummaries();
  }

  function updateWeightSanityHint() {
    const hint = $('#petWeightHint');
    if (!hint) return;
    const raw = Number($('#petWeight')?.value || 0);
    const unit = $('#petWeightUnit')?.value || 'kg';
    const kg = unit === 'lbs' ? raw / 2.20462 : raw;
    const bounds = {
      rabbit: [0.7, 7.5], cat: [1.8, 10.5], bird: [0.012, 2.2],
      small_mammal: [0.02, 2.8], fish: [0.001, 2.5], dog: [0.8, 95.0], reptile: [0.01, 35.0],
    };
    const b = bounds[state.formSpecies];
    if (!b || !raw) {
      hint.textContent = '';
      return;
    }
    const [lo, hi] = b;
    if (kg > hi * 1.15 || kg < lo * 0.4) {
      hint.style.color = '#a65e2e';
      hint.textContent = `${kg.toFixed(2)} kg is outside typical ${state.formSpecies} range (${lo}–${hi} kg). Check kg vs lbs.`;
    } else {
      hint.style.color = 'var(--ink-muted)';
      hint.textContent = `≈ ${kg.toFixed(2)} kg (typical: ${lo}–${hi} kg)`;
    }
  }

  function populatePetForm(pet) {
    $('#petIdInput').value = pet ? pet.id : '';
    $('#petFormTitle').textContent = pet ? `Edit ${pet.name}` : 'Create New Pet Profile';
    $('#petFormModeTag').textContent = pet ? 'Editing Existing' : 'New Pet';
    state.formSpecies = pet ? pet.species : 'dog';
    state.formBreed = pet ? pet.breed : state.catalog[state.formSpecies].breeds[0].id;
    $('#petName').value = pet?.name || '';
    $('#petAge').value = pet?.age_years ?? 2.0;
    $('#petStage').value = pet?.age_stage || 'adult';
    if ($('#petWeightUnit')) $('#petWeightUnit').value = 'kg';
    $('#petWeight').value = pet?.weight_kg ?? 10.0;
    $('#petActivity').value = pet?.activity_level || 'Moderate';
    $('#petAllergies').value = pet?.allergies || '';
    $('#petConditions').value = pet?.conditions || '';
    $('#petMedications').value = pet?.medications || '';
    $('#petFood').value = pet?.food || '';
    $('#petLifestyle').value = pet?.lifestyle || '';
    setPetWizardStep(1);
    renderProfilesTab();
  }

  // ---------- Tab 3: Health & Wellness ----------
  async function renderWellnessTab() {
    const pet = getActivePet();
    const bucket = getActivePetBucket();
    if (!pet) return;

    const spLabel = state.catalog[pet.species]?.label || pet.species;
    $('#vaccineSpeciesTag').textContent = `${spLabel} (${pet.age_stage})`;
    const vax = state.vaccineTemplates[pet.species] || [];
    $('#vaccineScheduleList').innerHTML = vax.map((v) => `
      <div class="timeline-item">
        <div>
          <strong>${escapeHtml(v.name)}</strong> <span class="tag">${escapeHtml(v.category)}</span>
          <div style="font-size:0.8rem; color:var(--ink-secondary); margin-top:4px;">Schedule: ${escapeHtml(v.schedule)}</div>
          <div style="font-size:0.75rem; color:var(--ink-muted);">Lifestyle fit: ${escapeHtml(v.lifestyle)}</div>
        </div>
      </div>
    `).join('');

    $('#remindersList').innerHTML = bucket.reminders.length
      ? bucket.reminders.map((r) => `
          <div class="timeline-item">
            <div>
              <strong>${escapeHtml(r.title)}</strong>
              <span class="tag ${r.refills_left <= 1 ? 'tag-rose' : 'tag-mint'}">${r.refills_left} refill(s) left</span>
              <div style="font-size:0.8rem; color:var(--ink-secondary); margin-top:3px;">
                ${escapeHtml(r.dosage)} • ${escapeHtml(r.frequency)} • Next Due: <strong>${escapeHtml(r.next_due)}</strong>
              </div>
              ${r.last_taken ? `<div style="font-size:0.74rem; color:var(--ink-muted);">Last given: ${escapeHtml(r.last_taken)}</div>` : ''}
            </div>
            <div style="display:flex; gap:6px; flex-wrap:wrap;">
              <button class="btn-soft btn-sm" data-rem-taken="${r.id}">${ICO.check} Dose Taken</button>
              <button class="btn-glass btn-sm" data-rem-refill="${r.id}">+ Refill</button>
              <button class="btn-glass btn-sm" data-rem-del="${r.id}" aria-label="Delete reminder">✕</button>
            </div>
          </div>
        `).join('')
      : `<div style="font-size:0.84rem; color:var(--ink-muted);">No active reminders yet.</div>`;

    $$('[data-rem-taken]').forEach((b) => b.addEventListener('click', async () => {
      await api(`/api/reminders/${b.dataset.remTaken}`, { method: 'PUT', body: JSON.stringify({ action: 'taken' }) });
      await loadBootstrap();
      showToast('Dose marked taken & next due date updated');
    }));
    $$('[data-rem-refill]').forEach((b) => b.addEventListener('click', async () => {
      await api(`/api/reminders/${b.dataset.remRefill}`, { method: 'PUT', body: JSON.stringify({ action: 'refill' }) });
      await loadBootstrap();
      showToast('Refill count incremented');
    }));
    $$('[data-rem-del]').forEach((b) => b.addEventListener('click', async () => {
      await api(`/api/reminders/${b.dataset.remDel}`, { method: 'DELETE' });
      await loadBootstrap();
    }));

    renderWeightChart(pet, bucket.records);
    $('#recordsList').innerHTML = bucket.records.length
      ? bucket.records.map((rec) => `
          <div class="timeline-item">
            <div style="min-width:0; flex:1;">
              <strong>${escapeHtml(rec.title)}</strong> <span class="tag">${escapeHtml(rec.record_type)}</span>
              <div style="font-size:0.78rem; color:var(--ink-muted); margin-top:3px;">
                Date: ${escapeHtml(rec.record_date)} ${rec.weight_kg ? `• Weight: ${rec.weight_kg} kg` : ''}
              </div>
              ${rec.notes ? `<div style="font-size:0.82rem; margin-top:4px;">${escapeHtml(rec.notes)}</div>` : ''}
              ${rec.attachment_data && rec.attachment_data.startsWith('data:image')
                ? `<img src="${rec.attachment_data}" alt="Record attachment" loading="lazy" decoding="async" style="margin-top:8px; max-width:160px; border-radius:10px;" />`
                : (rec.attachment_name ? `<div style="font-size:0.75rem; color:var(--accent); margin-top:4px;">${ICO.clip} ${escapeHtml(rec.attachment_name)}</div>` : '')}
            </div>
            <button class="btn-glass btn-sm" data-rec-del="${rec.id}" aria-label="Delete record">✕</button>
          </div>
        `).join('')
      : `<div style="font-size:0.84rem; color:var(--ink-muted);">No records uploaded yet.</div>`;

    $$('[data-rec-del]').forEach((b) => b.addEventListener('click', async () => {
      await api(`/api/records/${b.dataset.recDel}`, { method: 'DELETE' });
      await loadBootstrap();
    }));

    const galBox = $('#photoGalleryBox');
    if (galBox) {
      const photos = [];
      bucket.messages.forEach((m) => {
        if (m.image_preview && m.image_preview.startsWith('data:image')) {
          photos.push({
            src: m.image_preview,
            label: m.body_area ? `Check: ${m.body_area}` : 'Photo Check',
            caption: (m.content || '').slice(0, 60),
            date: (m.created_at || 'Chat').slice(0, 10),
          });
        }
      });
      bucket.records.forEach((rec) => {
        if (rec.attachment_data && rec.attachment_data.startsWith('data:image')) {
          photos.push({
            src: rec.attachment_data,
            label: rec.record_type || 'Record',
            caption: rec.title || 'Health attachment',
            date: rec.record_date || '',
          });
        }
      });
      renderPhotoComparison(photos);
      galBox.innerHTML = photos.length
        ? photos.map((ph) => `
            <div class="photo-gallery-card">
              <img src="${ph.src}" alt="${escapeHtml(ph.label)}" loading="lazy" decoding="async" class="photo-gallery-thumb" />
              <div style="margin-top:6px;">
                <span class="tag tag-mint">${escapeHtml(ph.label)}</span>
                <div style="font-size:0.78rem; font-weight:600; margin-top:4px;">${escapeHtml(ph.caption)}</div>
                <div style="font-size:0.71rem; color:var(--ink-muted);">${escapeHtml(ph.date)}</div>
              </div>
            </div>
          `).join('')
        : `<div style="font-size:0.83rem; color:var(--ink-muted);">No photos saved yet. Upload a photo in AI Care Chat or attach an image above to track healing visually.</div>`;
    }

    if ($('#w-nutrition')?.style.display === 'block') {
      await loadNutritionForActivePet(pet);
    }

    $('#postVisitList').innerHTML = state.postVisitProtocols.map((pv) => `
      <div class="timeline-item" style="flex-direction:column;">
        <div><strong>${escapeHtml(pv.title)}</strong> <span class="tag tag-amber">${escapeHtml(pv.timeline)}</span></div>
        <ul style="margin:6px 0; padding-left:18px; font-size:0.81rem;">
          ${pv.do.map((d) => `<li>${escapeHtml(d)}</li>`).join('')}
        </ul>
        <div style="font-size:0.78rem; color:#be123c;"><strong>Red flags:</strong> ${escapeHtml(pv.watch_for)}</div>
      </div>
    `).join('');

    $('#habitsList').innerHTML = bucket.habits.length
      ? bucket.habits.map((h) => `
          <div class="timeline-item">
            <div>
              <strong>${escapeHtml(h.category)}</strong> <span class="tag">${escapeHtml(h.logged_at)}</span>
              <div style="font-size:0.83rem; margin-top:4px;">${escapeHtml(h.summary)}</div>
              <div style="font-size:0.76rem; color:var(--ink-muted); margin-top:3px;">
                Mood: ${escapeHtml(h.mood)} • Appetite: ${escapeHtml(h.appetite_score)} • Stool: ${escapeHtml(h.stool_quality)}
                ${h.reaction_notes ? `• Reactions: ${escapeHtml(h.reaction_notes)}` : ''}
              </div>
            </div>
            <button class="btn-glass btn-sm" data-hab-del="${h.id}" aria-label="Delete habit">✕</button>
          </div>
        `).join('')
      : `<div style="font-size:0.84rem; color:var(--ink-muted);">No habit logs yet. Log meals, stool, sleep, or reactions to spot patterns.</div>`;

    $$('[data-hab-del]').forEach((b) => b.addEventListener('click', async () => {
      await api(`/api/habits/${b.dataset.habDel}`, { method: 'DELETE' });
      await loadBootstrap();
    }));

    renderExpensesTab(pet, bucket);
  }

  async function loadNutritionForActivePet(pet) {
    const out = $('#nutritionOutput');
    if (!pet || !out) return;
    try {
      const nut = await api('/api/nutrition', { method: 'POST', body: JSON.stringify({ pet_id: pet.id }) });
      state._nutritionLoadedForPet = pet.id;
      out.innerHTML = `
        <div style="display:flex; align-items:center; gap:10px; margin-bottom:10px;">
          ${PetIcons.render(pet.species, pet.breed, 42)}
          <div><strong>${escapeHtml(pet.name)}'s Tailored Nutrition Plan</strong><br/>
          <span style="font-size:0.77rem; color:var(--ink-muted);">${pet.weight_kg} kg • ${pet.age_stage} • ${escapeHtml(pet.activity_level)}</span></div>
        </div>
        <p style="margin:0 0 8px;"><strong>Daily Feeding Target:</strong> ${escapeHtml(nut.summary)}</p>
        <p style="margin:0 0 8px; color:#be123c;"><strong>Toxic / Avoid List:</strong> ${escapeHtml(nut.avoid_toxins)}</p>
        ${nut.condition_notes?.length ? `<p style="margin:0;"><strong>Condition &amp; Allergy Adjustments:</strong> ${escapeHtml(nut.condition_notes.join(' '))}</p>` : ''}
      `;
    } catch (_) {}
  }

  function renderExpensesTab(pet, bucket) {
    const expenses = bucket.expenses || [];
    const ins = bucket.insurance || null;
    const totalSpend = expenses.reduce((acc, x) => acc + Number(x.amount || 0), 0);
    const totalReimb = expenses.reduce((acc, x) => acc + Number(x.reimbursed || 0), 0);
    const netSpend = Math.max(0, totalSpend - totalReimb);

    animateCountUp($('#expTotalSpend'), totalSpend, '$', 2);
    animateCountUp($('#expTotalReimbursed'), totalReimb, '$', 2);
    animateCountUp($('#expNetSpend'), netSpend, '$', 2);
    if ($('#expSpendBar')) $('#expSpendBar').style.width = totalSpend > 0 ? '100%' : '18%';
    if ($('#expReimbBar')) $('#expReimbBar').style.width = totalSpend > 0 ? `${Math.min(100, Math.round((totalReimb / totalSpend) * 100))}%` : '8%';
    if ($('#expNetBar')) $('#expNetBar').style.width = totalSpend > 0 ? `${Math.min(100, Math.round((netSpend / totalSpend) * 100))}%` : '12%';
    if ($('#expPolicyBar')) $('#expPolicyBar').style.width = ins ? `${Math.min(100, Number(ins.coverage_pct || 80))}%` : '0%';
    if ($('#expPolicyBadge')) {
      $('#expPolicyBadge').textContent = ins
        ? `${ins.provider} (${ins.coverage_pct}%)`
        : 'Not configured';
    }
    if ($('#insCoverageTag')) {
      $('#insCoverageTag').textContent = ins ? `${ins.coverage_pct}% • $${ins.annual_deductible} ded.` : 'No Policy';
    }

    if ($('#insProvider')) $('#insProvider').value = ins?.provider || '';
    if ($('#insPolicyNo')) $('#insPolicyNo').value = ins?.policy_number || '';
    if ($('#insPremium')) $('#insPremium').value = ins ? ins.monthly_premium : '45';
    if ($('#insDeductible')) $('#insDeductible').value = ins ? ins.annual_deductible : '250';
    if ($('#insCoverage')) $('#insCoverage').value = ins ? ins.coverage_pct : '80';
    if ($('#insRenewal')) $('#insRenewal').value = ins?.renewal_date || '';
    if ($('#insPhone')) $('#insPhone').value = ins?.emergency_phone || '';
    if ($('#insNotes')) $('#insNotes').value = ins?.notes || '';

    const listEl = $('#expensesList');
    if (!listEl) return;
    listEl.innerHTML = expenses.length
      ? expenses.map((ex) => {
          const statusCls = ex.claim_status === 'Reimbursed' ? 'tag-mint' : (ex.claim_status === 'Claim Submitted' ? 'tag-amber' : '');
          return `
            <div class="timeline-item">
              <div style="min-width:0; flex:1;">
                <strong>${escapeHtml(ex.title)}</strong> <span class="tag">${escapeHtml(ex.category)}</span>
                <span class="tag ${statusCls}">${escapeHtml(ex.claim_status)}</span>
                <div style="font-size:0.79rem; color:var(--ink-secondary); margin-top:4px;">
                  Amount: <strong>$${Number(ex.amount || 0).toFixed(2)}</strong>
                  ${Number(ex.reimbursed || 0) > 0 ? ` • Reimbursed: <strong style="color:#047857;">$${Number(ex.reimbursed).toFixed(2)}</strong>` : ''}
                  • Date: ${escapeHtml(ex.expense_date)}
                </div>
              </div>
              <div style="display:flex; gap:6px; align-items:center;">
                ${ex.claim_status !== 'Reimbursed' && ins ? `<button type="button" class="btn-soft btn-sm" data-exp-reimb="${ex.id}">Mark Claimed</button>` : ''}
                <button type="button" class="btn-glass btn-sm" data-exp-del="${ex.id}" aria-label="Delete expense">✕</button>
              </div>
            </div>
          `;
        }).join('')
      : `<div style="font-size:0.84rem; color:var(--ink-muted);">No care expenses logged yet for ${escapeHtml(pet.name)}.</div>`;

    listEl.querySelectorAll('[data-exp-reimb]').forEach((btn) => btn.addEventListener('click', async () => {
      const ex = expenses.find((x) => x.id === Number(btn.dataset.expReimb));
      if (!ex) return;
      const pct = Number(ins?.coverage_pct || 80) / 100;
      const est = Number((Number(ex.amount || 0) * pct).toFixed(2));
      await api(`/api/expenses/${ex.id}`, {
        method: 'PUT',
        body: JSON.stringify({ claim_status: 'Reimbursed', reimbursed: est }),
      });
      await loadBootstrap();
      showToast(`Marked reimbursed ($${est.toFixed(2)})`);
    }));

    listEl.querySelectorAll('[data-exp-del]').forEach((btn) => btn.addEventListener('click', async () => {
      await api(`/api/expenses/${btn.dataset.expDel}`, { method: 'DELETE' });
      await loadBootstrap();
    }));
  }

  function renderPhotoComparison(photos) {
    const cmpBox = $('#photoCompareBox');
    if (!cmpBox) return;
    if (!photos || photos.length < 2) {
      cmpBox.innerHTML = photos && photos.length === 1
        ? `<div class="form-section-box" style="font-size:0.81rem; color:var(--ink-muted); margin-bottom:12px;">Upload 1 more photo (in AI Care Chat or Records) to unlock the interactive Before / After wound &amp; skin comparison slider.</div>`
        : '';
      return;
    }

    const sorted = photos.slice().sort((a, b) => String(a.date || '').localeCompare(String(b.date || '')));
    let beforeIdx = 0;
    let afterIdx = sorted.length - 1;

    const optionHtml = (selectedIdx) => sorted.map((p, i) =>
      `<option value="${i}" ${i === selectedIdx ? 'selected' : ''}>${escapeHtml(p.date || `#${i + 1}`)} • ${escapeHtml(p.label)} — ${escapeHtml((p.caption || '').slice(0, 32))}</option>`
    ).join('');

    cmpBox.innerHTML = `
      <div class="photo-compare-wrap">
        <div class="photo-compare-header">
          <div>
            <strong style="font-size:0.9rem;">Before / After Healing Comparison</strong>
            <div style="font-size:0.75rem; color:var(--ink-muted);">Drag the divider or slider to inspect wound, rash, or coat progress over time</div>
          </div>
          <button type="button" class="btn-glass btn-sm" id="btnSwapCompare">Swap Before / After</button>
        </div>
        <div class="photo-compare-controls">
          <div>
            <label class="field-label" for="cmpBeforeSel">Before (Baseline)</label>
            <select class="glass-select" id="cmpBeforeSel">${optionHtml(beforeIdx)}</select>
          </div>
          <div>
            <label class="field-label" for="cmpAfterSel">After (Comparison)</label>
            <select class="glass-select" id="cmpAfterSel">${optionHtml(afterIdx)}</select>
          </div>
        </div>
        <div class="photo-compare-stage" id="cmpStage" style="--split: 50%;">
          <img id="cmpAfterImg" class="photo-compare-img" alt="After comparison" />
          <div class="photo-compare-overlay">
            <img id="cmpBeforeImg" class="photo-compare-img" alt="Before baseline" />
          </div>
          <div class="photo-compare-divider" aria-hidden="true">
            <div class="photo-compare-handle">⇄</div>
          </div>
          <span class="photo-compare-badge before" id="cmpBeforeBadge">Before</span>
          <span class="photo-compare-badge after" id="cmpAfterBadge">After</span>
        </div>
        <div class="photo-compare-range-row">
          <span>Before</span>
          <input type="range" class="photo-compare-range" id="cmpRange" min="0" max="100" value="50" aria-label="Before and after comparison position" />
          <span>After</span>
        </div>
      </div>
    `;

    const stage = $('#cmpStage');
    const range = $('#cmpRange');
    const selB = $('#cmpBeforeSel');
    const selA = $('#cmpAfterSel');

    const updateImages = () => {
      const b = sorted[Number(selB.value)] || sorted[0];
      const a = sorted[Number(selA.value)] || sorted[sorted.length - 1];
      $('#cmpBeforeImg').src = b.src;
      $('#cmpAfterImg').src = a.src;
      $('#cmpBeforeBadge').textContent = `Before • ${b.date || b.label}`;
      $('#cmpAfterBadge').textContent = `After • ${a.date || a.label}`;
    };

    const setSplit = (pct) => {
      const clamped = Math.max(0, Math.min(100, Number(pct)));
      stage.style.setProperty('--split', `${clamped}%`);
      range.value = String(Math.round(clamped));
    };

    selB.addEventListener('change', updateImages);
    selA.addEventListener('change', updateImages);
    $('#btnSwapCompare').addEventListener('click', () => {
      const tmp = selB.value;
      selB.value = selA.value;
      selA.value = tmp;
      updateImages();
    });
    range.addEventListener('input', (e) => setSplit(e.target.value));

    let dragging = false;
    const updateFromPointer = (clientX) => {
      const rect = stage.getBoundingClientRect();
      if (!rect.width) return;
      setSplit(((clientX - rect.left) / rect.width) * 100);
    };
    stage.addEventListener('pointerdown', (e) => {
      dragging = true;
      stage.setPointerCapture?.(e.pointerId);
      updateFromPointer(e.clientX);
    });
    stage.addEventListener('pointermove', (e) => {
      if (dragging) updateFromPointer(e.clientX);
    });
    stage.addEventListener('pointerup', () => { dragging = false; });
    stage.addEventListener('pointercancel', () => { dragging = false; });

    updateImages();
  }

  function buildWeightChartSvg(pet, records, gradId = 'wtLine', lightText = false) {
    const pts = (records || [])
      .filter((r) => r.weight_kg && Number(r.weight_kg) > 0)
      .slice()
      .reverse();
    if (!pts.length) {
      pts.push({ record_date: 'Current', weight_kg: pet.weight_kg });
    }
    const w = 440, h = 155, pad = 28;
    const weights = pts.map((p) => Number(p.weight_kg));
    const minW = Math.min(...weights) * 0.92;
    const maxW = Math.max(...weights) * 1.08 || 1;
    const span = Math.max(0.1, maxW - minW);

    const coords = pts.map((p, i) => {
      const x = pts.length === 1 ? w / 2 : pad + (i / (pts.length - 1)) * (w - pad * 2);
      const y = h - pad - ((Number(p.weight_kg) - minW) / span) * (h - pad * 2);
      return { x, y, label: p.record_date, val: p.weight_kg };
    });

    const polyline = coords.map((c) => `${c.x},${c.y}`).join(' ');
    const areaPoints = coords.length > 1 ? `${coords[0].x},${h - pad} ${polyline} ${coords[coords.length - 1].x},${h - pad}` : '';
    const valFill = lightText ? '#22301f' : 'currentColor';
    const areaId = `${gradId}_area`;
    return `
      <svg viewBox="0 0 ${w} ${h}" style="width:100%; max-width:460px; height:auto;">
        <defs>
          <linearGradient id="${escapeHtml(gradId)}" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stop-color="var(--accent)"/>
            <stop offset="100%" stop-color="#d4a24c"/>
          </linearGradient>
          <linearGradient id="${escapeHtml(areaId)}" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="var(--accent)" stop-opacity="0.22"/>
            <stop offset="100%" stop-color="var(--accent)" stop-opacity="0.01"/>
          </linearGradient>
        </defs>
        <line x1="${pad}" y1="${h-pad}" x2="${w-pad}" y2="${h-pad}" stroke="rgba(93,107,87,0.24)"/>
        ${areaPoints ? `<polygon fill="url(#${escapeHtml(areaId)})" points="${areaPoints}"/>` : ''}
        ${coords.length > 1 ? `<polyline fill="none" stroke="url(#${escapeHtml(gradId)})" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round" points="${polyline}"/>` : ''}
        ${coords.map((c) => `
          <circle cx="${c.x}" cy="${c.y}" r="5" fill="var(--accent)" stroke="#fffdf6" stroke-width="2"/>
          <text x="${c.x}" y="${c.y - 10}" text-anchor="middle" font-size="11" font-weight="700" fill="${valFill}">${c.val}kg</text>
          <text x="${c.x}" y="${h - 8}" text-anchor="middle" font-size="10" fill="#5d6b57">${escapeHtml(String(c.label).slice(5))}</text>
        `).join('')}
      </svg>
    `;
  }

  function renderWeightChart(pet, records) {
    $('#weightChartBox').innerHTML = buildWeightChartSvg(pet, records, 'wtLineMain');
  }

  function openVetReportModal() {
    const pet = getActivePet();
    const bucket = getActivePetBucket();
    if (!pet) return showToast('Select or create a pet profile first.');

    const spInfo = state.catalog[pet.species] || {};
    const br = getBreedObj(pet.species, pet.breed);
    const generatedAt = new Date().toLocaleString();
    const clinicName = state.settings.privacy_clinic_name || 'Furry Friend Partner Veterinary Network';

    const urgentMsgs = bucket.messages.filter((m) => m.role === 'assistant' && (m.urgency === 'Now' || m.urgency === 'Soon' || (m.red_flags && m.red_flags.length)));
    const recentHabits = bucket.habits.slice(0, 12);
    const records = bucket.records || [];
    const reminders = bucket.reminders || [];

    const reportHtml = `
      <div class="vet-report-header">
        <div>
          <h2 class="vet-report-title">Furry Friend — Veterinary Clinical Summary</h2>
          <div class="vet-report-sub">Prepared for: ${escapeHtml(clinicName)} • Generated: ${escapeHtml(generatedAt)}</div>
        </div>
        <div style="text-align:right; font-size:0.78rem;">
          <strong>${escapeHtml(pet.name)}</strong><br/>
          ${escapeHtml(spInfo.label || pet.species)} • ${escapeHtml(br.name || pet.breed)}
        </div>
      </div>

      ${(pet.allergies || pet.conditions || urgentMsgs.some((m) => m.urgency === 'Now')) ? `
        <div class="vet-report-alert">
          <strong>Clinical Alerts:</strong>
          ${pet.allergies ? `Allergies: ${escapeHtml(pet.allergies)}. ` : ''}
          ${pet.conditions ? `Known Conditions: ${escapeHtml(pet.conditions)}. ` : ''}
          ${urgentMsgs.some((m) => m.urgency === 'Now') ? 'Prior NOW / urgent red-flag triage logged.' : ''}
        </div>
      ` : ''}

      <div class="vet-report-grid">
        <div class="vet-report-box">
          <h4>Patient Profile &amp; Vitals</h4>
          <div><strong>Age:</strong> ${escapeHtml(pet.age_years)} yrs (${escapeHtml(pet.age_stage)})</div>
          <div><strong>Current Weight:</strong> ${escapeHtml(pet.weight_kg)} kg (${(Number(pet.weight_kg || 0) * 2.20462).toFixed(1)} lbs)</div>
          <div><strong>Activity / Lifestyle:</strong> ${escapeHtml(pet.activity_level)} • ${escapeHtml(pet.lifestyle)}</div>
          <div><strong>Diet:</strong> ${escapeHtml(pet.food || 'Not specified')}</div>
        </div>
        <div class="vet-report-box">
          <h4>Medications, Allergies &amp; History</h4>
          <div><strong>Active Medications:</strong> ${escapeHtml(pet.medications || 'None reported')}</div>
          <div><strong>Allergies:</strong> ${escapeHtml(pet.allergies || 'None reported')}</div>
          <div><strong>Conditions:</strong> ${escapeHtml(pet.conditions || 'None reported')}</div>
        </div>
      </div>

      <div class="vet-report-section">
        <h4>Weight Trend Chart</h4>
        <div style="padding:10px; border:1px solid #e2e8f0; border-radius:12px; background:#f8fafc; text-align:center;">
          ${buildWeightChartSvg(pet, records, 'wtLineReport', true)}
        </div>
      </div>

      <div class="vet-report-section">
        <h4>Vaccines, Parasite Prevention &amp; Medication Schedule (${reminders.length})</h4>
        ${reminders.length ? `
          <table class="vet-report-table">
            <thead><tr><th>Type</th><th>Title</th><th>Dosage</th><th>Frequency</th><th>Next Due</th><th>Last Taken</th></tr></thead>
            <tbody>
              ${reminders.map((r) => `
                <tr>
                  <td>${escapeHtml(r.reminder_type)}</td>
                  <td><strong>${escapeHtml(r.title)}</strong></td>
                  <td>${escapeHtml(r.dosage || '—')}</td>
                  <td>${escapeHtml(r.frequency)}</td>
                  <td>${escapeHtml(r.next_due)}</td>
                  <td>${escapeHtml(r.last_taken || 'Pending')}</td>
                </tr>
              `).join('')}
            </tbody>
          </table>
        ` : '<div style="color:#64748b;">No vaccines or medications logged.</div>'}
      </div>

      <div class="vet-report-section">
        <h4>Health Records &amp; Lab History (${records.length})</h4>
        ${records.length ? `
          <table class="vet-report-table">
            <thead><tr><th>Date</th><th>Type</th><th>Title</th><th>Weight</th><th>Clinical Notes</th></tr></thead>
            <tbody>
              ${records.map((rec) => `
                <tr>
                  <td>${escapeHtml(rec.record_date)}</td>
                  <td>${escapeHtml(rec.record_type)}</td>
                  <td><strong>${escapeHtml(rec.title)}</strong></td>
                  <td>${rec.weight_kg ? `${escapeHtml(rec.weight_kg)} kg` : '—'}</td>
                  <td>${escapeHtml(rec.notes || '—')}</td>
                </tr>
              `).join('')}
            </tbody>
          </table>
        ` : '<div style="color:#64748b;">No health records uploaded yet.</div>'}
      </div>

      <div class="vet-report-section">
        <h4>Symptom &amp; Habit Timeline (${recentHabits.length})</h4>
        ${recentHabits.length ? `
          <table class="vet-report-table">
            <thead><tr><th>Logged</th><th>Category</th><th>Observation</th><th>Appetite / Mood / Stool</th></tr></thead>
            <tbody>
              ${recentHabits.map((h) => `
                <tr>
                  <td>${escapeHtml(h.logged_at)}</td>
                  <td>${escapeHtml(h.category)}</td>
                  <td>${escapeHtml(h.summary)}${h.reaction_notes ? ` (${escapeHtml(h.reaction_notes)})` : ''}</td>
                  <td>${escapeHtml(h.appetite_score)} • ${escapeHtml(h.mood)} • ${escapeHtml(h.stool_quality)}</td>
                </tr>
              `).join('')}
            </tbody>
          </table>
        ` : '<div style="color:#64748b;">No symptom or habit entries logged.</div>'}
      </div>

      ${urgentMsgs.length ? `
        <div class="vet-report-section">
          <h4>Recent Triage &amp; Red-Flag Events (${Math.min(5, urgentMsgs.length)})</h4>
          <table class="vet-report-table">
            <thead><tr><th>Date</th><th>Urgency</th><th>Summary Excerpt</th></tr></thead>
            <tbody>
              ${urgentMsgs.slice(-5).reverse().map((m) => `
                <tr>
                  <td>${escapeHtml((m.created_at || '').slice(0, 16).replace('T', ' '))}</td>
                  <td><strong>${escapeHtml(m.urgency)}</strong></td>
                  <td>${escapeHtml((m.content || '').replace(/[#*_`]/g, '').slice(0, 220))}${(m.content || '').length > 220 ? '…' : ''}</td>
                </tr>
              `).join('')}
            </tbody>
          </table>
        </div>
      ` : ''}

      <div style="margin-top:18px; padding-top:10px; border-top:1px solid #cbd5e1; font-size:0.72rem; color:#64748b;">
        Disclaimer: Owner-recorded summary generated by Furry Friend for veterinary review. Not a substitute for in-person clinical examination or diagnosis.
      </div>
    `;

    $('#vetReportContent').innerHTML = reportHtml;
    const printRoot = $('#vetReportPrintRoot');
    if (printRoot) printRoot.innerHTML = `<div class="vet-report-sheet">${reportHtml}</div>`;
    $('#vetReportModal').classList.add('open');
  }

  // ---------- Tab 4: Behavior & Training ----------
  function renderBehaviorTab() {
    const pet = getActivePet();
    const bucket = getActivePetBucket();
    if (!pet) return;

    const spInfo = state.catalog[pet.species] || {};
    const br = getBreedObj(pet.species, pet.breed);
    const stageTip = spInfo.life_stages?.[pet.age_stage] || '';

    $('#breedAgeGuidanceBox').innerHTML = `
      <div class="glass-card" style="padding:12px; margin-bottom:10px;">
        <strong>${escapeHtml(br.name)} Enrichment &amp; Care Fit</strong>
        <div style="margin-top:4px;">Energy Level: <strong>${escapeHtml(br.energy)}</strong> • Grooming: ${escapeHtml(br.grooming)}</div>
        <div style="color:var(--ink-muted); margin-top:3px;">Watchouts: ${escapeHtml(br.watchouts)}</div>
      </div>
      <div class="glass-card" style="padding:12px;">
        <strong>Life-Stage Milestone (${escapeHtml(pet.age_stage)})</strong>
        <div style="margin-top:4px;">${escapeHtml(stageTip)}</div>
      </div>
    `;

    const progressKey = `ff_train_${pet.id}`;
    const savedProgress = JSON.parse(localStorage.getItem(progressKey) || '{}');
    const plans = state.trainingPlans.filter((tp) => tp.species.includes(pet.species));
    const displayPlans = plans.length ? plans : state.trainingPlans;

    $('#trainingPlansList').innerHTML = displayPlans.map((tp) => `
      <div class="timeline-item" style="flex-direction:column;">
        <div style="display:flex; justify-content:space-between; width:100%; align-items:center;">
          <strong>${escapeHtml(tp.title)}</strong>
          <span class="tag tag-mint">Positive Reinforcement</span>
        </div>
        <div style="font-size:0.79rem; color:var(--ink-muted); margin:3px 0 6px;">${escapeHtml(tp.goal)}</div>
        <div style="display:flex; flex-direction:column; gap:5px; width:100%;">
          ${tp.steps.map((step, idx) => {
            const stepKey = `${tp.id}_${idx}`;
            const checked = !!savedProgress[stepKey];
            return `
              <label style="display:flex; gap:8px; align-items:flex-start; font-size:0.8rem; cursor:pointer;">
                <input type="checkbox" data-train-step="${stepKey}" ${checked ? 'checked' : ''} />
                <span style="${checked ? 'text-decoration:line-through; opacity:0.65;' : ''}">${escapeHtml(step)}</span>
              </label>
            `;
          }).join('')}
        </div>
      </div>
    `).join('');

    $$('[data-train-step]').forEach((cb) => cb.addEventListener('change', () => {
      savedProgress[cb.dataset.trainStep] = cb.checked;
      localStorage.setItem(progressKey, JSON.stringify(savedProgress));
      renderBehaviorTab();
    }));

    $('#behaviorHistoryList').innerHTML = bucket.behaviors.length
      ? bucket.behaviors.map((b) => `
          <div class="timeline-item">
            <div>
              <strong>${escapeHtml(b.title)}</strong> <span class="tag">${escapeHtml(b.logged_at)}</span>
              ${b.trigger_text ? `<div style="font-size:0.78rem; color:var(--ink-secondary); margin-top:3px;">Trigger: ${escapeHtml(b.trigger_text)}</div>` : ''}
              ${b.outcome ? `<div style="font-size:0.78rem; color:var(--ink-muted);">Outcome: ${escapeHtml(b.outcome)}</div>` : ''}
            </div>
            <button class="btn-glass btn-sm" data-beh-del="${b.id}" aria-label="Delete behavior log">✕</button>
          </div>
        `).join('')
      : `<div style="font-size:0.84rem; color:var(--ink-muted);">No behavior logs yet.</div>`;

    $$('[data-beh-del]').forEach((b) => b.addEventListener('click', async () => {
      await api(`/api/behaviors/${b.dataset.behDel}`, { method: 'DELETE' });
      await loadBootstrap();
    }));
  }

  // ---------- Tab 5: Safety, Knowledge Base, Vet Handoff & Privacy ----------
  function renderToxinResults(inputSel, speciesSel, targetSel) {
    const out = $(targetSel);
    if (!out) return;
    const q = ($(inputSel)?.value || '').trim().toLowerCase();
    const sp = ($(speciesSel)?.value || 'all').toLowerCase();
    const list = (state.toxicSubstances || []).filter((item) => {
      if (sp && sp !== 'all' && !(item.species || []).includes(sp)) return false;
      if (!q) return true;
      const hay = [item.name, ...(item.aliases || []), item.mechanism, item.symptoms].join(' ').toLowerCase();
      return hay.includes(q);
    });

    out.innerHTML = list.length
      ? list.map((t) => `
          <div class="toxin-card">
            <div class="toxin-card-head">
              <strong>${escapeHtml(t.name)}</strong>
              <span class="tag toxin-severity-${escapeHtml(t.severity)}">${escapeHtml(t.severity)}</span>
            </div>
            <div style="font-size:0.73rem; color:var(--ink-muted); margin-bottom:5px;">
              <strong>Species at risk:</strong> ${escapeHtml((t.species || []).join(', '))}
            </div>
            <div><strong>Watch for:</strong> ${escapeHtml(t.symptoms)}</div>
            <div style="margin-top:4px;"><strong>Action:</strong> ${escapeHtml(t.immediate_action)}</div>
            <div class="toxin-donot"><strong>Do NOT:</strong> ${escapeHtml(t.do_not)}</div>
            <div style="font-size:0.71rem; color:var(--ink-muted); margin-top:5px;">Source: ${escapeHtml(t.source)}</div>
          </div>
        `).join('')
      : `<div style="font-size:0.83rem; color:var(--ink-muted);">No matching toxins found for "${escapeHtml(q)}". If unsure about any ingested item, call ASPCA Poison Control at (888) 426-4435.</div>`;
  }

  function renderErClinicsList(targetSel, statusSel, data) {
    const out = $(targetSel);
    const status = $(statusSel);
    if (!out) return;
    const clinics = data.clinics || [];
    if (status) {
      if (clinics.length) {
        status.textContent = `Found ${clinics.length} nearby veterinary clinics${data.resolved_label ? ` near ${data.resolved_label}` : ''} (${data.source || 'Live Directory'}).`;
      } else {
        status.textContent = data.note || 'No nearby clinics returned by live directory — use Google Maps or 24/7 hotlines below.';
      }
    }
    if (!clinics.length) {
      out.innerHTML = `<div class="er-clinic-card"><strong>Fallback 24/7 Support</strong><div>Call ASPCA Poison Control <a href="tel:8884264435">(888) 426-4435</a> or open <a href="https://www.google.com/maps/search/24+hour+emergency+animal+hospital+near+me" target="_blank" rel="noopener">Google Maps 24h ER Search</a>.</div></div>`;
      return;
    }
    out.innerHTML = clinics.map((c) => {
      const telClean = (c.phone || '').replace(/[^+\d]/g, '');
      return `
        <div class="er-clinic-card">
          <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:8px;">
            <strong>${escapeHtml(c.name)}</strong>
            <span class="tag ${c.is_emergency ? 'tag-rose' : 'tag-mint'}">${c.is_emergency ? '24h / ER' : 'Vet Clinic'} • ${c.distance_km} km</span>
          </div>
          <div style="color:var(--ink-muted);">${escapeHtml(c.address)}</div>
          <div style="color:var(--ink-secondary);">${escapeHtml(c.hours)}</div>
          <div class="er-clinic-actions">
            ${telClean ? `<a class="btn-danger btn-sm" href="tel:${escapeHtml(telClean)}">${ICO.phone} ${escapeHtml(c.phone)}</a>` : `<span class="tag">Phone unlisted</span>`}
            <a class="btn-glass btn-sm" href="${escapeHtml(c.maps_url)}" target="_blank" rel="noopener">Directions</a>
          </div>
        </div>
      `;
    }).join('');
  }

  async function findNearbyErClinics({ useGps = true, query = '', targetSel, statusSel }) {
    const status = $(statusSel);
    const out = $(targetSel);
    if (status) status.textContent = useGps ? 'Requesting GPS location...' : `Searching veterinary clinics near "${query}"...`;
    if (out) out.innerHTML = '';

    if (useGps) {
      if (!navigator.geolocation) {
        if (status) status.textContent = 'Geolocation is not supported in this browser. Enter a city or ZIP code instead.';
        return;
      }
      navigator.geolocation.getCurrentPosition(
        async (pos) => {
          try {
            if (status) status.textContent = 'Looking up nearby 24-hour veterinary hospitals...';
            const data = await api(`/api/er-clinics?lat=${encodeURIComponent(pos.coords.latitude)}&lon=${encodeURIComponent(pos.coords.longitude)}`);
            renderErClinicsList(targetSel, statusSel, data);
          } catch (err) {
            if (status) status.textContent = err.message;
          }
        },
        (err) => {
          if (status) status.textContent = `Location permission declined (${err.message}). Enter a city or ZIP code below to find clinics.`;
        },
        { enableHighAccuracy: false, timeout: 9000 }
      );
      return;
    }

    if (!query.trim()) {
      if (status) status.textContent = 'Enter a city, state, or postal code to search.';
      return;
    }
    try {
      const data = await api(`/api/er-clinics?q=${encodeURIComponent(query.trim())}`);
      renderErClinicsList(targetSel, statusSel, data);
    } catch (err) {
      if (status) status.textContent = err.message;
    }
  }

  function renderSafetyTab() {
    const activePet = getActivePet();
    const tabSpSel = $('#toxinSpeciesTabSel');
    if (tabSpSel && activePet && !tabSpSel.dataset.userTouched) {
      tabSpSel.value = activePet.species || 'all';
    }
    renderToxinResults('#toxinSearchTabInput', '#toxinSpeciesTabSel', '#toxinResultsTab');

    const auditEl = $('#consentAuditStatus');
    if (auditEl) {
      if (state.consent?.accepted) {
        auditEl.innerHTML = `<strong>Safety Disclaimer Accepted:</strong> Version <code>${escapeHtml(state.consent.version)}</code> logged at <strong>${escapeHtml((state.consent.accepted_at || '').replace('T', ' ').slice(0, 19))}</strong>.`;
      } else {
        auditEl.innerHTML = `<strong>Safety Disclaimer Pending:</strong> Acceptance has not been logged yet.`;
      }
    }

    const q = ($('#kbSearchInput').value || '').toLowerCase();
    const filtered = state.knowledgeBase.filter((a) =>
      !q || a.source_title.toLowerCase().includes(q) || a.summary.toLowerCase().includes(q) || a.topics.some((t) => t.includes(q))
    );
    $('#kbArticlesList').innerHTML = filtered.map((a) => `
      <div class="timeline-item" style="flex-direction:column;">
        <div style="display:flex; gap:6px; align-items:center; flex-wrap:wrap;">
          <span class="source-badge">${ICO.book} ${escapeHtml(a.source_type)}</span>
          <strong>${escapeHtml(a.source_title)}</strong>
        </div>
        <div style="font-size:0.81rem; color:var(--ink-secondary); margin-top:4px;">${escapeHtml(a.summary)}</div>
      </div>
    `).join('');

    const hotlines = state.emergencyDirectory.hotlines || [];
    const hospitals = state.emergencyDirectory.regional_hospitals || [];
    $('#emergencyDirectoryList').innerHTML = [
      ...hotlines.map((h) => `
        <div class="timeline-item">
          <div>
            <strong>${ICO.phone} ${escapeHtml(h.name)}</strong>
            <div style="font-size:0.79rem; color:var(--ink-muted);">${escapeHtml(h.note)}</div>
          </div>
          <span class="tag tag-rose">${escapeHtml(h.phone)}</span>
        </div>
      `),
      ...hospitals.map((c) => `
        <div class="timeline-item">
          <div>
            <strong>${ICO.clinic} ${escapeHtml(c.name)}</strong> <span class="tag">${escapeHtml(c.region)}</span>
            <div style="font-size:0.78rem; color:var(--ink-muted);">${escapeHtml(c.hours)} • ${escapeHtml(c.services)}</div>
          </div>
          <span class="tag tag-mint">${escapeHtml(c.phone)}</span>
        </div>
      `),
    ].join('');

    const bucket = getActivePetBucket();
    $('#vetHandoffsList').innerHTML = bucket.handoffs.length
      ? bucket.handoffs.map((h) => `
          <div class="timeline-item" style="flex-direction:column;">
            <div style="display:flex; justify-content:space-between; width:100%; align-items:center; gap:8px;">
              <div><strong>Case #${h.id}</strong> <span class="urgency-pill urgency-${escapeHtml(h.urgency)}">${escapeHtml(h.urgency)}</span></div>
              <span class="tag tag-mint">${escapeHtml(h.status)}</span>
            </div>
            <div style="font-size:0.8rem; margin-top:4px;"><strong>Reason:</strong> ${escapeHtml(h.reason)}</div>
            <pre style="white-space:pre-wrap; font-family:inherit; font-size:0.75rem; background:rgba(255,255,255,0.72); padding:10px; border-radius:12px; width:100%; margin:8px 0 0;">${escapeHtml(h.summary_text)}</pre>
          </div>
        `).join('')
      : `<div style="font-size:0.84rem; color:var(--ink-muted);">No vet handoffs queued yet. Click "Talk to Human Vet" anytime.</div>`;

    $('#privPersonalize').checked = state.settings.privacy_personalization !== 'false';
    $('#privPhoto').checked = state.settings.privacy_photo_retention !== 'false';
    $('#privVetShare').checked = state.settings.privacy_vet_sharing !== 'false';
  }

  async function copyTextSafely(txt) {
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(txt);
        return true;
      }
    } catch (_) {}
    try {
      const ta = document.createElement('textarea');
      ta.value = txt;
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      const ok = document.execCommand('copy');
      ta.remove();
      return ok;
    } catch (_) {
      return false;
    }
  }

  // ---------- Event Wiring ----------
  function bindEvents() {
    $$('.nav-item').forEach((btn) => {
      btn.addEventListener('click', () => switchMainTab(btn.dataset.tab));
    });

    $('#sidebarPetList')?.addEventListener('click', (e) => {
      const btn = e.target.closest('.pet-pill');
      if (!btn) return;
      state.activePetId = Number(btn.dataset.petId);
      renderAll();
      showToast(`Switched to ${getActivePet()?.name}`);
    });

    $$('#wellnessSubtabs .subtab-btn').forEach((btn) => {
      btn.addEventListener('click', () => switchSubTab('#wellnessSubtabs', '#tab-wellness', btn.dataset.subtab));
    });

    $$('#profilesSubtabs .subtab-btn').forEach((btn) => {
      btn.addEventListener('click', () => switchSubTab('#profilesSubtabs', '#tab-profiles', btn.dataset.subtab));
    });

    const openModal = (id) => $(`#${id}`).classList.add('open');
    const closeModal = (id) => {
      const el = $(`#${id}`);
      if (!el || el.dataset.blocking === 'true') return;
      el.classList.remove('open');
    };
    $$('[data-close]').forEach((b) => b.addEventListener('click', () => closeModal(b.dataset.close)));
    $$('.modal-overlay').forEach((m) => m.addEventListener('click', (e) => {
      if (e.target === m && m.dataset.blocking !== 'true') m.classList.remove('open');
    }));

    // First-use safety disclaimer consent gate
    const consentCb = $('#consentAckCheckbox');
    const consentBtn = $('#btnAcceptConsent');
    consentCb?.addEventListener('change', () => {
      if (consentBtn) consentBtn.disabled = !consentCb.checked;
    });
    consentBtn?.addEventListener('click', async () => {
      if (!consentCb?.checked) return;
      try {
        const res = await api('/api/consent/accept', {
          method: 'POST',
          body: JSON.stringify({ version: state.consent?.version || '2026-v1' }),
        });
        state.consent = res.consent;
        $('#consentModal')?.classList.remove('open');
        renderSafetyTab();
        showToast('Safety disclaimer acknowledged');
      } catch (err) {
        showToast(err.message);
      }
    });

    // Toxin Quick-Search wiring (Modal + Safety Tab)
    $('#btnOpenToxinModal')?.addEventListener('click', () => {
      const pet = getActivePet();
      const modalSp = $('#toxinSpeciesModalSel');
      if (modalSp && pet) modalSp.value = pet.species || 'all';
      renderToxinResults('#toxinSearchModalInput', '#toxinSpeciesModalSel', '#toxinResultsModal');
      openModal('toxinModal');
    });
    $('#toxinSearchModalInput')?.addEventListener('input', debounce(() => renderToxinResults('#toxinSearchModalInput', '#toxinSpeciesModalSel', '#toxinResultsModal'), 120));
    $('#toxinSpeciesModalSel')?.addEventListener('change', () => renderToxinResults('#toxinSearchModalInput', '#toxinSpeciesModalSel', '#toxinResultsModal'));
    $$('#toxinQuickChipsModal [data-toxin-q]').forEach((b) => b.addEventListener('click', () => {
      const inp = $('#toxinSearchModalInput');
      if (inp) { inp.value = b.dataset.toxinQ; renderToxinResults('#toxinSearchModalInput', '#toxinSpeciesModalSel', '#toxinResultsModal'); }
    }));

    $('#toxinSearchTabInput')?.addEventListener('input', debounce(() => renderToxinResults('#toxinSearchTabInput', '#toxinSpeciesTabSel', '#toxinResultsTab'), 120));
    $('#toxinSpeciesTabSel')?.addEventListener('change', (e) => {
      e.target.dataset.userTouched = '1';
      renderToxinResults('#toxinSearchTabInput', '#toxinSpeciesTabSel', '#toxinResultsTab');
    });
    $$('#toxinQuickChipsTab [data-toxin-q]').forEach((b) => b.addEventListener('click', () => {
      const inp = $('#toxinSearchTabInput');
      if (inp) { inp.value = b.dataset.toxinQ; renderToxinResults('#toxinSearchTabInput', '#toxinSpeciesTabSel', '#toxinResultsTab'); }
    }));

    // Geolocation & City 24h ER Finder wiring
    $('#btnBannerFindEr')?.addEventListener('click', () => findNearbyErClinics({ useGps: true, targetSel: '#bannerErResults', statusSel: '#emergencyBannerDetail' }));
    $('#btnFindNearbyEr')?.addEventListener('click', () => findNearbyErClinics({ useGps: true, targetSel: '#nearbyErResults', statusSel: '#nearbyErStatus' }));
    $('#btnSearchErCity')?.addEventListener('click', () => findNearbyErClinics({ useGps: false, query: $('#erLocationInput')?.value || '', targetSel: '#nearbyErResults', statusSel: '#nearbyErStatus' }));
    $('#erLocationInput')?.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        e.preventDefault();
        findNearbyErClinics({ useGps: false, query: $('#erLocationInput')?.value || '', targetSel: '#nearbyErResults', statusSel: '#nearbyErStatus' });
      }
    });

    $('#btnOpenLlmModal').addEventListener('click', () => openModal('llmModal'));
    $('#topbarHealthChip')?.addEventListener('click', () => {
      const mode = $('#topbarHealthChip')?.dataset.mode;
      if (mode === 'triage') {
        openModal('triageModal');
      } else {
        switchMainTab('wellness');
        switchSubTab('#wellnessSubtabs', '#tab-wellness', 'w-vaccines');
      }
    });
    $('#btnOpenTriage').addEventListener('click', () => openModal('triageModal'));
    $('#btnOpenTriageSide').addEventListener('click', () => openModal('triageModal'));
    $('#btnDashQuickTriage')?.addEventListener('click', () => openModal('triageModal'));
    $('#btnDashQuickToxin')?.addEventListener('click', () => $('#btnOpenToxinModal')?.click());
    $('#dashCardVaccine')?.addEventListener('click', () => {
      switchMainTab('wellness');
      switchSubTab('#wellnessSubtabs', '#tab-wellness', 'w-vaccines');
    });
    $('#dashCardWeight')?.addEventListener('click', () => {
      switchMainTab('wellness');
      switchSubTab('#wellnessSubtabs', '#tab-wellness', 'w-records');
    });
    $('#dashCardHabit')?.addEventListener('click', () => {
      switchMainTab('wellness');
      switchSubTab('#wellnessSubtabs', '#tab-wellness', 'w-habits');
    });
    $('#btnHumanOverride').addEventListener('click', () => openModal('handoffModal'));
    $('#btnOpenHandoffSide').addEventListener('click', () => openModal('handoffModal'));
    $('#btnTriggerHandoffTab').addEventListener('click', () => openModal('handoffModal'));

    $('#btnEmergencyQuick').addEventListener('click', () => {
      triggerEmergencyBanner([{ category: 'Quick 24/7 Emergency Routing' }], 'Use the nearest 24-hour ER link or poison control hotlines below immediately if your pet is in distress.');
    });
    $('#btnDismissEmergency').addEventListener('click', () => $('#emergencyBanner').classList.remove('visible'));

    $('#btnQuickAddPet').addEventListener('click', () => {
      switchMainTab('profiles');
      switchSubTab('#profilesSubtabs', '#tab-profiles', 'p-manage');
      populatePetForm(null);
    });
    $('#btnNewPetReset').addEventListener('click', () => populatePetForm(null));
    $('#mobilePetSelect')?.addEventListener('change', (e) => {
      const pid = Number(e.target.value);
      if (!pid) return;
      state.activePetId = pid;
      renderAll();
      showToast(`Switched to ${getActivePet()?.name}`);
    });
    $('#btnGotoHabitsSide').addEventListener('click', () => {
      switchMainTab('wellness');
      switchSubTab('#wellnessSubtabs', '#tab-wellness', 'w-habits');
    });

    // Chat Composer, Auto-Grow, Drag & Drop, Paste
    $('#btnSendChat').addEventListener('click', () => sendChatMessage());
    const chatInp = $('#chatInput');
    chatInp.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        sendChatMessage();
        chatInp.style.height = 'auto';
      }
    });
    chatInp.addEventListener('input', () => {
      chatInp.style.height = 'auto';
      chatInp.style.height = Math.min(110, chatInp.scrollHeight) + 'px';
    });
    chatInp.addEventListener('paste', (e) => {
      const items = Array.from(e.clipboardData?.items || []);
      const imgItem = items.find((i) => i.type.startsWith('image/'));
      if (imgItem) {
        handlePhotoSelect(imgItem.getAsFile());
        showToast('Photo pasted for visual check');
      }
    });

    const chatBox = $('.chat-box');
    if (chatBox) {
      ['dragenter', 'dragover'].forEach((ev) => chatBox.addEventListener(ev, (e) => {
        e.preventDefault();
        chatBox.classList.add('drag-over');
      }));
      ['dragleave', 'drop'].forEach((ev) => chatBox.addEventListener(ev, (e) => {
        e.preventDefault();
        chatBox.classList.remove('drag-over');
      }));
      chatBox.addEventListener('drop', (e) => {
        const file = e.dataTransfer?.files?.[0];
        if (file && file.type.startsWith('image/')) {
          handlePhotoSelect(file);
          showToast('Photo attached via drag & drop');
        }
      });
    }

    $('#btnClearChat')?.addEventListener('click', async () => {
      const pet = getActivePet();
      if (!pet) return;
      if (!window.confirm(`Clear chat history for ${pet.name}? Profile, health records & reminders stay saved.`)) return;
      await api(`/api/pets/${pet.id}/chat`, { method: 'DELETE' });
      const bucket = getActivePetBucket();
      if (bucket) bucket.messages = [];
      renderChat();
      showToast(`Started fresh chat for ${pet.name}`);
    });
    $('#chatPhotoInput').addEventListener('change', (e) => handlePhotoSelect(e.target.files[0]));
    $('#btnRemovePhoto').addEventListener('click', clearPendingPhoto);

    // Voice Speech-to-Text Input
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    const voiceBtn = $('#btnVoiceInput');
    if (voiceBtn) {
      if (!SpeechRec) voiceBtn.title = 'Voice input requires Chrome/Edge microphone support';
      let activeRec = null;
      voiceBtn.addEventListener('click', () => {
        if (!SpeechRec) return showToast('Voice dictation is supported in Chrome or Edge browsers.');
        if (activeRec) {
          activeRec.stop();
          activeRec = null;
          voiceBtn.classList.remove('recording');
          return;
        }
        try {
          const rec = new SpeechRec();
          activeRec = rec;
          rec.lang = 'en-US';
          rec.interimResults = false;
          voiceBtn.classList.add('recording');
          rec.onresult = (ev) => {
            const spoken = ev.results?.[0]?.[0]?.transcript || '';
            if (spoken) {
              const inp = $('#chatInput');
              inp.value = inp.value ? `${inp.value.trim()} ${spoken}` : spoken;
              inp.dispatchEvent(new Event('input'));
              showToast('Voice captured');
            }
          };
          rec.onend = () => { activeRec = null; voiceBtn.classList.remove('recording'); };
          rec.onerror = () => {
            activeRec = null;
            voiceBtn.classList.remove('recording');
            showToast('Could not capture voice — check microphone permission');
          };
          rec.start();
        } catch (_) {
          voiceBtn.classList.remove('recording');
        }
      });
    }

    // LLM Presets
    const presetConfig = {
      internet_ai: { provider: 'internet_ai', model: 'gemini-2.5-flash', note: 'Auto Free AI works without a key (uses any saved env keys or free public AI + clinical engine).' },
      gemini: { provider: 'gemini', model: 'gemini-2.5-flash', note: 'Get a free Google Gemini API key (no credit card) at aistudio.google.com/apikey and paste it below for unlimited vision & chat.' },
      groq: { provider: 'openai_compatible', model: 'llama-3.3-70b-versatile', url: 'https://api.groq.com/openai/v1/chat/completions', note: 'Get a free ultra-fast Groq key at console.groq.com/keys and paste it below.' },
      ollama: { provider: 'ollama', model: 'llama3.2', url: 'http://localhost:11434/api/chat', note: 'Runs locally on your computer with zero cloud calls (requires Ollama running locally).' },
    };
    $$('[data-llm-preset]').forEach((btn) => btn.addEventListener('click', () => {
      const cfg = presetConfig[btn.dataset.llmPreset];
      if (!cfg) return;
      $('#llmProvider').value = cfg.provider;
      $('#llmModel').value = cfg.model;
      if (cfg.url) $('#llmOllamaUrl').value = cfg.url;
      const noteEl = $('#llmPresetNote');
      if (noteEl) { noteEl.style.display = 'block'; noteEl.textContent = cfg.note; }
    }));

    // Forms
    $('#triageForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const pet = getActivePet();
      if (!pet) return;
      try {
        const res = await api('/api/triage', {
          method: 'POST',
          body: JSON.stringify({
            pet_id: pet.id,
            chief_complaint: $('#trChief').value,
            appetite: $('#trAppetite').value,
            drinking: $('#trDrinking').value,
            bathroom: $('#trBathroom').value,
            energy: $('#trEnergy').value,
            injuries: $('#trInjuries').value,
            medications_exposure: $('#trMeds').value,
          }),
        });
        closeModal('triageModal');
        await loadBootstrap();
        if (res.urgency === 'Now') triggerEmergencyBanner(res.red_flags || [{ category: 'Structured Triage: NOW' }]);
        showToast(`Triage classified: ${res.urgency}`);
      } catch (err) {
        showToast(err.message);
      }
    });

    $('#petWeight')?.addEventListener('input', updateWeightSanityHint);
    $('#petWeightUnit')?.addEventListener('change', (e) => {
      const inp = $('#petWeight');
      const v = Number(inp?.value || 0);
      if (v > 0) {
        inp.value = e.target.value === 'lbs'
          ? (v * 2.20462).toFixed(2)
          : (v / 2.20462).toFixed(3).replace(/\.?0+$/, '');
      }
      updateWeightSanityHint();
    });

    const validateWizardStep2 = () => {
      const nm = ($('#petName')?.value || '').trim();
      const wt = Number($('#petWeight')?.value || 0);
      if (!nm) {
        setPetWizardStep(2);
        $('#petName')?.focus();
        showToast('Please enter a pet name first');
        return false;
      }
      if (!(wt > 0)) {
        setPetWizardStep(2);
        $('#petWeight')?.focus();
        showToast('Please enter a valid positive weight');
        return false;
      }
      return true;
    };

    $('#btnWizNext1')?.addEventListener('click', () => setPetWizardStep(2));
    $('#btnWizBack2')?.addEventListener('click', () => setPetWizardStep(1));
    $('#btnWizNext2')?.addEventListener('click', () => {
      if (validateWizardStep2()) setPetWizardStep(3);
    });
    $('#btnWizBack3')?.addEventListener('click', () => setPetWizardStep(2));
    $$('[data-wiz-goto]').forEach((btn) => btn.addEventListener('click', () => {
      const target = Number(btn.dataset.wizGoto);
      if (target === 3 && !validateWizardStep2()) return;
      setPetWizardStep(target);
    }));

    $('#petConditions')?.addEventListener('input', debounce(() => renderBreedRiskChips(), 160));
    $('#btnAddAllBreedRisks')?.addEventListener('click', () => {
      const br = getBreedObj(state.formSpecies, state.formBreed);
      const risks = getBreedRiskList(br);
      const inp = $('#petConditions');
      if (!inp || !risks.length) return;
      const existing = inp.value.split(',').map((s) => s.trim()).filter(Boolean);
      for (const r of risks) {
        if (!existing.some((e) => e.toLowerCase() === r.toLowerCase())) existing.push(r);
      }
      inp.value = existing.join(', ');
      renderBreedRiskChips(br);
      showToast(`Added ${br.name} health watchouts`);
    });

    $('#petProfileForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      if (!validateWizardStep2()) return;
      const pid = $('#petIdInput').value;
      const rawWeight = Number($('#petWeight').value || 1);
      const unit = $('#petWeightUnit')?.value || 'kg';
      const weightKg = unit === 'lbs' ? Number((rawWeight / 2.20462).toFixed(3)) : rawWeight;
      const payload = {
        name: $('#petName').value.trim(),
        species: state.formSpecies,
        breed: state.formBreed,
        age_years: Number($('#petAge').value || 1),
        age_stage: $('#petStage').value,
        weight_kg: weightKg,
        activity_level: $('#petActivity').value,
        allergies: $('#petAllergies').value.trim(),
        conditions: $('#petConditions').value.trim(),
        medications: $('#petMedications').value.trim(),
        food: $('#petFood').value.trim(),
        lifestyle: $('#petLifestyle').value.trim(),
      };
      try {
        if (pid) {
          await api(`/api/pets/${pid}`, { method: 'PUT', body: JSON.stringify(payload) });
          state.activePetId = Number(pid);
          showToast(`Updated ${payload.name}'s profile`);
        } else {
          const res = await api('/api/pets', { method: 'POST', body: JSON.stringify(payload) });
          state.activePetId = res.pet.id;
          showToast(`Created ${payload.name}'s profile`);
        }
        await loadBootstrap();
      } catch (err) {
        showToast(err.message);
      }
    });

    $('#reminderForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const pet = getActivePet();
      if (!pet) return;
      await api('/api/reminders', {
        method: 'POST',
        body: JSON.stringify({
          pet_id: pet.id,
          reminder_type: $('#remType').value,
          title: $('#remTitle').value,
          dosage: $('#remDosage').value,
          frequency: $('#remFreq').value,
          next_due: $('#remDue').value,
          refills_left: Number($('#remRefills').value || 1),
        }),
      });
      e.target.reset();
      await loadBootstrap();
      showToast('Reminder added');
    });

    $('#recordForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const pet = getActivePet();
      if (!pet) return;
      const fileInput = $('#recFile').files[0];
      let attachData = '';
      let attachName = '';
      if (fileInput) {
        attachName = fileInput.name;
        attachData = await new Promise((resolve) => {
          const r = new FileReader();
          r.onload = (ev) => resolve(ev.target.result || '');
          r.readAsDataURL(fileInput);
        });
      }
      await api('/api/records', {
        method: 'POST',
        body: JSON.stringify({
          pet_id: pet.id,
          record_type: $('#recType').value,
          title: $('#recTitle').value,
          record_date: $('#recDate').value,
          weight_kg: $('#recWeight').value || null,
          notes: $('#recNotes').value,
          attachment_name: attachName,
          attachment_data: attachData,
        }),
      });
      e.target.reset();
      await loadBootstrap();
      showToast('Health record saved');
    });

    $('#btnRecalcNutrition').addEventListener('click', () => loadNutritionForActivePet(getActivePet()));

    $('#habitForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const pet = getActivePet();
      if (!pet) return;
      await api('/api/habits', {
        method: 'POST',
        body: JSON.stringify({
          pet_id: pet.id,
          category: $('#habCategory').value,
          mood: $('#habMood').value,
          appetite_score: $('#habAppetite').value,
          stool_quality: $('#habStool').value,
          summary: $('#habSummary').value,
          reaction_notes: $('#habReactions').value,
        }),
      });
      e.target.reset();
      await loadBootstrap();
      showToast('Logged to habit timeline');
    });

    $('#insuranceForm')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      const pet = getActivePet();
      if (!pet) return;
      await api('/api/insurance', {
        method: 'POST',
        body: JSON.stringify({
          pet_id: pet.id,
          provider: $('#insProvider').value.trim(),
          policy_number: $('#insPolicyNo').value.trim(),
          monthly_premium: Number($('#insPremium').value || 0),
          annual_deductible: Number($('#insDeductible').value || 0),
          coverage_pct: Number($('#insCoverage').value || 80),
          renewal_date: $('#insRenewal').value,
          emergency_phone: $('#insPhone').value.trim(),
          notes: $('#insNotes').value.trim(),
        }),
      });
      await loadBootstrap();
      showToast(`Saved insurance policy for ${pet.name}`);
    });

    $('#expenseForm')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      const pet = getActivePet();
      if (!pet) return;
      await api('/api/expenses', {
        method: 'POST',
        body: JSON.stringify({
          pet_id: pet.id,
          category: $('#expCategory').value,
          title: $('#expTitle').value.trim(),
          amount: Number($('#expAmount').value || 0),
          expense_date: $('#expDate').value,
          claim_status: $('#expClaimStatus').value,
          reimbursed: Number($('#expReimbursed').value || 0),
        }),
      });
      e.target.reset();
      await loadBootstrap();
      showToast('Expense logged');
    });

    $('#behaviorTriageForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const pet = getActivePet();
      if (!pet) return;
      const res = await api('/api/behavior-triage', {
        method: 'POST',
        body: JSON.stringify({
          pet_id: pet.id,
          behavior_desc: $('#btDesc').value,
          onset: $('#btOnset').value,
          touch_sensitive: $('#btTouch').checked,
          appetite_change: $('#btAppetite').checked,
        }),
      });
      $('#behaviorTriageResult').innerHTML = `
        <div class="glass-card" style="padding:12px; font-size:0.83rem;">
          <span class="urgency-pill urgency-${escapeHtml(res.urgency)}">${escapeHtml(res.urgency)}</span>
          <strong style="margin-left:6px;">${escapeHtml(res.classification)}</strong>
          ${res.medical_flags.length ? `<ul style="margin:6px 0; padding-left:18px; color:#be123c;">${res.medical_flags.map((f) => `<li>${escapeHtml(f)}</li>`).join('')}</ul>` : ''}
          <ul style="margin:6px 0 0; padding-left:18px;">${res.next_steps.map((s) => `<li>${escapeHtml(s)}</li>`).join('')}</ul>
        </div>
      `;
    });

    $('#behaviorLogForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const pet = getActivePet();
      if (!pet) return;
      await api('/api/behaviors', {
        method: 'POST',
        body: JSON.stringify({
          pet_id: pet.id,
          title: $('#blTitle').value,
          trigger_text: $('#blTrigger').value,
          outcome: $('#blOutcome').value,
        }),
      });
      e.target.reset();
      await loadBootstrap();
      showToast('Behavior log saved');
    });

    $('#kbSearchInput').addEventListener('input', debounce(() => renderSafetyTab(), 140));

    $('#handoffForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const pet = getActivePet();
      if (!pet) return;
      try {
        const res = await api('/api/handoffs', {
          method: 'POST',
          body: JSON.stringify({
            pet_id: pet.id,
            urgency: $('#hoUrgency').value,
            reason: $('#hoReason').value,
          }),
        });
        $('#handoffPreviewBox').innerHTML = `
          <div class="glass-card" style="padding:12px;">
            <strong style="color:#047857;">Queued for Veterinarian (Case #${res.handoff.id})</strong>
            <pre style="white-space:pre-wrap; font-family:inherit; font-size:0.78rem; margin:8px 0;">${escapeHtml(res.handoff.summary_text)}</pre>
            <button type="button" class="btn-soft btn-sm" id="btnCopyHandoff">Copy Summary</button>
          </div>
        `;
        $('#btnCopyHandoff').addEventListener('click', async () => {
          const copied = await copyTextSafely(res.handoff.summary_text);
          showToast(copied ? 'Clinical handoff summary copied' : 'Summary ready to select & copy');
        });
        await loadBootstrap();
      } catch (err) {
        showToast(err.message);
      }
    });

    $('#llmSettingsForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const payload = {
        llm_provider: $('#llmProvider').value,
        llm_model: $('#llmModel').value.trim(),
        ollama_url: $('#llmOllamaUrl').value.trim(),
        internet_search_enabled: $('#llmInternetSearch')?.checked ?? true,
      };
      if (state.settings.client_key_input_enabled) {
        const apiKeyVal = $('#llmApiKey')?.value.trim() || '';
        payload.llm_api_key = apiKeyVal || '__KEEP__';
      }
      try {
        await api('/api/settings/llm', {
          method: 'PUT',
          body: JSON.stringify(payload),
        });
        if ($('#llmApiKey')) $('#llmApiKey').value = '';
        closeModal('llmModal');
        await loadBootstrap();
        showToast('LLM model configuration saved');
      } catch (err) {
        showToast(err.message);
      }
    });

    $('#btnPurgeLegacyKey')?.addEventListener('click', async () => {
      try {
        await api('/api/settings/llm-key', { method: 'DELETE' });
        await loadBootstrap();
        showToast('Legacy SQLite API key purged');
      } catch (err) {
        showToast(err.message);
      }
    });

    // ---------- WebCrypto AES-256-GCM Encrypted Backup & One-Tap Restore ----------
    const bufToB64 = (buf) => {
      const bytes = new Uint8Array(buf);
      let bin = '';
      for (let i = 0; i < bytes.length; i += 8192) {
        bin += String.fromCharCode(...bytes.subarray(i, i + 8192));
      }
      return btoa(bin);
    };
    const b64ToBuf = (b64) => {
      const bin = atob(b64);
      const bytes = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
      return bytes;
    };
    const deriveAesKey = async (passphrase, saltBytes, iterations = 150000) => {
      const enc = new TextEncoder();
      const baseKey = await window.crypto.subtle.importKey('raw', enc.encode(passphrase), 'PBKDF2', false, ['deriveKey']);
      return window.crypto.subtle.deriveKey(
        { name: 'PBKDF2', salt: saltBytes, iterations, hash: 'SHA-256' },
        baseKey,
        { name: 'AES-GCM', length: 256 },
        false,
        ['encrypt', 'decrypt']
      );
    };
    const encryptBackupVault = async (vaultObj, passphrase) => {
      const salt = window.crypto.getRandomValues(new Uint8Array(16));
      const iv = window.crypto.getRandomValues(new Uint8Array(12));
      const key = await deriveAesKey(passphrase, salt, 150000);
      const plaintext = new TextEncoder().encode(JSON.stringify(vaultObj));
      const cipherBuf = await window.crypto.subtle.encrypt({ name: 'AES-GCM', iv }, key, plaintext);
      return {
        format: 'furry-friend-encrypted-v1',
        kdf: 'PBKDF2-SHA256',
        iterations: 150000,
        cipher: 'AES-256-GCM',
        created_at: new Date().toISOString(),
        salt_b64: bufToB64(salt),
        iv_b64: bufToB64(iv),
        ciphertext_b64: bufToB64(cipherBuf),
      };
    };
    const decryptBackupVault = async (envelope, passphrase) => {
      const salt = b64ToBuf(envelope.salt_b64);
      const iv = b64ToBuf(envelope.iv_b64);
      const cipherBytes = b64ToBuf(envelope.ciphertext_b64);
      const key = await deriveAesKey(passphrase, salt, Number(envelope.iterations) || 150000);
      const plainBuf = await window.crypto.subtle.decrypt({ name: 'AES-GCM', iv }, key, cipherBytes);
      return JSON.parse(new TextDecoder().decode(plainBuf));
    };
    const restoreVaultPayload = async (payload) => {
      const res = await api('/api/privacy/import', {
        method: 'POST',
        body: JSON.stringify(payload),
      });
      const firstId = res.restored_pets?.[0]?.id;
      if (firstId) state.activePetId = firstId;
      await loadBootstrap(Boolean(firstId));
      const c = res.counts || {};
      showToast(`Restored ${c.pets || 0} pet(s), ${c.records || 0} records, ${c.reminders || 0} reminders`);
    };

    $('#btnExportEncryptedBackup')?.addEventListener('click', () => {
      if (!window.crypto?.subtle) {
        return showToast('WebCrypto encryption requires HTTPS or localhost. Use Export Active Pet JSON over LAN HTTP.');
      }
      $('#backupPass1').value = '';
      $('#backupPass2').value = '';
      openModal('backupModal');
    });

    $('#backupEncryptForm')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      const p1 = $('#backupPass1').value;
      const p2 = $('#backupPass2').value;
      if (p1.length < 6) return showToast('Passphrase must be at least 6 characters.');
      if (p1 !== p2) return showToast('Passphrases do not match.');
      try {
        const vault = await api('/api/privacy/export-all');
        const encrypted = await encryptBackupVault(vault, p1);
        const blob = new Blob([JSON.stringify(encrypted, null, 2)], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `furry-friend-backup-${new Date().toISOString().slice(0, 10)}.ffbackup.json`;
        a.click();
        URL.revokeObjectURL(url);
        $('#backupPass1').value = '';
        $('#backupPass2').value = '';
        closeModal('backupModal');
        showToast(`Encrypted backup created (${vault.pets?.length || 0} pet(s))`);
      } catch (err) {
        showToast(err.message);
      }
    });

    let pendingEncryptedEnvelope = null;
    $('#importBackupFile')?.addEventListener('change', async (e) => {
      const file = e.target.files?.[0];
      e.target.value = '';
      if (!file) return;
      try {
        const txt = await file.text();
        const parsed = JSON.parse(txt);
        if (parsed?.format === 'furry-friend-encrypted-v1') {
          if (!window.crypto?.subtle) {
            return showToast('Decrypting encrypted backups requires HTTPS or localhost.');
          }
          pendingEncryptedEnvelope = parsed;
          const sumEl = $('#restoreDecryptSummary');
          if (sumEl) {
            sumEl.textContent = `Encrypted backup created ${(parsed.created_at || '').slice(0, 19).replace('T', ' ')}. Enter your passphrase to decrypt and restore.`;
          }
          $('#restorePass').value = '';
          openModal('restoreDecryptModal');
          return;
        }
        if (parsed?.pet || Array.isArray(parsed?.pets)) {
          await restoreVaultPayload(parsed);
          return;
        }
        showToast('Unrecognized backup JSON format');
      } catch (err) {
        showToast(`Could not read backup: ${err.message}`);
      }
    });

    $('#restoreDecryptForm')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      if (!pendingEncryptedEnvelope) return;
      const pass = $('#restorePass').value;
      try {
        const plain = await decryptBackupVault(pendingEncryptedEnvelope, pass);
        pendingEncryptedEnvelope = null;
        $('#restorePass').value = '';
        closeModal('restoreDecryptModal');
        await restoreVaultPayload(plain);
      } catch (_) {
        showToast('Incorrect passphrase or corrupted encrypted backup');
      }
    });

    const savePrivacy = async () => {
      await api('/api/settings/privacy', {
        method: 'PUT',
        body: JSON.stringify({
          privacy_personalization: $('#privPersonalize').checked,
          privacy_photo_retention: $('#privPhoto').checked,
          privacy_vet_sharing: $('#privVetShare').checked,
        }),
      });
      await loadBootstrap();
      showToast('Privacy preferences updated');
    };
    $('#privPersonalize').addEventListener('change', savePrivacy);
    $('#privPhoto').addEventListener('change', savePrivacy);
    $('#privVetShare').addEventListener('change', savePrivacy);

    $('#btnExportVetPdf')?.addEventListener('click', openVetReportModal);
    $('#btnExportVetPdfSafety')?.addEventListener('click', openVetReportModal);
    $('#btnPrintVetReport')?.addEventListener('click', () => {
      const printRoot = $('#vetReportPrintRoot');
      const content = $('#vetReportContent');
      if (printRoot && content) {
        printRoot.innerHTML = `<div class="vet-report-sheet">${content.innerHTML}</div>`;
      }
      window.print();
    });

    $('#btnExportPetJson').addEventListener('click', async () => {
      const pet = getActivePet();
      if (!pet) return;
      const data = await api(`/api/privacy/export/${pet.id}`);
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `furry-friend-${pet.name.toLowerCase()}.json`;
      a.click();
      URL.revokeObjectURL(url);
      showToast('Exported pet data JSON');
    });

    $('#btnWipePetHistory').addEventListener('click', async () => {
      const pet = getActivePet();
      if (!pet || !confirm(`Wipe all chat, health, habit, and behavior history for ${pet.name}?`)) return;
      await api(`/api/privacy/wipe/${pet.id}`, { method: 'DELETE' });
      await loadBootstrap();
      showToast(`History wiped for ${pet.name}`);
    });

    $('#btnDeleteActivePet').addEventListener('click', async () => {
      const pet = getActivePet();
      if (!pet || !confirm(`Permanently delete ${pet.name} and all records?`)) return;
      await api(`/api/pets/${pet.id}`, { method: 'DELETE' });
      await loadBootstrap(false);
      showToast(`Deleted ${pet.name}`);
    });

    // ---------- Account, Household Sharing & Cloud Mirror Sync ----------
    $('#btnAuthModal')?.addEventListener('click', () => {
      renderAuthStatus();
      openModal('authModal');
    });

    $$('#authSubtabs [data-auth-tab]').forEach((btn) => btn.addEventListener('click', () => {
      $$('#authSubtabs [data-auth-tab]').forEach((b) => b.classList.toggle('active', b === btn));
      const mode = btn.dataset.authTab;
      if ($('#authLoginForm')) $('#authLoginForm').style.display = mode === 'login' ? 'block' : 'none';
      if ($('#authRegisterForm')) $('#authRegisterForm').style.display = mode === 'register' ? 'block' : 'none';
    }));

    $('#authLoginForm')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      try {
        await api('/api/auth/login', {
          method: 'POST',
          body: JSON.stringify({
            email: $('#loginEmail').value.trim(),
            password: $('#loginPassword').value,
          }),
        });
        $('#loginPassword').value = '';
        await loadBootstrap(false);
        showToast(`Signed in as ${state.user?.display_name || 'owner'}`);
      } catch (err) {
        showToast(err.message);
      }
    });

    $('#authRegisterForm')?.addEventListener('submit', async (e) => {
      e.preventDefault();
      try {
        await api('/api/auth/register', {
          method: 'POST',
          body: JSON.stringify({
            display_name: $('#regName').value.trim(),
            email: $('#regEmail').value.trim(),
            password: $('#regPassword').value,
            invite_code: $('#regInvite').value.trim(),
            claim_guest_pets: $('#regClaimGuest')?.checked ?? true,
          }),
        });
        $('#regPassword').value = '';
        await loadBootstrap(false);
        showToast(`Account created for ${state.user?.display_name || 'owner'}`);
      } catch (err) {
        showToast(err.message);
      }
    });

    $('#btnCopyInviteCode')?.addEventListener('click', async () => {
      const code = state.user?.invite_code || '';
      if (!code) return;
      const ok = await copyTextSafely(code);
      showToast(ok ? `Copied invite code ${code}` : `Invite code: ${code}`);
    });

    $('#btnRotateInviteCode')?.addEventListener('click', async () => {
      try {
        const res = await api('/api/auth/household/rotate-code', { method: 'POST', body: '{}' });
        state.user = res.user;
        renderAuthStatus();
        showToast(`New invite code: ${res.invite_code}`);
      } catch (err) {
        showToast(err.message);
      }
    });

    $('#btnJoinHousehold')?.addEventListener('click', async () => {
      const code = ($('#joinHouseholdCodeInput')?.value || '').trim().toUpperCase();
      if (!code) return showToast('Enter a household invite code');
      try {
        await api('/api/auth/household/join', {
          method: 'POST',
          body: JSON.stringify({ invite_code: code }),
        });
        $('#joinHouseholdCodeInput').value = '';
        await loadBootstrap(false);
        showToast(`Joined household ${state.user?.household_name || code}`);
      } catch (err) {
        showToast(err.message);
      }
    });

    $('#btnSaveLocalMirror')?.addEventListener('click', async () => {
      try {
        const vault = await api('/api/privacy/export-all');
        localStorage.setItem('furry_friend_vault_mirror', JSON.stringify(vault));
        renderAuthStatus();
        showToast(`Saved browser mirror (${vault.pets?.length || 0} pets)`);
      } catch (err) {
        showToast(err.message);
      }
    });

    $('#btnPushMirrorToServer')?.addEventListener('click', async () => {
      try {
        const raw = localStorage.getItem('furry_friend_vault_mirror');
        if (!raw) return showToast('No browser mirror found yet. Click Save Browser Mirror first.');
        const vault = JSON.parse(raw);
        const res = await api('/api/privacy/import', {
          method: 'POST',
          body: JSON.stringify(vault),
        });
        await loadBootstrap(false);
        showToast(`Synced ${res.counts?.pets || 0} pet(s) to server`);
      } catch (err) {
        showToast(err.message);
      }
    });

    $('#btnLogout')?.addEventListener('click', async () => {
      await api('/api/auth/logout', { method: 'POST', body: '{}' });
      await loadBootstrap(false);
      closeModal('authModal');
      showToast('Signed out to Guest mode');
    });
  }

  async function bootWithColdStart() {
    const overlay = $('#coldStartOverlay');
    const statusEl = $('#coldStartStatus');
    const timerEl = $('#coldStartTimer');
    const actionsEl = $('#coldStartActions');
    const retryBtn = $('#btnRetryColdStart');
    const snapBtn = $('#btnLoadOfflineSnapshot');

    let hasSnap = false;
    try { hasSnap = Boolean(localStorage.getItem('furry_friend_offline_snapshot')); } catch (_) {}
    if (snapBtn && hasSnap) snapBtn.style.display = 'inline-flex';

    const hideOverlay = () => {
      if (overlay) overlay.classList.add('hidden');
    };

    const startTime = Date.now();
    let timerInt = setInterval(() => {
      const secs = Math.floor((Date.now() - startTime) / 1000);
      if (timerEl) timerEl.textContent = `Elapsed: ${secs}s`;
      if (secs >= 3 && statusEl) {
        statusEl.textContent = 'Waking Furry Friend server — Render free-tier instances sleep after inactivity (~15–40s)…';
      }
    }, 500);

    const tryConnect = async () => {
      if (actionsEl) actionsEl.style.display = 'none';
      for (let attempt = 0; attempt < 8; attempt++) {
        try {
          await loadBootstrap(false);
          clearInterval(timerInt);
          hideOverlay();
          return true;
        } catch (_) {
          if (attempt < 7) {
            await new Promise((r) => setTimeout(r, 2500));
          }
        }
      }
      clearInterval(timerInt);
      if (statusEl) statusEl.textContent = 'Server is still waking up or offline.';
      if (actionsEl) actionsEl.style.display = 'flex';
      return false;
    };

    retryBtn?.addEventListener('click', () => {
      if (statusEl) statusEl.textContent = 'Retrying server connection…';
      tryConnect();
    });
    snapBtn?.addEventListener('click', () => {
      try {
        const raw = localStorage.getItem('furry_friend_offline_snapshot');
        if (!raw) return;
        const snap = JSON.parse(raw);
        applyBootstrapData(snap, false);
        hideOverlay();
        showToast('Loaded cached offline snapshot (read-only until server reconnects)');
      } catch (_) {}
    });

    await tryConnect();
  }

  document.addEventListener('DOMContentLoaded', async () => {
    initTheme();
    initNatureParticles();
    initSpatial3DStudio();
    bindEvents();
    if ('serviceWorker' in navigator) {
      navigator.serviceWorker.register('/sw.js').catch(() => {});
    }
    await bootWithColdStart();
    window.Pet3DEngine?.updateFraming();
    const active = getActivePet();
    if (active) populatePetForm(active);

    // Lightweight keep-alive ping every 10 minutes while tab is visible
    setInterval(() => {
      if (document.visibilityState === 'visible') {
        fetch('/healthz', { cache: 'no-store' }).catch(() => {});
      }
    }, 10 * 60 * 1000);
  });
})();
