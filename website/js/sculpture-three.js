/* .NEMA • Three.js Real 3D Cel-Shading (三渲二) Production Engine
 * Renders the bundled ariadne-relief-3d.glb with classical Greek comic cel-shading:
 * - 3-tier stepped toon diffuse lighting (Toon ramp: shadow / midtone / full lit)
 * - Stylized sacred gold materials with high metalness, mirror specular & emissive glow
 * - GLB relief only: no independent decorative geometry
 * - Source-texture crown silhouette repair and single visible golden skein
 * - Fixed frontal framing and PNG export
 */
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

(async () => {
  'use strict';
  const host = document.getElementById('ariadneStatue3d');
  if (!host) return;
  const stage = host.querySelector('.sculpture-viewport');
  const label = document.getElementById('stageState');

  // 1. Create standard Three.js 3-tier stepped toon ramp texture (RedFormat)
  function createToonRampTexture(levels = 3) {
    const data = new Uint8Array(levels);
    for (let i = 0; i < levels; i++) {
      data[i] = Math.round((i / (levels - 1)) * 255);
    }
    const texture = new THREE.DataTexture(data, levels, 1, THREE.RedFormat);
    texture.minFilter = THREE.NearestFilter;
    texture.magFilter = THREE.NearestFilter;
    texture.generateMipmaps = false;
    texture.needsUpdate = true;
    return texture;
  }

  const toonRamp = createToonRampTexture(3);

  // 2. Initialize Three.js Scene, Camera, and WebGLRenderer
  const scene = new THREE.Scene();
  window.NEMA_SCENE = scene;
  const framingHalfSize = 3.58 / 0.90; // Slightly smaller homepage statue
  const camera = new THREE.OrthographicCamera(-framingHalfSize, framingHalfSize, framingHalfSize, -framingHalfSize, 0.1, 100);
  camera.position.set(0, -0.18, 13);
  camera.lookAt(0, -0.20, 0);

  const renderer = new THREE.WebGLRenderer({
    alpha: true,
    antialias: true,
    powerPreference: 'high-performance',
    preserveDrawingBuffer: true
  });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2.0));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.25;
  renderer.setClearColor(0x000000, 0);

  // Stop 2D canvas fallback if running
  const priorStatue = window.NEMA_STATUE;
  // Keep the original maze visible until a complete GLB frame is rendered.

  renderer.domElement.className = 'sculpture-canvas three is-cel-3d';
  renderer.domElement.setAttribute('aria-label', '3D 阿里阿德涅克里特浮雕雕塑 · 古希腊美漫三渲二交互场景');
  // Canvas remains detached until the first successful render.

  // 3. Dramatic Greek Comic Lighting (美漫戏剧光照)
  // Warm Apollo Key Light
  const warmKey = new THREE.DirectionalLight(0xfff0db, 2.4);
  warmKey.position.set(-3.2, 5.0, 7.5);
  scene.add(warmKey);

  // Cool Aegean Rim/Accent Light
  const coolRim = new THREE.DirectionalLight(0x7ac4f0, 1.8);
  coolRim.position.set(4.2, -1.2, -5.5);
  scene.add(coolRim);

  // Temple Floor Bounce Fill
  const floorFill = new THREE.DirectionalLight(0xe8dec8, 0.7);
  floorFill.position.set(0, -4, 3);
  scene.add(floorFill);

  // Atmosphere Ambient
  const hemi = new THREE.HemisphereLight(0xfffaee, 0x182c40, 1.3);
  scene.add(hemi);

  // 4. Load Real 3D GLB Model
  const loader = new GLTFLoader();
  let asset;
  try {
    asset = await loader.loadAsync('assets/ariadne-relief-3d.glb');
  } catch (loadErr) {
    console.warn('GLB load failed in Three.js:', loadErr);
    return;
  }

  const pivot = new THREE.Group();
  const hero = asset.scene;
  hero.scale.set(1, 1, 1);
  pivot.add(hero);
  scene.add(pivot);

  // Restore the omitted crown silhouette in the existing relief grid.
  // The source texture contains the full head; the GLB index buffer stops at y=2.9565.
  function restoreCrown(mesh, map) {
    const g = mesh.geometry, p = g.getAttribute('position'), uv = g.getAttribute('uv');
    const idx = g.getIndex();
    const img = map?.image;
    if (!idx || !uv || !img || p.count !== 99099) return;
    const cols = 273, rows = p.count / cols;
    // 273 × 363 source grid, including its final narrow column.
    if (!Number.isInteger(rows) || Math.abs(p.getY(0) - 3.147826) > 0.001 || Math.abs(p.getX(cols) - p.getX(0)) > 0.001) return;
    const canvas = document.createElement('canvas');
    canvas.width = img.width; canvas.height = img.height;
    const ctx = canvas.getContext('2d', { willReadFrequently: true });
    if (!ctx) return;
    ctx.drawImage(img, 0, 0);
    const pixels = ctx.getImageData(0, 0, canvas.width, canvas.height).data;
    // Recover a continuous silhouette from the warm sculpture against the blue source.
    // The first eleven grid rows have no indexed faces and zero relief depth.
    function foreground(u, v) {
      const x = Math.max(0, Math.min(canvas.width - 1, Math.round(u * (canvas.width - 1))));
      const y = Math.max(0, Math.min(canvas.height - 1, Math.round((1-v) * (canvas.height - 1))));
      const i = (y * canvas.width + x) * 4;
      return pixels[i+3] > 100 && pixels[i] > 30 && pixels[i] > pixels[i+2] * 0.95;
    }
    const out = Array.from(idx.array);
    const used = new Set(out);
    const triangleKey = (a,b,c) => [a,b,c].sort((x,y)=>x-y).join(':');
    const existing = new Set();
    for (let i=0;i<out.length;i+=3) existing.add(triangleKey(out[i],out[i+1],out[i+2]));
    const ranges = [];
    for (let row=0;row<=12;row++) {
      let lo=cols, hi=-1;
      for (let col=0;col<cols;col++) {
        const i=row*cols+col, u=uv.getX(i), v=uv.getY(i);
        if (u>=0.38 && u<=0.60 && foreground(u,v)) {lo=Math.min(lo,col);hi=Math.max(hi,col);}
      }
      ranges.push([lo,hi]);
    }
    let restored=0;
    for (let row=0;row<11;row++) {
      const [lo,hi]=ranges[row], [nextLo,nextHi]=ranges[row+1];
      if (hi<lo || nextHi<nextLo) continue;
      for (let col=Math.max(0,Math.min(lo,nextLo)-1);col<Math.min(cols-1,Math.max(hi,nextHi)+1);col++) {
        const a=row*cols+col,b=a+cols,c=b+1,d=a+1;
        for (const tri of [[a,b,c],[a,c,d]]) {
          const u=tri.reduce((v,i)=>v+uv.getX(i),0)/3;
          const v=tri.reduce((v,i)=>v+uv.getY(i),0)/3;
          const key=triangleKey(...tri);
          if (!existing.has(key) && foreground(u,v)) {
            out.push(...tri);existing.add(key);restored++;
            for (const i of tri) {
              const rr=Math.floor(i/cols), cc=i%cols;
              if (rr>=11 || used.has(i)) continue;
              // Build relief depth rather than restoring a flat, unlit patch.
              const depth=Math.max(0,p.getZ(12*cols+cc));
              const taper=Math.min(1,Math.max(0.12,(rr-4)/7));
              p.setZ(i,Math.max(0.015,depth*taper*0.65));
            }
          }
        }
      }
    }
    if (restored) {
      p.needsUpdate=true;
      g.setIndex(out);g.computeVertexNormals();g.computeBoundingBox();g.computeBoundingSphere();
    }
    host.dataset.crownRestoredTriangles = String(restored);
  }

  // 5. Preserve the source relief and remove duplicate gold overlays.
  hero.traverse(o => {
    if (!o.isMesh) return;
    if (o.geometry) {
      o.geometry.computeVertexNormals();
    }
    const part = o.name || '';

    // A. Front relief: keep the original painted gold ball/thread and restore the crown.
    if (part === 'sculpture_front') {
      const origMap = o.material && o.material.map;
      if (origMap) {
        try { restoreCrown(o, origMap); } catch (err) { console.warn('Crown silhouette repair failed:', err); }
        origMap.wrapT = THREE.RepeatWrapping;
        origMap.repeat.y = -1;
        origMap.offset.y = 1;
        origMap.needsUpdate = true;
      }
      o.material = new THREE.MeshToonMaterial({
        map: origMap || null,
        gradientMap: toonRamp,
        side: THREE.DoubleSide,
        color: 0xffffff
      });
    }
    // B. Relief Back & Marble Edges: Cel-Shaded Pentelic Marble
    else if (part === 'sculpture_back' || part === 'side_marble') {
      o.material = new THREE.MeshToonMaterial({
        color: part === 'sculpture_back' ? 0xe2dac9 : 0xc7bba9,
        gradientMap: toonRamp
      });
    }
    // The baked front relief already includes the held ball and its thread.
    // Separate sphere, skeins and thread duplicate that image and obscure the fingers.
    else if (part === 'gold_orb' || part === 'gold_thread' || part.startsWith('skein_')) {
      o.visible = false;
    }
  });

  // 9. OrbitControls Setup - Fixed Frontal View (Rotation disabled)
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.dampingFactor = 0.055;
  controls.enablePan = false;
  controls.enableRotate = false; // Model orientation locked to front view
  controls.enableZoom = false;   // Zoom disabled to preserve classical monument framing
  controls.target.set(0, 0.04, 0);
  controls.update();

  const motion = window.NEMAMotion;
  controls.addEventListener('start', () => motion?.interaction(true));
  controls.addEventListener('end', () => motion?.interaction(false));

  // Mouse interactive pointer parallax for dynamic 3D light response
  let mouseX = 0, mouseY = 0;
  let targetMouseX = 0, targetMouseY = 0;
  const onPointerMove = e => {
    targetMouseX = (e.clientX / window.innerWidth) * 2 - 1;
    targetMouseY = (e.clientY / window.innerHeight) * 2 - 1;
  };
  window.addEventListener('pointermove', onPointerMove, { passive: true });

  // 10. Viewport Resizing
  function getStageSize() {
    const r = stage.getBoundingClientRect();
    return {
      w: Math.max(2, Math.round(r.width)),
      h: Math.max(2, Math.round(r.height))
    };
  }

  // The front-facing statue is static; cache its camera-space bounds once.
  // Fit the actual GLB rather than relying solely on a fixed frustum.
  hero.updateWorldMatrix(true, true);
  camera.updateMatrixWorld(true);
  const statueBounds = new THREE.Box3().setFromObject(hero);
  const corner = new THREE.Vector3();
  let statueHalfWidth = 0, statueHalfHeight = 0;
  if (!statueBounds.isEmpty()) {
    for (const x of [statueBounds.min.x, statueBounds.max.x]) {
      for (const y of [statueBounds.min.y, statueBounds.max.y]) {
        for (const z of [statueBounds.min.z, statueBounds.max.z]) {
          corner.set(x, y, z).applyMatrix4(camera.matrixWorldInverse);
          statueHalfWidth = Math.max(statueHalfWidth, Math.abs(corner.x));
          statueHalfHeight = Math.max(statueHalfHeight, Math.abs(corner.y));
        }
      }
    }
  }
  const safeFrame = 0.86; // Leave at least 7% of the viewport at each edge.
  host.dataset.safeFrame = String(safeFrame);
  let lastSize = '';
  function resize() {
    const { w, h } = getStageSize();
    const key = w + 'x' + h;
    if (key === lastSize) return;
    lastSize = key;
    renderer.setSize(w, h, false);
    const aspect = w / h;
    const baseSize = Math.max(framingHalfSize,
      statueHalfHeight / safeFrame, statueHalfWidth / (safeFrame * aspect));
    camera.left = -baseSize * aspect;
    camera.right = baseSize * aspect;
    camera.top = baseSize;
    camera.bottom = -baseSize;
    camera.updateProjectionMatrix();
  }
  resize();

  // 11. Visibility & Intersection Observer
  let visible = true;
  const observer = new IntersectionObserver(entries => {
    visible = entries[0].isIntersecting;
    motion?.setVisible(visible);
  });
  observer.observe(host);

  // 12. Public Statue API
  const api = {
    ready: true,
    mode: 'threejs-cel-3d',
    turn(rad) {
      // Model locked to front view; angle remains 0
      motion?.setAngle(0);
      controls.reset();
    },
    reset() {
      motion?.reset();
      controls.reset();
    },
    pause(val) {
      motion?.pause(val);
    },
    screenshot() {
      return renderer.domElement.toDataURL('image/png');
    },
    get angle() {
      return 0;
    },
    stop() {
      window.removeEventListener('pointermove', onPointerMove);
      observer.disconnect();
      controls.dispose();
      renderer.dispose();
    }
  };

  window.NEMA_STATUE = api;
  window.NEMA_THREE = api;

  if (label) {
    label.textContent = 'Three.js 3D 美漫三渲二 · 阿里阿德涅 · ' + (motion?.status || '神殿光影流转中');
  }
  renderer.render(scene, camera);
  priorStatue?.stop?.();
  stage.replaceChildren(renderer.domElement);
  host.classList.add('is-live', 'is-three');
  window.dispatchEvent(new Event('nema-statue-ready'));

  // 13. Render Animation Loop: Dynamic 3D Lighting & Celestial Motion
  function frame(now) {
    requestAnimationFrame(frame);
    if (!visible) return;
    resize();

    const isMoving = !motion?.paused && !motion?.reduced && !document.body.classList.contains('motion-off');
    
    // Model orientation permanently fixed to front view (0°)
    pivot.rotation.y = 0;

    // Smooth mouse parallax lerp
    mouseX += (targetMouseX - mouseX) * 0.05;
    mouseY += (targetMouseY - mouseY) * 0.05;

    if (isMoving) {
      // Dynamic 3D Celestial Light Movement: sweeping Apollo sun light across real geometric relief
      const tLight = now * 0.00032;
      const sweepX = -1.0 + Math.sin(tLight) * 2.8;
      const sweepY = 4.2 + Math.cos(tLight * 0.65) * 1.3;
      const sweepZ = 6.8 + Math.sin(tLight * 1.1) * 1.4;

      warmKey.position.set(
        sweepX + mouseX * 2.8,
        sweepY - mouseY * 2.0,
        sweepZ
      );

      coolRim.position.set(
        4.0 - mouseX * 1.2,
        -1.0 + Math.sin(tLight * 0.5) * 0.8,
        -5.0
      );

    } else {
      warmKey.position.set(-2.0 + mouseX * 2.8, 4.5 - mouseY * 2.0, 7.0);
    }

    controls.update();
    renderer.render(scene, camera);
  }

  requestAnimationFrame(frame);
})();
