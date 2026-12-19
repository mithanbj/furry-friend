/**
 * Furry Friend — Award-Worthy Spatial WebGL 3D Companion Engine (Zero External Dependencies)
 * Renders flat-shaded 3D sculptural animals (Dog, Cat, Rabbit, Bird, Fish, Reptile) in a
 * full-viewport WebGL scene behind the glass UI, dynamically framing the Hero 3D Care Stage
 * when visible and drifting through the ambient background across all workspaces.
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

  function hexToRgb(hex) {
    const h = (hex || '#52796f').replace('#', '');
    const n = parseInt(h.length === 3 ? h.split('').map((c) => c + c).join('') : h, 16);
    if (Number.isNaN(n)) return [0.32, 0.47, 0.44];
    return [((n >> 16) & 255) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255];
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

  function xformPt(p, sx, sy, sz, rx, ry, rz, tx, ty, tz) {
    let x = p[0] * sx, y = p[1] * sy, z = p[2] * sz;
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
    return [x + tx, y + ty, z + tz];
  }

  // Flat-shaded faceted geometry builder
  // partTag: 0=body/head, 1=tail/fin, 2=ear/wing/crest, 3=turntable halo, 4=ambient orbit shards
  function createBuilder() {
    const pos = [], norm = [], col = [], tag = [];

    function pushTri(a, b, c, rgb, ptag = 0) {
      const ux = b[0] - a[0], uy = b[1] - a[1], uz = b[2] - a[2];
      const vx = c[0] - a[0], vy = c[1] - a[1], vz = c[2] - a[2];
      let nx = uy * vz - uz * vy;
      let ny = uz * vx - ux * vz;
      let nz = ux * vy - uy * vx;
      const len = Math.hypot(nx, ny, nz) || 1;
      nx /= len; ny /= len; nz /= len;
      for (const pt of [a, b, c]) {
        pos.push(pt[0], pt[1], pt[2]);
        norm.push(nx, ny, nz);
        col.push(rgb[0], rgb[1], rgb[2]);
        tag.push(ptag);
      }
    }

    function addBox(tx, ty, tz, sx, sy, sz, rgb, rx = 0, ry = 0, rz = 0, ptag = 0) {
      const hs = 0.5;
      const raw = [
        [-hs, -hs, hs], [hs, -hs, hs], [hs, hs, hs], [-hs, hs, hs],
        [-hs, -hs, -hs], [hs, -hs, -hs], [hs, hs, -hs], [-hs, hs, -hs],
      ].map((p) => xformPt(p, sx, sy, sz, rx, ry, rz, tx, ty, tz));
      const faces = [
        [0, 1, 2, 3], [5, 4, 7, 6], [4, 0, 3, 7],
        [1, 5, 6, 2], [3, 2, 6, 7], [4, 5, 1, 0],
      ];
      for (const [i0, i1, i2, i3] of faces) {
        pushTri(raw[i0], raw[i1], raw[i2], rgb, ptag);
        pushTri(raw[i0], raw[i2], raw[i3], rgb, ptag);
      }
    }

    function addOcta(tx, ty, tz, sx, sy, sz, rgb, rx = 0, ry = 0, rz = 0, ptag = 0) {
      const raw = [
        [0, 1, 0], [0, -1, 0], [1, 0, 0], [-1, 0, 0], [0, 0, 1], [0, 0, -1],
      ].map((p) => xformPt(p, sx, sy, sz, rx, ry, rz, tx, ty, tz));
      const tris = [
        [0, 4, 2], [0, 2, 5], [0, 5, 3], [0, 3, 4],
        [1, 2, 4], [1, 5, 2], [1, 3, 5], [1, 4, 3],
      ];
      for (const [a, b, c] of tris) pushTri(raw[a], raw[b], raw[c], rgb, ptag);
    }

    function addPrism(tx, ty, tz, sx, sy, sz, rgb, rx = 0, ry = 0, rz = 0, ptag = 0) {
      const raw = [
        [-0.5, -0.5, 0.45], [0.5, -0.5, 0.45], [0, 0.65, 0.0],
        [-0.5, -0.5, -0.45], [0.5, -0.5, -0.45], [0, 0.65, -0.05],
      ].map((p) => xformPt(p, sx, sy, sz, rx, ry, rz, tx, ty, tz));
      const tris = [
        [0, 1, 2], [4, 3, 5],
        [0, 2, 5], [0, 5, 3],
        [1, 4, 5], [1, 5, 2],
        [0, 3, 4], [0, 4, 1],
      ];
      for (const [a, b, c] of tris) pushTri(raw[a], raw[b], raw[c], rgb, ptag);
    }

    function addRing(ty, rIn, rOut, segs, rgb, ptag = 3) {
      for (let i = 0; i < segs; i++) {
        const a0 = (i / segs) * Math.PI * 2;
        const a1 = ((i + 1) / segs) * Math.PI * 2;
        const p0 = [Math.cos(a0) * rIn, ty, Math.sin(a0) * rIn];
        const p1 = [Math.cos(a0) * rOut, ty, Math.sin(a0) * rOut];
        const p2 = [Math.cos(a1) * rOut, ty, Math.sin(a1) * rOut];
        const p3 = [Math.cos(a1) * rIn, ty, Math.sin(a1) * rIn];
        pushTri(p0, p2, p1, rgb, ptag);
        pushTri(p0, p3, p2, rgb, ptag);
      }
    }

    return { pos, norm, col, tag, addBox, addOcta, addPrism, addRing };
  }

  function buildAnimalGeometry(species) {
    const b = createBuilder();
    const darkEye = [0.10, 0.13, 0.11];
    const nose = [0.16, 0.13, 0.12];
    const pink = [0.89, 0.56, 0.58];
    const gold = [0.87, 0.68, 0.31];
    const sageRing = hexToRgb(SPECIES_ACCENT[species] || '#52796f');
    const softMist = [0.76, 0.87, 0.82];

    // Sculptural 3D orbital stage rings + floating geometric botanical shards
    b.addRing(-0.92, 0.88, 1.04, 32, sageRing, 3);
    b.addRing(-0.95, 1.24, 1.30, 36, softMist, 3);
    for (let i = 0; i < 6; i++) {
      const ang = (i / 6) * Math.PI * 2;
      const rad = 1.48 + (i % 2) * 0.25;
      b.addOcta(
        Math.cos(ang) * rad,
        -0.35 + Math.sin(i * 1.7) * 0.52,
        Math.sin(ang) * rad,
        0.075, 0.11, 0.075,
        i % 2 ? gold : sageRing,
        i * 0.4, i * 0.7, 0.2,
        4
      );
    }

    if (species === 'cat') {
      const coat = [0.86, 0.63, 0.43];
      const coatLight = [0.97, 0.93, 0.87];
      const earDark = [0.64, 0.38, 0.22];
      b.addOcta(0, -0.22, -0.05, 0.42, 0.52, 0.40, coat, 0.18, 0, 0, 0);
      b.addOcta(0, -0.26, 0.18, 0.25, 0.34, 0.16, coatLight, 0.12, 0, 0, 0);
      b.addBox(-0.22, -0.60, -0.14, 0.22, 0.34, 0.32, coat, 0, 0.18, 0, 0);
      b.addBox(0.22, -0.60, -0.14, 0.22, 0.34, 0.32, coat, 0, -0.18, 0, 0);
      b.addBox(-0.14, -0.62, 0.18, 0.13, 0.42, 0.14, coatLight, 0, 0, 0, 0);
      b.addBox(0.14, -0.62, 0.18, 0.13, 0.42, 0.14, coatLight, 0, 0, 0, 0);
      b.addOcta(0, 0.32, 0.14, 0.33, 0.30, 0.32, coat, 0, 0, 0, 0);
      b.addBox(0, 0.24, 0.41, 0.16, 0.11, 0.10, coatLight, 0, 0, 0, 0);
      b.addOcta(0, 0.27, 0.47, 0.045, 0.035, 0.035, pink, 0, 0, 0, 0);
      b.addBox(-0.13, 0.36, 0.41, 0.06, 0.06, 0.04, [0.24, 0.56, 0.42], 0, 0, -0.2, 0);
      b.addBox(0.13, 0.36, 0.41, 0.06, 0.06, 0.04, [0.24, 0.56, 0.42], 0, 0, 0.2, 0);
      b.addPrism(-0.20, 0.64, 0.12, 0.18, 0.26, 0.14, coat, 0, 0, 0.22, 2);
      b.addPrism(0.20, 0.64, 0.12, 0.18, 0.26, 0.14, coat, 0, 0, -0.22, 2);
      b.addPrism(-0.20, 0.62, 0.16, 0.10, 0.16, 0.08, earDark, 0, 0, 0.22, 2);
      b.addPrism(0.20, 0.62, 0.16, 0.10, 0.16, 0.08, earDark, 0, 0, -0.22, 2);
      b.addBox(0, 0.07, 0.14, 0.34, 0.08, 0.32, [0.71, 0.41, 0.23], 0.12, 0, 0, 0);
      b.addBox(0.06, -0.66, -0.45, 0.10, 0.12, 0.42, coat, 0.22, 0.45, 0, 1);
      b.addBox(0.24, -0.44, -0.66, 0.09, 0.38, 0.10, earDark, -0.4, 0.3, -0.3, 1);
    } else if (species === 'rabbit' || species === 'small_mammal') {
      const fur = [0.94, 0.91, 0.88];
      const patch = [0.79, 0.54, 0.65];
      b.addOcta(0, -0.32, -0.05, 0.46, 0.42, 0.54, fur, 0.1, 0, 0, 0);
      b.addOcta(0, 0.18, 0.24, 0.30, 0.28, 0.32, fur, 0, 0, 0, 0);
      b.addOcta(0, 0.15, 0.54, 0.05, 0.04, 0.04, pink, 0, 0, 0, 0);
      b.addBox(-0.14, 0.24, 0.48, 0.05, 0.05, 0.05, darkEye, 0, 0, 0, 0);
      b.addBox(0.14, 0.24, 0.48, 0.05, 0.05, 0.05, darkEye, 0, 0, 0, 0);
      b.addBox(-0.12, 0.68, 0.16, 0.10, 0.56, 0.08, fur, -0.15, 0, 0.14, 2);
      b.addBox(0.12, 0.68, 0.16, 0.10, 0.56, 0.08, fur, -0.15, 0, -0.14, 2);
      b.addBox(-0.12, 0.68, 0.20, 0.05, 0.40, 0.03, patch, -0.15, 0, 0.14, 2);
      b.addBox(0.12, 0.68, 0.20, 0.05, 0.40, 0.03, patch, -0.15, 0, -0.14, 2);
      b.addBox(-0.15, -0.74, 0.26, 0.13, 0.14, 0.20, fur, 0, 0, 0, 0);
      b.addBox(0.15, -0.74, 0.26, 0.13, 0.14, 0.20, fur, 0, 0, 0, 0);
      b.addOcta(0, -0.46, -0.58, 0.16, 0.16, 0.16, [0.99, 0.98, 0.96], 0, 0, 0, 1);
    } else if (species === 'bird') {
      const feather = [0.24, 0.63, 0.66];
      const belly = [0.95, 0.87, 0.64];
      const wing = [0.16, 0.44, 0.49];
      b.addOcta(0, -0.08, 0, 0.34, 0.44, 0.38, feather, 0.35, 0, 0, 0);
      b.addOcta(0, -0.10, 0.18, 0.22, 0.30, 0.18, belly, 0.35, 0, 0, 0);
      b.addOcta(0, 0.34, 0.16, 0.24, 0.24, 0.24, feather, 0, 0, 0, 0);
      b.addPrism(0, 0.30, 0.44, 0.12, 0.18, 0.14, gold, 1.45, 0, 0, 0);
      b.addPrism(0, 0.62, 0.12, 0.10, 0.24, 0.16, gold, -0.35, 0, 0, 2);
      b.addBox(-0.12, 0.38, 0.34, 0.05, 0.05, 0.05, darkEye, 0, 0, 0, 0);
      b.addBox(0.12, 0.38, 0.34, 0.05, 0.05, 0.05, darkEye, 0, 0, 0, 0);
      b.addPrism(-0.42, 0.02, -0.06, 0.42, 0.30, 0.12, wing, 0.2, 0.3, 1.15, 2);
      b.addPrism(0.42, 0.02, -0.06, 0.42, 0.30, 0.12, wing, 0.2, -0.3, -1.15, 2);
      b.addBox(0, -0.50, -0.42, 0.18, 0.06, 0.50, wing, -0.55, 0, 0, 1);
      b.addBox(0, -0.66, 0.06, 0.72, 0.07, 0.07, [0.46, 0.36, 0.26], 0, 0, 0, 0);
    } else if (species === 'fish') {
      const coral = [0.92, 0.53, 0.32];
      const teal = [0.22, 0.56, 0.61];
      const cream = [0.97, 0.94, 0.88];
      b.addOcta(0, 0.02, 0.04, 0.24, 0.42, 0.56, coral, 0, 0, 0, 0);
      b.addOcta(0, 0.02, 0.12, 0.25, 0.32, 0.16, cream, 0, 0, 0, 0);
      b.addBox(-0.15, 0.12, 0.38, 0.05, 0.06, 0.06, darkEye, 0, 0, 0, 0);
      b.addBox(0.15, 0.12, 0.38, 0.05, 0.06, 0.06, darkEye, 0, 0, 0, 0);
      b.addPrism(0, 0.48, -0.04, 0.08, 0.34, 0.32, teal, -0.35, 0, 0, 2);
      b.addPrism(0, 0.02, -0.66, 0.08, 0.48, 0.36, gold, 0, 0, 1.57, 1);
      b.addPrism(-0.26, -0.06, 0.10, 0.22, 0.14, 0.14, teal, 0.3, -0.4, 0.9, 2);
      b.addPrism(0.26, -0.06, 0.10, 0.22, 0.14, 0.14, teal, 0.3, 0.4, -0.9, 2);
      b.addOcta(-0.55, 0.45, 0.20, 0.07, 0.07, 0.07, [0.75, 0.93, 0.97], 0, 0, 0, 4);
      b.addOcta(0.48, 0.58, -0.15, 0.05, 0.05, 0.05, [0.75, 0.93, 0.97], 0, 0, 0, 4);
    } else if (species === 'reptile') {
      const scaleGreen = [0.33, 0.56, 0.38];
      const crestGold = [0.79, 0.67, 0.31];
      b.addOcta(0, -0.36, 0, 0.32, 0.24, 0.58, scaleGreen, 0, 0, 0, 0);
      b.addOcta(0, -0.12, 0.52, 0.24, 0.20, 0.30, scaleGreen, -0.1, 0, 0, 0);
      b.addBox(-0.14, -0.06, 0.60, 0.05, 0.05, 0.05, gold, 0, 0, 0, 0);
      b.addBox(0.14, -0.06, 0.60, 0.05, 0.05, 0.05, gold, 0, 0, 0, 0);
      for (let i = 0; i < 4; i++) {
        b.addPrism(0, -0.14 - i * 0.03, 0.24 - i * 0.20, 0.08, 0.14, 0.10, crestGold, -0.25, 0, 0, 2);
      }
      b.addBox(-0.34, -0.58, 0.26, 0.12, 0.28, 0.12, scaleGreen, 0, 0, 0.38, 0);
      b.addBox(0.34, -0.58, 0.26, 0.12, 0.28, 0.12, scaleGreen, 0, 0, -0.38, 0);
      b.addBox(-0.34, -0.58, -0.28, 0.12, 0.28, 0.12, scaleGreen, 0, 0, 0.38, 0);
      b.addBox(0.34, -0.58, -0.28, 0.12, 0.28, 0.12, scaleGreen, 0, 0, -0.38, 0);
      b.addPrism(0, -0.44, -0.68, 0.16, 0.16, 0.56, scaleGreen, 1.45, 0.25, 0, 1);
    } else {
      const fur = [0.85, 0.66, 0.39];
      const chest = [0.95, 0.87, 0.69];
      const earCol = [0.64, 0.44, 0.22];
      b.addOcta(0, -0.24, 0.02, 0.44, 0.40, 0.60, fur, -0.10, 0, 0, 0);
      b.addOcta(0, -0.22, 0.32, 0.32, 0.32, 0.24, chest, 0, 0, 0, 0);
      b.addBox(-0.20, -0.60, 0.24, 0.14, 0.42, 0.15, fur, 0, 0, 0, 0);
      b.addBox(0.20, -0.60, 0.24, 0.14, 0.42, 0.15, fur, 0, 0, 0, 0);
      b.addBox(-0.20, -0.60, -0.26, 0.15, 0.42, 0.17, fur, 0, 0, 0, 0);
      b.addBox(0.20, -0.60, -0.26, 0.15, 0.42, 0.17, fur, 0, 0, 0, 0);
      b.addOcta(0, 0.26, 0.30, 0.34, 0.32, 0.34, fur, 0, 0, 0, 0);
      b.addBox(0, 0.18, 0.56, 0.20, 0.15, 0.22, chest, 0.06, 0, 0, 0);
      b.addOcta(0, 0.22, 0.68, 0.06, 0.045, 0.045, nose, 0, 0, 0, 0);
      b.addBox(-0.14, 0.31, 0.52, 0.055, 0.055, 0.05, darkEye, 0, 0, 0, 0);
      b.addBox(0.14, 0.31, 0.52, 0.055, 0.055, 0.05, darkEye, 0, 0, 0, 0);
      b.addBox(-0.29, 0.24, 0.28, 0.10, 0.30, 0.18, earCol, 0.12, 0, 0.22, 2);
      b.addBox(0.29, 0.24, 0.28, 0.10, 0.30, 0.18, earCol, 0.12, 0, -0.22, 2);
      b.addBox(0, -0.02, 0.32, 0.36, 0.08, 0.36, sageRing, -0.25, 0, 0, 0);
      b.addOcta(0, -0.08, 0.52, 0.06, 0.06, 0.03, gold, 0, 0, 0, 0);
      b.addBox(0, -0.02, -0.52, 0.11, 0.36, 0.11, fur, -0.68, 0, 0, 1);
    }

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
          p.x += sin(uTime * 4.4) * 0.095 * max(0.0, (-p.z + 0.3));
        } else if (aTag > 1.5 && aTag < 2.5) {
          p.y += sin(uTime * 2.8 + p.x * 3.0) * 0.026;
        } else if (aTag > 3.5) {
          p.y += sin(uTime * 1.9 + p.x * 2.4 + p.z * 2.0) * 0.14;
        } else if (aTag < 0.5) {
          float breath = 1.0 + sin(uTime * 2.1) * 0.014;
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

      vec3 l1 = normalize(vec3(0.65, 0.85, 0.72));
      vec3 l2 = normalize(vec3(-0.75, 0.25, 0.45));
      float d1 = max(dot(n, l1), 0.0);
      float d2 = max(dot(n, l2), 0.0);

      vec3 h = normalize(l1 + v);
      float spec = pow(max(dot(n, h), 0.0), 26.0) * (uDark > 0.5 ? 0.32 : 0.20);
      float fresnel = pow(1.0 - max(dot(n, v), 0.0), 2.5);
      float rimStrength = uDark > 0.5 ? 0.78 : 0.44;

      vec3 ambient = vCol * (uDark > 0.5 ? 0.44 : 0.58);
      vec3 diffuse = vCol * (d1 * 0.68 + d2 * 0.26);
      vec3 color = ambient + diffuse + vec3(1.0, 0.97, 0.90) * spec + uRimCol * fresnel * rimStrength;

      float baseAlpha = (vTag > 2.5) ? (uDark > 0.5 ? 0.62 : 0.46) : 1.0;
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
      this.species = 'dog';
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
      this.fitScale = 0.46;
      this.targetFitScale = 0.46;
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

      this.bufPos = gl.createBuffer();
      this.bufNorm = gl.createBuffer();
      this.bufCol = gl.createBuffer();
      this.bufTag = gl.createBuffer();

      gl.enable(gl.DEPTH_TEST);
      gl.enable(gl.BLEND);
      gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);

      this.uploadMesh(this.species);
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

    uploadMesh(species) {
      const gl = this.gl;
      if (!gl) return;
      const geo = buildAnimalGeometry(species);
      this.vertexCount = geo.vertexCount;

      gl.bindBuffer(gl.ARRAY_BUFFER, this.bufPos);
      gl.bufferData(gl.ARRAY_BUFFER, geo.positions, gl.STATIC_DRAW);
      gl.bindBuffer(gl.ARRAY_BUFFER, this.bufNorm);
      gl.bufferData(gl.ARRAY_BUFFER, geo.normals, gl.STATIC_DRAW);
      gl.bindBuffer(gl.ARRAY_BUFFER, this.bufCol);
      gl.bufferData(gl.ARRAY_BUFFER, geo.colors, gl.STATIC_DRAW);
      gl.bindBuffer(gl.ARRAY_BUFFER, this.bufTag);
      gl.bufferData(gl.ARRAY_BUFFER, geo.tags, gl.STATIC_DRAW);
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
        // Ambient sculpted 3D watermark floating gently behind glass panels on scrolled/other views
        this.targetViewX = vw < 768 ? 0.0 : 0.28;
        this.targetViewY = -0.04;
        this.targetViewZ = -2.95;
        this.targetFitScale = vw < 768 ? 0.72 : 0.92;
        this.targetAlpha = 0.44;
      }
    }

    setSpecies(species) {
      const next = species || 'dog';
      if (next !== this.species) {
        this.species = next;
        this.popScale = 0.70;
        this.uploadMesh(next);
      }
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

    spinOnce() {
      this.targetRy += Math.PI * 2;
    }

    drawFrame(tSec) {
      const gl = this.gl;
      if (!gl || !this.vertexCount) return;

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

      gl.bindBuffer(gl.ARRAY_BUFFER, this.bufPos);
      gl.enableVertexAttribArray(this.loc.aPos);
      gl.vertexAttribPointer(this.loc.aPos, 3, gl.FLOAT, false, 0, 0);

      gl.bindBuffer(gl.ARRAY_BUFFER, this.bufNorm);
      gl.enableVertexAttribArray(this.loc.aNorm);
      gl.vertexAttribPointer(this.loc.aNorm, 3, gl.FLOAT, false, 0, 0);

      gl.bindBuffer(gl.ARRAY_BUFFER, this.bufCol);
      gl.enableVertexAttribArray(this.loc.aCol);
      gl.vertexAttribPointer(this.loc.aCol, 3, gl.FLOAT, false, 0, 0);

      gl.bindBuffer(gl.ARRAY_BUFFER, this.bufTag);
      gl.enableVertexAttribArray(this.loc.aTag);
      gl.vertexAttribPointer(this.loc.aTag, 1, gl.FLOAT, false, 0, 0);

      gl.drawArrays(gl.TRIANGLES, 0, this.vertexCount);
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
