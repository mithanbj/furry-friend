/**
 * Furry Friend — Detailed Anatomical WebGL 3D Companion & Subspecies Engine
 * Pure zero-dependency WebGL renderer generating smooth-normal organic 3D sculptures
 * across all 7 animal classes and all 60 subspecies/breeds with LRU GPU buffer caching,
 * subsurface coat wrap lighting, specular eyes/nose highlights, and orbital staging.
 */
(() => {
  'use strict';

  const SPECIES_ACCENT = {
    dog: '#52796f',
    cat: '#b4693a',
    rabbit: '#a05a78',
    small_mammal: '#a05a78',
    bird: '#2f7f86',
    fish: '#2f7f86',
    reptile: '#4b7a52',
  };

  const DARK_EYE = [0.06, 0.07, 0.07];
  const WET_NOSE = [0.11, 0.09, 0.09];
  const PINK = [0.91, 0.61, 0.64];
  const GOLD = [0.87, 0.68, 0.31];
  const CREAM = [0.96, 0.92, 0.85];

  function hexToRgb(hex) {
    const h = (hex || '#52796f').replace('#', '');
    const n = parseInt(h.length === 3 ? h.split('').map((c) => c + c).join('') : h, 16);
    if (Number.isNaN(n)) return [0.32, 0.47, 0.44];
    return [((n >> 16) & 255) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255];
  }

  function mixRgb(a, b, t) {
    return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
  }

  function mat4Mul(a, b) {
    const o = new Float32Array(16);
    for (let c = 0; c < 4; c++) {
      for (let r = 0; r < 4; r++) {
        o[c * 4 + r] =
          a[r] * b[c * 4] +
          a[4 + r] * b[c * 4 + 1] +
          a[8 + r] * b[c * 4 + 2] +
          a[12 + r] * b[c * 4 + 3];
      }
    }
    return o;
  }
  function mat4Perspective(fovRad, aspect, near, far) {
    const f = 1 / Math.tan(fovRad / 2);
    const nf = 1 / (near - far);
    return new Float32Array([
      f / aspect, 0, 0, 0,
      0, f, 0, 0,
      0, 0, (far + near) * nf, -1,
      0, 0, 2 * far * near * nf, 0,
    ]);
  }
  function mat4Translate(x, y, z) {
    return new Float32Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, x, y, z, 1]);
  }
  function mat4RotateY(rad) {
    const c = Math.cos(rad), s = Math.sin(rad);
    return new Float32Array([c, 0, -s, 0, 0, 1, 0, 0, s, 0, c, 0, 0, 0, 0, 1]);
  }
  function mat4RotateX(rad) {
    const c = Math.cos(rad), s = Math.sin(rad);
    return new Float32Array([1, 0, 0, 0, 0, c, s, 0, 0, -s, c, 0, 0, 0, 0, 1]);
  }
  function mat4Scale(s) {
    return new Float32Array([s, 0, 0, 0, 0, s, 0, 0, 0, 0, s, 0, 0, 0, 0, 1]);
  }

  function rotVec(v, rx, ry, rz) {
    let x = v[0], y = v[1], z = v[2];
    if (rx) {
      const c = Math.cos(rx), s = Math.sin(rx);
      const ny = y * c - z * s, nz = y * s + z * c;
      y = ny; z = nz;
    }
    if (ry) {
      const c = Math.cos(ry), s = Math.sin(ry);
      const nx = x * c + z * s, nz = -x * s + z * c;
      x = nx; z = nz;
    }
    if (rz) {
      const c = Math.cos(rz), s = Math.sin(rz);
      const nx = x * c - y * s, ny = x * s + y * c;
      x = nx; y = ny;
    }
    return [x, y, z];
  }

  // Smooth anatomical mesh builder
  // partTag: 0=body, 1=tail/caudal fin, 2=ear/wing/crest/dorsal fin, 3=turntable halo, 4=orbit particles, 5=glossy eye/wet nose
  function createBuilder() {
    const pos = [], norm = [], col = [], tag = [];

    function pushV(p, n, rgb, ptag) {
      const len = Math.hypot(n[0], n[1], n[2]) || 1;
      pos.push(p[0], p[1], p[2]);
      norm.push(n[0] / len, n[1] / len, n[2] / len);
      col.push(rgb[0], rgb[1], rgb[2]);
      tag.push(ptag);
    }

    function addEllipsoid(cx, cy, cz, rx, ry, rz, rgb, rotX = 0, rotY = 0, rotZ = 0, ptag = 0, uSeg = 14, vSeg = 10, colorFn = null) {
      const grid = [];
      for (let iv = 0; iv <= vSeg; iv++) {
        const theta = (iv / vSeg) * Math.PI;
        const st = Math.sin(theta), ct = Math.cos(theta);
        const row = [];
        for (let iu = 0; iu <= uSeg; iu++) {
          const phi = (iu / uSeg) * Math.PI * 2;
          const sp = Math.sin(phi), cp = Math.cos(phi);
          const lx = st * cp * rx;
          const ly = ct * ry;
          const lz = st * sp * rz;
          const lnx = (st * cp) / Math.max(0.02, rx);
          const lny = ct / Math.max(0.02, ry);
          const lnz = (st * sp) / Math.max(0.02, rz);
          const rp = rotVec([lx, ly, lz], rotX, rotY, rotZ);
          const rn = rotVec([lnx, lny, lnz], rotX, rotY, rotZ);
          const cVal = colorFn ? colorFn(st * cp, ct, st * sp, rgb) : rgb;
          row.push({ p: [rp[0] + cx, rp[1] + cy, rp[2] + cz], n: rn, c: cVal });
        }
        grid.push(row);
      }
      for (let iv = 0; iv < vSeg; iv++) {
        for (let iu = 0; iu < uSeg; iu++) {
          const a = grid[iv][iu], b = grid[iv + 1][iu], c = grid[iv + 1][iu + 1], d = grid[iv][iu + 1];
          if (iv > 0) {
            pushV(a.p, a.n, a.c, ptag);
            pushV(b.p, b.n, b.c, ptag);
            pushV(d.p, d.n, d.c, ptag);
          }
          if (iv < vSeg - 1) {
            pushV(b.p, b.n, b.c, ptag);
            pushV(c.p, c.n, c.c, ptag);
            pushV(d.p, d.n, d.c, ptag);
          }
        }
      }
    }

    function addTube(pts, radii, rgbOrFn, segs = 10, ptag = 0, flatAxis = 1.0) {
      if (pts.length < 2) return;
      const rings = [];
      for (let i = 0; i < pts.length; i++) {
        const p = pts[i];
        const prev = pts[Math.max(0, i - 1)];
        const next = pts[Math.min(pts.length - 1, i + 1)];
        let tx = next[0] - prev[0], ty = next[1] - prev[1], tz = next[2] - prev[2];
        const tl = Math.hypot(tx, ty, tz) || 1;
        tx /= tl; ty /= tl; tz /= tl;

        // Stable orthonormal frame
        let ux = 0, uy = 1, uz = 0;
        if (Math.abs(ty) > 0.92) { ux = 1; uy = 0; uz = 0; }
        let bx = ty * uz - tz * uy, by = tz * ux - tx * uz, bz = tx * uy - ty * ux;
        const bl = Math.hypot(bx, by, bz) || 1;
        bx /= bl; by /= bl; bz /= bl;
        const nx = by * tz - bz * ty, ny = bz * tx - bx * tz, nz = bx * ty - by * tx;

        const r = Array.isArray(radii) ? radii[i] : radii;
        const ring = [];
        for (let k = 0; k <= segs; k++) {
          const ang = (k / segs) * Math.PI * 2;
          const ca = Math.cos(ang), sa = Math.sin(ang) * flatAxis;
          const vx = bx * ca + nx * sa;
          const vy = by * ca + ny * sa;
          const vz = bz * ca + nz * sa;
          const colVal = typeof rgbOrFn === 'function' ? rgbOrFn(i / (pts.length - 1), ca, sa) : rgbOrFn;
          ring.push({
            p: [p[0] + vx * r, p[1] + vy * r, p[2] + vz * r],
            n: [vx, vy, vz],
            c: colVal,
          });
        }
        rings.push(ring);
      }

      for (let i = 0; i < rings.length - 1; i++) {
        for (let k = 0; k < segs; k++) {
          const a = rings[i][k], b = rings[i + 1][k], c = rings[i + 1][k + 1], d = rings[i][k + 1];
          pushV(a.p, a.n, a.c, ptag);
          pushV(b.p, b.n, b.c, ptag);
          pushV(d.p, d.n, d.c, ptag);
          pushV(b.p, b.n, b.c, ptag);
          pushV(c.p, c.n, c.c, ptag);
          pushV(d.p, d.n, d.c, ptag);
        }
      }
      // Cap first & last rings with smooth spherical poles
      const startRgb = typeof rgbOrFn === 'function' ? rgbOrFn(0, 0, 0) : rgbOrFn;
      const endRgb = typeof rgbOrFn === 'function' ? rgbOrFn(1, 0, 0) : rgbOrFn;
      const p0 = pts[0], p1 = pts[1];
      const nStart = [p0[0] - p1[0], p0[1] - p1[1], p0[2] - p1[2]];
      const sl = Math.hypot(nStart[0], nStart[1], nStart[2]) || 1;
      const r0 = Array.isArray(radii) ? radii[0] : radii;
      const cap0 = [p0[0] + (nStart[0] / sl) * r0 * 0.5, p0[1] + (nStart[1] / sl) * r0 * 0.5, p0[2] + (nStart[2] / sl) * r0 * 0.5];
      for (let k = 0; k < segs; k++) {
        pushV(cap0, nStart, startRgb, ptag);
        pushV(rings[0][k + 1].p, rings[0][k + 1].n, rings[0][k + 1].c, ptag);
        pushV(rings[0][k].p, rings[0][k].n, rings[0][k].c, ptag);
      }
      const li = pts.length - 1;
      const pe = pts[li], pp = pts[li - 1];
      const nEnd = [pe[0] - pp[0], pe[1] - pp[1], pe[2] - pp[2]];
      const el = Math.hypot(nEnd[0], nEnd[1], nEnd[2]) || 1;
      const re = Array.isArray(radii) ? radii[li] : radii;
      const capE = [pe[0] + (nEnd[0] / el) * re * 0.55, pe[1] + (nEnd[1] / el) * re * 0.55, pe[2] + (nEnd[2] / el) * re * 0.55];
      for (let k = 0; k < segs; k++) {
        pushV(capE, nEnd, endRgb, ptag);
        pushV(rings[li][k].p, rings[li][k].n, rings[li][k].c, ptag);
        pushV(rings[li][k + 1].p, rings[li][k + 1].n, rings[li][k + 1].c, ptag);
      }
    }

    // Thin sculpted fin or feather blade from root edge to fanned tips
    function addFanBlade(rootPts, tipPts, rootRgb, tipRgb, ptag = 1, sideFlip = false) {
      for (let i = 0; i < rootPts.length - 1; i++) {
        const a = rootPts[i], b = rootPts[i + 1], c = tipPts[i + 1], d = tipPts[i];
        const ux = b[0] - a[0], uy = b[1] - a[1], uz = b[2] - a[2];
        const vx = d[0] - a[0], vy = d[1] - a[1], vz = d[2] - a[2];
        let nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
        if (sideFlip) { nx = -nx; ny = -ny; nz = -nz; }
        const nl = Math.hypot(nx, ny, nz) || 1;
        const n = [nx / nl, ny / nl, nz / nl];
        const nBack = [-n[0], -n[1], -n[2]];
        // Front face
        pushV(a, n, rootRgb, ptag); pushV(b, n, rootRgb, ptag); pushV(c, n, tipRgb, ptag);
        pushV(a, n, rootRgb, ptag); pushV(c, n, tipRgb, ptag); pushV(d, n, tipRgb, ptag);
        // Double-sided reverse normal for translucent fins/ears
        pushV(a, nBack, rootRgb, ptag); pushV(c, nBack, tipRgb, ptag); pushV(b, nBack, rootRgb, ptag);
        pushV(a, nBack, rootRgb, ptag); pushV(d, nBack, tipRgb, ptag); pushV(c, nBack, tipRgb, ptag);
      }
    }

    function addGlossyEye(x, y, z, r = 0.044, irisCol = DARK_EYE) {
      addEllipsoid(x, y, z, r, r * 1.05, r * 0.85, irisCol, 0, 0, 0, 5, 10, 8);
      addEllipsoid(x + (x >= 0 ? -r * 0.12 : r * 0.12), y + r * 0.22, z + r * 0.65, r * 0.34, r * 0.34, r * 0.28, [0.99, 0.99, 1.0], 0, 0, 0, 5, 6, 5);
    }

    function addSculptedNose(x, y, z, rx, ry, rz, rgb = WET_NOSE) {
      addEllipsoid(x, y, z, rx, ry, rz, rgb, 0, 0, 0, 5, 10, 8);
    }

    function addRing(ty, rIn, rOut, segs, rgb, ptag = 3) {
      for (let i = 0; i < segs; i++) {
        const a0 = (i / segs) * Math.PI * 2;
        const a1 = ((i + 1) / segs) * Math.PI * 2;
        const p0 = [Math.cos(a0) * rIn, ty, Math.sin(a0) * rIn];
        const p1 = [Math.cos(a0) * rOut, ty, Math.sin(a0) * rOut];
        const p2 = [Math.cos(a1) * rOut, ty, Math.sin(a1) * rOut];
        const p3 = [Math.cos(a1) * rIn, ty, Math.sin(a1) * rIn];
        const n = [0, 1, 0];
        pushV(p0, n, rgb, ptag); pushV(p2, n, rgb, ptag); pushV(p1, n, rgb, ptag);
        pushV(p0, n, rgb, ptag); pushV(p3, n, rgb, ptag); pushV(p2, n, rgb, ptag);
      }
    }

    return { pos, norm, col, tag, addEllipsoid, addTube, addFanBlade, addGlossyEye, addSculptedNose, addRing };
  }

  // Shared 60-subspecies anatomical trait registry matching SPECIES_CATALOG IDs verbatim
  const DOG_BREEDS = {
    golden_retriever:   { main: '#d8a65a', sec: '#f2dfb3', ear: '#b87e34', collar: '#52796f', muz: 0.36, earType: 'flop',   earSz: 1.0,  leg: 1.0,  body: 1.04, fluff: 0.28, tail: 'plume' },
    labrador_retriever: { main: '#e2bd74', sec: '#f6ebd0', ear: '#c99f52', collar: '#2f7f86', muz: 0.36, earType: 'flop',   earSz: 0.92, leg: 1.0,  body: 1.05, fluff: 0.05, tail: 'otter' },
    german_shepherd:    { main: '#c58a47', sec: '#332924', ear: '#2c221e', collar: '#52796f', muz: 0.42, earType: 'prick',  earSz: 1.15, leg: 1.06, body: 1.08, fluff: 0.16, tail: 'saber', mask: 'saddle' },
    french_bulldog:     { main: '#d8c5ae', sec: '#f7f1e7', ear: '#544a44', collar: '#b4693a', muz: 0.18, earType: 'bat',    earSz: 1.25, leg: 0.78, body: 0.88, fluff: 0.0,  tail: 'bob', mask: 'muzzle' },
    poodle:             { main: '#efe5d6', sec: '#fffcf7', ear: '#e5d4bb', collar: '#a05a78', muz: 0.38, earType: 'flop',   earSz: 1.05, leg: 1.02, body: 0.94, fluff: 0.65, tail: 'pom', crown: true },
    beagle:             { main: '#c97b3e', sec: '#f7f3eb', ear: '#6b3e24', collar: '#52796f', muz: 0.32, earType: 'hound',  earSz: 1.32, leg: 0.84, body: 0.98, fluff: 0.0,  tail: 'saber', mask: 'saddle' },
    siberian_husky:     { main: '#869099', sec: '#f5f7f8', ear: '#4c5359', collar: '#2f7f86', muz: 0.38, earType: 'prick',  earSz: 1.0,  leg: 1.02, body: 1.02, fluff: 0.34, tail: 'curl', eye: '#60a5fa', mask: 'husky' },
    corgi:              { main: '#d98236', sec: '#f8f5ef', ear: '#c56b24', collar: '#52796f', muz: 0.30, earType: 'bat',    earSz: 1.28, leg: 0.52, body: 1.24, fluff: 0.25, tail: 'bob', mask: 'corgi' },
    dachshund:          { main: '#7a3c22', sec: '#c27b43', ear: '#592916', collar: '#b4693a', muz: 0.40, earType: 'hound',  earSz: 1.22, leg: 0.46, body: 1.44, fluff: 0.0,  tail: 'otter' },
    shih_tzu:           { main: '#d8c8b0', sec: '#faf7f0', ear: '#7e6348', collar: '#a05a78', muz: 0.16, earType: 'flop',   earSz: 1.08, leg: 0.68, body: 0.88, fluff: 0.55, tail: 'curl', crown: true },
    pomeranian:         { main: '#e69442', sec: '#fae6c3', ear: '#c87228', collar: '#b4693a', muz: 0.24, earType: 'prick',  earSz: 0.72, leg: 0.72, body: 0.80, fluff: 0.78, tail: 'curl' },
    border_collie:      { main: '#25282c', sec: '#f7f7f5', ear: '#1e2024', collar: '#52796f', muz: 0.36, earType: 'prick',  earSz: 0.94, leg: 1.02, body: 1.02, fluff: 0.30, tail: 'plume', mask: 'tuxedo' },
    rottweiler:         { main: '#222224', sec: '#b96931', ear: '#1a1a1c', collar: '#a8322e', muz: 0.30, earType: 'flop',   earSz: 0.88, leg: 1.04, body: 1.10, fluff: 0.0,  tail: 'bob', mask: 'rotty' },
    pug:                { main: '#dfc59c', sec: '#f0dfc4', ear: '#2c2521', collar: '#b4693a', muz: 0.14, earType: 'button', earSz: 0.74, leg: 0.78, body: 0.90, fluff: 0.0,  tail: 'pug_curl', mask: 'muzzle' },
    mixed_dog:          { main: '#c58e58', sec: '#f2e4cc', ear: '#6b4728', collar: '#52796f', muz: 0.34, earType: 'flop',   earSz: 0.95, leg: 0.96, body: 1.0,  fluff: 0.14, tail: 'saber' },
  };

  const CAT_BREEDS = {
    persian:            { main: '#f3ece0', sec: '#ffffff', ear: '#dfcfb7', eye: '#d97706', muz: 0.14, earType: 'small',  fluff: 0.65, slim: 1.12, pattern: 'solid' },
    siamese:            { main: '#efe3cf', sec: '#4a3529', ear: '#3f2b20', eye: '#38bdf8', muz: 0.34, earType: 'tall',   fluff: 0.0,  slim: 0.88, pattern: 'point' },
    maine_coon:         { main: '#9b6b45', sec: '#efe4d4', ear: '#6b4429', eye: '#65a30d', muz: 0.30, earType: 'lynx',   fluff: 0.72, slim: 1.14, pattern: 'tabby' },
    ragdoll:            { main: '#f4eee6', sec: '#5e4c41', ear: '#4c3c32', eye: '#3b82f6', muz: 0.24, earType: 'med',    fluff: 0.48, slim: 1.06, pattern: 'point' },
    british_shorthair:  { main: '#7c8894', sec: '#94a0ac', ear: '#636e79', eye: '#e08e26', muz: 0.20, earType: 'round',  fluff: 0.20, slim: 1.15, pattern: 'solid' },
    bengal:             { main: '#d89648', sec: '#f6e7cb', ear: '#543218', eye: '#16a34a', muz: 0.28, earType: 'med',    fluff: 0.0,  slim: 0.94, pattern: 'spots' },
    sphynx:             { main: '#dfb9ab', sec: '#ebd0c6', ear: '#cfa191', eye: '#eab308', muz: 0.30, earType: 'radar',  fluff: -0.1, slim: 0.84, pattern: 'solid' },
    scottish_fold:      { main: '#b9b4aa', sec: '#e8e3da', ear: '#938e84', eye: '#d97706', muz: 0.20, earType: 'fold',   fluff: 0.16, slim: 1.08, pattern: 'solid' },
    tabby_dsh:          { main: '#cf8243', sec: '#f6ead7', ear: '#8a4c1d', eye: '#4d7c0f', muz: 0.26, earType: 'med',    fluff: 0.06, slim: 0.98, pattern: 'tabby' },
    abyssinian:         { main: '#b86238', sec: '#e3ac79', ear: '#7b391b', eye: '#65a30d', muz: 0.30, earType: 'tall',   fluff: 0.0,  slim: 0.90, pattern: 'solid' },
  };

  function buildCanine(b, breedId) {
    const t = DOG_BREEDS[breedId] || DOG_BREEDS.golden_retriever;
    const main = hexToRgb(t.main), sec = hexToRgb(t.sec), ear = hexToRgb(t.ear), col = hexToRgb(t.collar);
    const eyeC = t.eye ? hexToRgb(t.eye) : DARK_EYE;
    const groundY = -0.88;
    const legH = 0.44 * t.leg;
    const bodyY = groundY + legH + 0.18;
    const bLen = 0.50 * t.body;
    const bRad = t.fluff > 0.4 ? 0.30 : 0.26;

    // Sculpted ribcage + abdomen (organic dual ellipsoids instead of a single prism)
    b.addEllipsoid(0, bodyY + 0.04, 0.14 * t.body, bRad * 1.04, bRad * 0.98, bLen * 0.62, t.mask === 'tuxedo' || t.mask === 'saddle' ? main : main, -0.06, 0, 0, 0, 16, 12);
    b.addEllipsoid(0, bodyY + 0.02, -0.18 * t.body, bRad * 0.90, bRad * 0.88, bLen * 0.55, main, 0.06, 0, 0, 0, 14, 10);
    // Warm chest bib + belly
    b.addEllipsoid(0, bodyY + 0.01, 0.26 * t.body + 0.04, bRad * 0.72, bRad * 0.76, 0.18, sec, 0.2, 0, 0, 0, 12, 10);
    if (t.mask === 'saddle') {
      b.addEllipsoid(0, bodyY + 0.15, -0.02, bRad * 0.88, 0.16, bLen * 0.72, sec, 0, 0, 0, 0, 12, 8);
    }
    if (t.fluff > 0.35) {
      b.addEllipsoid(0, bodyY + 0.18, 0.28 * t.body, 0.30 + t.fluff * 0.08, 0.22, 0.22, sec, 0.3, 0, 0, 0, 14, 10);
    }

    // Articulated 4 tapered legs with rounded paws
    const frontZ = 0.24 * t.body;
    const backZ = -0.25 * t.body;
    const pawCol = (t.mask === 'corgi' || t.mask === 'tuxedo' || t.mask === 'saddle') ? sec : main;
    for (const sx of [-0.15, 0.15]) {
      const fPts = [[sx, bodyY - 0.04, frontZ], [sx, groundY + legH * 0.45, frontZ + 0.02], [sx, groundY + 0.04, frontZ + 0.04]];
      b.addTube(fPts, [0.095, 0.072, 0.062], (u) => (u > 0.65 ? pawCol : main), 10, 0);
      b.addEllipsoid(sx, groundY + 0.045, frontZ + 0.08, 0.075, 0.048, 0.09, pawCol, 0, 0, 0, 0, 10, 8);

      const bPts = [[sx, bodyY - 0.02, backZ], [sx, groundY + legH * 0.50, backZ - 0.04], [sx, groundY + 0.04, backZ - 0.01]];
      b.addTube(bPts, [0.115, 0.078, 0.062], (u) => (u > 0.65 ? pawCol : main), 10, 0);
      b.addEllipsoid(sx, groundY + 0.045, backZ + 0.04, 0.075, 0.048, 0.09, pawCol, 0, 0, 0, 0, 10, 8);
    }

    // Muscular neck + collar & golden botanical tag
    const headY = bodyY + 0.36;
    const headZ = 0.32 * t.body + 0.04;
    b.addTube([[0, bodyY + 0.10, headZ - 0.08], [0, headY - 0.08, headZ - 0.02]], [0.18, 0.16], main, 12, 0);
    b.addTube([[0, bodyY + 0.16, headZ - 0.06], [0, bodyY + 0.22, headZ - 0.03]], [0.195, 0.195], col, 14, 0);
    b.addEllipsoid(0, bodyY + 0.10, headZ + 0.15, 0.042, 0.045, 0.022, GOLD, 0, 0, 0, 5, 10, 8);

    // Sculpted cranium + cheeks + poodle crown if applicable
    b.addEllipsoid(0, headY, headZ, 0.22, 0.21, 0.23, main, 0, 0, 0, 0, 16, 12);
    if (t.crown) {
      b.addEllipsoid(0, headY + 0.18, headZ + 0.02, 0.15, 0.12, 0.15, sec, 0, 0, 0, 0, 12, 10);
    }

    // Parametric snout & wet nose
    const mLen = t.muz * 0.56;
    const mCol = (t.mask === 'muzzle') ? ear : ((t.mask === 'husky' || t.mask === 'corgi' || t.mask === 'tuxedo' || t.mask === 'rotty') ? sec : main);
    b.addEllipsoid(0, headY - 0.055, headZ + 0.14 + mLen * 0.45, 0.115, 0.09, 0.12 + mLen * 0.5, mCol, 0.06, 0, 0, 0, 14, 10);
    b.addSculptedNose(0, headY - 0.02, headZ + 0.23 + mLen, 0.046, 0.034, 0.036, WET_NOSE);

    // Expressive glossy eyes with subtle brow spots on Rottweiler / Husky mask
    for (const sx of [-1, 1]) {
      b.addGlossyEye(sx * 0.105, headY + 0.055, headZ + 0.185, 0.040, eyeC);
      if (t.mask === 'rotty') {
        b.addEllipsoid(sx * 0.09, headY + 0.11, headZ + 0.17, 0.035, 0.022, 0.025, sec, 0, 0, 0, 0, 8, 6);
      }
    }

    // Anatomical Ears (Flop / Prick / Bat / Hound / Button)
    for (const sx of [-1, 1]) {
      if (t.earType === 'prick' || t.earType === 'bat') {
        const eh = 0.21 * t.earSz;
        const ew = t.earType === 'bat' ? 0.11 : 0.085;
        const ex = sx * (0.14 + (t.earType === 'bat' ? 0.04 : 0));
        b.addEllipsoid(ex, headY + 0.17 + eh * 0.42, headZ - 0.02, ew, eh * 0.58, 0.05, ear, 0.12, 0, -sx * 0.24, 2, 12, 10);
        b.addEllipsoid(ex, headY + 0.16 + eh * 0.36, headZ + 0.015, ew * 0.56, eh * 0.40, 0.02, PINK, 0.12, 0, -sx * 0.24, 2, 8, 6);
      } else if (t.earType === 'button') {
        b.addEllipsoid(sx * 0.20, headY + 0.09, headZ + 0.02, 0.075, 0.085, 0.045, ear, 0.35, 0, sx * 0.48, 2, 10, 8);
      } else {
        const drop = t.earType === 'hound' ? 0.32 * t.earSz : 0.22 * t.earSz;
        const ePts = [
          [sx * 0.19, headY + 0.10, headZ - 0.02],
          [sx * 0.24, headY - 0.02, headZ + 0.01],
          [sx * 0.23, headY - drop, headZ + 0.04],
        ];
        b.addTube(ePts, [0.06, 0.085, 0.072], ear, 10, 2, 0.55);
      }
    }

    // Tail Styles
    const tZ = -bLen * 0.68 - 0.06;
    const tY = bodyY + 0.08;
    if (t.tail === 'bob') {
      b.addEllipsoid(0, tY + 0.03, tZ - 0.04, 0.065, 0.065, 0.08, main, -0.4, 0, 0, 1, 10, 8);
    } else if (t.tail === 'pug_curl' || t.tail === 'curl') {
      b.addTube(
        [[0, tY, tZ], [0, tY + 0.18, tZ - 0.08], [0, tY + 0.30, tZ + 0.04], [0.04, tY + 0.22, tZ + 0.12]],
        t.tail === 'curl' ? [0.08, 0.09, 0.08, 0.05] : [0.05, 0.048, 0.042, 0.032],
        t.tail === 'curl' ? sec : main,
        10,
        1
      );
    } else if (t.tail === 'pom') {
      b.addTube([[0, tY, tZ], [0, tY + 0.18, tZ - 0.14]], [0.05, 0.045], main, 8, 1);
      b.addEllipsoid(0, tY + 0.22, tZ - 0.18, 0.11, 0.11, 0.11, sec, 0, 0, 0, 1, 12, 10);
    } else {
      const rCurve = t.tail === 'plume' ? [0.07, 0.085, 0.065, 0.03] : [0.065, 0.055, 0.042, 0.025];
      b.addTube(
        [[0, tY, tZ], [0, tY + 0.10, tZ - 0.16], [0, tY + 0.24, tZ - 0.24], [0, tY + 0.38, tZ - 0.18]],
        rCurve,
        t.tail === 'plume' ? sec : main,
        10,
        1
      );
    }
  }

  function buildFeline(b, breedId) {
    const t = CAT_BREEDS[breedId] || CAT_BREEDS.tabby_dsh;
    const main = hexToRgb(t.main), sec = hexToRgb(t.sec), ear = hexToRgb(t.ear), eyeC = hexToRgb(t.eye);
    const pointCol = t.pattern === 'point' ? sec : main;
    const w = t.slim;
    const groundY = -0.88;

    // Seated graceful feline haunches + chest
    b.addEllipsoid(0, groundY + 0.36, -0.06, 0.23 * w, 0.28, 0.24 * w, main, 0.24, 0, 0, 0, 16, 12);
    b.addEllipsoid(0, groundY + 0.56, 0.07, 0.18 * w, 0.24, 0.18 * w, main, 0.15, 0, 0, 0, 14, 10);
    b.addEllipsoid(0, groundY + 0.52, 0.18, 0.13 * w, 0.20, 0.10, t.pattern === 'point' ? main : sec, 0.12, 0, 0, 0, 12, 8);
    if (t.fluff > 0.35) {
      b.addEllipsoid(0, groundY + 0.72, 0.10, 0.24, 0.18, 0.20, sec, 0.15, 0, 0, 0, 14, 10);
    }
    if (t.pattern === 'spots' || t.pattern === 'tabby') {
      const spotCol = mixRgb(main, ear, 0.75);
      for (let i = 0; i < 4; i++) {
        b.addEllipsoid((i % 2 ? 1 : -1) * 0.17, groundY + 0.38 + i * 0.06, -0.08 + i * 0.04, 0.055, 0.04, 0.04, spotCol, 0, 0, 0, 0, 8, 6);
      }
    }

    // Haunches & neat front legs with point socks
    for (const sx of [-1, 1]) {
      b.addEllipsoid(sx * 0.18 * w, groundY + 0.20, -0.10, 0.11, 0.18, 0.15, main, 0, sx * 0.2, 0, 0, 12, 10);
      b.addTube(
        [[sx * 0.095, groundY + 0.50, 0.13], [sx * 0.085, groundY + 0.24, 0.16], [sx * 0.085, groundY + 0.04, 0.18]],
        [0.062, 0.048, 0.046],
        (u) => (u > 0.72 ? pointCol : main),
        10,
        0
      );
      b.addEllipsoid(sx * 0.085, groundY + 0.04, 0.21, 0.055, 0.036, 0.068, pointCol, 0, 0, 0, 0, 10, 8);
    }

    // Head + cheeks + whisker muzzle pads
    const headY = groundY + 0.96;
    const headZ = 0.14;
    b.addEllipsoid(0, headY, headZ, 0.21 * w, 0.19, 0.20, main, 0, 0, 0, 0, 16, 12);
    if (t.pattern === 'point') {
      b.addEllipsoid(0, headY - 0.03, headZ + 0.14, 0.14, 0.12, 0.10, sec, 0, 0, 0, 0, 12, 10);
    }
    const mOut = 0.12 + t.muz * 0.18;
    b.addEllipsoid(-0.042, headY - 0.055, headZ + mOut, 0.052, 0.042, 0.05, t.pattern === 'point' ? sec : sec, 0, 0, 0, 0, 10, 8);
    b.addEllipsoid(0.042, headY - 0.055, headZ + mOut, 0.052, 0.042, 0.05, t.pattern === 'point' ? sec : sec, 0, 0, 0, 0, 10, 8);
    b.addSculptedNose(0, headY - 0.035, headZ + mOut + 0.042, 0.030, 0.024, 0.024, t.pattern === 'point' ? sec : PINK);

    // Cat eyes
    for (const sx of [-1, 1]) {
      b.addGlossyEye(sx * 0.085, headY + 0.025, headZ + 0.17, 0.044, eyeC);
    }

    // Feline Ear Variations
    for (const sx of [-1, 1]) {
      if (t.earType === 'fold') {
        b.addEllipsoid(sx * 0.16, headY + 0.13, headZ + 0.03, 0.075, 0.05, 0.06, pointCol, 0.55, 0, -sx * 0.45, 2, 10, 8);
      } else {
        const eh = t.earType === 'radar' ? 0.23 : (t.earType === 'tall' || t.earType === 'lynx' ? 0.19 : (t.earType === 'small' ? 0.11 : 0.15));
        const ew = t.earType === 'radar' ? 0.10 : 0.078;
        const tilt = t.earType === 'radar' ? 0.42 : 0.25;
        b.addEllipsoid(sx * 0.135, headY + 0.16 + eh * 0.35, headZ - 0.01, ew, eh * 0.56, 0.042, pointCol, 0.08, 0, -sx * tilt, 2, 12, 10);
        b.addEllipsoid(sx * 0.135, headY + 0.15 + eh * 0.30, headZ + 0.02, ew * 0.55, eh * 0.38, 0.02, PINK, 0.08, 0, -sx * tilt, 2, 8, 6);
        if (t.earType === 'lynx') {
          b.addEllipsoid(sx * 0.16, headY + 0.20 + eh * 0.72, headZ - 0.01, 0.022, 0.05, 0.022, pointCol, 0, 0, -sx * tilt, 2, 6, 5);
        }
      }
    }

    // Sweeping curved cat tail
    const tailPts = [
      [0, groundY + 0.16, -0.24],
      [0.14, groundY + 0.22, -0.44],
      [0.24, groundY + 0.42, -0.42],
      [0.18, groundY + 0.62, -0.28],
    ];
    const tRad = t.fluff > 0.35 ? [0.068, 0.08, 0.078, 0.055] : (t.slim < 0.88 ? [0.036, 0.032, 0.026, 0.02] : [0.052, 0.048, 0.042, 0.032]);
    b.addTube(tailPts, tRad, (u) => (u > 0.55 ? pointCol : main), 10, 1);
  }

  function buildRabbit(b, breedId) {
    const configs = {
      holland_lop:      { main: '#e6d6c3', sec: '#fffbf5', ear: '#b89878', lop: true,  len: 1.0, fluff: 0.12 },
      mini_lop:         { main: '#c58f5e', sec: '#f7ece0', ear: '#9e6a3c', lop: true,  len: 1.02, fluff: 0.14 },
      netherland_dwarf: { main: '#d8cfc6', sec: '#ffffff', ear: '#b2a69c', lop: false, len: 0.86, earH: 0.55, fluff: 0.1 },
      lionhead:         { main: '#f2e4d5', sec: '#ffffff', ear: '#c7a483', lop: false, len: 0.96, earH: 0.82, fluff: 0.72 },
      rex:              { main: '#8c6d5b', sec: '#dfd3ca', ear: '#6b4f3f', lop: false, len: 1.06, earH: 0.95, fluff: 0.0 },
      flemish_giant:    { main: '#9b958e', sec: '#e5e0d8', ear: '#78726b', lop: false, len: 1.24, earH: 1.25, fluff: 0.08 },
      angora:           { main: '#faf6ef', sec: '#ffffff', ear: '#e5d4c8', lop: false, len: 1.06, earH: 0.90, fluff: 0.85 },
    };
    const t = configs[breedId] || configs.holland_lop;
    const main = hexToRgb(t.main), sec = hexToRgb(t.sec), ear = hexToRgb(t.ear);
    const groundY = -0.88;
    const fluffR = 0.06 * t.fluff;

    b.addEllipsoid(0, groundY + 0.34, -0.06, 0.30 + fluffR, 0.27 + fluffR, 0.38 * t.len + fluffR, main, 0.08, 0, 0, 0, 16, 12);
    b.addEllipsoid(0, groundY + 0.30, 0.22, 0.20, 0.18, 0.14, sec, 0.15, 0, 0, 0, 12, 10);
    // Head & Lionhead mane
    const hY = groundY + 0.62, hZ = 0.24 * t.len;
    if (t.fluff > 0.5) {
      b.addEllipsoid(0, hY - 0.02, hZ - 0.05, 0.28, 0.25, 0.22, sec, 0, 0, 0, 0, 14, 10);
    }
    b.addEllipsoid(0, hY, hZ, 0.20 + fluffR * 0.6, 0.19 + fluffR * 0.5, 0.22, main, 0, 0, 0, 0, 16, 12);
    b.addSculptedNose(0, hY - 0.025, hZ + 0.215, 0.036, 0.028, 0.026, PINK);
    for (const sx of [-1, 1]) {
      b.addGlossyEye(sx * 0.125, hY + 0.04, hZ + 0.135, 0.038, DARK_EYE);
      b.addEllipsoid(sx * 0.12, groundY + 0.06, hZ + 0.02, 0.065, 0.045, 0.095, sec, 0, 0, 0, 0, 10, 8);
      b.addEllipsoid(sx * 0.20, groundY + 0.14, -0.14, 0.10, 0.14, 0.16, main, 0, 0, 0, 0, 10, 8);
      // Lop vs Upright Ears
      if (t.lop) {
        const lPts = [
          [sx * 0.18, hY + 0.12, hZ - 0.02],
          [sx * 0.25, hY - 0.02, hZ],
          [sx * 0.25, hY - 0.28, hZ + 0.04],
        ];
        b.addTube(lPts, [0.055, 0.075, 0.065], ear, 10, 2, 0.48);
      } else {
        const eh = 0.42 * (t.earH || 1.0);
        b.addEllipsoid(sx * 0.095, hY + 0.15 + eh * 0.5, hZ - 0.06, 0.068, eh * 0.55, 0.036, main, -0.18, 0, -sx * 0.14, 2, 12, 10);
        b.addEllipsoid(sx * 0.095, hY + 0.15 + eh * 0.48, hZ - 0.04, 0.038, eh * 0.40, 0.018, PINK, -0.18, 0, -sx * 0.14, 2, 8, 6);
      }
    }
    // Fluffy cotton tail
    b.addEllipsoid(0, groundY + 0.28, -0.42 * t.len, 0.12, 0.12, 0.12, CREAM, 0, 0, 0, 1, 12, 10);
  }

  function buildAvian(b, breedId) {
    const configs = {
      budgerigar:   { body: '#4ade80', belly: '#fde047', wing: '#15803d', tail: '#2563eb', beak: '#d4a24c', crest: false, sz: 0.88 },
      cockatiel:    { body: '#9ca3af', belly: '#d1d5db', wing: '#6b7280', tail: '#4b5563', beak: '#e5d4b8', crest: true, face: '#fef08a', cheek: '#f97316', sz: 0.96 },
      african_grey: { body: '#8e969e', belly: '#a8b0b8', wing: '#697179', tail: '#dc2626', beak: '#1f2937', crest: false, sz: 1.06 },
      macaw:        { body: '#dc2626', belly: '#ef4444', wing: '#1d4ed8', tail: '#2563eb', beak: '#f5efe6', crest: false, sz: 1.14, longTail: true },
      canary:       { body: '#facc15', belly: '#fef08a', wing: '#eab308', tail: '#ca8a04', beak: '#fb923c', crest: false, sz: 0.82 },
      lovebird:     { body: '#22c55e', belly: '#86efac', wing: '#15803d', tail: '#16a34a', beak: '#f5d0c5', face: '#fb7185', sz: 0.88 },
      conure:       { body: '#f97316', belly: '#facc15', wing: '#16a34a', tail: '#0284c7', beak: '#292524', sz: 0.98 },
    };
    const t = configs[breedId] || configs.cockatiel;
    const body = hexToRgb(t.body), belly = hexToRgb(t.belly), wing = hexToRgb(t.wing), tail = hexToRgb(t.tail), beak = hexToRgb(t.beak);
    const face = t.face ? hexToRgb(t.face) : body;
    const s = t.sz;
    const groundY = -0.82;

    // Natural wood perch + feet claws
    b.addTube([[-0.55, groundY + 0.16, 0.04], [0.55, groundY + 0.16, 0.04]], [0.042, 0.042], hexToRgb('#785a3c'), 10, 0);
    for (const sx of [-0.09, 0.09]) {
      b.addEllipsoid(sx, groundY + 0.21, 0.06, 0.036, 0.03, 0.048, GOLD, 0, 0, 0, 0, 8, 6);
    }

    // Streamlined chest/torso
    b.addEllipsoid(0, groundY + 0.56, 0.02, 0.23 * s, 0.34 * s, 0.25 * s, body, 0.36, 0, 0, 0, 16, 12);
    b.addEllipsoid(0, groundY + 0.53, 0.11, 0.17 * s, 0.25 * s, 0.16 * s, belly, 0.36, 0, 0, 0, 12, 10);

    // Head + cheek patches + hooked/conical beak + crest
    const hY = groundY + 0.96 * s + 0.08, hZ = 0.16;
    b.addEllipsoid(0, hY, hZ, 0.17 * s, 0.17 * s, 0.18 * s, face, 0, 0, 0, 0, 14, 12);
    b.addTube([[0, hY - 0.01, hZ + 0.14 * s], [0, hY - 0.05, hZ + 0.25 * s], [0, hY - 0.11, hZ + 0.27 * s]], [0.062 * s, 0.042 * s, 0.016 * s], beak, 10, 0);
    for (const sx of [-1, 1]) {
      b.addGlossyEye(sx * 0.11 * s, hY + 0.03, hZ + 0.10 * s, 0.034, DARK_EYE);
      if (t.cheek) {
        b.addEllipsoid(sx * 0.135 * s, hY - 0.03, hZ + 0.06 * s, 0.045, 0.045, 0.03, hexToRgb(t.cheek), 0, 0, 0, 0, 10, 8);
      }
      // Sculpted layered wings
      const rw = [[sx * 0.16 * s, groundY + 0.72, 0.02], [sx * 0.17 * s, groundY + 0.56, -0.06], [sx * 0.14 * s, groundY + 0.40, -0.14]];
      const tw = [[sx * 0.48 * s, groundY + 0.76, -0.10], [sx * 0.52 * s, groundY + 0.54, -0.22], [sx * 0.24 * s, groundY + 0.30, -0.28]];
      b.addFanBlade(rw, tw, wing, mixRgb(wing, body, 0.4), 2, sx < 0);
    }
    if (t.crest) {
      b.addTube([[0, hY + 0.14, hZ + 0.02], [0, hY + 0.30, hZ - 0.06], [0, hY + 0.39, hZ - 0.18]], [0.036, 0.024, 0.01], face, 8, 2);
    }
    const tailLen = t.longTail ? 0.65 : 0.36;
    b.addFanBlade(
      [[-0.08, groundY + 0.34, -0.14], [0, groundY + 0.34, -0.16], [0.08, groundY + 0.34, -0.14]],
      [[-0.12, groundY + 0.12 - tailLen * 0.4, -0.24 - tailLen], [0, groundY + 0.10 - tailLen * 0.42, -0.28 - tailLen], [0.12, groundY + 0.12 - tailLen * 0.4, -0.24 - tailLen]],
      tail, mixRgb(tail, GOLD, 0.2), 1
    );
  }

  function buildReptile(b, breedId) {
    const groundY = -0.86;
    if (breedId === 'ball_python' || breedId === 'corn_snake') {
      const isBall = breedId === 'ball_python';
      const baseC = hexToRgb(isBall ? '#b58d52' : '#d95328');
      const saddleC = hexToRgb(isBall ? '#3d281a' : '#7a1c14');
      // Sculpted overlapping 3D coiled snake body
      const pts = [], radii = [];
      const steps = 42;
      for (let i = 0; i <= steps; i++) {
        const u = i / steps;
        const ang = u * Math.PI * 3.4;
        const rOrbit = 0.62 * (1 - u * 0.52);
        const px = Math.cos(ang) * rOrbit;
        const pz = Math.sin(ang) * rOrbit;
        const py = groundY + 0.14 + (u > 0.78 ? (u - 0.78) * 2.2 : u * 0.24);
        pts.push([px, py, pz]);
        radii.push(0.05 + Math.sin(u * Math.PI) * 0.085);
      }
      b.addTube(pts, radii, (u) => (Math.sin(u * 42) > 0.15 ? saddleC : baseC), 12, 0);
      const hp = pts[pts.length - 1];
      b.addEllipsoid(hp[0], hp[1] + 0.04, hp[2] + 0.08, 0.12, 0.075, 0.15, baseC, 0.08, 0, 0, 0, 12, 10);
      for (const sx of [-1, 1]) {
        b.addGlossyEye(hp[0] + sx * 0.085, hp[1] + 0.065, hp[2] + 0.13, 0.028, GOLD);
      }
      b.addTube([[hp[0], hp[1] + 0.01, hp[2] + 0.22], [hp[0], hp[1], hp[2] + 0.30]], [0.01, 0.006], PINK, 6, 1);
      return;
    }

    if (breedId === 'red_eared_slider') {
      const shellC = hexToRgb('#3d5a3b'), rimC = hexToRgb('#a38c46'), skinC = hexToRgb('#4e7044'), earRed = hexToRgb('#d9463e');
      // Domed hexagonal carapace & pale plastron
      b.addEllipsoid(0, groundY + 0.26, 0, 0.50, 0.32, 0.58, shellC, 0, 0, 0, 0, 16, 10);
      b.addEllipsoid(0, groundY + 0.16, 0, 0.53, 0.07, 0.61, rimC, 0, 0, 0, 0, 16, 8);
      b.addEllipsoid(0, groundY + 0.12, 0, 0.44, 0.07, 0.52, CREAM, 0, 0, 0, 0, 12, 6);
      // Neck + head + signature red ear stripes
      b.addTube([[0, groundY + 0.22, 0.44], [0, groundY + 0.34, 0.66], [0, groundY + 0.40, 0.78]], [0.11, 0.095, 0.09], skinC, 10, 0);
      b.addEllipsoid(0, groundY + 0.42, 0.84, 0.12, 0.095, 0.14, skinC, 0, 0, 0, 0, 12, 10);
      for (const sx of [-1, 1]) {
        b.addGlossyEye(sx * 0.08, groundY + 0.45, 0.90, 0.030, GOLD);
        b.addEllipsoid(sx * 0.105, groundY + 0.42, 0.77, 0.025, 0.026, 0.065, earRed, 0, 0, 0, 0, 8, 6);
        b.addTube([[sx * 0.36, groundY + 0.14, 0.28], [sx * 0.50, groundY + 0.06, 0.36]], [0.08, 0.07], skinC, 8, 0);
        b.addTube([[sx * 0.36, groundY + 0.14, -0.28], [sx * 0.48, groundY + 0.06, -0.34]], [0.08, 0.07], skinC, 8, 0);
      }
      b.addTube([[0, groundY + 0.16, -0.52], [0, groundY + 0.12, -0.68]], [0.05, 0.015], skinC, 6, 1);
      return;
    }

    if (breedId === 'chameleon') {
      const green = hexToRgb('#34a853'), band = hexToRgb('#2f7f86'), casque = hexToRgb('#65a30d');
      b.addTube([[-0.75, groundY + 0.24, 0], [0.75, groundY + 0.24, 0]], [0.045, 0.04], hexToRgb('#6d5137'), 10, 0);
      // Laterally compressed arched chameleon torso + helmet casque + turret eyes + spiral tail
      b.addEllipsoid(0, groundY + 0.48, 0.02, 0.16, 0.26, 0.42, (x, y, z) => (Math.sin(z * 16) > 0.2 ? band : green), 0.12, 0, 0, 0, 14, 12);
      b.addEllipsoid(0, groundY + 0.56, 0.46, 0.15, 0.15, 0.20, green, 0, 0, 0, 0, 12, 10);
      b.addEllipsoid(0, groundY + 0.74, 0.38, 0.07, 0.16, 0.12, casque, -0.38, 0, 0, 2, 10, 8);
      for (const sx of [-1, 1]) {
        b.addEllipsoid(sx * 0.14, groundY + 0.59, 0.49, 0.068, 0.068, 0.068, casque, 0, 0, 0, 0, 10, 8);
        b.addGlossyEye(sx * 0.18, groundY + 0.59, 0.50, 0.032, DARK_EYE);
        b.addTube([[sx * 0.12, groundY + 0.38, 0.24], [sx * 0.15, groundY + 0.26, 0.24]], [0.05, 0.04], green, 8, 0);
        b.addTube([[sx * 0.12, groundY + 0.38, -0.22], [sx * 0.15, groundY + 0.26, -0.22]], [0.05, 0.04], green, 8, 0);
      }
      // Spiral prehensile tail
      const spiral = [], sRad = [];
      for (let i = 0; i <= 20; i++) {
        const u = i / 20;
        const th = u * Math.PI * 2.5;
        const sr = 0.24 * (1 - u * 0.65);
        spiral.push([0, groundY + 0.38 - Math.cos(th) * sr, -0.44 - Math.sin(th) * sr]);
        sRad.push(0.06 * (1 - u * 0.72));
      }
      b.addTube(spiral, sRad, green, 8, 1);
      return;
    }

    // Lizards: Bearded Dragon, Leopard Gecko, Crested Gecko
    const isBeardie = breedId === 'bearded_dragon';
    const isCrested = breedId === 'crested_gecko';
    const scaleC = hexToRgb(isBeardie ? '#c79759' : (isCrested ? '#a8703c' : '#e6b84c'));
    const spotC = hexToRgb(isBeardie ? '#7d5428' : '#3a2b1c');
    b.addEllipsoid(0, groundY + 0.24, 0, isBeardie ? 0.32 : 0.20, 0.14, 0.44, scaleC, 0, 0, 0, 0, 14, 10);
    b.addEllipsoid(0, groundY + 0.32, 0.46, isBeardie ? 0.21 : 0.15, 0.12, 0.20, scaleC, 0.08, 0, 0, 0, 12, 10);
    if (isBeardie) {
      b.addEllipsoid(0, groundY + 0.22, 0.44, 0.20, 0.10, 0.12, spotC, 0.25, 0, 0, 2, 10, 8);
    }
    for (const sx of [-1, 1]) {
      b.addGlossyEye(sx * 0.11, groundY + 0.37, 0.50, 0.032, isCrested ? GOLD : DARK_EYE);
      b.addTube([[sx * 0.20, groundY + 0.22, 0.22], [sx * 0.32, groundY + 0.14, 0.28], [sx * 0.34, groundY + 0.04, 0.32]], [0.055, 0.045, 0.035], scaleC, 8, 0);
      b.addTube([[sx * 0.20, groundY + 0.22, -0.22], [sx * 0.32, groundY + 0.14, -0.26], [sx * 0.34, groundY + 0.04, -0.22]], [0.055, 0.045, 0.035], scaleC, 8, 0);
    }
    // Tail (fat bulbous tail on Leopard Gecko, tapering on Bearded Dragon, leaf paddle on Crested Gecko)
    const tRad = isBeardie ? [0.09, 0.06, 0.025] : (isCrested ? [0.055, 0.08, 0.045] : [0.075, 0.12, 0.045]);
    b.addTube([[0, groundY + 0.22, -0.38], [0.08, groundY + 0.16, -0.64], [0.18, groundY + 0.14, -0.84]], tRad, scaleC, 10, 1);
  }

  function buildFish(b, breedId) {
    const configs = {
      betta_fish: { body: '#2563eb', stripe: '#dc2626', fin: '#7c3aed', len: 1.05, h: 0.72, veil: true },
      goldfish:   { body: '#f97316', stripe: '#fed7aa', fin: '#fb923c', len: 0.92, h: 1.02, veil: true },
      guppy:      { body: '#14b8a6', stripe: '#facc15', fin: '#38bdf8', len: 0.96, h: 0.68, fan: true },
      clownfish:  { body: '#f97316', stripe: '#ffffff', fin: '#1f2937', len: 0.95, h: 0.92, bands: true },
      neon_tetra: { body: '#cbd5e1', stripe: '#06b6d4', fin: '#ef4444', len: 1.08, h: 0.65, neon: true },
      koi:        { body: '#fafaf9', stripe: '#dc2626', fin: '#1c1917', len: 1.24, h: 0.84, koi: true },
      angelfish:  { body: '#e2e8f0', stripe: '#334155', fin: '#64748b', len: 0.72, h: 1.48, angel: true },
    };
    const t = configs[breedId] || configs.clownfish;
    const body = hexToRgb(t.body), stripe = hexToRgb(t.stripe), fin = hexToRgb(t.fin);

    // Sculpted hydrodynamic body with breed markings
    b.addEllipsoid(0, 0.02, 0.08, 0.19, 0.28 * t.h, 0.48 * t.len, (x, y, z) => {
      if (t.bands && (Math.abs(z) < 0.14 || z > 0.44 || z < -0.52)) return stripe;
      if (t.neon) return y > 0.05 ? stripe : (z < 0 && y < -0.04 ? fin : body);
      if (t.koi && (z > 0.12 || Math.sin(z * 10 + x * 4) > 0.35)) return stripe;
      if (t.angel && Math.abs(Math.sin(z * 9)) > 0.6) return stripe;
      return body;
    }, 0, 0, 0, 0, 18, 12);

    for (const sx of [-1, 1]) {
      b.addGlossyEye(sx * 0.13, 0.08 * t.h, 0.36 * t.len, 0.042, DARK_EYE);
      b.addEllipsoid(sx * 0.16, 0.08 * t.h, 0.36 * t.len, 0.012, 0.05, 0.05, GOLD, 0, 0, 0, 5, 8, 6);
      // Pectoral fins
      b.addFanBlade(
        [[sx * 0.17, -0.02, 0.16], [sx * 0.16, -0.08, 0.06]],
        [[sx * 0.36, -0.10, -0.02], [sx * 0.32, -0.18, -0.12]],
        body, fin, 2, sx < 0
      );
    }

    // Flowing caudal tail + dorsal sail
    const tailSpread = t.veil ? 0.54 : (t.fan ? 0.42 : 0.32);
    const tailLen = t.veil ? 0.65 : 0.44;
    const zR = -0.36 * t.len;
    b.addFanBlade(
      [[0, 0.12 * t.h, zR], [0, 0, zR - 0.04], [0, -0.12 * t.h, zR]],
      [[0, tailSpread, zR - tailLen], [0, 0.02, zR - tailLen * 0.85], [0, -tailSpread, zR - tailLen]],
      body, fin, 1
    );
    const dHeight = t.angel ? 0.72 : (t.veil ? 0.42 : 0.28);
    b.addFanBlade(
      [[0, 0.24 * t.h, 0.14], [0, 0.22 * t.h, -0.18]],
      [[0, 0.24 * t.h + dHeight, -0.02], [0, 0.20 * t.h + dHeight * 0.9, -0.34]],
      stripe, fin, 2
    );
    // Floating 3D bubbles
    b.addEllipsoid(-0.48, 0.48, 0.22, 0.055, 0.055, 0.055, [0.76, 0.94, 0.98], 0, 0, 0, 4, 8, 6);
    b.addEllipsoid(0.42, 0.62, -0.10, 0.040, 0.040, 0.040, [0.76, 0.94, 0.98], 0, 0, 0, 4, 8, 6);
  }

  function buildSmallMammal(b, breedId) {
    const groundY = -0.86;
    if (breedId === 'ferret') {
      const cream = hexToRgb('#f4e8d1'), sable = hexToRgb('#4a3222');
      // Long sinuous mustelid arch + dark bandit mask + legs + tail
      b.addTube(
        [[0, groundY + 0.18, -0.38], [0, groundY + 0.34, -0.12], [0, groundY + 0.38, 0.16], [0, groundY + 0.56, 0.34]],
        [0.14, 0.17, 0.16, 0.13],
        cream, 14, 0
      );
      b.addEllipsoid(0, groundY + 0.62, 0.44, 0.14, 0.12, 0.17, cream, 0.12, 0, 0, 0, 14, 10);
      b.addEllipsoid(0, groundY + 0.64, 0.52, 0.13, 0.05, 0.07, sable, 0, 0, 0, 0, 10, 8);
      b.addSculptedNose(0, groundY + 0.60, 0.61, 0.028, 0.022, 0.022, PINK);
      for (const sx of [-1, 1]) {
        b.addGlossyEye(sx * 0.08, groundY + 0.65, 0.55, 0.028, DARK_EYE);
        b.addEllipsoid(sx * 0.11, groundY + 0.72, 0.40, 0.045, 0.05, 0.025, cream, 0, 0, 0, 2, 8, 6);
        b.addTube([[sx * 0.11, groundY + 0.30, 0.24], [sx * 0.12, groundY + 0.06, 0.28]], [0.055, 0.042], sable, 8, 0);
        b.addTube([[sx * 0.12, groundY + 0.20, -0.30], [sx * 0.13, groundY + 0.06, -0.26]], [0.06, 0.045], sable, 8, 0);
      }
      b.addTube([[0, groundY + 0.18, -0.40], [0.08, groundY + 0.14, -0.68], [0.16, groundY + 0.22, -0.86]], [0.06, 0.05, 0.025], sable, 10, 1);
      return;
    }

    if (breedId === 'hedgehog') {
      const belly = hexToRgb('#efe3d3'), quill = hexToRgb('#4f3c2f'), tip = hexToRgb('#d8cbb8');
      b.addEllipsoid(0, groundY + 0.26, 0.04, 0.28, 0.22, 0.36, belly, 0, 0, 0, 0, 14, 10);
      // Spiny quill mantle dome + radial quill cones
      b.addEllipsoid(0, groundY + 0.34, -0.05, 0.34, 0.28, 0.40, quill, -0.1, 0, 0, 0, 16, 12);
      for (let i = 0; i < 14; i++) {
        const ang = (i / 14) * Math.PI * 2;
        const ring = i % 2 === 0 ? 0.24 : 0.14;
        b.addEllipsoid(Math.cos(ang) * ring, groundY + 0.56 - (i % 2) * 0.08, Math.sin(ang) * ring - 0.06, 0.032, 0.10, 0.032, i % 3 ? quill : tip, Math.sin(ang) * 0.4, 0, -Math.cos(ang) * 0.4, 2, 6, 5);
      }
      b.addEllipsoid(0, groundY + 0.27, 0.40, 0.14, 0.11, 0.18, belly, 0.1, 0, 0, 0, 12, 10);
      b.addSculptedNose(0, groundY + 0.25, 0.58, 0.036, 0.030, 0.030, WET_NOSE);
      for (const sx of [-1, 1]) {
        b.addGlossyEye(sx * 0.09, groundY + 0.31, 0.47, 0.030, DARK_EYE);
        b.addEllipsoid(sx * 0.14, groundY + 0.37, 0.32, 0.045, 0.055, 0.025, belly, 0, 0, -sx * 0.3, 2, 8, 6);
        b.addEllipsoid(sx * 0.16, groundY + 0.05, 0.20, 0.045, 0.035, 0.06, PINK, 0, 0, 0, 0, 8, 6);
      }
      return;
    }

    if (breedId === 'guinea_pig') {
      const amber = hexToRgb('#d47e34'), dark = hexToRgb('#2d2521');
      // Rounded tailless tricolor cavy body
      b.addEllipsoid(0, groundY + 0.28, -0.04, 0.31, 0.25, 0.44, (x, y, z) => (z > 0.18 ? amber : (x < 0 ? CREAM : dark)), 0, 0, 0, 0, 16, 12);
      b.addEllipsoid(0, groundY + 0.34, 0.36, 0.21, 0.18, 0.22, amber, 0.12, 0, 0, 0, 14, 10);
      b.addSculptedNose(0, groundY + 0.30, 0.57, 0.034, 0.026, 0.026, PINK);
      for (const sx of [-1, 1]) {
        b.addGlossyEye(sx * 0.14, groundY + 0.39, 0.46, 0.032, DARK_EYE);
        b.addEllipsoid(sx * 0.19, groundY + 0.44, 0.32, 0.065, 0.042, 0.075, PINK, 0.45, 0, -sx * 0.45, 2, 8, 6);
        b.addEllipsoid(sx * 0.16, groundY + 0.05, 0.22, 0.055, 0.038, 0.075, PINK, 0, 0, 0, 0, 8, 6);
      }
      return;
    }

    if (breedId === 'sugar_glider') {
      const slate = hexToRgb('#94a3b8'), stripe = hexToRgb('#1e293b');
      b.addEllipsoid(0, groundY + 0.42, 0, 0.20, 0.24, 0.26, (x, y, z) => (Math.abs(x) < 0.04 && y > 0 ? stripe : slate), 0.15, 0, 0, 0, 14, 10);
      b.addEllipsoid(0, groundY + 0.68, 0.16, 0.16, 0.15, 0.17, slate, 0, 0, 0, 0, 14, 10);
      b.addSculptedNose(0, groundY + 0.65, 0.33, 0.026, 0.022, 0.022, PINK);
      for (const sx of [-1, 1]) {
        b.addGlossyEye(sx * 0.088, groundY + 0.71, 0.27, 0.045, DARK_EYE);
        b.addEllipsoid(sx * 0.14, groundY + 0.80, 0.11, 0.065, 0.095, 0.028, slate, 0.1, 0, -sx * 0.4, 2, 8, 6);
        // Patagium glide cape
        b.addFanBlade([[sx * 0.16, groundY + 0.56, 0.06], [sx * 0.16, groundY + 0.28, -0.10]], [[sx * 0.36, groundY + 0.46, 0.12], [sx * 0.32, groundY + 0.20, -0.16]], slate, CREAM, 2, sx < 0);
      }
      b.addTube([[0, groundY + 0.24, -0.22], [0.06, groundY + 0.30, -0.52], [0.14, groundY + 0.56, -0.66]], [0.06, 0.07, 0.05], slate, 10, 1);
      return;
    }

    // Hamster, Chinchilla, Fancy Rat
    const isHam = breedId === 'syrian_hamster';
    const isRat = breedId === 'fancy_rat';
    const bodyCol = hexToRgb(isHam ? '#dca15d' : (isRat ? '#f5f2eb' : '#9ca3af'));
    const hoodCol = hexToRgb(isRat ? '#4b5563' : (isHam ? '#f9f4eb' : '#d1d5db'));
    b.addEllipsoid(0, groundY + 0.30, -0.02, isRat ? 0.20 : 0.27, 0.24, isRat ? 0.36 : 0.32, bodyCol, 0.12, 0, 0, 0, 14, 12);
    if (isHam) {
      b.addEllipsoid(0, groundY + 0.24, 0.12, 0.22, 0.18, 0.18, CREAM, 0, 0, 0, 0, 12, 8);
    }
    const hY = groundY + 0.50, hZ = isRat ? 0.26 : 0.20;
    b.addEllipsoid(0, hY, hZ, 0.17, 0.15, isRat ? 0.22 : 0.18, isRat ? hoodCol : bodyCol, 0.1, 0, 0, 0, 14, 10);
    b.addSculptedNose(0, hY - 0.02, hZ + (isRat ? 0.22 : 0.18), 0.030, 0.024, 0.024, PINK);
    for (const sx of [-1, 1]) {
      b.addGlossyEye(sx * 0.095, hY + 0.04, hZ + 0.13, 0.032, DARK_EYE);
      const earR = isHam ? 0.052 : (isRat ? 0.068 : 0.105);
      b.addEllipsoid(sx * 0.14, hY + 0.14, hZ - 0.04, earR, earR * 1.1, 0.025, isHam || isRat ? PINK : bodyCol, 0.15, 0, -sx * 0.35, 2, 10, 8);
      b.addEllipsoid(sx * 0.13, groundY + 0.05, 0.12, 0.05, 0.035, 0.065, PINK, 0, 0, 0, 0, 8, 6);
    }
    if (isRat) {
      b.addTube([[0, groundY + 0.16, -0.34], [0.12, groundY + 0.12, -0.62], [0.28, groundY + 0.20, -0.78]], [0.032, 0.022, 0.012], PINK, 8, 1);
    } else if (!isHam) {
      b.addTube([[0, groundY + 0.22, -0.28], [0, groundY + 0.44, -0.44], [0.04, groundY + 0.62, -0.34]], [0.075, 0.09, 0.06], bodyCol, 10, 1);
    } else {
      b.addEllipsoid(0, groundY + 0.20, -0.32, 0.055, 0.055, 0.055, CREAM, 0, 0, 0, 1, 8, 6);
    }
  }

  function buildAnimalGeometry(species, breedId) {
    const b = createBuilder();
    const sp = species || 'dog';
    const sageRing = hexToRgb(SPECIES_ACCENT[sp] || '#52796f');
    const softMist = [0.76, 0.87, 0.82];

    // Grounded architectural turntable halo + floating botanical shards
    b.addRing(-0.91, 0.88, 1.02, 36, sageRing, 3);
    b.addRing(-0.94, 1.22, 1.27, 40, softMist, 3);
    for (let i = 0; i < 6; i++) {
      const ang = (i / 6) * Math.PI * 2;
      const rad = 1.46 + (i % 2) * 0.22;
      b.addEllipsoid(Math.cos(ang) * rad, -0.32 + Math.sin(i * 1.7) * 0.48, Math.sin(ang) * rad, 0.048, 0.085, 0.048, i % 2 ? GOLD : sageRing, i * 0.3, 0, 0.2, 4, 8, 6);
    }

    if (sp === 'cat') buildFeline(b, breedId);
    else if (sp === 'rabbit') buildRabbit(b, breedId);
    else if (sp === 'bird') buildAvian(b, breedId);
    else if (sp === 'reptile') buildReptile(b, breedId);
    else if (sp === 'fish') buildFish(b, breedId);
    else if (sp === 'small_mammal') buildSmallMammal(b, breedId);
    else buildCanine(b, breedId);

    return {
      positions: new Float32Array(b.pos),
      normals: new Float32Array(b.norm),
      colors: new Float32Array(b.col),
      tags: new Float32Array(b.tag),
      vertexCount: b.pos.length / 3,
    };
  }

  const VS_SRC = `
    attribute vec3 aPos;
    attribute vec3 aNorm;
    attribute vec3 aCol;
    attribute float aTag;

    uniform mat4 uProj;
    uniform mat4 uView;
    uniform mat4 uModel;
    uniform float uTime;
    uniform float uReduced;

    varying vec3 vNorm;
    varying vec3 vCol;
    varying vec3 vViewPos;
    varying float vTag;

    void main() {
      vec3 p = aPos;
      if (uReduced < 0.5) {
        if (aTag > 0.5 && aTag < 1.5) {
          p.x += sin(uTime * 4.2) * 0.075 * max(0.0, (-p.z + 0.2));
        } else if (aTag > 1.5 && aTag < 2.5) {
          p.y += sin(uTime * 2.6 + p.x * 3.0) * 0.020;
        } else if (aTag > 3.5 && aTag < 4.5) {
          p.y += sin(uTime * 1.8 + p.x * 2.4 + p.z * 2.0) * 0.12;
        } else if (aTag < 0.5) {
          float breath = 1.0 + sin(uTime * 2.0) * 0.011;
          p.xz *= breath;
        }
      }
      vec4 mvPos = uView * uModel * vec4(p, 1.0);
      vViewPos = -mvPos.xyz;
      vNorm = mat3(uView * uModel) * aNorm;
      vCol = aCol;
      vTag = aTag;
      gl_Position = uProj * mvPos;
    }
  `;

  const FS_SRC = `
    precision mediump float;
    varying vec3 vNorm;
    varying vec3 vCol;
    varying vec3 vViewPos;
    varying float vTag;

    uniform vec3 uRimCol;
    uniform float uDark;
    uniform float uAlphaBoost;

    void main() {
      vec3 n = normalize(vNorm);
      vec3 v = normalize(vViewPos);

      vec3 l1 = normalize(vec3(0.62, 0.88, 0.72));
      vec3 l2 = normalize(vec3(-0.78, 0.28, 0.45));

      // Wrap diffuse for natural soft fur/feathers/scale scattering
      float wrap1 = max(0.0, (dot(n, l1) + 0.32) / 1.32);
      float diff2 = max(dot(n, l2), 0.0);

      // Glossy specular highlights on wet eyes/noses (vTag > 4.5) vs satin coat sheen
      vec3 h = normalize(l1 + v);
      float isGloss = step(4.5, vTag);
      float specPow = mix(24.0, 84.0, isGloss);
      float specAmp = mix(uDark > 0.5 ? 0.22 : 0.14, 0.92, isGloss);
      float spec = pow(max(dot(n, h), 0.0), specPow) * specAmp;

      float fresnel = pow(1.0 - max(dot(n, v), 0.0), 2.6);
      float rimStrength = uDark > 0.5 ? 0.75 : 0.42;

      vec3 skyCol = uDark > 0.5 ? vec3(0.18, 0.28, 0.22) : vec3(0.95, 0.96, 0.92);
      vec3 bounceCol = uDark > 0.5 ? vec3(0.08, 0.12, 0.10) : vec3(0.68, 0.65, 0.56);
      vec3 hemi = mix(bounceCol, skyCol, n.y * 0.5 + 0.5) * 0.36;

      vec3 color = vCol * (0.28 + wrap1 * 0.62 + diff2 * 0.24) + vCol * hemi + vec3(1.0, 0.98, 0.94) * spec + uRimCol * fresnel * rimStrength;
      float baseAlpha = (vTag > 2.5 && vTag < 4.5) ? (uDark > 0.5 ? 0.62 : 0.46) : 1.0;
      gl_FragColor = vec4(color, baseAlpha * uAlphaBoost);
    }
  `;

  function compileShader(gl, type, src) {
    const sh = gl.createShader(type);
    gl.shaderSource(sh, src);
    gl.compileShader(sh);
    if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) return null;
    return sh;
  }

  const ZONE_ANGLES = {
    reset: { ry: 0.44, rx: 0.14 },
    skin: { ry: 1.08, rx: 0.20 },
    coat: { ry: -0.96, rx: 0.22 },
    eyes: { ry: 0.03, rx: 0.05 },
    ears: { ry: 0.78, rx: 0.02 },
    paws: { ry: 0.32, rx: 0.48 },
    teeth: { ry: 0.0, rx: -0.06 },
    stool: { ry: 2.38, rx: 0.26 },
  };

  class Pet3DController {
    constructor() {
      this.canvas = null;
      this.stageEl = null;
      this.viewportEl = null;
      this.gl = null;
      this.meshCache = new Map();
      this.activeMesh = null;
      this.species = 'dog';
      this.breed = 'golden_retriever';
      this.isDark = false;
      this.mood = 'wellness';
      this.autoSpin = true;
      this.dragging = false;
      this.lastX = 0;
      this.lastY = 0;
      this.targetRy = 0.44;
      this.targetRx = 0.14;
      this.curRy = 0.44;
      this.curRx = 0.14;
      this.popScale = 1.0;
      this.fitScale = 0.48;
      this.targetFitScale = 0.48;
      this.ptrX = 0;
      this.ptrY = 0;
      this.viewX = 0;
      this.viewY = 0;
      this.viewZ = -3.95;
      this.targetViewX = 0;
      this.targetViewY = 0;
      this.targetViewZ = -3.95;
      this.alphaBoost = 0.92;
      this.targetAlpha = 0.92;
      this.reduced = Boolean(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
    }

    init(canvasId, stageId, viewportId) {
      this.canvas = document.getElementById(canvasId);
      this.stageEl = document.getElementById(stageId);
      this.viewportEl = viewportId ? document.getElementById(viewportId) : this.stageEl;
      if (!this.canvas) return false;
      const glOpts = { alpha: true, antialias: true, powerPreference: 'high-performance' };
      const gl = this.canvas.getContext('webgl', glOpts) || this.canvas.getContext('experimental-webgl', glOpts);
      if (!gl) return false;
      this.gl = gl;

      const vs = compileShader(gl, gl.VERTEX_SHADER, VS_SRC);
      const fs = compileShader(gl, gl.FRAGMENT_SHADER, FS_SRC);
      if (!vs || !fs) return false;

      const prog = gl.createProgram();
      gl.attachShader(prog, vs);
      gl.attachShader(prog, fs);
      gl.linkProgram(prog);
      if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) return false;
      gl.useProgram(prog);

      this.loc = {
        aPos: gl.getAttribLocation(prog, 'aPos'),
        aNorm: gl.getAttribLocation(prog, 'aNorm'),
        aCol: gl.getAttribLocation(prog, 'aCol'),
        aTag: gl.getAttribLocation(prog, 'aTag'),
        uProj: gl.getUniformLocation(prog, 'uProj'),
        uView: gl.getUniformLocation(prog, 'uView'),
        uModel: gl.getUniformLocation(prog, 'uModel'),
        uTime: gl.getUniformLocation(prog, 'uTime'),
        uReduced: gl.getUniformLocation(prog, 'uReduced'),
        uRimCol: gl.getUniformLocation(prog, 'uRimCol'),
        uDark: gl.getUniformLocation(prog, 'uDark'),
        uAlphaBoost: gl.getUniformLocation(prog, 'uAlphaBoost'),
      };

      gl.enable(gl.DEPTH_TEST);
      gl.enable(gl.BLEND);
      gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);

      this.uploadMesh(this.species, this.breed);
      this.resize();
      this.updateFraming();

      window.addEventListener('resize', () => {
        this.resize();
        this.updateFraming();
      });
      window.addEventListener('scroll', () => this.updateFraming(), { passive: true });
      window.addEventListener('pointermove', (e) => {
        const w = window.innerWidth || 1;
        const h = window.innerHeight || 1;
        this.ptrX = (e.clientX / w - 0.5) * 2;
        this.ptrY = (e.clientY / h - 0.5) * 2;
        if (this.dragging) {
          const dx = e.clientX - this.lastX;
          const dy = e.clientY - this.lastY;
          this.lastX = e.clientX;
          this.lastY = e.clientY;
          this.targetRy += dx * 0.012;
          this.targetRx = Math.max(-0.48, Math.min(0.66, this.targetRx + dy * 0.008));
        }
      }, { passive: true });
      window.addEventListener('pointerup', () => { this.dragging = false; });

      if (this.stageEl) {
        this.stageEl.addEventListener('pointerdown', (e) => {
          if (e.target.closest('button')) return;
          this.dragging = true;
          this.lastX = e.clientX;
          this.lastY = e.clientY;
          this.autoSpin = false;
        });
      }

      this.startLoop();
      return true;
    }

    uploadMesh(species, breed) {
      const gl = this.gl;
      if (!gl) return;
      const key = `${species || 'dog'}:${breed || 'default'}`;
      let entry = this.meshCache.get(key);
      if (!entry) {
        const geo = buildAnimalGeometry(species, breed);
        const mkBuf = (data) => {
          const buf = gl.createBuffer();
          gl.bindBuffer(gl.ARRAY_BUFFER, buf);
          gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
          return buf;
        };
        entry = {
          bufPos: mkBuf(geo.positions),
          bufNorm: mkBuf(geo.normals),
          bufCol: mkBuf(geo.colors),
          bufTag: mkBuf(geo.tags),
          vertexCount: geo.vertexCount,
        };
        // Evict oldest GPU mesh if cache exceeds 12 entries
        if (this.meshCache.size >= 12) {
          const oldestKey = this.meshCache.keys().next().value;
          const old = this.meshCache.get(oldestKey);
          if (old) {
            gl.deleteBuffer(old.bufPos);
            gl.deleteBuffer(old.bufNorm);
            gl.deleteBuffer(old.bufCol);
            gl.deleteBuffer(old.bufTag);
          }
          this.meshCache.delete(oldestKey);
        }
        this.meshCache.set(key, entry);
      }
      this.activeMesh = entry;
    }

    resize() {
      if (!this.canvas || !this.gl) return;
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      const w = Math.max(300, Math.round((window.innerWidth || 1024) * dpr));
      const h = Math.max(300, Math.round((window.innerHeight || 768) * dpr));
      if (this.canvas.width !== w || this.canvas.height !== h) {
        this.canvas.width = w;
        this.canvas.height = h;
        this.gl.viewport(0, 0, w, h);
      }
    }

    updateFraming() {
      const targetEl = this.viewportEl || this.stageEl;
      if (!targetEl) return;
      const vw = window.innerWidth || 1024;
      const vh = window.innerHeight || 768;
      const rect = targetEl.getBoundingClientRect();
      const stageVisible = rect.width > 40 && rect.height > 40 && rect.bottom > 80 && rect.top < vh - 40;
      if (stageVisible) {
        const cxNdc = ((rect.left + rect.width / 2) / vw - 0.5) * 2;
        const cyNdc = -((rect.top + rect.height / 2) / vh - 0.5) * 2;
        const dist = -3.95;
        const halfH = Math.tan(0.66 / 2) * Math.abs(dist);
        const halfW = halfH * (vw / Math.max(1, vh));
        const fitByHeight = ((rect.height * 0.80) / Math.max(1, vh)) * (halfH * 2) / 1.88;
        const fitByWidth = ((rect.width * 0.72) / Math.max(1, vw)) * (halfW * 2) / 2.35;
        this.targetFitScale = Math.max(0.28, Math.min(1.05, Math.min(fitByHeight, fitByWidth)));
        this.targetViewX = cxNdc * halfW;
        this.targetViewY = cyNdc * halfH + 0.03 * this.targetFitScale;
        this.targetViewZ = dist;
        this.targetAlpha = 0.98;
      } else {
        this.targetViewX = vw < 768 ? 0.0 : 0.28;
        this.targetViewY = -0.04;
        this.targetViewZ = -2.95;
        this.targetFitScale = vw < 768 ? 0.72 : 0.92;
        this.targetAlpha = 0.44;
      }
    }

    setPet(species, breed) {
      const sp = species || 'dog';
      const br = breed || '';
      if (sp !== this.species || br !== this.breed) {
        this.species = sp;
        this.breed = br;
        this.popScale = 0.72;
        this.uploadMesh(sp, br);
      }
    }

    setSpecies(species) {
      this.setPet(species, this.breed);
    }

    setTheme(isDark) {
      this.isDark = Boolean(isDark);
    }

    setMood(mode) {
      this.mood = mode || 'wellness';
    }

    focusZone(zone) {
      const preset = ZONE_ANGLES[zone] || ZONE_ANGLES.reset;
      this.autoSpin = zone === 'reset';
      this.targetRy = preset.ry;
      this.targetRx = preset.rx;
    }

    toggleSpin() {
      this.autoSpin = !this.autoSpin;
      return this.autoSpin;
    }

    drawFrame(tSec) {
      const gl = this.gl;
      const mesh = this.activeMesh;
      if (!gl || !mesh || !mesh.vertexCount) return;

      gl.clearColor(0, 0, 0, 0);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);

      if (this.autoSpin && !this.dragging && !this.reduced) {
        this.targetRy += 0.004;
      }
      const parallaxRy = this.dragging ? 0 : this.ptrX * 0.14;
      const parallaxRx = this.dragging ? 0 : this.ptrY * 0.06;

      this.curRy += (this.targetRy + parallaxRy - this.curRy) * 0.08;
      this.curRx += (this.targetRx + parallaxRx - this.curRx) * 0.08;
      this.popScale += (1.0 - this.popScale) * 0.14;
      this.fitScale += (this.targetFitScale - this.fitScale) * 0.12;
      this.alphaBoost += (this.targetAlpha - this.alphaBoost) * 0.12;
      this.viewX += (this.targetViewX - this.viewX) * 0.10;
      this.viewY += (this.targetViewY - this.viewY) * 0.10;
      this.viewZ += (this.targetViewZ - this.viewZ) * 0.10;

      const aspect = (this.canvas.width || 1) / (this.canvas.height || 1);
      const proj = mat4Perspective(0.66, aspect, 0.1, 30.0);
      const view = mat4Translate(this.viewX, this.viewY, this.viewZ);
      const floatY = this.reduced ? 0 : Math.sin(tSec * 1.45) * 0.042 * this.fitScale;
      const model = mat4Mul(
        mat4Translate(0, floatY, 0),
        mat4Mul(mat4RotateX(this.curRx), mat4Mul(mat4RotateY(this.curRy), mat4Scale(this.popScale * this.fitScale)))
      );

      let rimHex = SPECIES_ACCENT[this.species] || '#52796f';
      if (this.mood === 'triage') rimHex = '#d9544d';
      else if (this.mood === 'watch') rimHex = '#d4a24c';
      const rimRgb = hexToRgb(rimHex);

      gl.uniformMatrix4fv(this.loc.uProj, false, proj);
      gl.uniformMatrix4fv(this.loc.uView, false, view);
      gl.uniformMatrix4fv(this.loc.uModel, false, model);
      gl.uniform1f(this.loc.uTime, tSec);
      gl.uniform1f(this.loc.uReduced, this.reduced ? 1.0 : 0.0);
      gl.uniform3fv(this.loc.uRimCol, rimRgb);
      gl.uniform1f(this.loc.uDark, this.isDark ? 1.0 : 0.0);
      gl.uniform1f(this.loc.uAlphaBoost, this.alphaBoost);

      gl.bindBuffer(gl.ARRAY_BUFFER, mesh.bufPos);
      gl.enableVertexAttribArray(this.loc.aPos);
      gl.vertexAttribPointer(this.loc.aPos, 3, gl.FLOAT, false, 0, 0);

      gl.bindBuffer(gl.ARRAY_BUFFER, mesh.bufNorm);
      gl.enableVertexAttribArray(this.loc.aNorm);
      gl.vertexAttribPointer(this.loc.aNorm, 3, gl.FLOAT, false, 0, 0);

      gl.bindBuffer(gl.ARRAY_BUFFER, mesh.bufCol);
      gl.enableVertexAttribArray(this.loc.aCol);
      gl.vertexAttribPointer(this.loc.aCol, 3, gl.FLOAT, false, 0, 0);

      gl.bindBuffer(gl.ARRAY_BUFFER, mesh.bufTag);
      gl.enableVertexAttribArray(this.loc.aTag);
      gl.vertexAttribPointer(this.loc.aTag, 1, gl.FLOAT, false, 0, 0);

      gl.drawArrays(gl.TRIANGLES, 0, mesh.vertexCount);
    }

    startLoop() {
      if (this.reduced) {
        this.drawFrame(0);
        return;
      }
      const tick = (now) => {
        if (document.visibilityState !== 'hidden') {
          this.drawFrame(now * 0.001);
        }
        requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    }
  }

  window.Pet3DEngine = new Pet3DController();
})();
