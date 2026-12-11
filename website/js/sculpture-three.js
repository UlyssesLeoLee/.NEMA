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
  camera.position.set(0, 0.96, 13);
  camera.lookAt(0, 0.90, 0);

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
    const g=mesh.geometry, p=g.getAttribute('position'), uv=g.getAttribute('uv'), idx=g.getIndex();
    const img=map?.image;
    host.dataset.crownRepairStatus='checking';
    if (!idx || !uv || !img) throw Error('Missing relief inputs');
    let cols=1;
    while(cols<p.count && Math.abs(p.getY(cols)-p.getY(0))<1e-5) cols++;
    const rows=p.count/cols;
    if(!Number.isInteger(rows)||cols<3) throw Error('Not a rectangular relief grid');
    const out=Array.from(idx.array), used=new Set(out);
    let first=rows;
    for(const i of out) first=Math.min(first,Math.floor(i/cols));
    const c=document.createElement('canvas');c.width=img.width;c.height=img.height;
    const ctx=c.getContext('2d',{willReadFrequently:true});
    ctx.drawImage(img,0,0);
    const pix=ctx.getImageData(0,0,c.width,c.height).data;
    // Recover the connected source silhouette, including dark hair.
    const pixel=(u,v)=>{
      const x=Math.max(0,Math.min(c.width-1,Math.round(u*(c.width-1))));
      const y=Math.max(0,Math.min(c.height-1,Math.round((1-v)*(c.height-1))));
      return (y*c.width+x)*4;
    };
    let transparent=0;
    const bg=[];
    for(let x=0;x<c.width;x++){
      if(pix[x*4+3]<32)transparent++;
      if(x%Math.max(1,Math.floor(c.width/32))===0)bg.push([pix[x*4],pix[x*4+1],pix[x*4+2]]);
    }
    const alphaMask=transparent>c.width*0.15;
    const fg=(u,v)=>{
      const i=pixel(u,v);
      if(alphaMask)return pix[i+3]>16;
      return pix[i+3]>16 && Math.min(...bg.map(b=>Math.hypot(pix[i]-b[0],pix[i+1]-b[1],pix[i+2]-b[2])))>12;
    };
    const key=(a,b,c)=>[a,b,c].sort((x,y)=>x-y).join(':');
    const known=new Set();
    for(let i=0;i<out.length;i+=3)known.add(key(out[i],out[i+1],out[i+2]));
    const candidates=[],byVertex=new Map();
    // Scan the entire UV-backed relief grid. The previous first+2 limit assumed
    // every missing crown triangle occupied only the first two rows. In this GLB,
    // side/edge triangles keep row 0 marked as used, so that heuristic silently
    // skipped the central crown region and left the same flat horizontal cut.
    for(let row=0;row<rows-1;row++)for(let col=0;col<cols-1;col++){
      const a=row*cols+col,b=a+cols,c=b+1,d=a+1;
      for(const tri of [[a,b,c],[a,c,d]]){
        if(known.has(key(...tri)))continue;
        if(!fg(tri.reduce((s,i)=>s+uv.getX(i),0)/3,tri.reduce((s,i)=>s+uv.getY(i),0)/3))continue;
        const id=candidates.push({tri,row})-1;
        for(const i of tri){if(!byVertex.has(i))byVertex.set(i,[]);byVertex.get(i).push(id);}
      }
    }
    const queue=[],reached=new Set();
    for(let id=0;id<candidates.length;id++)if(candidates[id].tri.some(i=>used.has(i))){queue.push(id);reached.add(id);}
    for(let q=0;q<queue.length;q++)for(const i of candidates[queue[q]].tri)for(const id of byVertex.get(i)||[]){
      if(!reached.has(id)){reached.add(id);queue.push(id);}
    }
    const originalUsed=new Set(used);
    const originalZ=new Float32Array(p.count);
    for(let i=0;i<p.count;i++)originalZ[i]=p.getZ(i);
    const winding=([a,b,c])=>(p.getX(b)-p.getX(a))*(p.getY(c)-p.getY(a))-(p.getY(b)-p.getY(a))*(p.getX(c)-p.getX(a));
    const sign=Math.sign(winding(out.slice(0,3)))||1;
    let added=0,top=first;
    for(const id of queue){
      const {tri,row}=candidates[id];
      out.push(...(Math.sign(winding(tri))===sign?tri:[tri[0],tri[2],tri[1]]));
      added++;top=Math.min(top,row);
      for(const i of tri){
        if(used.has(i))continue;
        const rr=Math.floor(i/cols),cc=i%cols;
        let best=Infinity,depth=0;
        for(let y=first;y<Math.min(rows,first+9);y++)for(let x=Math.max(0,cc-8);x<=Math.min(cols-1,cc+8);x++){
          const j=y*cols+x;
          if(!originalUsed.has(j)||originalZ[j]<=0)continue;
          const dist=(y-rr)**2+(x-cc)**2;
          if(dist<best){best=dist;depth=originalZ[j];}
        }
        p.setZ(i,Math.max(0.008,depth*Math.max(0.12,1-(first-rr)/Math.max(12,first+1))));
        used.add(i);
      }
    }
    host.dataset.crownMask=alphaMask?'source-alpha':'border-color-connected';
    if(added){p.needsUpdate=true;g.setIndex(out);g.computeVertexNormals();g.computeBoundingBox();g.computeBoundingSphere();}
    host.dataset.crownRestoredTriangles=String(added);
    host.dataset.crownTopRow=String(top);
    host.dataset.crownRepairStatus=top<first?'restored':first<=5?'already-complete':'unresolved';
    if(host.dataset.crownRepairStatus==='unresolved')console.error('Crown geometry still missing', {first,top,added});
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
        try { restoreCrown(o, origMap); } catch (err) { host.dataset.crownRepairStatus='error'; console.error('Crown silhouette repair failed:', err); }
        origMap.wrapT = THREE.RepeatWrapping;
        origMap.repeat.y = -1;
        origMap.offset.y = 1;
        origMap.needsUpdate = true;
      }
      o.material = new THREE.MeshToonMaterial({
        map: origMap || null,
        gradientMap: toonRamp,
        side: THREE.DoubleSide,
        transparent: o.material?.transparent ?? true,
        alphaTest: 0.02,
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
  controls.target.set(0, 1.14, 0);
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
  const statueBounds = new THREE.Box3();
  hero.traverseVisible(o => {
    if (!o.isMesh) return;
    const p = o.geometry.getAttribute('position'), idx = o.geometry.getIndex();
    const v = new THREE.Vector3();
    for (let k=0;k<(idx ? idx.count : p.count);k++) {
      v.fromBufferAttribute(p, idx ? idx.getX(k) : k).applyMatrix4(o.matrixWorld);
      statueBounds.expandByPoint(v);
    }
  });
  const corner = new THREE.Vector3();
  let minViewX = Infinity, maxViewX = -Infinity;
  let minViewY = Infinity, maxViewY = -Infinity;
  if (!statueBounds.isEmpty()) {
    for (const x of [statueBounds.min.x, statueBounds.max.x]) {
      for (const y of [statueBounds.min.y, statueBounds.max.y]) {
        for (const z of [statueBounds.min.z, statueBounds.max.z]) {
          corner.set(x, y, z).applyMatrix4(camera.matrixWorldInverse);
          minViewX = Math.min(minViewX, corner.x);
          maxViewX = Math.max(maxViewX, corner.x);
          minViewY = Math.min(minViewY, corner.y);
          maxViewY = Math.max(maxViewY, corner.y);
        }
      }
    }
  }
  // Fit by object dimensions, not distance from the shifted camera center.
  // This keeps the sculpture's scale unchanged when we translate the camera for crown headroom.
  const statueHalfWidth = Number.isFinite(minViewX) ? (maxViewX - minViewX) / 2 : 0;
  const statueHalfHeight = Number.isFinite(minViewY) ? (maxViewY - minViewY) / 2 : 0;
  const safeFrame = 0.86; // Restore the original model scale; use camera translation for headroom.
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
    const margin = baseSize * (1-safeFrame);
    const low = maxViewY + margin - baseSize;
    const high = minViewY - margin + baseSize;
    const shift = low <= high ? Math.max(low, Math.min(0, high)) : (minViewY+maxViewY)/2;
    camera.top = baseSize + shift;
    camera.bottom = -baseSize + shift;
    host.dataset.crownHeadroom = String(camera.top-maxViewY);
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
