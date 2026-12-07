/**
 * 抖音小游戏实机启动引导（bootstrap.js）
 * 1. 加载完整 3D 赛博城引擎（./app.bundle.js），主屏 Canvas 直接运行 Three.js WebGL。
 * 2. 创建离屏 2D Canvas 绘制无畏×赛博霓虹 UI，通过单张 WebGL 正交面片实时叠加到 3D 画面上层。
 * 3. 绑定抖音原生多点触控、前后台切换暂停、内存告警自动降档与震动反馈。
 */
const { CanvasUI } = require('../ui/canvas-ui.js');

function bootMiniGame() {
  const isTT = typeof tt !== 'undefined';
  const g = typeof globalThis !== 'undefined' ? globalThis : GameGlobal;

  const logicW = g.innerWidth || 844;
  const logicH = g.innerHeight || 390;
  const uiDpr = Math.min(g.devicePixelRatio || 1, 1.5);
  const safe = g.__TT_SAFE_AREA__ || { left: 0, right: 0, top: 0, bottom: 0 };

  // 创建离屏 2D UI 画布（独立于主屏 WebGL 画布）
  const uiCanvas = isTT ? tt.createCanvas() : document.createElement('canvas');
  uiCanvas.width = Math.round(logicW * uiDpr);
  uiCanvas.height = Math.round(logicH * uiDpr);
  const uiCtx = uiCanvas.getContext('2d');
  if (uiCtx && uiCtx.setTransform) {
    uiCtx.setTransform(uiDpr, 0, 0, uiDpr, 0, 0);
  }

  const ui = new CanvasUI(logicW, logicH, safe);
  let hookedRender = false;
  let hookedInput = false;
  let hookedHud = false;
  let hookedEvents = false;
  let uiScene = null;
  let uiCam = null;
  let uiTex = null;
  let lastUiDrawMs = 0;
  let drawnState = null;

  function getGame() {
    return g.__G || null;
  }

  function makeCallbacks() {
    return {
      deploy() {
        const G = getGame();
        if (!G || !G.game) return;
        try { G.audio && G.audio.resume && G.audio.resume(); } catch (e) {}
        ui.clearTouches();
        G.game.start({});
      },
      resume() {
        const G = getGame();
        if (!G || !G.game) return;
        ui.clearTouches();
        G.game.resume();
      },
      retry() {
        const G = getGame();
        if (!G || !G.game) return;
        ui.clearTouches();
        G.game.retry();
      },
      restart() {
        const G = getGame();
        if (!G || !G.game) return;
        ui.clearTouches();
        G.game.start({ quick: true });
      },
      setQuality(name) {
        const G = getGame();
        if (!G || !G.render || !G.render.setQuality) return;
        const preset = name === 'medium'
          ? { name: 'medium', scale: 0.85, shadow: 1024, tex: 512, volSteps: 0, planar: 0, rain: 0.45, bloom: true, ao: false }
          : { name: 'low', scale: 0.72, shadow: 512, tex: 512, volSteps: 0, planar: 0, rain: 0.28, bloom: true, ao: false };
        try { G.render.setQuality(preset); } catch (e) {}
      }
    };
  }

  const callbacks = makeCallbacks();

  function attachRenderOverlay(G) {
    if (hookedRender || !G || !G.render || !G.renderer || !G.THREE) return;
    hookedRender = true;
    const THREE = G.THREE;

    uiTex = new THREE.CanvasTexture(uiCanvas);
    uiTex.minFilter = THREE.LinearFilter;
    uiTex.magFilter = THREE.LinearFilter;
    uiTex.generateMipmaps = false;
    if (THREE.SRGBColorSpace) uiTex.colorSpace = THREE.SRGBColorSpace;

    const geo = new THREE.PlaneGeometry(2, 2);
    const mat = new THREE.MeshBasicMaterial({
      map: uiTex,
      transparent: true,
      depthTest: false,
      depthWrite: false,
      toneMapped: false
    });
    const quad = new THREE.Mesh(geo, mat);
    quad.frustumCulled = false;

    uiScene = new THREE.Scene();
    uiScene.add(quad);
    uiCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);

    const origFrame = G.render.frame;
    G.render.frame = function wrappedMiniGameFrame(dt) {
      if (origFrame) origFrame(dt);
      const now = Date.now();
      // 30Hz 刷新 2D Canvas UI（交互时立绘），控制移动端纹理上传带宽
      const state = G.game?.state || 'boot';
      if (state !== drawnState || ui.dirty || (state !== 'paused' && now - lastUiDrawMs >= 33)) {
        drawnState = state;
        ui.dirty = false;
        lastUiDrawMs = now;
        if (uiCtx) ui.render(uiCtx, Math.min(dt || 0.033, 0.1), G);
        uiTex.needsUpdate = true;
      }
      const renderer = G.renderer;
      const prevAutoClear = renderer.autoClear;
      renderer.autoClear = false;
      renderer.setRenderTarget(null);
      renderer.clearDepth();
      renderer.render(uiScene, uiCam);
      renderer.autoClear = prevAutoClear;
    };
  }

  function attachInputBridge(G) {
    if (hookedInput || !G || !G.input) return;
    hookedInput = true;
    const inp = G.input;
    inp.touch = true;
    inp.autoFire = ui.autoFire;
    inp.aimAssist = true;

    const origUpdate = inp.update;
    const origDown = inp.down;
    const origPressed = inp.pressed;
    const origEndFrame = inp.endFrame;

    inp.update = function (dt) {
      if (origUpdate) origUpdate(dt);
      ui.syncToEngine(G);
    };
    inp.down = function (action) {
      if (ui.holdActions.has(action)) return true;
      return origDown ? origDown(action) : false;
    };
    inp.pressed = function (action) {
      if (ui.pulseActions.has(action)) return true;
      return origPressed ? origPressed(action) : false;
    };
    inp.endFrame = function () {
      ui.pulseActions.clear();
      if (origEndFrame) origEndFrame();
    };
  }

  function attachHudBridge(G) {
    if (hookedHud || !G || !G.hud) return;
    hookedHud = true;
    const hud = G.hud;
    const state = g.__TT_HUD_STATE__;
    if (!state) return;

    const wrap = (name, fn) => {
      const orig = hud[name];
      hud[name] = function (...args) {
        try { fn(...args); } catch (e) {}
        ui.dirty = true;
        return orig ? orig.apply(hud, args) : undefined;
      };
    };

    wrap('setMarkers', (markers) => { state.markers = markers || []; });
    wrap('setObjective', (txt) => { state.objective = String(txt || ''); });
    wrap('setRelays', (cut, total) => { state.relaysCut = cut | 0; state.relaysTotal = total | 0; });
    wrap('setPrompt', (label, prog, mode) => { state.promptMode = mode; state.promptLabel = label || null; state.promptProgress = Number(prog || 0); });
    wrap('radio', (txt, sec) => {
      state.radioText = String(txt || '');
      state.radioUntil = Date.now() + Math.max(1.5, Number(sec || 3.5)) * 1000;
    });
    wrap('warn', (txt, sec) => {
      state.warnText = String(txt || '');
      state.warnUntil = Date.now() + Math.max(1.5, Number(sec || 3)) * 1000;
    });
    wrap('message', (txt, sec) => {
      state.msgText = String(txt || '');
      state.msgUntil = sec ? Date.now() + Number(sec) * 1000 : 0;
    });
  }

  function attachEventHooks(G) {
    if (hookedEvents || !G || !G.events || !G.events.on) return;
    hookedEvents = true;
    G.events.on('player:hitEnemy', (ev) => {
      ui.triggerHit(ev && ev.weak, ev && ev.killed);
      ui.dirty = true;
    });
  }

  // 轮询挂载（等待异步 QC() 逐步初始化 render / input / hud / events）
  function pollAttach() {
    const G = getGame();
    if (G) {
      attachRenderOverlay(G);
      attachInputBridge(G);
      attachHudBridge(G);
      attachEventHooks(G);
    }
    if (!hookedRender || !hookedInput || !hookedHud || !hookedEvents) {
      setTimeout(pollAttach, 60);
    }
  }

  // 绑定抖音小游戏原生多点触控与生命周期事件
  if (isTT) {
    if (tt.onTouchStart) {
      tt.onTouchStart((res) => {
        const list = (res && (res.changedTouches || res.touches)) || [];
        ui.onTouchStart(list, getGame(), callbacks);
        ui.dirty = true;
      });
    }
    if (tt.onTouchMove) {
      tt.onTouchMove((res) => {
        const list = (res && (res.changedTouches || res.touches)) || [];
        ui.onTouchMove(list);
      });
    }
    if (tt.onTouchEnd) {
      tt.onTouchEnd((res) => {
        const list = (res && (res.changedTouches || res.touches)) || [];
        ui.onTouchEnd(list);
        ui.dirty = true;
      });
    }
    if (tt.onTouchCancel) {
      tt.onTouchCancel((res) => {
        const list = (res && (res.changedTouches || res.touches)) || [];
        ui.onTouchEnd(list);
        ui.dirty = true;
      });
    }

    tt.onHide && tt.onHide(() => {
      ui.clearTouches();
      const G = getGame();
      if (G && G.game && G.game.state === 'playing') {
        try { G.game.pause(); } catch (e) {}
      }
    });

    tt.onShow && tt.onShow(() => {
      const G = getGame();
      if (G && G.render && G.render.resize) {
        try { G.render.resize(); } catch (e) {}
      }
      ui.dirty = true;
    });

    // 收到抖音系统低内存警告时自动下调渲染分辨率保活
    tt.onMemoryWarning && tt.onMemoryWarning(() => {
      const G = getGame();
      if (G && G.render && G.render.setQuality) {
        try {
          G.render.setQuality({
            name: 'low', scale: 0.65, shadow: 512, tex: 512,
            volSteps: 0, planar: 0, rain: 0.2, bloom: false, ao: false
          });
        } catch (e) {}
      }
    });
  }

  // 启动 3D 主引擎（./app.bundle.js 由 scripts/build_minigame.py 自动从 src/web/js 同步）
  pollAttach();
  require('./app.bundle.js');
}

module.exports = { bootMiniGame };
