/**
 * Furry Friend — Frontend Application Controller
 */
(() => {
  'use strict';

  const state = {
    catalog: {},
    vaccineTemplates: {},
    trainingPlans: [],
    postVisitProtocols: [],
    knowledgeBase: [],
    emergencyDirectory: { hotlines: [], regional_hospitals: [] },
    pets: [],
    petData: {},
    settings: {},
    networkUrls: [],
    imageEngine: '',
    activePetId: null,
    explorerSpecies: 'dog',
    formSpecies: 'dog',
    formBreed: 'golden_retriever',
    pendingImageDataUrl: '',
  };

  const $ = (sel) => document.querySelector(sel);
  const $$ = (sel) => Array.from(document.querySelectorAll(sel));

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

  function formatMarkdown(md) {
    let text = escapeHtml(md || '');
    const lines = text.split('\n');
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

  function inlineMd(s) {
    return s
      .replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>')
      .replace(/`([^`]+)`/g, '<code>$1</code>')
      .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
      .replace(/\*(.+?)\*/g, '<em>$1</em>');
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

  // ---------- Bootstrap & Refresh ----------
  async function loadBootstrap(preservePetId = true) {
    const data = await api('/api/bootstrap');
    state.catalog = data.species_catalog;
    state.vaccineTemplates = data.vaccine_templates;
    state.trainingPlans = data.training_plans;
    state.postVisitProtocols = data.post_visit_protocols;
    state.knowledgeBase = data.knowledge_base;
    state.emergencyDirectory = data.emergency_directory;
    state.pets = data.pets;
    state.petData = data.pet_data;
    state.settings = data.settings;
    state.networkUrls = data.network_urls || [];
    state.imageEngine = data.image_engine || '';

    if (!preservePetId || !state.pets.some((p) => p.id === state.activePetId)) {
      state.activePetId = state.pets[0]?.id || null;
    }
    renderAll();
  }

  function renderAll() {
    renderSidebarPets();
    renderTopbar();
    renderLlmStatus();
    renderChat();
    renderProfilesTab();
    renderWellnessTab();
    renderBehaviorTab();
    renderSafetyTab();
  }

  // ---------- Sidebar & Topbar ----------
  function renderSidebarPets() {
    const list = $('#sidebarPetList');
    const mobileSel = $('#mobilePetSelect');
    if (!state.pets.length) {
      list.innerHTML = `<div style="font-size:0.8rem; color:var(--ink-muted); padding:6px;">No pets yet. Add one!</div>`;
      if (mobileSel) mobileSel.innerHTML = `<option value="">No pets</option>`;
      return;
    }
    if (mobileSel) {
      mobileSel.innerHTML = state.pets.map((p) => `<option value="${p.id}" ${p.id === state.activePetId ? 'selected' : ''}>🐾 ${escapeHtml(p.name)}</option>`).join('');
    }
    list.innerHTML = state.pets.map((p) => {
      const spLabel = state.catalog[p.species]?.label || p.species;
      const br = getBreedObj(p.species, p.breed);
      return `
        <button class="pet-pill ${p.id === state.activePetId ? 'active' : ''}" data-pet-id="${p.id}">
          ${PetIcons.render(p.species, p.breed, 36)}
          <div class="pet-pill-meta">
            <div class="pet-pill-name">${escapeHtml(p.name)}</div>
            <div class="pet-pill-sub">${escapeHtml(br.name)} • ${escapeHtml(spLabel)}</div>
          </div>
        </button>
      `;
    }).join('');

    list.querySelectorAll('.pet-pill').forEach((btn) => {
      btn.addEventListener('click', () => {
        state.activePetId = Number(btn.dataset.petId);
        renderAll();
        showToast(`Switched to ${getActivePet()?.name}`);
      });
    });
  }

  function renderTopbar() {
    const pet = getActivePet();
    if (!pet) {
      $('#topbarPetIcon').innerHTML = PetIcons.render('dog', 'golden_retriever', 44);
      $('#topbarPetName').textContent = 'Create Your First Pet';
      $('#topbarPetBadge').textContent = 'No Pet Selected';
      $('#topbarPetMeta').innerHTML = `<span class="meta-chip">Go to Pets &amp; Breeds to create a profile</span>`;
      return;
    }
    const spLabel = state.catalog[pet.species]?.label || pet.species;
    const br = getBreedObj(pet.species, pet.breed);
    $('#topbarPetIcon').innerHTML = PetIcons.render(pet.species, pet.breed, 46);
    $('#topbarPetName').textContent = pet.name;
    $('#topbarPetBadge').textContent = `${spLabel} • ${br.name}`;
    $('#topbarPetMeta').innerHTML = `
      <span class="meta-chip">🎂 ${pet.age_years} yrs (${escapeHtml(pet.age_stage)})</span>
      <span class="meta-chip">⚖️ ${pet.weight_kg} kg</span>
      <span class="meta-chip">⚠️ Allergies: ${escapeHtml(pet.allergies || 'None')}</span>
      <span class="meta-chip">💊 Meds: ${escapeHtml(pet.medications || 'None')}</span>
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
    const webOn = state.settings.internet_search_enabled !== 'false';
    const webChk = $('#llmInternetSearch');
    if (webChk) webChk.checked = webOn;
    const webBadge = $('#webGroundedBadge');
    if (webBadge) {
      webBadge.textContent = prov === 'builtin' ? '📘 Offline Engine' : '🤖 Active AI';
      webBadge.className = `tag ${prov === 'builtin' ? 'tag-amber' : 'tag-mint'}`;
    }
    $('#llmKeyHint').textContent = state.settings.llm_api_key_masked
      ? `Saved key: ${state.settings.llm_api_key_masked} (leave blank to keep)`
      : 'No key saved yet (environment variables GEMINI_API_KEY / OPENAI_API_KEY also supported).';
    const lanBox = $('#lanUrlsBox');
    if (lanBox) {
      lanBox.innerHTML = state.networkUrls.length
        ? state.networkUrls.map((u) => `<div><code>${escapeHtml(u)}</code></div>`).join('') +
          `<div style="margin-top:4px; font-size:0.74rem; color:var(--ink-muted);">Image Analyzer: ${escapeHtml(state.imageEngine || 'Built-in')}</div>`
        : '<code>http://127.0.0.1:8080</code>';
    }
  }

  // ---------- Chat & Triage ----------
  function renderChat() {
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
          ? `<span class="tag tag-rose" title="Diet mismatch detected for ${escapeHtml(pet.species)}">⚠️ Diet Alert: ${escapeHtml(pet.food)}</span>`
          : `<span class="tag" title="Diet">${escapeHtml(pet.food)}</span>`);
      }
      if (!chips.length) chips.push(`<span class="tag tag-mint">Healthy baseline</span>`);
      ctxCard.innerHTML = chips.join('');

      // Dynamically tailor quick prompt chips to the active pet & species
      const spPrompts = {
        rabbit: [
          ['🥣 Safe hay & greens', `What is the right daily diet and hay portion for ${pet.name}?`],
          ['💩 Poop / GI check', `${pet.name} hasn't eaten hay or pooped much today. What should I check?`],
          ['🥕 Safe treats', `Which veggies and fruits can ${pet.name} safely eat as treats?`],
          ['👂 Ear & head check', `${pet.name} is shaking their head or scratching ears. Is it serious?`],
          ['🩺 Wellness summary', `Give me a quick care summary for ${pet.name}`],
        ],
        fish: [
          ['💧 Water parameters', `What water temperature and ammonia levels should ${pet.name} have?`],
          ['🍽️ Feeding amount', `How much and how often should I feed ${pet.name}?`],
          ['🫧 Swimming / fins', `${pet.name} looks lethargic or has frayed fins. What should I check?`],
          ['🩺 Tank summary', `Give me a quick care summary for ${pet.name}`],
        ],
        bird: [
          ['🥗 Pellets & veggies', `What is the healthiest daily diet for ${pet.name}?`],
          ['🚫 Toxic foods check', `Which household foods and fumes are dangerous for ${pet.name}?`],
          ['🪶 Feathers & breathing', `${pet.name} seems fluffed up and sleepy. What should I check?`],
          ['🐾 Biting / behavior', `How do I calmly train and enrich ${pet.name}?`],
        ],
        reptile: [
          ['☀️ Heat & UVB check', `What basking temperature and UVB setup does ${pet.name} need?`],
          ['🥗 Safe diet & calcium', `What should ${pet.name} eat and how often?`],
          ['🧬 Shedding / appetite', `${pet.name} isn't eating well lately. What should I check?`],
          ['🩺 Habitat summary', `Give me a quick care summary for ${pet.name}`],
        ],
      };
      const defaultChips = [
        ['🍽️ Not eating', `${pet.name} hasn't eaten breakfast today and seems sleepy. What should I check?`],
        ['🥣 Diet & portion', `What is the right daily food portion and safe treats for ${pet.name}?`],
        ['👂 Ear itch', `${pet.name} is scratching their ears and shaking their head.`],
        ['💉 Post-vaccine', `How should I care for ${pet.name} for 48 hours after vaccinations?`],
        ['🐾 Pain vs behavior', `Is sudden biting or hiding a sign of pain or normal behavior for ${pet.name}?`],
      ];
      const activeSet = spPrompts[pet.species] || defaultChips;
      const qpBox = $('#quickPrompts');
      if (qpBox) {
        qpBox.innerHTML = activeSet.map(([lbl, pr]) =>
          `<button class="quick-chip" data-prompt="${escapeHtml(pr)}">${escapeHtml(lbl)}</button>`
        ).join('');
        qpBox.querySelectorAll('.quick-chip').forEach((c) => c.addEventListener('click', () => sendChatMessage(c.dataset.prompt)));
      }
    }

    if (!bucket.messages.length) {
      box.innerHTML = `<div style="text-align:center; padding:36px; color:var(--ink-muted);">Ask anything about ${escapeHtml(pet?.name || 'your pet')} below, or drop a photo for a quick check.</div>`;
      return;
    }

    box.innerHTML = bucket.messages.map((m, idx) => {
      const isUser = m.role === 'user';
      const urgencyHtml = !isUser && m.urgency
        ? `<span class="urgency-pill urgency-${escapeHtml(m.urgency)}">${m.urgency === 'Now' ? '🚨' : m.urgency === 'Soon' ? '⏱️' : '👁️'} ${escapeHtml(m.urgency)}</span>`
        : '';
      const srcList = !isUser && Array.isArray(m.sources) ? m.sources : [];
      const sourcesHtml = srcList.length
        ? `<span class="source-badge" title="${escapeHtml(srcList.map((s) => `${s.source_type}: ${s.source_title}`).join('\n'))}">📚 ${srcList.length} Vet ${srcList.length === 1 ? 'Guide' : 'Guides'}</span>`
        : '';
      const speakHtml = !isUser && ('speechSynthesis' in window)
        ? `<button type="button" class="source-badge speak-btn" data-speak-idx="${idx}" title="Read answer aloud">🔊 Listen</button>`
        : '';
      const hasSavedKey = Boolean(state.settings.llm_api_key_masked);
      const engineHtml = !isUser && m.engine_used === 'Online LLM'
        ? `<span class="source-badge" title="Answered by active online AI model">🤖 Online LLM</span>`
        : (!isUser && !hasSavedKey && m.engine_used === 'Clinical Engine'
          ? `<button type="button" class="source-badge open-llm-btn" title="Public AI quota hit or offline — tap to paste free Gemini/Groq key">⚡ Setup Online LLM</button>`
          : '');
      const imgHtml = m.image_preview
        ? `<div style="margin-bottom:8px;"><img src="${m.image_preview}" alt="Uploaded check" style="max-width:210px; border-radius:12px; border:1px solid rgba(255,255,255,0.8);" /><div style="font-size:0.72rem; opacity:0.85;">Area: ${escapeHtml(m.body_area || 'general')}</div></div>`
        : '';

      return `
        <div class="msg-row ${isUser ? 'user' : 'assistant'}">
          ${!isUser && pet ? PetIcons.render(pet.species, pet.breed, 34) : ''}
          <div class="msg-bubble">
            ${imgHtml}
            ${isUser ? `<p>${escapeHtml(m.content)}</p>` : formatMarkdown(m.content)}
            ${(urgencyHtml || sourcesHtml || speakHtml || engineHtml) ? `<div class="msg-meta">${urgencyHtml}${engineHtml}${sourcesHtml}${speakHtml}</div>` : ''}
          </div>
        </div>
      `;
    }).join('');
    box.querySelectorAll('[data-speak-idx]').forEach((btn) => btn.addEventListener('click', () => {
      const m = bucket.messages[Number(btn.dataset.speakIdx)];
      if (!m || !('speechSynthesis' in window)) return;
      if (btn.classList.contains('speaking')) {
        window.speechSynthesis.cancel();
        btn.classList.remove('speaking');
        btn.textContent = '🔊 Listen';
        return;
      }
      window.speechSynthesis.cancel();
      box.querySelectorAll('.speak-btn').forEach((b) => { b.classList.remove('speaking'); b.textContent = '🔊 Listen'; });
      const clean = (m.content || '').replace(/[#>*_`]/g, ' ').replace(/\s+/g, ' ').trim();
      const utt = new SpeechSynthesisUtterance(clean);
      utt.rate = 1.02;
      utt.onend = () => { btn.classList.remove('speaking'); btn.textContent = '🔊 Listen'; };
      utt.onerror = () => { btn.classList.remove('speaking'); btn.textContent = '🔊 Listen'; };
      btn.classList.add('speaking');
      btn.textContent = '⏹ Stop';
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

    // Typing indicator
    const box = $('#chatMessages');
    const typingEl = document.createElement('div');
    typingEl.className = 'msg-row assistant';
    typingEl.innerHTML = `${PetIcons.render(pet.species, pet.breed, 34)}<div class="msg-bubble"><div class="typing-dots"><span></span><span></span><span></span></div></div>`;
    box.appendChild(typingEl);
    box.querySelectorAll('.open-llm-btn').forEach((b) => b.addEventListener('click', () => $('#btnOpenLlmModal')?.click()));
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
        role: 'assistant',
        content: res.reply,
        urgency: res.urgency,
        engine_used: res.engine_used || '',
        sources: res.sources || [],
        red_flags: res.red_flags || [],
      });
      renderChat();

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
      // High-clarity smart resize (up to 1024px) for skin/eye/ear/stool detail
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

  // ---------- Tab 2: Pet Profiles & All Species/Breed Icons ----------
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
    // Saved pet cards
    const cardsEl = $('#savedPetsCards');
    cardsEl.innerHTML = state.pets.map((p) => {
      const sp = state.catalog[p.species]?.label || p.species;
      const br = getBreedObj(p.species, p.breed);
      return `
        <div class="timeline-item">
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
            <button class="btn-soft btn-sm" data-select-pet="${p.id}">Select</button>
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

    // Explorer Showcase
    renderSpeciesGrid('#explorerSpeciesGrid', state.explorerSpecies, (sp) => {
      state.explorerSpecies = sp;
      renderProfilesTab();
    });
    const exBreeds = state.catalog[state.explorerSpecies]?.breeds || [];
    if (!exBreeds.some((b) => b.id === state._explorerBreed)) {
      state._explorerBreed = exBreeds[0]?.id || '';
    }
    renderBreedGrid('#explorerBreedGrid', state.explorerSpecies, state._explorerBreed, (brId) => {
      state._explorerBreed = brId;
      renderProfilesTab();
    });
    const exBr = getBreedObj(state.explorerSpecies, state._explorerBreed);
    $('#explorerBreedDetail').innerHTML = `
      <div style="display:flex; gap:12px; align-items:center;">
        ${PetIcons.render(state.explorerSpecies, state._explorerBreed, 50)}
        <div>
          <strong>${escapeHtml(exBr.name)}</strong> (${escapeHtml(state.catalog[state.explorerSpecies]?.label || '')})<br/>
          <span style="color:var(--ink-secondary);">Size: ${escapeHtml(exBr.size)} • Energy: ${escapeHtml(exBr.energy)} • Grooming: ${escapeHtml(exBr.grooming)}</span><br/>
          <span style="color:var(--ink-muted);">Key Watchouts: ${escapeHtml(exBr.watchouts)}</span>
        </div>
      </div>
    `;

    // Form Species & Breed selectors
    renderSpeciesGrid('#formSpeciesGrid', state.formSpecies, (sp) => {
      state.formSpecies = sp;
      state.formBreed = state.catalog[sp]?.breeds[0]?.id || '';
      renderProfilesTab();
    });
    renderBreedGrid('#formBreedGrid', state.formSpecies, state.formBreed, (brId) => {
      state.formBreed = brId;
      renderProfilesTab();
    });
    updateWeightSanityHint();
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
      hint.style.color = '#be123c';
      hint.textContent = `⚠️ ${kg.toFixed(2)} kg is outside typical ${state.formSpecies} range (${lo}–${hi} kg). Check kg vs lbs.`;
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
    renderProfilesTab();
  }

  // ---------- Tab 3: Health & Wellness ----------
  async function renderWellnessTab() {
    const pet = getActivePet();
    const bucket = getActivePetBucket();
    if (!pet) return;

    // 1. Vaccine & Parasite Schedules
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

    // 2. Reminders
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
              <button class="btn-soft btn-sm" data-rem-taken="${r.id}">✓ Dose Taken</button>
              <button class="btn-glass btn-sm" data-rem-refill="${r.id}">+ Refill</button>
              <button class="btn-glass btn-sm" data-rem-del="${r.id}">✕</button>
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

    // 3. Weight Chart + Digital Records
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
                ? `<img src="${rec.attachment_data}" alt="Record attachment" style="margin-top:8px; max-width:160px; border-radius:10px;" />`
                : (rec.attachment_name ? `<div style="font-size:0.75rem; color:#0284c7; margin-top:4px;">📎 ${escapeHtml(rec.attachment_name)}</div>` : '')}
            </div>
            <button class="btn-glass btn-sm" data-rec-del="${rec.id}">✕</button>
          </div>
        `).join('')
      : `<div style="font-size:0.84rem; color:var(--ink-muted);">No records uploaded yet.</div>`;

    $$('[data-rec-del]').forEach((b) => b.addEventListener('click', async () => {
      await api(`/api/records/${b.dataset.recDel}`, { method: 'DELETE' });
      await loadBootstrap();
    }));

    // 3b. Visual Photo & Healing Gallery (aggregates chat visual checks + image health records)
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
      galBox.innerHTML = photos.length
        ? photos.map((ph) => `
            <div class="photo-gallery-card">
              <img src="${ph.src}" alt="${escapeHtml(ph.label)}" class="photo-gallery-thumb" />
              <div style="margin-top:6px;">
                <span class="tag tag-mint">${escapeHtml(ph.label)}</span>
                <div style="font-size:0.78rem; font-weight:600; margin-top:4px;">${escapeHtml(ph.caption)}</div>
                <div style="font-size:0.71rem; color:var(--ink-muted);">${escapeHtml(ph.date)}</div>
              </div>
            </div>
          `).join('')
        : `<div style="font-size:0.83rem; color:var(--ink-muted);">No photos saved yet. Upload a skin, ear, eye, or paw photo in AI Chat or attach an image above to track healing visually.</div>`;
    }

    // 4. Nutrition & Post-Visit Care
    try {
      const nut = await api('/api/nutrition', { method: 'POST', body: JSON.stringify({ pet_id: pet.id }) });
      $('#nutritionOutput').innerHTML = `
        <div style="display:flex; align-items:center; gap:10px; margin-bottom:10px;">
          ${PetIcons.render(pet.species, pet.breed, 40)}
          <div><strong>${escapeHtml(pet.name)}'s Tailored Nutrition Plan</strong><br/>
          <span style="font-size:0.77rem; color:var(--ink-muted);">${pet.weight_kg} kg • ${pet.age_stage} • ${escapeHtml(pet.activity_level)}</span></div>
        </div>
        <p style="margin:0 0 8px;"><strong>Daily Feeding Target:</strong> ${escapeHtml(nut.summary)}</p>
        <p style="margin:0 0 8px; color:#be123c;"><strong>⚠️ Toxic / Avoid List:</strong> ${escapeHtml(nut.avoid_toxins)}</p>
        ${nut.condition_notes?.length ? `<p style="margin:0;"><strong>Condition &amp; Allergy Adjustments:</strong> ${escapeHtml(nut.condition_notes.join(' '))}</p>` : ''}
      `;
    } catch (_) {}

    $('#postVisitList').innerHTML = state.postVisitProtocols.map((pv) => `
      <div class="timeline-item" style="flex-direction:column;">
        <div><strong>${escapeHtml(pv.title)}</strong> <span class="tag tag-amber">${escapeHtml(pv.timeline)}</span></div>
        <ul style="margin:6px 0; padding-left:18px; font-size:0.81rem;">
          ${pv.do.map((d) => `<li>${escapeHtml(d)}</li>`).join('')}
        </ul>
        <div style="font-size:0.78rem; color:#be123c;"><strong>Red flags:</strong> ${escapeHtml(pv.watch_for)}</div>
      </div>
    `).join('');

    // 5. Habit Timeline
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
            <button class="btn-glass btn-sm" data-hab-del="${h.id}">✕</button>
          </div>
        `).join('')
      : `<div style="font-size:0.84rem; color:var(--ink-muted);">No habit logs yet. Log meals, stool, sleep, or reactions to spot patterns.</div>`;

    $$('[data-hab-del]').forEach((b) => b.addEventListener('click', async () => {
      await api(`/api/habits/${b.dataset.habDel}`, { method: 'DELETE' });
      await loadBootstrap();
    }));
  }

  function renderWeightChart(pet, records) {
    const pts = records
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
    $('#weightChartBox').innerHTML = `
      <svg viewBox="0 0 ${w} ${h}" style="width:100%; max-width:460px; height:auto;">
        <defs>
          <linearGradient id="wtLine" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stop-color="#0EA5E9"/>
            <stop offset="100%" stop-color="#10B981"/>
          </linearGradient>
        </defs>
        <line x1="${pad}" y1="${h-pad}" x2="${w-pad}" y2="${h-pad}" stroke="rgba(100,116,139,0.25)"/>
        ${coords.length > 1 ? `<polyline fill="none" stroke="url(#wtLine)" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round" points="${polyline}"/>` : ''}
        ${coords.map((c) => `
          <circle cx="${c.x}" cy="${c.y}" r="5" fill="#0EA5E9" stroke="#FFFFFF" stroke-width="2"/>
          <text x="${c.x}" y="${c.y - 10}" text-anchor="middle" font-size="11" font-weight="700" fill="#0F172A">${c.val}kg</text>
          <text x="${c.x}" y="${h - 8}" text-anchor="middle" font-size="10" fill="#64748B">${escapeHtml(String(c.label).slice(5))}</text>
        `).join('')}
      </svg>
    `;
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

    // Training Plans with persisted checkbox progress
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

    // Behavior history
    $('#behaviorHistoryList').innerHTML = bucket.behaviors.length
      ? bucket.behaviors.map((b) => `
          <div class="timeline-item">
            <div>
              <strong>${escapeHtml(b.title)}</strong> <span class="tag">${escapeHtml(b.logged_at)}</span>
              ${b.trigger_text ? `<div style="font-size:0.78rem; color:var(--ink-secondary); margin-top:3px;">Trigger: ${escapeHtml(b.trigger_text)}</div>` : ''}
              ${b.outcome ? `<div style="font-size:0.78rem; color:var(--ink-muted);">Outcome: ${escapeHtml(b.outcome)}</div>` : ''}
            </div>
            <button class="btn-glass btn-sm" data-beh-del="${b.id}">✕</button>
          </div>
        `).join('')
      : `<div style="font-size:0.84rem; color:var(--ink-muted);">No behavior logs yet.</div>`;

    $$('[data-beh-del]').forEach((b) => b.addEventListener('click', async () => {
      await api(`/api/behaviors/${b.dataset.behDel}`, { method: 'DELETE' });
      await loadBootstrap();
    }));
  }

  // ---------- Tab 5: Safety, Knowledge Base, Vet Handoff & Privacy ----------
  function renderSafetyTab() {
    const q = ($('#kbSearchInput').value || '').toLowerCase();
    const filtered = state.knowledgeBase.filter((a) =>
      !q || a.source_title.toLowerCase().includes(q) || a.summary.toLowerCase().includes(q) || a.topics.some((t) => t.includes(q))
    );
    $('#kbArticlesList').innerHTML = filtered.map((a) => `
      <div class="timeline-item" style="flex-direction:column;">
        <div style="display:flex; gap:6px; align-items:center; flex-wrap:wrap;">
          <span class="source-badge">📚 ${escapeHtml(a.source_type)}</span>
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
            <strong>☎️ ${escapeHtml(h.name)}</strong>
            <div style="font-size:0.79rem; color:var(--ink-muted);">${escapeHtml(h.note)}</div>
          </div>
          <span class="tag tag-rose">${escapeHtml(h.phone)}</span>
        </div>
      `),
      ...hospitals.map((c) => `
        <div class="timeline-item">
          <div>
            <strong>🏥 ${escapeHtml(c.name)}</strong> <span class="tag">${escapeHtml(c.region)}</span>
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
            <pre style="white-space:pre-wrap; font-family:inherit; font-size:0.75rem; background:rgba(255,255,255,0.7); padding:10px; border-radius:12px; width:100%; margin:8px 0 0;">${escapeHtml(h.summary_text)}</pre>
          </div>
        `).join('')
      : `<div style="font-size:0.84rem; color:var(--ink-muted);">No vet handoffs queued yet. Click "Talk to Human Vet" anytime.</div>`;

    $('#privPersonalize').checked = state.settings.privacy_personalization !== 'false';
    $('#privPhoto').checked = state.settings.privacy_photo_retention !== 'false';
    $('#privVetShare').checked = state.settings.privacy_vet_sharing !== 'false';
  }

  // ---------- Event Wiring ----------
  function bindEvents() {
    // Main navigation tabs
    $$('.nav-item').forEach((btn) => {
      btn.addEventListener('click', () => {
        const tab = btn.dataset.tab;
        $$('.nav-item').forEach((b) => b.classList.toggle('active', b === btn));
        $$('.tab-view').forEach((v) => v.classList.toggle('active', v.id === `tab-${tab}`));
      });
    });

    // Wellness subtabs
    $$('#wellnessSubtabs .subtab-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        const sub = btn.dataset.subtab;
        $$('#wellnessSubtabs .subtab-btn').forEach((b) => b.classList.toggle('active', b === btn));
        $$('#tab-wellness .subtab-panel').forEach((p) => { p.style.display = p.id === sub ? 'block' : 'none'; });
      });
    });

    // Profiles subtabs
    $$('#profilesSubtabs .subtab-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        const sub = btn.dataset.subtab;
        $$('#profilesSubtabs .subtab-btn').forEach((b) => b.classList.toggle('active', b === btn));
        $$('#tab-profiles .subtab-panel').forEach((p) => { p.style.display = p.id === sub ? 'block' : 'none'; });
      });
    });

    // Modals open/close
    const openModal = (id) => $(`#${id}`).classList.add('open');
    const closeModal = (id) => $(`#${id}`).classList.remove('open');
    $$('[data-close]').forEach((b) => b.addEventListener('click', () => closeModal(b.dataset.close)));
    $$('.modal-overlay').forEach((m) => m.addEventListener('click', (e) => { if (e.target === m) m.classList.remove('open'); }));

    $('#btnOpenLlmModal').addEventListener('click', () => openModal('llmModal'));
    $('#btnOpenTriage').addEventListener('click', () => openModal('triageModal'));
    $('#btnOpenTriageSide').addEventListener('click', () => openModal('triageModal'));
    $('#btnHumanOverride').addEventListener('click', () => openModal('handoffModal'));
    $('#btnOpenHandoffSide').addEventListener('click', () => openModal('handoffModal'));
    $('#btnTriggerHandoffTab').addEventListener('click', () => openModal('handoffModal'));

    $('#btnEmergencyQuick').addEventListener('click', () => {
      triggerEmergencyBanner([{ category: 'Quick 24/7 Emergency Routing' }], 'Use the nearest 24-hour ER link or poison control hotlines below immediately if your pet is in distress.');
    });
    $('#btnDismissEmergency').addEventListener('click', () => $('#emergencyBanner').classList.remove('visible'));

    $('#btnQuickAddPet').addEventListener('click', () => {
      $$('.nav-item').find((b) => b.dataset.tab === 'profiles').click();
      $$('#profilesSubtabs .subtab-btn').find((b) => b.dataset.subtab === 'p-manage').click();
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
      $$('.nav-item').find((b) => b.dataset.tab === 'wellness').click();
      $$('#wellnessSubtabs .subtab-btn').find((b) => b.dataset.subtab === 'w-habits').click();
    });

    // Chat send, auto-grow, drag-drop & clipboard paste photo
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
    $$('.quick-chip').forEach((c) => c.addEventListener('click', () => sendChatMessage(c.dataset.prompt)));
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

    // Voice Speech-to-Text Input (Web Speech API, degrades cleanly if browser lacks SpeechRecognition)
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    const voiceBtn = $('#btnVoiceInput');
    if (voiceBtn) {
      if (!SpeechRec) {
        voiceBtn.title = 'Voice input requires Chrome/Edge microphone support';
      }
      let activeRec = null;
      voiceBtn.addEventListener('click', () => {
        if (!SpeechRec) {
          showToast('Voice dictation is supported in Chrome or Edge browsers.');
          return;
        }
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
          rec.onend = () => {
            activeRec = null;
            voiceBtn.classList.remove('recording');
          };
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

    // One-Click Free LLM Presets
    $$('[data-llm-preset]').forEach((btn) => btn.addEventListener('click', () => {
      const p = btn.dataset.llmPreset;
      const noteEl = $('#llmPresetNote');
      if (p === 'internet_ai') {
        $('#llmProvider').value = 'internet_ai';
        $('#llmModel').value = 'gemini-2.5-flash';
        if (noteEl) { noteEl.style.display = 'block'; noteEl.textContent = 'Auto Free AI works without a key (uses any saved env keys or free public AI + clinical engine).'; }
      } else if (p === 'gemini') {
        $('#llmProvider').value = 'gemini';
        $('#llmModel').value = 'gemini-2.5-flash';
        if (noteEl) { noteEl.style.display = 'block'; noteEl.textContent = 'Get a free Google Gemini API key (no credit card) at aistudio.google.com/apikey and paste it below for unlimited vision & chat.'; }
      } else if (p === 'groq') {
        $('#llmProvider').value = 'openai_compatible';
        $('#llmModel').value = 'llama-3.3-70b-versatile';
        $('#llmOllamaUrl').value = 'https://api.groq.com/openai/v1/chat/completions';
        if (noteEl) { noteEl.style.display = 'block'; noteEl.textContent = 'Get a free ultra-fast Groq key at console.groq.com/keys and paste it below.'; }
      } else if (p === 'ollama') {
        $('#llmProvider').value = 'ollama';
        $('#llmModel').value = 'llama3.2';
        $('#llmOllamaUrl').value = 'http://localhost:11434/api/chat';
        if (noteEl) { noteEl.style.display = 'block'; noteEl.textContent = 'Runs locally on your computer with zero cloud calls (requires Ollama running locally).'; }
      }
    }));

    // Structured Triage Form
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
        if (res.urgency === 'Now') {
          triggerEmergencyBanner(res.red_flags || [{ category: 'Structured Triage: NOW' }]);
        }
        showToast(`Triage classified: ${res.urgency}`);
      } catch (err) {
        showToast(err.message);
      }
    });

    // Pet Profile Save Form (with kg / lbs conversion & validation)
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
    $('#petProfileForm').addEventListener('submit', async (e) => {
      e.preventDefault();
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

    // Reminder Form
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

    // Health Record Form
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

    $('#btnRecalcNutrition').addEventListener('click', () => renderWellnessTab());

    // Habit Form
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

    // Behavior Triage Form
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

    // Behavior Log Form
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

    // Knowledge base search
    $('#kbSearchInput').addEventListener('input', () => renderSafetyTab());

    // Vet Handoff Form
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
            <strong style="color:#047857;">✓ Queued for Veterinarian (Case #${res.handoff.id})</strong>
            <pre style="white-space:pre-wrap; font-family:inherit; font-size:0.78rem; margin:8px 0;">${escapeHtml(res.handoff.summary_text)}</pre>
            <button type="button" class="btn-soft btn-sm" id="btnCopyHandoff">📋 Copy Summary</button>
          </div>
        `;
        $('#btnCopyHandoff').addEventListener('click', async () => {
          const txt = res.handoff.summary_text;
          let copied = false;
          try {
            if (navigator.clipboard && window.isSecureContext) {
              await navigator.clipboard.writeText(txt);
              copied = true;
            }
          } catch (_) {}
          if (!copied) {
            try {
              const ta = document.createElement('textarea');
              ta.value = txt;
              ta.style.position = 'fixed';
              ta.style.opacity = '0';
              document.body.appendChild(ta);
              ta.select();
              copied = document.execCommand('copy');
              ta.remove();
            } catch (_) {}
          }
          showToast(copied ? 'Clinical handoff summary copied' : 'Summary ready to select & copy');
        });
        await loadBootstrap();
      } catch (err) {
        showToast(err.message);
      }
    });

    // LLM Settings Form
    $('#llmSettingsForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const apiKeyVal = $('#llmApiKey').value.trim();
      await api('/api/settings/llm', {
        method: 'PUT',
        body: JSON.stringify({
          llm_provider: $('#llmProvider').value,
          llm_model: $('#llmModel').value.trim(),
          llm_api_key: apiKeyVal || '__KEEP__',
          ollama_url: $('#llmOllamaUrl').value.trim(),
          internet_search_enabled: $('#llmInternetSearch')?.checked ?? true,
        }),
      });
      $('#llmApiKey').value = '';
      closeModal('llmModal');
      await loadBootstrap();
      showToast('LLM model configuration saved');
    });

    // Privacy Controls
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
  }

  // ---------- Init ----------
  document.addEventListener('DOMContentLoaded', async () => {
    bindEvents();
    if ('serviceWorker' in navigator) {
      navigator.serviceWorker.register('/sw.js').catch(() => {});
    }
    await loadBootstrap(false);
    const active = getActivePet();
    if (active) populatePetForm(active);
  });
})();
