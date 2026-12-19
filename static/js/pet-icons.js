/**
 * Furry Friend - Complete Custom Vector SVG Icon Library
 * Covers all 7 Pet Species + all 60 Breeds/Subspecies with distinct silhouettes,
 * coat/feather/scale/fin markings, and soft liquid-glass color harmonies.
 */

window.PetIcons = (() => {
  const wrap = (bg1, bg2, innerSvg, size = 48, className = '') => {
    const uid = `${bg1.replace('#','')}_${bg2.replace('#','')}`;
    return `
    <svg class="pet-svg-icon ${className}" width="${size}" height="${size}" viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
      <defs>
        <linearGradient id="g_${uid}" x1="4" y1="4" x2="60" y2="60" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="${bg1}" stop-opacity="0.42"/>
          <stop offset="55%" stop-color="#FFFFFF" stop-opacity="0.65"/>
          <stop offset="100%" stop-color="${bg2}" stop-opacity="0.28"/>
        </linearGradient>
        <linearGradient id="s_${uid}" x1="16" y1="4" x2="48" y2="28" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.88"/>
          <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
        </linearGradient>
      </defs>
      <rect x="2" y="2" width="60" height="60" rx="19" fill="url(#g_${uid})" stroke="rgba(255,255,255,0.95)" stroke-width="1.6"/>
      <ellipse cx="28" cy="11" rx="18" ry="6" fill="url(#s_${uid})"/>
      ${innerSvg}
    </svg>
  `;
  };

  // ---------- DOG BREED RENDERER ----------
  const dogPresets = {
    dog:               { coat: '#E9B97A', ear: '#C68B49', muzzle: '#FFF4E2', ears: 'floppy', mark: 'none' },
    golden_retriever:  { coat: '#F2C166', ear: '#D99B38', muzzle: '#FFF3D6', ears: 'feather', mark: 'golden_smile' },
    labrador_retriever:{ coat: '#F4DCA4', ear: '#DFC180', muzzle: '#FFF9EC', ears: 'floppy', mark: 'collar' },
    german_shepherd:   { coat: '#D79E59', ear: '#3B2F2F', muzzle: '#3B2F2F', ears: 'upright', mark: 'gsd_mask' },
    french_bulldog:    { coat: '#E8D6C3', ear: '#5E5047', muzzle: '#5E5047', ears: 'bat', mark: 'frenchie' },
    poodle:            { coat: '#F9EFE6', ear: '#ECD7C6', muzzle: '#FFFFFF', ears: 'curly', mark: 'puff' },
    beagle:            { coat: '#FBF8F3', ear: '#A76134', muzzle: '#FFFFFF', ears: 'long_floppy', mark: 'tricolor' },
    siberian_husky:    { coat: '#8E9BAA', ear: '#53606E', muzzle: '#FFFFFF', ears: 'upright', mark: 'husky_mask' },
    corgi:             { coat: '#E89B4F', ear: '#D27D2D', muzzle: '#FFFFFF', ears: 'big_upright', mark: 'corgi_blaze' },
    dachshund:         { coat: '#8F4729', ear: '#632D17', muzzle: '#D9935A', ears: 'long_floppy', mark: 'tan_brows' },
    shih_tzu:          { coat: '#F7EDE2', ear: '#B2845E', muzzle: '#FFFFFF', ears: 'fluffy_drop', mark: 'topknot' },
    pomeranian:        { coat: '#F59F45', ear: '#DA7F24', muzzle: '#FFE8CC', ears: 'small_upright', mark: 'fluff_ruff' },
    border_collie:     { coat: '#323842', ear: '#22262E', muzzle: '#FFFFFF', ears: 'tipped', mark: 'collie_blaze' },
    rottweiler:        { coat: '#2B2D34', ear: '#2B2D34', muzzle: '#C67E3E', ears: 'floppy', mark: 'tan_brows' },
    pug:               { coat: '#E8CFA8', ear: '#3E3530', muzzle: '#3E3530', ears: 'button', mark: 'pug_wrinkle' },
    mixed_dog:         { coat: '#D99E6B', ear: '#7A5238', muzzle: '#FFF5E8', ears: 'one_up', mark: 'eye_patch' },
  };

  function drawDog(id) {
    const p = dogPresets[id] || dogPresets.dog;
    let earsSvg = '';
    if (p.ears === 'upright' || p.ears === 'big_upright' || p.ears === 'small_upright') {
      const topY = p.ears === 'big_upright' ? 8 : (p.ears === 'small_upright' ? 14 : 10);
      earsSvg = `
        <path d="M18 27 L14 ${topY} L28 20 Z" fill="${p.ear}" stroke="#3B312B" stroke-width="1.6" stroke-linejoin="round"/>
        <path d="M46 27 L50 ${topY} L36 20 Z" fill="${p.ear}" stroke="#3B312B" stroke-width="1.6" stroke-linejoin="round"/>
        <path d="M18 24 L17 ${topY+4} L25 21 Z" fill="#F6B8C0"/>
        <path d="M46 24 L47 ${topY+4} L39 21 Z" fill="#F6B8C0"/>
      `;
    } else if (p.ears === 'bat') {
      earsSvg = `
        <ellipse cx="18" cy="19" rx="6" ry="10" transform="rotate(-14 18 19)" fill="${p.ear}" stroke="#3B312B" stroke-width="1.6"/>
        <ellipse cx="46" cy="19" rx="6" ry="10" transform="rotate(14 46 19)" fill="${p.ear}" stroke="#3B312B" stroke-width="1.6"/>
        <ellipse cx="18" cy="19" rx="3" ry="6" transform="rotate(-14 18 19)" fill="#F3B8C2"/>
        <ellipse cx="46" cy="19" rx="3" ry="6" transform="rotate(14 46 19)" fill="#F3B8C2"/>
      `;
    } else if (p.ears === 'tipped') {
      earsSvg = `
        <path d="M17 25 L14 13 L25 18 L21 23 Z" fill="${p.ear}" stroke="#222" stroke-width="1.5" stroke-linejoin="round"/>
        <path d="M47 25 L50 13 L39 18 L43 23 Z" fill="${p.ear}" stroke="#222" stroke-width="1.5" stroke-linejoin="round"/>
      `;
    } else if (p.ears === 'one_up') {
      earsSvg = `
        <path d="M18 25 L15 11 L28 20 Z" fill="${p.ear}" stroke="#3B312B" stroke-width="1.5" stroke-linejoin="round"/>
        <ellipse cx="48" cy="29" rx="5.5" ry="10" transform="rotate(-15 48 29)" fill="${p.ear}" stroke="#3B312B" stroke-width="1.5"/>
      `;
    } else if (p.ears === 'curly') {
      earsSvg = `
        <circle cx="14" cy="28" r="6" fill="${p.ear}" stroke="#6B5B51" stroke-width="1.4"/>
        <circle cx="13" cy="35" r="5.5" fill="${p.ear}" stroke="#6B5B51" stroke-width="1.4"/>
        <circle cx="50" cy="28" r="6" fill="${p.ear}" stroke="#6B5B51" stroke-width="1.4"/>
        <circle cx="51" cy="35" r="5.5" fill="${p.ear}" stroke="#6B5B51" stroke-width="1.4"/>
      `;
    } else if (p.ears === 'long_floppy' || p.ears === 'feather' || p.ears === 'fluffy_drop') {
      earsSvg = `
        <ellipse cx="14" cy="33" rx="6" ry="12" transform="rotate(12 14 33)" fill="${p.ear}" stroke="#3B312B" stroke-width="1.5"/>
        <ellipse cx="50" cy="33" rx="6" ry="12" transform="rotate(-12 50 33)" fill="${p.ear}" stroke="#3B312B" stroke-width="1.5"/>
      `;
    } else {
      earsSvg = `
        <path d="M17 22 C10 24, 10 37, 16 39 C19 37, 19 29, 19 25 Z" fill="${p.ear}" stroke="#3B312B" stroke-width="1.5"/>
        <path d="M47 22 C54 24, 54 37, 48 39 C45 37, 45 29, 45 25 Z" fill="${p.ear}" stroke="#3B312B" stroke-width="1.5"/>
      `;
    }

    let extra = '';
    if (p.mark === 'puff') {
      extra += `<circle cx="32" cy="17" r="9" fill="${p.coat}" stroke="#6B5B51" stroke-width="1.3"/>
                <circle cx="25" cy="19" r="6" fill="${p.coat}" stroke="#6B5B51" stroke-width="1.2"/>
                <circle cx="39" cy="19" r="6" fill="${p.coat}" stroke="#6B5B51" stroke-width="1.2"/>`;
    } else if (p.mark === 'fluff_ruff') {
      extra += `<circle cx="32" cy="36" r="19" fill="#FFD394" opacity="0.65"/>`;
    } else if (p.mark === 'topknot') {
      extra += `<path d="M27 17 C29 10, 35 10, 37 17 Z" fill="#F27D9D" stroke="#3B312B" stroke-width="1.2"/>`;
    } else if (p.mark === 'husky_mask') {
      extra += `<path d="M20 26 Q26 20 32 25 Q38 20 44 26 Q46 38 32 45 Q18 38 20 26 Z" fill="#FFFFFF"/>`;
    } else if (p.mark === 'corgi_blaze' || p.mark === 'collie_blaze') {
      extra += `<path d="M29 19 L35 19 L34 36 L30 36 Z" fill="#FFFFFF"/>`;
    } else if (p.mark === 'tricolor') {
      extra += `<path d="M18 24 C22 18, 30 20, 30 28 C25 30, 19 30, 18 24 Z" fill="#3B2F2F"/>
                <path d="M46 24 C42 18, 34 20, 34 28 C39 30, 45 30, 46 24 Z" fill="#3B2F2F"/>`;
    } else if (p.mark === 'eye_patch') {
      extra += `<circle cx="25" cy="30" r="5.5" fill="#63402A"/>`;
    } else if (p.mark === 'tan_brows') {
      extra += `<ellipse cx="25" cy="25" rx="2.8" ry="1.6" fill="#D98F4E"/>
                <ellipse cx="39" cy="25" rx="2.8" ry="1.6" fill="#D98F4E"/>`;
    } else if (p.mark === 'pug_wrinkle') {
      extra += `<path d="M26 25 Q32 23 38 25" stroke="#6E5748" stroke-width="1.3" stroke-linecap="round"/>`;
    } else if (p.mark === 'gsd_mask') {
      extra += `<path d="M27 18 L32 24 L37 18" stroke="#3B2F2F" stroke-width="2.4" stroke-linecap="round"/>`;
    }

    const eyeColor = p.mark === 'husky_mask' ? '#4FA8F7' : '#252120';
    const inner = `
      ${earsSvg}
      <circle cx="32" cy="33" r="15.5" fill="${p.coat}" stroke="#3B312B" stroke-width="1.7"/>
      ${extra}
      <ellipse cx="32" cy="39" rx="8.5" ry="6.8" fill="${p.muzzle}"/>
      <circle cx="25" cy="30" r="2.4" fill="${eyeColor}"/>
      <circle cx="39" cy="30" r="2.4" fill="${eyeColor}"/>
      <circle cx="24.3" cy="29.2" r="0.8" fill="#FFF"/>
      <circle cx="38.3" cy="29.2" r="0.8" fill="#FFF"/>
      <ellipse cx="32" cy="36.5" rx="3.4" ry="2.3" fill="#2A2220"/>
      <path d="M29 40.5 Q32 43.5 35 40.5" stroke="#2A2220" stroke-width="1.5" stroke-linecap="round" fill="none"/>
      ${p.mark === 'golden_smile' ? `<path d="M30 41.5 Q32 45.5 34 41.5 Z" fill="#F48A9A"/>` : ''}
    `;
    return wrap('#7EC8FF', '#F8C285', inner);
  }

  // ---------- CAT BREED RENDERER ----------
  const catPresets = {
    cat:              { coat: '#F6BA7E', ear: '#E09B5B', muzzle: '#FFF4E6', eyes: '#3E8E63', style: 'standard' },
    persian:          { coat: '#FFF8F0', ear: '#F0DFD0', muzzle: '#FFFFFF', eyes: '#E08A3C', style: 'fluffy_flat' },
    siamese:          { coat: '#F7EBDC', ear: '#544038', muzzle: '#544038', eyes: '#4AA8FF', style: 'pointed' },
    maine_coon:       { coat: '#A88263', ear: '#7A5B43', muzzle: '#F2E5D5', eyes: '#5AA469', style: 'lynx_tufts' },
    ragdoll:          { coat: '#FBF5EE', ear: '#7D675B', muzzle: '#FFFFFF', eyes: '#48A2F7', style: 'ragdoll_v' },
    british_shorthair:{ coat: '#9AA8B8', ear: '#7C8B9C', muzzle: '#B7C4D4', eyes: '#E59035', style: 'chubby' },
    bengal:           { coat: '#E9A74A', ear: '#B57224', muzzle: '#FFF2DC', eyes: '#56A868', style: 'spotted' },
    sphynx:           { coat: '#F2C6B8', ear: '#E3A798', muzzle: '#F7D4C8', eyes: '#6BB892', style: 'hairless' },
    scottish_fold:    { coat: '#CED4DC', ear: '#AEBAC7', muzzle: '#EAEEF3', eyes: '#E09132', style: 'folded' },
    tabby_dsh:        { coat: '#E39D5C', ear: '#BA7234', muzzle: '#FFF3E4', eyes: '#5FA868', style: 'tabby_m' },
    abyssinian:       { coat: '#C97542', ear: '#9D5126', muzzle: '#F4CFA8', eyes: '#78AD52', style: 'sleek' },
  };

  function drawCat(id) {
    const p = catPresets[id] || catPresets.cat;
    let ears = `
      <path d="M18 28 L16 11 L29 20 Z" fill="${p.ear}" stroke="#3B312B" stroke-width="1.6" stroke-linejoin="round"/>
      <path d="M46 28 L48 11 L35 20 Z" fill="${p.ear}" stroke="#3B312B" stroke-width="1.6" stroke-linejoin="round"/>
      <path d="M19 25 L18 15 L26 20 Z" fill="#F8B4C4"/>
      <path d="M45 25 L46 15 L38 20 Z" fill="#F8B4C4"/>
    `;
    if (p.style === 'folded') {
      ears = `
        <path d="M16 26 Q13 18 23 20 Z" fill="${p.ear}" stroke="#3B312B" stroke-width="1.5"/>
        <path d="M48 26 Q51 18 41 20 Z" fill="${p.ear}" stroke="#3B312B" stroke-width="1.5"/>
      `;
    } else if (p.style === 'lynx_tufts') {
      ears += `<path d="M16 11 L14 7 M48 11 L50 7" stroke="#5A4232" stroke-width="1.8" stroke-linecap="round"/>`;
    } else if (p.style === 'hairless') {
      ears = `
        <path d="M18 28 L12 9 L28 19 Z" fill="${p.ear}" stroke="#6B4D45" stroke-width="1.5" stroke-linejoin="round"/>
        <path d="M46 28 L52 9 L36 19 Z" fill="${p.ear}" stroke="#6B4D45" stroke-width="1.5" stroke-linejoin="round"/>
        <path d="M18 25 L15 13 L25 20 Z" fill="#F6A5A5"/>
        <path d="M46 25 L49 13 L39 20 Z" fill="#F6A5A5"/>
      `;
    }

    let marks = '';
    if (p.style === 'tabby_m' || p.style === 'lynx_tufts') {
      marks += `<path d="M27 22 L29 26 L32 22 L35 26 L37 22" stroke="#6E4526" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>`;
    } else if (p.style === 'spotted') {
      marks += `<circle cx="22" cy="24" r="1.8" fill="#6E4526"/><circle cx="42" cy="24" r="1.8" fill="#6E4526"/>
                <circle cx="20" cy="36" r="1.6" fill="#6E4526"/><circle cx="44" cy="36" r="1.6" fill="#6E4526"/>`;
    } else if (p.style === 'pointed') {
      marks += `<ellipse cx="32" cy="34" rx="10" ry="8" fill="#544038" opacity="0.88"/>`;
    } else if (p.style === 'ragdoll_v') {
      marks += `<path d="M21 21 L32 33 L43 21 L47 33 C47 41 40 46 32 46 C24 46 17 41 17 33 Z" fill="#FFFFFF" opacity="0.9"/>`;
    } else if (p.style === 'fluffy_flat') {
      marks += `<circle cx="32" cy="34" r="18" fill="${p.coat}" opacity="0.45"/>`;
    } else if (p.style === 'hairless') {
      marks += `<path d="M28 22 Q32 20 36 22 M29 25 Q32 23 35 25" stroke="#C78A7B" stroke-width="1.1" stroke-linecap="round"/>`;
    }

    const rX = p.style === 'chubby' || p.style === 'fluffy_flat' ? 17 : 15;
    const inner = `
      ${ears}
      <ellipse cx="32" cy="34" rx="${rX}" ry="14" fill="${p.coat}" stroke="#3B312B" stroke-width="1.6"/>
      ${marks}
      <ellipse cx="32" cy="38" rx="6.5" ry="4.5" fill="${p.muzzle}" opacity="0.8"/>
      <ellipse cx="25" cy="31" rx="2.6" ry="3" fill="${p.eyes}"/>
      <ellipse cx="39" cy="31" rx="2.6" ry="3" fill="${p.eyes}"/>
      <ellipse cx="25" cy="31" rx="1" ry="2" fill="#1E1E1E"/>
      <ellipse cx="39" cy="31" rx="1" ry="2" fill="#1E1E1E"/>
      <polygon points="32,37 29.5,34.5 34.5,34.5" fill="#F2859B"/>
      <path d="M28.5 39.5 Q32 42 35.5 39.5" stroke="#3B312B" stroke-width="1.3" stroke-linecap="round" fill="none"/>
      <path d="M12 34 L21 35 M12 38 L21 38 M52 34 L43 35 M52 38 L43 38" stroke="#4D423C" stroke-width="1.1" stroke-linecap="round"/>
    `;
    return wrap('#F9A8D4', '#A5B4FC', inner);
  }

  // ---------- RABBIT BREED RENDERER ----------
  const rabbitPresets = {
    rabbit:           { coat: '#FFFFFF', ear: '#F2E6E6', inner: '#F8B4C4', type: 'upright' },
    holland_lop:      { coat: '#F0D9B5', ear: '#D4B184', inner: '#F4A6B8', type: 'lop' },
    netherland_dwarf: { coat: '#D9DFE6', ear: '#B8C2CE', inner: '#F6B2C3', type: 'tiny_up' },
    lionhead:         { coat: '#FBF2E6', ear: '#E5CFAF', inner: '#F6B4C4', type: 'mane' },
    rex:              { coat: '#8E6248', ear: '#6D4731', inner: '#E598A8', type: 'upright' },
    flemish_giant:    { coat: '#9CA3AF', ear: '#7B828E', inner: '#F3B4C2', type: 'tall_up' },
    mini_lop:         { coat: '#54575C', ear: '#3E4145', inner: '#E89BAE', type: 'lop' },
    angora:           { coat: '#FFFDF9', ear: '#EFE6DC', inner: '#F7B7C5', type: 'angora' },
  };

  function drawRabbit(id) {
    const p = rabbitPresets[id] || rabbitPresets.rabbit;
    let ears = '';
    if (p.type === 'lop') {
      ears = `
        <ellipse cx="15" cy="36" rx="5.2" ry="13" transform="rotate(14 15 36)" fill="${p.ear}" stroke="#3B312B" stroke-width="1.5"/>
        <ellipse cx="49" cy="36" rx="5.2" ry="13" transform="rotate(-14 49 36)" fill="${p.ear}" stroke="#3B312B" stroke-width="1.5"/>
      `;
    } else if (p.type === 'tiny_up') {
      ears = `
        <ellipse cx="26" cy="17" rx="3.8" ry="8" transform="rotate(-10 26 17)" fill="${p.ear}" stroke="#3B312B" stroke-width="1.5"/>
        <ellipse cx="38" cy="17" rx="3.8" ry="8" transform="rotate(10 38 17)" fill="${p.ear}" stroke="#3B312B" stroke-width="1.5"/>
      `;
    } else {
      const h = p.type === 'tall_up' ? 14 : 11;
      ears = `
        <ellipse cx="25" cy="16" rx="4.6" ry="${h}" transform="rotate(-10 25 16)" fill="${p.ear}" stroke="#3B312B" stroke-width="1.5"/>
        <ellipse cx="39" cy="16" rx="4.6" ry="${h}" transform="rotate(10 39 16)" fill="${p.ear}" stroke="#3B312B" stroke-width="1.5"/>
        <ellipse cx="25" cy="16" rx="2.2" ry="${h-3}" transform="rotate(-10 25 16)" fill="${p.inner}"/>
        <ellipse cx="39" cy="16" rx="2.2" ry="${h-3}" transform="rotate(10 39 16)" fill="${p.inner}"/>
      `;
    }
    const fluff = p.type === 'mane' || p.type === 'angora'
      ? `<circle cx="32" cy="36" r="18.5" fill="${p.coat}" stroke="#C8BEB3" stroke-width="1.2" stroke-dasharray="3 2"/>`
      : '';

    const inner = `
      ${fluff}
      ${ears}
      <ellipse cx="32" cy="36" rx="14.5" ry="13" fill="${p.coat}" stroke="#3B312B" stroke-width="1.6"/>
      <circle cx="25.5" cy="33" r="2.3" fill="#231F20"/>
      <circle cx="38.5" cy="33" r="2.3" fill="#231F20"/>
      <circle cx="24.8" cy="32.2" r="0.8" fill="#FFF"/>
      <circle cx="37.8" cy="32.2" r="0.8" fill="#FFF"/>
      <ellipse cx="22" cy="38" rx="2.8" ry="1.8" fill="#F9B5C4" opacity="0.7"/>
      <ellipse cx="42" cy="38" rx="2.8" ry="1.8" fill="#F9B5C4" opacity="0.7"/>
      <polygon points="32,39 30,36.5 34,36.5" fill="#F2859B"/>
      <path d="M29 41.5 Q32 43.5 35 41.5" stroke="#3B312B" stroke-width="1.3" stroke-linecap="round" fill="none"/>
    `;
    return wrap('#86EFAC', '#93C5FD', inner);
  }

  // ---------- BIRD BREED RENDERER ----------
  const birdPresets = {
    bird:         { body: '#5EC2F2', wing: '#3B9ED9', belly: '#E2F6FF', beak: '#F6B445', crest: false, cheek: false },
    budgerigar:   { body: '#7ED957', wing: '#4BA832', belly: '#FFF275', beak: '#D9A441', crest: false, cheek: 'blue' },
    cockatiel:    { body: '#D5D8DC', wing: '#9CA3AF', belly: '#FFF6B3', beak: '#A39E93', crest: true, cheek: 'orange' },
    african_grey: { body: '#9BA4B0', wing: '#737D8C', belly: '#E2E8F0', beak: '#2E3238', crest: false, cheek: 'red_tail' },
    macaw:        { body: '#EF4444', wing: '#3B82F6', belly: '#FACC15', beak: '#F3E8D2', crest: false, cheek: 'macaw' },
    canary:       { body: '#FDE047', wing: '#EAB308', belly: '#FEF08A', beak: '#F4A261', crest: false, cheek: false },
    lovebird:     { body: '#65C466', wing: '#43A047', belly: '#FF7B72', beak: '#F7D098', crest: false, cheek: 'peach' },
    conure:       { body: '#2EB872', wing: '#1E824C', belly: '#F59E0B', beak: '#374151', crest: false, cheek: 'conure' },
  };

  function drawBird(id) {
    const p = birdPresets[id] || birdPresets.bird;
    const crest = p.crest ? `<path d="M29 18 Q24 8 18 11 Q25 14 27 20" stroke="#F6D55C" stroke-width="3" stroke-linecap="round" fill="none"/>` : '';
    const cheek = p.cheek === 'orange'
      ? `<circle cx="38" cy="27" r="3.4" fill="#F97316"/>`
      : (p.cheek === 'peach'
        ? `<ellipse cx="34" cy="24" rx="9" ry="7" fill="#FB7185" opacity="0.85"/>`
        : (p.cheek === 'macaw'
          ? `<ellipse cx="36" cy="24" rx="6" ry="4.5" fill="#FFFFFF"/>`
          : (p.cheek === 'blue' ? `<circle cx="38" cy="26" r="2.2" fill="#3B82F6"/>` : '')));
    const tail = p.cheek === 'red_tail'
      ? `<path d="M16 42 L10 53 L21 47 Z" fill="#EF4444" stroke="#3B312B" stroke-width="1.3"/>`
      : `<path d="M18 42 L10 53 L22 47 Z" fill="${p.wing}" stroke="#3B312B" stroke-width="1.3"/>`;

    const inner = `
      ${tail}
      ${crest}
      <ellipse cx="31" cy="36" rx="13" ry="15" transform="rotate(-12 31 36)" fill="${p.body}" stroke="#3B312B" stroke-width="1.6"/>
      <ellipse cx="33" cy="39" rx="8" ry="10" fill="${p.belly}" opacity="0.85"/>
      <circle cx="34" cy="23" r="10.5" fill="${p.body}" stroke="#3B312B" stroke-width="1.6"/>
      ${cheek}
      <ellipse cx="26" cy="38" rx="7" ry="10" transform="rotate(14 26 38)" fill="${p.wing}" stroke="#3B312B" stroke-width="1.4"/>
      <path d="M43 21 Q50 23 45 28 L41 25 Z" fill="${p.beak}" stroke="#3B312B" stroke-width="1.4" stroke-linejoin="round"/>
      <circle cx="37.5" cy="21" r="2" fill="#1E293B"/>
      <circle cx="38" cy="20.4" r="0.7" fill="#FFF"/>
      <path d="M28 50 L28 54 M35 50 L35 54" stroke="#D97706" stroke-width="2" stroke-linecap="round"/>
    `;
    return wrap('#7DD3FC', '#FDE68A', inner);
  }

  // ---------- REPTILE BREED RENDERER ----------
  function drawReptile(id) {
    let inner = '';
    if (id === 'ball_python' || id === 'corn_snake') {
      const c1 = id === 'ball_python' ? '#C29B61' : '#EF6C3B';
      const c2 = id === 'ball_python' ? '#4A3525' : '#A82E1B';
      inner = `
        <path d="M16 44 C12 34, 24 28, 36 32 C46 35, 50 44, 38 48 C24 52, 16 48, 22 39 C26 33, 34 26, 32 19" stroke="${c1}" stroke-width="8" stroke-linecap="round" fill="none"/>
        <path d="M16 44 C12 34, 24 28, 36 32 C46 35, 50 44, 38 48 C24 52, 16 48, 22 39 C26 33, 34 26, 32 19" stroke="${c2}" stroke-width="8" stroke-linecap="round" stroke-dasharray="3 8" fill="none" opacity="0.65"/>
        <ellipse cx="33" cy="18" rx="7" ry="5.5" fill="${c1}" stroke="#3B312B" stroke-width="1.5"/>
        <circle cx="31" cy="17" r="1.5" fill="#1E1E1E"/>
        <circle cx="36" cy="17" r="1.5" fill="#1E1E1E"/>
        <path d="M33 13 L33 9 M33 10 L31 8 M33 10 L35 8" stroke="#EF4444" stroke-width="1.2" stroke-linecap="round"/>
      `;
    } else if (id === 'red_eared_slider') {
      inner = `
        <path d="M14 38 C14 23, 46 23, 46 38 Z" fill="#4D7C52" stroke="#2D4A31" stroke-width="1.6"/>
        <path d="M22 28 L38 28 M18 33 L42 33 M30 25 L30 38" stroke="#A3C962" stroke-width="1.4"/>
        <ellipse cx="49" cy="34" rx="6" ry="4.5" fill="#70A358" stroke="#2D4A31" stroke-width="1.4"/>
        <path d="M47 33 L51 34" stroke="#EF4444" stroke-width="2" stroke-linecap="round"/>
        <circle cx="51" cy="32.5" r="1.3" fill="#1E1E1E"/>
        <path d="M20 39 L18 47 M40 39 L42 47" stroke="#70A358" stroke-width="4.5" stroke-linecap="round"/>
      `;
    } else if (id === 'chameleon') {
      inner = `
        <path d="M18 42 C10 42, 11 32, 18 33 C22 34, 21 39, 18 38" stroke="#34D399" stroke-width="4" fill="none" stroke-linecap="round"/>
        <ellipse cx="32" cy="33" rx="13" ry="9" fill="#34D399" stroke="#1F6F54" stroke-width="1.6"/>
        <path d="M39 25 L48 21 L49 32 L40 34 Z" fill="#10B981" stroke="#1F6F54" stroke-width="1.5" stroke-linejoin="round"/>
        <circle cx="44" cy="27" r="3" fill="#A7F3D0" stroke="#1F6F54" stroke-width="1.2"/>
        <circle cx="44" cy="27" r="1.1" fill="#1E293B"/>
        <path d="M24 30 L24 36 M30 29 L30 37 M36 30 L36 36" stroke="#059669" stroke-width="2" stroke-linecap="round"/>
      `;
    } else if (id === 'bearded_dragon') {
      inner = `
        <path d="M16 42 L20 26 L32 20 L44 26 L48 42 Q32 49 16 42 Z" fill="#E2A856" stroke="#5A4024" stroke-width="1.6"/>
        <path d="M14 32 L18 30 M13 37 L17 36 M50 32 L46 30 M51 37 L47 36" stroke="#A86B2D" stroke-width="2" stroke-linecap="round"/>
        <path d="M23 41 Q32 48 41 41" fill="#473A32" opacity="0.75"/>
        <circle cx="25" cy="29" r="2.2" fill="#1E1E1E"/>
        <circle cx="39" cy="29" r="2.2" fill="#1E1E1E"/>
        <path d="M26 36 Q32 39 38 36" stroke="#5A4024" stroke-width="1.4" stroke-linecap="round" fill="none"/>
      `;
    } else if (id === 'crested_gecko') {
      inner = `
        <path d="M19 36 L22 20 L27 23 L32 18 L37 23 L42 20 L45 36 Q32 47 19 36 Z" fill="#D98B4E" stroke="#4D3524" stroke-width="1.6" stroke-linejoin="round"/>
        <circle cx="25" cy="30" r="3" fill="#FDE68A" stroke="#4D3524" stroke-width="1.2"/>
        <circle cx="39" cy="30" r="3" fill="#FDE68A" stroke="#4D3524" stroke-width="1.2"/>
        <ellipse cx="25" cy="30" rx="0.9" ry="2.2" fill="#111"/>
        <ellipse cx="39" cy="30" rx="0.9" ry="2.2" fill="#111"/>
        <path d="M27 38 Q32 41 37 38" stroke="#4D3524" stroke-width="1.3" fill="none"/>
      `;
    } else {
      // reptile default + leopard_gecko
      inner = `
        <ellipse cx="32" cy="33" rx="14" ry="11" fill="#F4C752" stroke="#5A4520" stroke-width="1.6"/>
        <circle cx="26" cy="26" r="1.6" fill="#3E2D14"/><circle cx="36" cy="25" r="1.5" fill="#3E2D14"/>
        <circle cx="22" cy="35" r="1.4" fill="#3E2D14"/><circle cx="41" cy="36" r="1.6" fill="#3E2D14"/>
        <circle cx="25" cy="31" r="2.4" fill="#1E1E1E"/>
        <circle cx="39" cy="31" r="2.4" fill="#1E1E1E"/>
        <path d="M26 38 Q32 42 38 38" stroke="#5A4520" stroke-width="1.4" stroke-linecap="round" fill="none"/>
      `;
    }
    return wrap('#6EE7B7', '#FCD34D', inner);
  }

  // ---------- FISH BREED RENDERER ----------
  function drawFish(id) {
    const presets = {
      fish:       { body: '#60A5FA', fin: '#38BDF8', mark: 'none' },
      betta_fish: { body: '#6366F1', fin: '#EC4899', mark: 'veil' },
      goldfish:   { body: '#FB923C', fin: '#FDBA74', mark: 'fan' },
      guppy:      { body: '#34D399', fin: '#F472B6', mark: 'fan' },
      clownfish:  { body: '#F97316', fin: '#EA580C', mark: 'stripes' },
      neon_tetra: { body: '#CBD5E1', fin: '#60A5FA', mark: 'neon' },
      koi:        { body: '#FFFFFF', fin: '#FB923C', mark: 'koi' },
      angelfish:  { body: '#E2E8F0', fin: '#64748B', mark: 'angel' },
    };
    const p = presets[id] || presets.fish;

    if (p.mark === 'angel') {
      return wrap('#7DD3FC', '#C4B5FD', `
        <polygon points="32,10 46,32 32,54 18,32" fill="${p.body}" stroke="#334155" stroke-width="1.5"/>
        <path d="M27 18 L27 46 M35 20 L35 44" stroke="#334155" stroke-width="3" opacity="0.7"/>
        <path d="M18 32 L10 25 L10 39 Z" fill="${p.fin}" stroke="#334155" stroke-width="1.3"/>
        <circle cx="40" cy="30" r="2" fill="#1E293B"/>
      `);
    }

    const tail = p.mark === 'veil' || p.mark === 'fan'
      ? `<path d="M22 32 C10 16, 8 28, 12 32 C8 36, 10 48, 22 32 Z" fill="${p.fin}" opacity="0.9" stroke="#334155" stroke-width="1.3"/>
         <path d="M28 22 C24 12, 34 12, 38 22 Z" fill="${p.fin}" opacity="0.85"/>`
      : `<path d="M21 32 L11 22 L13 32 L11 42 Z" fill="${p.fin}" stroke="#334155" stroke-width="1.4" stroke-linejoin="round"/>`;

    let marks = '';
    if (p.mark === 'stripes') {
      marks = `<path d="M29 22 L29 42 M39 22 L39 42" stroke="#FFFFFF" stroke-width="3.6"/>
               <path d="M29 22 L29 42 M39 22 L39 42" stroke="#1E293B" stroke-width="0.9"/>`;
    } else if (p.mark === 'neon') {
      marks = `<path d="M22 30 L45 30" stroke="#00E5FF" stroke-width="3" stroke-linecap="round"/>
               <path d="M22 35 L36 35" stroke="#EF4444" stroke-width="3" stroke-linecap="round"/>`;
    } else if (p.mark === 'koi') {
      marks = `<circle cx="30" cy="29" r="4.5" fill="#F97316"/><circle cx="39" cy="34" r="3.5" fill="#1E293B"/>`;
    }

    const inner = `
      ${tail}
      <ellipse cx="34" cy="32" rx="14" ry="9.5" fill="${p.body}" stroke="#334155" stroke-width="1.6"/>
      ${marks}
      <circle cx="42" cy="30" r="2.1" fill="#1E293B"/>
      <circle cx="42.5" cy="29.4" r="0.7" fill="#FFF"/>
      <circle cx="51" cy="24" r="1.4" fill="rgba(255,255,255,0.8)"/>
      <circle cx="54" cy="19" r="2" fill="rgba(255,255,255,0.7)"/>
    `;
    return wrap('#67E8F9', '#818CF8', inner);
  }

  // ---------- SMALL MAMMAL BREED RENDERER ----------
  function drawSmallMammal(id) {
    if (id === 'hedgehog') {
      return wrap('#FDE68A', '#FCA5A5', `
        <path d="M14 40 L12 31 L18 27 L19 19 L27 20 L33 15 L39 20 L46 21 L48 30 L50 40 Z" fill="#7C5C48" stroke="#3B2B22" stroke-width="1.5" stroke-linejoin="round"/>
        <ellipse cx="32" cy="38" rx="12" ry="9.5" fill="#F7E5D0" stroke="#3B2B22" stroke-width="1.5"/>
        <circle cx="27" cy="36" r="2" fill="#1E1E1E"/><circle cx="37" cy="36" r="2" fill="#1E1E1E"/>
        <circle cx="32" cy="40" r="2.2" fill="#3B2B22"/>
      `);
    }
    if (id === 'ferret') {
      return wrap('#C4B5FD', '#FDE68A', `
        <circle cx="20" cy="23" r="4.5" fill="#E8DCCB" stroke="#3B312B" stroke-width="1.4"/>
        <circle cx="44" cy="23" r="4.5" fill="#E8DCCB" stroke="#3B312B" stroke-width="1.4"/>
        <ellipse cx="32" cy="34" rx="14" ry="12" fill="#F5EFE6" stroke="#3B312B" stroke-width="1.6"/>
        <path d="M21 31 Q32 27 43 31 Q41 36 32 34 Q23 36 21 31 Z" fill="#5C4438"/>
        <circle cx="26" cy="32" r="2" fill="#111"/><circle cx="38" cy="32" r="2" fill="#111"/>
        <polygon points="32,39 30,37 34,37" fill="#F48FB1"/>
      `);
    }
    if (id === 'sugar_glider') {
      return wrap('#93C5FD', '#E9D5FF', `
        <ellipse cx="20" cy="22" rx="5" ry="7" transform="rotate(-20 20 22)" fill="#CBD5E1" stroke="#334155" stroke-width="1.4"/>
        <ellipse cx="44" cy="22" rx="5" ry="7" transform="rotate(20 44 22)" fill="#CBD5E1" stroke="#334155" stroke-width="1.4"/>
        <circle cx="32" cy="34" r="14" fill="#CBD5E1" stroke="#334155" stroke-width="1.6"/>
        <path d="M32 20 L32 36" stroke="#334155" stroke-width="2.6" stroke-linecap="round"/>
        <circle cx="25" cy="33" r="3" fill="#0F172A"/><circle cx="39" cy="33" r="3" fill="#0F172A"/>
        <circle cx="24.2" cy="32" r="1" fill="#FFF"/><circle cx="38.2" cy="32" r="1" fill="#FFF"/>
        <circle cx="32" cy="38" r="2" fill="#F48FB1"/>
      `);
    }

    const smPresets = {
      small_mammal:   { coat: '#F5C184', cheek: '#FFF3E4', ear: '#E6A05C', earSize: 4.5 },
      syrian_hamster: { coat: '#F2AE5C', cheek: '#FFF6E8', ear: '#D98E3E', earSize: 4.5 },
      guinea_pig:     { coat: '#E99B4E', cheek: '#FFFFFF', ear: '#A86234', earSize: 4.2 },
      chinchilla:     { coat: '#B5BEC9', cheek: '#E5EBF2', ear: '#939FAD', earSize: 6.8 },
      fancy_rat:      { coat: '#E6D8CC', cheek: '#FFFFFF', ear: '#F3B4C2', earSize: 6.2 },
    };
    const p = smPresets[id] || smPresets.small_mammal;
    const gpPatch = id === 'guinea_pig'
      ? `<path d="M18 32 C22 21, 30 22, 31 31 C27 36, 20 36, 18 32 Z" fill="#633D26"/>`
      : '';

    return wrap('#FDE68A', '#F9A8D4', `
      <circle cx="20" cy="22" r="${p.earSize}" fill="${p.ear}" stroke="#3B312B" stroke-width="1.4"/>
      <circle cx="44" cy="22" r="${p.earSize}" fill="${p.ear}" stroke="#3B312B" stroke-width="1.4"/>
      <ellipse cx="32" cy="35" rx="15" ry="13" fill="${p.coat}" stroke="#3B312B" stroke-width="1.6"/>
      ${gpPatch}
      <ellipse cx="25" cy="39" rx="5.5" ry="4.5" fill="${p.cheek}"/>
      <ellipse cx="39" cy="39" rx="5.5" ry="4.5" fill="${p.cheek}"/>
      <circle cx="25.5" cy="32" r="2.2" fill="#1E1E1E"/><circle cx="38.5" cy="32" r="2.2" fill="#1E1E1E"/>
      <circle cx="24.9" cy="31.3" r="0.7" fill="#FFF"/><circle cx="37.9" cy="31.3" r="0.7" fill="#FFF"/>
      <ellipse cx="32" cy="37" rx="2.4" ry="1.8" fill="#F2859B"/>
      <path d="M13 36 L20 37 M13 40 L20 39 M51 36 L44 37 M51 40 L44 39" stroke="#52463F" stroke-width="1" stroke-linecap="round"/>
    `);
  }

  function getIcon(species, breedId, size = 48, className = '') {
    const id = breedId || species;
    if (species === 'dog' || dogPresets[id]) return drawDog(id);
    if (species === 'cat' || catPresets[id]) return drawCat(id);
    if (species === 'rabbit' || rabbitPresets[id]) return drawRabbit(id);
    if (species === 'bird' || birdPresets[id]) return drawBird(id);
    if (species === 'reptile' || ['bearded_dragon','leopard_gecko','ball_python','corn_snake','red_eared_slider','chameleon','crested_gecko'].includes(id)) {
      return drawReptile(id);
    }
    if (species === 'fish' || ['betta_fish','goldfish','guppy','clownfish','neon_tetra','koi','angelfish'].includes(id)) {
      return drawFish(id);
    }
    return drawSmallMammal(id);
  }

  // Allow custom width/height scaling cleanly by rewriting outer width/height attributes
  function render(species, breedId, size = 44, className = '') {
    const svg = getIcon(species, breedId, size, className);
    return svg.replace(`width="48" height="48"`, `width="${size}" height="${size}"`).replace(`class="pet-svg-icon "`, `class="pet-svg-icon ${className}"`);
  }

  return { render };
})();
