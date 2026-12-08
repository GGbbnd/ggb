/**
 * 抖音小游戏运行时完整适配层（tt-adapter.js）
 * 作用：
 * 1. 桥接抖音小游戏原生 Canvas（主屏 WebGL + 离屏 2D 贴图生成）、存储、震动、音频与安全区。
 * 2. 提供轻量虚拟 DOM 垫片，使零点突击 3D 引擎（app.bundle.js）无需浏览器 DOM 即可零报错运行。
 * 3. 自动采集启动进度与 HUD 事件，供原生 2D Canvas UI 实时绘制。
 */
(function initDouyinAdapter() {
  const g = typeof globalThis !== 'undefined' ? globalThis : (typeof GameGlobal !== 'undefined' ? GameGlobal : {});
  const isTT = typeof tt !== 'undefined';

  if (!g.window) g.window = g;
  if (!g.self) g.self = g;
  g.__TT_MINIGAME__ = isTT;

  // 启动进度与 HUD 状态共享总线（供 canvas-ui.js 实时读取）
  g.__TT_BOOT_STATE__ = { msg: '正在初始化零点协议...', progress: 0.02, done: false, fatal: null };
  g.__TT_HUD_STATE__ = {
    objective: '切断三处上行中继',
    relaysCut: 0,
    relaysTotal: 3,
    promptLabel: null,
    promptProgress: 0,
    radioText: '',
    radioUntil: 0,
    warnText: '',
    warnUntil: 0,
    msgText: '',
    msgUntil: 0,
    locked: false
  };

  if (!isTT) {
    return;
  }

  const sys = tt.getSystemInfoSync ? tt.getSystemInfoSync() : {
    windowWidth: 844,
    windowHeight: 390,
    pixelRatio: 2,
    platform: 'android',
    safeArea: { left: 0, right: 844, top: 0, bottom: 390, width: 844, height: 390 }
  };

  // 确保横屏宽高方向正确
  const logicW = Math.max(sys.windowWidth || 844, sys.windowHeight || 390);
  const logicH = Math.min(sys.windowWidth || 844, sys.windowHeight || 390);
  const dpr = Math.min(sys.pixelRatio || 1, 1.5); // 与移动端渲染优化保持一致：封顶 1.5 控显存

  const sa = sys.safeArea || { left: 0, right: logicW, top: 0, bottom: logicH };
  const safeLeft = Math.max(0, Math.min(sa.left || 0, 64));
  const safeRight = Math.max(0, Math.min(logicW - (sa.right || logicW), 64));
  const safeTop = Math.max(0, Math.min(sa.top || 0, 36));
  const safeBottom = Math.max(0, Math.min(logicH - (sa.bottom || logicH), 36));

  g.__TT_SYS_INFO__ = sys;
  g.__TT_SAFE_AREA__ = { left: safeLeft, right: safeRight, top: safeTop, bottom: safeBottom };

  // 主屏 Canvas（抖音小游戏首次调用 tt.createCanvas() 创建主屏画布，专供 Three.js WebGL 使用）
  const mainCanvas = tt.createCanvas();
  mainCanvas.width = Math.round(logicW * dpr);
  mainCanvas.height = Math.round(logicH * dpr);
  mainCanvas.style = mainCanvas.style || {};
  mainCanvas.clientWidth = logicW;
  mainCanvas.clientHeight = logicH;
  if (!mainCanvas.getBoundingClientRect) {
    mainCanvas.getBoundingClientRect = () => ({
      left: 0, top: 0, right: logicW, bottom: logicH, width: logicW, height: logicH, x: 0, y: 0
    });
  }
  if (!mainCanvas.addEventListener) mainCanvas.addEventListener = function () {};
  if (!mainCanvas.removeEventListener) mainCanvas.removeEventListener = function () {};
  if (!mainCanvas.focus) mainCanvas.focus = function () {};

  g.__TT_MAIN_CANVAS__ = mainCanvas;
  g.innerWidth = logicW;
  g.innerHeight = logicH;
  g.devicePixelRatio = dpr;

  // 屏幕信息
  if (!g.screen) {
    g.screen = { width: logicW, height: logicH, orientation: { type: 'landscape-primary' } };
  }

  // Location / URLSearchParams 垫片
  if (!g.location) {
    g.location = {
      href: 'https://zero-breach.minigame/',
      search: '',
      hash: '',
      pathname: '/',
      origin: 'https://zero-breach.minigame',
      reload() {}
    };
  }
  if (typeof g.URLSearchParams === 'undefined') {
    g.URLSearchParams = class MiniURLSearchParams {
      constructor(init) {
        this._entries = [];
        if (typeof init === 'string') {
          const s = init.replace(/^\?/, '');
          if (s) {
            for (const part of s.split('&')) {
              const idx = part.indexOf('=');
              const k = decodeURIComponent(idx >= 0 ? part.slice(0, idx) : part);
              const v = decodeURIComponent(idx >= 0 ? part.slice(idx + 1) : '');
              if (k) this._entries.push([k, v]);
            }
          }
        }
      }
      [Symbol.iterator]() { return this._entries[Symbol.iterator](); }
      get(k) { const f = this._entries.find(e => e[0] === k); return f ? f[1] : null; }
    };
  }

  // Navigator 垫片（带移动标识以自动触发 3D 场景移动端显存瘦身 + 震动桥接）
  const platformTag = /ios/i.test(String(sys.platform || '')) ? 'iPhone; CPU iPhone OS 16_0 like Mac OS X' : 'Linux; Android 13';
  const navBase = g.navigator || {};
  const vibrateImpl = (pattern) => {
    try {
      const ms = Array.isArray(pattern) ? (pattern[0] || 15) : Number(pattern || 15);
      if (ms >= 28 && tt.vibrateShort) {
        tt.vibrateShort({ type: 'medium' });
      } else if (tt.vibrateShort) {
        tt.vibrateShort({ type: 'light' });
      }
    } catch (e) {}
    return true;
  };
  try {
    g.navigator = Object.assign({}, navBase, {
      userAgent: navBase.userAgent || `Mozilla/5.0 (${platformTag}) Mobile DouyinMicroGame ZeroBreach/1.0`,
      maxTouchPoints: 5,
      hardwareConcurrency: navBase.hardwareConcurrency || 4,
      vibrate: vibrateImpl,
      getGamepads: () => []
    });
  } catch (e) {
    try { g.navigator.vibrate = vibrateImpl; } catch (_) {}
  }

  // matchMedia 垫片（声明触屏粗指针环境）
  if (!g.matchMedia) {
    g.matchMedia = (q) => ({
      matches: /coarse|landscape/i.test(String(q || '')),
      media: String(q || ''),
      addEventListener() {},
      removeEventListener() {}
    });
  }

  // WebAudio 桥接（若抖音版本支持 tt.createWebAudioContext 则启用真实程序化音效）
  if (!g.AudioContext && !g.webkitAudioContext && typeof tt.createWebAudioContext === 'function') {
    g.AudioContext = function TTWebAudioContext() {
      return tt.createWebAudioContext();
    };
  }

  // 本地存储桥接：localStorage -> tt.getStorageSync / tt.setStorageSync
  if (!g.localStorage) {
    g.localStorage = {
      getItem(key) {
        try {
          const val = tt.getStorageSync(String(key));
          return val === '' || val === undefined || val === null ? null : String(val);
        } catch (e) {
          return null;
        }
      },
      setItem(key, value) {
        try { tt.setStorageSync(String(key), String(value)); } catch (e) {}
      },
      removeItem(key) {
        try { tt.removeStorageSync(String(key)); } catch (e) {}
      }
    };
  }

  // 轻量递归虚拟 DOM 节点（保证 hM / pM / v_ 无 DOM 零报错运行）
  function makeStubElement(tag, id) {
    const classes = new Set();
    const attrs = {};
    const styleObj = {};
    const node = {
      tagName: String(tag || 'DIV').toUpperCase(),
      id: id || '',
      value: '1',
      hidden: false,
      textContent: '',
      innerHTML: '',
      dataset: {},
      style: styleObj,
      children: [],
      classList: {
        add(...cs) {
          for (const c of cs) classes.add(c);
          if (id === 'boot' && classes.has('done')) {
            g.__TT_BOOT_STATE__.done = true;
            g.__TT_BOOT_STATE__.progress = 1;
          }
        },
        remove(...cs) {
          for (const c of cs) classes.delete(c);
          if (id === 'h-cross') g.__TT_HUD_STATE__.locked = classes.has('locked');
        },
        toggle(c, force) {
          const on = force === undefined ? !classes.has(c) : !!force;
          if (on) classes.add(c); else classes.delete(c);
          if (id === 'h-cross' && c === 'locked') g.__TT_HUD_STATE__.locked = on;
          return on;
        },
        contains(c) { return classes.has(c); }
      },
      setAttribute(k, v) { attrs[k] = String(v); },
      getAttribute(k) { return attrs[k] ?? null; },
      removeAttribute(k) { delete attrs[k]; },
      addEventListener() {},
      removeEventListener() {},
      appendChild(child) { if (child) node.children.push(child); return child; },
      append(...items) { for (const it of items) if (it && typeof it === 'object') node.children.push(it); },
      remove() {},
      focus() {},
      blur() {},
      contains() { return false; },
      closest() { return null; },
      getBoundingClientRect() { return { left: 0, top: 0, right: logicW, bottom: logicH, width: logicW, height: logicH }; },
      querySelector(sel) {
        if (sel === '.h-cross') return crossStub;
        return makeStubElement('DIV', '');
      },
      querySelectorAll() { return []; }
    };
    return node;
  }

  const appStub = makeStubElement('DIV', 'app');
  const uiStub = makeStubElement('DIV', 'ui');
  const bootStub = makeStubElement('DIV', 'boot');
  const bootMsgStub = makeStubElement('DIV', 'boot-msg');
  const bootFillStub = makeStubElement('I', 'boot-fill');
  const crossStub = makeStubElement('DIV', 'h-cross');

  // 实时拦截启动文案与进度条宽度
  Object.defineProperty(bootMsgStub, 'textContent', {
    get() { return g.__TT_BOOT_STATE__.msg; },
    set(v) { g.__TT_BOOT_STATE__.msg = String(v || ''); }
  });
  Object.defineProperty(bootFillStub.style, 'width', {
    get() { return Math.round(g.__TT_BOOT_STATE__.progress * 100) + '%'; },
    set(v) {
      const num = parseFloat(String(v || '0'));
      if (!Number.isNaN(num)) g.__TT_BOOT_STATE__.progress = Math.max(0, Math.min(1, num / 100));
    }
  });

  const elemById = {
    view: mainCanvas,
    app: appStub,
    ui: uiStub,
    boot: bootStub,
    'boot-msg': bootMsgStub,
    'boot-fill': bootFillStub
  };

  function createElementImpl(tag) {
    const t = String(tag || '').toLowerCase();
    if (t === 'canvas') {
      const c = tt.createCanvas();
      c.style = c.style || {};
      return c;
    }
    if (t === 'img' || t === 'image') {
      return tt.createImage ? tt.createImage() : {};
    }
    return makeStubElement(t, '');
  }

  g.document = {
    hidden: false,
    activeElement: null,
    pointerLockElement: null,
    fullscreenElement: null,
    fullscreenEnabled: false,
    webkitFullscreenElement: null,
    webkitFullscreenEnabled: false,
    fonts: { ready: Promise.resolve() },
    documentElement: makeStubElement('HTML', 'html'),
    body: makeStubElement('BODY', 'body'),
    getElementById(id) { return elemById[id] || null; },
    querySelector(sel) {
      if (sel === '.h-cross') return crossStub;
      if (sel === '.hud') return uiStub;
      return makeStubElement('DIV', '');
    },
    querySelectorAll() { return []; },
    createElement: createElementImpl,
    createElementNS(_ns, tag) { return createElementImpl(tag); },
    addEventListener() {},
    removeEventListener() {},
    exitPointerLock() {},
    exitFullscreen() {}
  };

  if (!g.addEventListener) g.addEventListener = function () {};
  if (!g.removeEventListener) g.removeEventListener = function () {};
  if (!g.Image && tt.createImage) {
    g.Image = function TTImage() { return tt.createImage(); };
  }
  if (!g.performance || !g.performance.now) {
    const startTs = Date.now();
    g.performance = {
      now: () => (tt.getPerformance ? tt.getPerformance().now() : (Date.now() - startTs))
    };
  }
})();
