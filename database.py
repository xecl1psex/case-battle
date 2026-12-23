<!doctype html>
<html lang="ru">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Замок на краю бури</title>

  <style>
    :root {
      color-scheme: dark;
      --ink: #e8eef3;
      --muted: #9baeb9;
      --line: rgba(177, 205, 218, 0.24);
      --panel: rgba(8, 17, 25, 0.56);
      --accent: #d9a25c;
    }

    * { box-sizing: border-box; }

    html, body {
      width: 100%;
      height: 100%;
      margin: 0;
      overflow: hidden;
      background: #050a10;
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont,
        "Segoe UI", sans-serif;
    }

    #scene { position: fixed; inset: 0; }

    canvas {
      display: block;
      width: 100%;
      height: 100%;
      touch-action: none;
      cursor: grab;
    }

    canvas:active { cursor: grabbing; }

    #vignette {
      position: fixed;
      inset: 0;
      pointer-events: none;
      background:
        radial-gradient(circle at 50% 44%, transparent 38%, rgba(1, 5, 9, 0.25) 76%, rgba(1, 4, 7, 0.72) 100%),
        linear-gradient(to bottom, rgba(4, 10, 16, 0.18), transparent 24%, transparent 72%, rgba(3, 7, 11, 0.35));
      z-index: 2;
    }

    .hud {
      position: fixed;
      inset: 0;
      z-index: 3;
      pointer-events: none;
      color: var(--ink);
    }

    .brand {
      position: absolute;
      top: clamp(22px, 4vw, 54px);
      left: clamp(20px, 4vw, 58px);
      max-width: 430px;
      text-shadow: 0 2px 20px rgba(0, 0, 0, 0.65);
    }

    .eyebrow {
      display: flex;
      align-items: center;
      gap: 10px;
      margin-bottom: 13px;
      color: var(--accent);
      font-size: 10px;
      font-weight: 700;
      letter-spacing: 0.24em;
      text-transform: uppercase;
    }

    .eyebrow::before {
      content: "";
      width: 31px;
      height: 1px;
      background: currentColor;
    }

    h1 {
      margin: 0;
      font-family: Georgia, "Times New Roman", serif;
      font-size: clamp(38px, 6vw, 76px);
      font-weight: 400;
      line-height: 0.95;
      letter-spacing: -0.035em;
    }

    .subtitle {
      max-width: 360px;
      margin: 18px 0 0;
      color: var(--muted);
      font-size: 13px;
      line-height: 1.65;
    }

    .weather {
      position: absolute;
      top: clamp(20px, 4vw, 48px);
      right: clamp(20px, 4vw, 50px);
      display: flex;
      align-items: center;
      gap: 10px;
      padding: 10px 13px;
      border: 1px solid var(--line);
      border-radius: 999px;
      background: var(--panel);
      backdrop-filter: blur(12px);
      color: #b8cbd4;
      font-size: 10px;
      font-weight: 700;
      letter-spacing: 0.18em;
    }

    .weather-dot {
      width: 7px;
      height: 7px;
      border-radius: 50%;
      background: #73d5ff;
      box-shadow: 0 0 12px #73d5ff;
    }

    .footer {
      position: absolute;
      right: clamp(20px, 4vw, 50px);
      bottom: clamp(20px, 4vw, 42px);
      color: rgba(210, 226, 235, 0.62);
      font-size: 10px;
      letter-spacing: 0.12em;
      text-align: right;
      text-transform: uppercase;
    }

    .controls {
      position: absolute;
      left: clamp(20px, 4vw, 58px);
      bottom: clamp(20px, 4vw, 42px);
      display: flex;
      align-items: center;
      gap: 18px;
      color: rgba(210, 226, 235, 0.62);
      font-size: 10px;
      letter-spacing: 0.12em;
      text-transform: uppercase;
    }

    button {
      pointer-events: auto;
      border: 1px solid var(--line);
      border-radius: 999px;
      padding: 9px 13px;
      background: var(--panel);
      color: #d8e5e9;
      font: inherit;
      font-size: 10px;
      letter-spacing: 0.12em;
      text-transform: uppercase;
      cursor: pointer;
      backdrop-filter: blur(12px);
      transition: border-color 160ms ease, background 160ms ease;
    }

    button:hover {
      border-color: rgba(217, 162, 92, 0.65);
      background: rgba(25, 31, 34, 0.78);
    }

    #loading {
      position: fixed;
      inset: 0;
      z-index: 10;
      display: grid;
      place-items: center;
      background: #050a10;
      color: #8fa8b3;
      font-size: 11px;
      letter-spacing: 0.2em;
      text-transform: uppercase;
      transition: opacity 500ms ease;
    }

    #loading.hidden { opacity: 0; pointer-events: none; }

    @media (max-width: 700px) {
      .subtitle { max-width: 280px; }
      .weather { top: auto; right: 18px; bottom: 70px; }
      .controls { left: 18px; bottom: 22px; }
      .footer { display: none; }
    }
  </style>
</head>

<body>
  <div id="scene"></div>
  <div id="vignette"></div>

  <div class="hud">
    <section class="brand">
      <div class="eyebrow">Воксельная руина</div>
      <h1>Замок<br>на краю бури</h1>
      <p class="subtitle">
        Затерявшийся средневековый замок, разрушенный ветром и забытый временем.
      </p>
    </section>

    <div class="weather">
      <span class="weather-dot"></span>
      БУРЯ / 18°
    </div>

    <div class="controls">
      <span>Перетаскивание — обзор</span>
      <span>Колесо — зум</span>
      <button id="reset" type="button">Сброс</button>
    </div>

    <div class="footer">
      Процедурная сцена · Three.js<br>
      30 × 40 холст · Ярмарка Мастеров
    </div>
  </div>

  <div id="loading">Готовят бурю…</div>

  <script type="module">
    import * as THREE from "https://cdnjs.cloudflare.com/ajax/libs/three.js/0.160.0/three.module.min.js";

    // -------------------------------------------------------------------------
    // Инициализация
    // -------------------------------------------------------------------------

    const sceneHost = document.getElementById("scene");
    const loading = document.getElementById("loading");

    const renderer = new THREE.WebGLRenderer({
      antialias: true,
      powerPreference: "high-performance"
    });

    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.75));
    renderer.setSize(window.innerWidth, window.innerHeight);
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.18;
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    sceneHost.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x07121d);
    scene.fog = new THREE.FogExp2(0x08141e, 0.0125);

    const camera = new THREE.PerspectiveCamera(
      43,
      window.innerWidth / window.innerHeight,
      0.1,
      180
    );

    const clock = new THREE.Clock();
    const castle = new THREE.Group();
    scene.add(castle);

    // Детерминированный генератор случайных чисел.
    function mulberry32(seed) {
      return function () {
        let t = seed += 0x6D2B79F5;
        t = Math.imul(t ^ (t >>> 15), t | 1);
        t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
        return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
      };
    }

    const random = mulberry32(0x31415926);
    const randomRange = (min, max) => min + (max - min) * random();
    const clamp = THREE.MathUtils.clamp;

    // -------------------------------------------------------------------------
    // Материалы и вспомогательные функции
    // -------------------------------------------------------------------------

    const M = {
      stone: new THREE.MeshStandardMaterial({
        color: 0xffffff,
        roughness: 0.96
      }),
      leaf: new THREE.MeshStandardMaterial({
        color: 0xffffff,
        roughness: 1,
        flatShading: true
      }),
      grass: new THREE.MeshStandardMaterial({
        color: 0xffffff,
        roughness: 1
      }),
      rubble: new THREE.MeshStandardMaterial({
        color: 0xffffff,
        roughness: 1
      }),
      ground: new THREE.MeshStandardMaterial({
        color: 0x17211d,
        roughness: 1
      }),
      hill: new THREE.MeshStandardMaterial({
        color: 0x1b2825,
        roughness: 1,
        flatShading: true
      }),
      wood: new THREE.MeshStandardMaterial({
        color: 0x3b281b,
        roughness: 0.95
      }),
      iron: new THREE.MeshStandardMaterial({
        color: 0x252b2e,
        roughness: 0.58,
        metalness: 0.65
      }),
      window: new THREE.MeshStandardMaterial({
        color: 0x030607,
        roughness: 1
      }),
      litWindow: new THREE.MeshStandardMaterial({
        color: 0x713018,
        emissive: 0xff681f,
        emissiveIntensity: 0.8,
        roughness: 0.7
      }),
      moon: new THREE.MeshBasicMaterial({
        color: 0xb9c8cb
      })
    };

    const blocksByMaterial = new Map();

    function addBlock(
      material,
      x, y, z,
      sx = 1, sy = 1, sz = 1,
      rotation = 0,
      color = null,
      parent = castle
    ) {
      const mat = typeof material === "string" ? M[material] : material;

      if (!blocksByMaterial.has(mat)) {
        blocksByMaterial.set(mat, []);
      }

      blocksByMaterial.get(mat).push({
        x, y, z,
        sx, sy, sz,
        rotation,
        color: color ?? 0xffffff
      });
    }

    // FIX #1: добавлен параметр parent = castle
    function makeInstanced(
      blocks,
      material,
      castShadow = true,
      receiveShadow = true,
      parent = castle
    ) {
      if (!blocks.length) return null;

      const mesh = new THREE.InstancedMesh(
        new THREE.BoxGeometry(1, 1, 1),
        material,
        blocks.length
      );

      const dummy = new THREE.Object3D();

      blocks.forEach((block, index) => {
        dummy.position.set(block.x, block.y, block.z);
        dummy.rotation.set(block.rotation ?? 0);
        dummy.scale.set(block.sx ?? 1, block.sy ?? 1, block.sz ?? 1);
        dummy.updateMatrix();

        mesh.setMatrixAt(index, dummy.matrix);

        if (block.color !== null && block.color !== undefined) {
          mesh.setColorAt(index, new THREE.Color(block.color));
        }
      });

      mesh.instanceMatrix.needsUpdate = true;
      if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;

      mesh.castShadow = castShadow;
      mesh.receiveShadow = receiveShadow;
      mesh.computeBoundingSphere();
      parent.add(mesh);

      return mesh;
    }

    function solidBlock(material, x, y, z, sx = 1, sy = 1, sz = 1, parent = scene) {
      const mesh = new THREE.Mesh(
        new THREE.BoxGeometry(sx, sy, sz),
        material
      );

      mesh.position.set(x, y, z);
      mesh.castShadow = true;
      mesh.receiveShadow = true;
      parent.add(mesh);

      return mesh;
    }

    // -------------------------------------------------------------------------
    // Небо, туман и атмосферный свет
    // -------------------------------------------------------------------------

    const sky = new THREE.Mesh(
      new THREE.SphereGeometry(100, 32, 18),
      new THREE.ShaderMaterial({
        side: THREE.BackSide,
        depthWrite: false,
        uniforms: {
          topColor: { value: new THREE.Color(0x02070d) },
          horizonColor: { value: new THREE.Color(0x31414b) },
          lowerColor: { value: new THREE.Color(0x090d10) }
        },
        vertexShader: `
          varying vec3 vPosition;
          void main() {
            vPosition = position;
            gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
          }
        `,
        fragmentShader: `
          uniform vec3 topColor;
          uniform vec3 horizonColor;
          uniform vec3 lowerColor;
          varying vec3 vPosition;

          void main() {
            float h = normalize(vPosition).y;
            vec3 color = mix(
              horizonColor,
              topColor,
              smoothstep(0.0, 0.78, h)
            );
            color = mix(
              color,
              lowerColor,
              smoothstep(-0.45, 0.08, h)
            );

            float band = sin(h * 8.0 + 0.6) * 0.5 + 0.5;
            color *= 0.72 + band * 0.18;

            gl_FragColor = vec4(color, 1.0);
          }
        `
      })
    );

    scene.add(sky);

    const hemisphere = new THREE.HemisphereLight(0x718ba8, 0x17110c, 0.58);
    scene.add(hemisphere);

    const moonLight = new THREE.DirectionalLight(0x9fc8e5, 2.35);
    moonLight.position.set(-24, 34, 18);
    moonLight.castShadow = true;
    moonLight.shadow.mapSize.set(2048, 2048);
    moonLight.shadow.camera.left = -42;
    moonLight.shadow.camera.right = 42;
    moonLight.shadow.camera.top = 42;
    moonLight.shadow.camera.bottom = -42;
    moonLight.shadow.camera.near = 1;
    moonLight.shadow.camera.far = 100;
    moonLight.shadow.bias = -0.00035;
    moonLight.target.position.set(-1, 0, 0);
    scene.add(moonLight, moonLight.target);

    const warmRim = new THREE.DirectionalLight(0xff813c, 0.75);
    warmRim.position.set(28, 14, -20);
    scene.add(warmRim);

    const gateLight = new THREE.PointLight(0xff9b45, 13, 15, 2);
    gateLight.position.set(-2, 1.8, 7.2);
    scene.add(gateLight);

    // -------------------------------------------------------------------------
    // Разрушенный замок: основные объёмы, башни, стены и арка
    // -------------------------------------------------------------------------

    // Главный keep: 11 × 11 × 9.
    for (let x = -6; x <= 4; x++) {
      for (let z = -5; z <= 5; z++) {
        for (let y = 0; y < 9; y++) {
          if (y === 8 && (
            random() < 0.2 ||
            (x === -6 || (x === 4 && z === 5 && random() < 0.5))
          )) {
            continue;
          }

          const color = random() < 0.13
            ? randomRange(0x77756d, 0x9a9280)
            : 0xffffff;

          addBlock(
            "stone",
            x, y + 0.5, z,
            1, 1, 1,
            random() < 0.08 ? randomRange(-0.035, 0.035) : 0,
            color
          );
        }
      }
    }

    // FIX #4: окно теперь знает ось, вдоль которой "смотрит".
    // axis='z' — окно на стене, перпендикулярной Z (лицо стены с z=face);
    // axis='x' — окно на стене, перпендикулярной X.
    function addWindow(x, y, z, width = 0.65, height = 1.25, axis = 'z', sign = 1) {
      if (axis === 'z') {
        addBlock("window", x, y, z, width, height, 0.14);
        addBlock("stone", x - width / 2, y, z + sign * 0.08, 0.12, height + 0.16, 0.22);
        addBlock("stone", x + width / 2, y, z + sign * 0.08, 0.12, height + 0.16, 0.22);
        addBlock("stone", x, y, z + sign * 0.09, width + 0.16, 0.12, 0.22);
        addBlock("iron", x, y, z + sign * 0.19, 0.07, height * 0.72, 0.05);
      } else {
        addBlock("window", x, y, z, 0.14, height, width);
        addBlock("stone", x + sign * 0.08, y, z - width / 2, 0.22, height + 0.16, 0.12);
        addBlock("stone", x + sign * 0.08, y, z + width / 2, 0.22, height + 0.16, 0.12);
        addBlock("stone", x + sign * 0.09, y, z, 0.22, 0.12, width + 0.16);
        addBlock("iron", x + sign * 0.19, y, z, 0.05, height * 0.72, 0.07);
      }
    }

    // Окна главного keep (лицевая сторона z=5.5).
    const mainWindows = [
      [-4.2, 2.0], [-2.1, 2.0], [0, 2.0], [2.1, 2.0], [4.2, 2.0],
      [-4.2, 5.2], [-2.1, 5.2], [0, 5.2], [2.1, 5.2], [4.2, 5.2],
      [-4.2, 7.4], [4.2, 7.4]
    ];

    for (const [x, y] of mainWindows) {
      addWindow(x, y, 5.5);            // лицо стены keep'а
    }

    // Окна с правой стороны (x=5.5).
    for (const z of [-3, -1, 1, 3]) {
      addWindow(5.5, 2.0, z, 0.65, 1.25, 'x');
      addWindow(5.5, 5.2, z, 0.65, 1.25, 'x');
    }

    function addTower(cx, cz, half, height, ruined = false) {
      for (let y = 0; y < height; y++) {
        for (let x = cx - half; x <= cx + half; x++) {
          for (let z = cz - half; z <= cz + half; z++) {
            if (ruined && y > height - 4 && random() < 0.19) {
              continue;
            }

            const color = random() < 0.11
              ? randomRange(0x716d64, 0xa09784)
              : 0xffffff;

            addBlock(
              "stone",
              x, y + 0.5, z,
              1, 1, 1,
              random() < 0.06 ? randomRange(-0.035, 0.035) : 0,
              color
            );
          }
        }
      }

      // Мерлоны / зубцы.
      const edge = new Set();

      for (let x = cx - half; x <= cx + half; x++) {
        for (let z = cz - half; z <= cz + half; z++) {
          if (x === cx - half || x === cx + half || z === cz - half || z === cz + half) {
            edge.add(`${x},${z}`);
          }
        }
      }

      for (const key of edge) {
        const [x, z] = key.split(",").map(Number);

        if (ruined && random() < 0.48) continue;

        addBlock(
          "stone",
          x, height + 0.5, z,
          0.95, 0.95, 0.95
        );
      }

      // Башенные окна (на лицевой стороне башни).
      const faceZ = cz + half + 0.5;
      for (const x of [cx - 1, cx, cx + 1]) {
        for (const y of [2.2, 5.2]) {
          if (x > cx - half - 0.5 && x < cx + half + 0.5) {
            addWindow(x, y, faceZ);
          }
        }
      }
    }

    addTower(-11, 1, 2, 11, false);
    addTower(10, -5, 2, 12, false);
    addTower(-10, -7, 1.5, 7, true);
    addTower(-11, 8, 1.5, 4, true);
    addTower(11, 8, 1.5, 5, true);

    function wallX(z0, z1, x, height = 4, ruined = false) {
      for (let z = z0; z <= z1; z++) {
        for (let yy = 0; yy < height; yy++) {
          if (ruined && yy >= height - 1 && random() < 0.34) {
            continue;
          }

          addBlock(
            "stone",
            x, yy + 0.5, z,
            1, 1, 1,
            random() < 0.05 ? randomRange(-0.035, 0.035) : 0
          );
        }
      }
    }

    function wallZ(x0, x1, z, height = 4, ruined = false) {
      for (let x = x0; x <= x1; x++) {
        for (let yy = 0; yy < height; yy++) {
          if (ruined && yy >= height - 1 && random() < 0.34) {
            continue;
          }

          addBlock(
            "stone",
            x, yy + 0.5, z,
            1, 1, 1,
            random() < 0.05 ? randomRange(-0.035, 0.035) : 0
          );
        }
      }
    }

    // Остатки периметра.
    wallX(-13, -5, 6.5, 5, true);
    wallX(1, 13, 6.5, 5, true);
    wallX(-5, 7.5, 5.5, 5, true);
    wallX(-7, 6.5, -6.5, 4, true);
    wallZ(-13, 13, -6.5, 4, true);
    wallZ(-13, -9, -6.5, 4, true);
    wallZ(7, 13, -6.5, 4, true);

    // Мерлоны на разрушенных стенах.
    for (let x = -13; x <= 13; x++) {
      if (x < -5 || x > 1) {
        if (random() < 0.24) continue;
        addBlock("stone", x, 5.5, 6.5, 0.9, 0.9, 0.9);
      }
    }

    for (let z = -5; z <= 7.5; z++) {
      if (z < -5 || z > 1) {
        if (random() < 0.24) continue;
        addBlock("stone", 5.5, 5.5, z, 0.9, 0.9, 0.9);
      }
    }

    // Арка и вход.
    for (let x = -4; x <= 0; x++) {
      for (let y = 0; y <= 3; y++) {
        addBlock("window", x, y + 0.5, 6.62, 0.72, 1.1, 0.15);
      }
    }

    for (let x = -4.4; x <= 0.4; x += 0.8) {
      addBlock("stone", x, 2.5, 6.72, 0.52, 5.0, 0.55);
    }

    for (let i = 0; i < 9; i++) {
      const angle = Math.PI * i / 9;
      const x = Math.cos(angle) * 2.2;
      const y = 3.5 + Math.sin(angle) * 2.2;
      addBlock("stone", x, y, 6.74, 0.55, 0.72, 0.55);
    }

    solidBlock(M.wood, -2, 1.2, 6.76, 2.15, 2.5, 0.2);
    addBlock("iron", -2, 1.2, 6.91, 1.65, 0.14, 0.08);
    addBlock("iron", -2, 1.2, 6.91, 0.14, 2.25, 0.08);

    // -------------------------------------------------------------------------
    // Дорога, руины, деревья, трава
    // -------------------------------------------------------------------------

    for (let i = 0; i < 25; i++) {
      const z = 6.9 + i * 0.9;
      const x = -2 + Math.sin(i * 0.8) * 0.8;

      addBlock(
        "rubble",
        x, 0.08, z,
        randomRange(0.8, 1.35),
        randomRange(0.16, 0.34),
        randomRange(0.8, 1.4),
        randomRange(-0.12, 0.12)
      );
    }

    for (let i = 0; i < 90; i++) {
      const x = randomRange(-18, 18);
      const z = randomRange(-14, 16);

      if (Math.hypot(x + 1, z) < 13) continue;

      addBlock(
        "rubble",
        x, randomRange(-0.1, 0.35), z,
        randomRange(0.45, 1.5),
        randomRange(0.25, 0.85),
        randomRange(0.45, 1.5),
        randomRange(-0.2, 0.2)
      );
    }

    // FIX #2: сбрасываем ВСЕ накопленные воксели в InstancedMesh,
    // иначе замок/стены/окна/руины вообще не рисуются.
    for (const [material, blocks] of blocksByMaterial.entries()) {
      makeInstanced(blocks, material);
    }
    blocksByMaterial.clear();

    const treeData = [];

    for (let i = 0; i < 34; i++) {
      const x = randomRange(-36, 36);
      const z = randomRange(-28, 31);

      if (Math.hypot(x + 1, z) < 14) continue;
      if (Math.abs(x + 2) < 1.8 && z > 6) continue;

      treeData.push({
        x,
        z,
        scale: randomRange(0.75, 1.45)
      });
    }

    const treeTrunks = [];
    const treeCanopies = [];

    for (const tree of treeData) {
      treeTrunks.push({
        x: tree.x,
        y: 1.1 * tree.scale,
        z: tree.z,
        sx: 0.45 * tree.scale,
        sy: 2.2 * tree.scale,
        sz: 0.45 * tree.scale
      });

      for (let i = 0; i < 4; i++) {
        treeCanopies.push({
          x: tree.x + randomRange(-0.7, 0.7) * tree.scale,
          y: (2.35 + i * 0.75) * tree.scale,
          z: tree.z + randomRange(-0.7, 0.7) * tree.scale,
          sx: randomRange(1.8, 3.4) * tree.scale,
          sy: randomRange(1.2, 2.3) * tree.scale,
          sz: randomRange(1.8, 3.4) * tree.scale,
          color: randomRange(0x26352d, 0x344237)
        });
      }
    }

    makeInstanced(treeTrunks, M.wood);
    makeInstanced(treeCanopies, M.leaf);

    const grassData = [];

    for (let i = 0; i < 1000; i++) {
      const x = randomRange(-42, 42);
      const z = randomRange(-40, 38);

      if (Math.hypot(x + 1, z) < 12) continue;
      if (Math.abs(x + 2) < 1.8 && z > 6) continue;

      grassData.push({
        x,
        y: randomRange(0.05, 0.28),
        z,
        sx: randomRange(0.05, 0.13),
        sy: randomRange(0.35, 0.95),
        sz: randomRange(0.05, 0.13),
        rotation: randomRange(-0.18, 0.18),
        color: randomRange(0x344136, 0x65705a)
      });
    }

    makeInstanced(grassData, M.grass);

    // Низкие холмы.
    for (let i = 0; i < 24; i++) {
      const side = i % 2 === 0 ? -1 : 1;
      const x = side * randomRange(29, 45);
      const z = randomRange(-38, 36);

      solidBlock(
        M.hill,
        x, -0.35, z,
        randomRange(5, 12),
        randomRange(1.2, 3.2),
        randomRange(5, 12)
      );
    }

    // -------------------------------------------------------------------------
    // Воксельные грозовые облака
    // -------------------------------------------------------------------------

    const cloudMaterials = [
      new THREE.MeshStandardMaterial({ color: 0x111c26, roughness: 1, flatShading: true }),
      new THREE.MeshStandardMaterial({ color: 0x1c2933, roughness: 1, flatShading: true }),
      new THREE.MeshStandardMaterial({ color: 0x29363e, roughness: 1, flatShading: true })
    ];

    const clouds = [];

    function addCloud(x, y, z, scale = 1) {
      const group = new THREE.Group();
      group.position.set(x, y, z);
      group.scale.setScalar(scale);
      group.userData.speed = randomRange(-0.12, 0.12);
      group.userData.drift = randomRange(-0.03, 0.03);

      for (let i = 0; i < 13; i++) {
        const cloud = new THREE.Mesh(
          new THREE.BoxGeometry(1, 1, 1),
          cloudMaterials[Math.floor(random() * cloudMaterials.length)]
        );

        cloud.position.set(
          randomRange(-3.2, 3.2),
          randomRange(-1.5, 1.5),
          randomRange(-2.2, 2.2)
        );

        cloud.scale.set(
          randomRange(2.2, 5.5),
          randomRange(1.2, 3.6),
          randomRange(2.0, 5.0)
        );

        group.add(cloud);
      }

      scene.add(group);
      clouds.push(group);
    }

    addCloud(-34, 22, -38, 1.35);
    addCloud(24, 25, -48, 1.6);
    addCloud(-47, 28, -15, 1.1);
    addCloud(43, 20, -20, 1.25);
    addCloud(-18, 30, -63, 1.4);
    addCloud(5, 27, -72, 1.55);
    addCloud(-5, 19, -10, 0.8);

    // Блок-луна на фоне бури.
    solidBlock(M.moon, -30, 27, -70, 4.2, 2.4, 1.2);

    // -------------------------------------------------------------------------
    // Дождь
    // -------------------------------------------------------------------------

    const rainCount = 950;
    const rainPositions = new Float32Array(rainCount * 3);
    const rainVelocities = new Float32Array(rainCount * 3);

    for (let i = 0; i < rainCount; i++) {
      rainPositions[i * 3] = randomRange(-43, 43);
      rainPositions[i * 3 + 1] = randomRange(2, 38);
      rainPositions[i * 3 + 2] = randomRange(-45, 40);

      rainVelocities[i * 3] = randomRange(-0.55, 0.55);
      rainVelocities[i * 3 + 1] = randomRange(5.5, 11.5);
      rainVelocities[i * 3 + 2] = randomRange(-1.1, 1.1);
    }

    const rainGeometry = new THREE.BufferGeometry();
    rainGeometry.setAttribute(
      "position",
      new THREE.BufferAttribute(rainPositions, 3)
    );

    const rain = new THREE.Points(
      rainGeometry,
      new THREE.PointsMaterial({
        color: 0xa4c1cc,
        size: 0.12,
        transparent: true,
        opacity: 0.68,
        depthWrite: false,
        sizeAttenuation: true
      })
    );

    scene.add(rain);

    // -------------------------------------------------------------------------
    // Молния: цепочка из светящихся вокселей
    // -------------------------------------------------------------------------

    const lightningBaseMaterial = new THREE.MeshBasicMaterial({
      color: 0xc7edff,
      transparent: true,
      opacity: 0.95,
      depthWrite: false
    });

    const lightningPath = [new THREE.Vector3(19, 17, 16)];
    let lightningPointer = lightningPath[0].clone();

    for (let i = 0; i < 10; i++) {
      const direction = new THREE.Vector3(
        randomRange(-1, 1),
        randomRange(-0.2, 0.2),
        randomRange(-1, 1)
      ).normalize();

      lightningPointer.addScaledVector(direction, randomRange(2.5, 4.8));
      lightningPath.push(lightningPointer.clone());

      if (i % 3 === 0) {
        const branchStart = lightningPointer.clone();

        for (let k = 1; k <= 3; k++) {
          const branchDirection = new THREE.Vector3(
            randomRange(-1, 1),
            randomRange(-0.18, 0.18),
            randomRange(-1, 1)
          ).normalize();

          branchStart.addScaledVector(
            branchDirection,
            randomRange(1.4, 2.7)
          );

          lightningPath.push(branchStart.clone());
        }
      }
    }

    // FIX #3: каждому сегменту молнии — свой клон материала,
    // иначе opacity перезаписывается и вся цепочка мигает одинаково.
    const lightningMeshes = lightningPath.map((position) => {
      const mesh = new THREE.Mesh(
        new THREE.BoxGeometry(0.42, 0.42, 0.42),
        lightningBaseMaterial.clone()
      );

      mesh.position.copy(position);
      mesh.material.opacity = 0;
      mesh.visible = false;
      scene.add(mesh);
      return mesh;
    });

    let lightningTime = 100; // "погашена"
    const stormLight = new THREE.PointLight(0x72d9ff, 0, 30, 2);
    stormLight.position.set(19, 17, 16);
    scene.add(stormLight);

    function triggerLightning() {
      lightningTime = 0;
      stormLight.intensity = 28;
      stormLight.color.setHex(0x83dcff);
      for (const m of lightningMeshes) m.visible = true;
    }

    // FIX #3b: автотриггер молнии — иначе triggerLightning() никто не звал.
    let nextLightning = 3 + Math.random() * 5;

    // -------------------------------------------------------------------------
    // Камера: простая орбитальная модель
    // -------------------------------------------------------------------------

    const view = {
      target: new THREE.Vector3(-1, 4, 0),
      radius: 38,
      theta: 0.58,
      phi: 1.18
    };

    function updateCamera() {
      const sinPhi = Math.sin(view.phi);

      camera.position.set(
        view.target.x + view.radius * sinPhi * Math.sin(view.theta),
        view.target.y + view.radius * Math.cos(view.phi),
        view.target.z + view.radius * sinPhi * Math.cos(view.theta)
      );

      camera.lookAt(view.target);
    }

    const pointers = new Map();
    let lastPinchDistance = 0;

    function getPinchDistance() {
      const values = [...pointers.values()];
      if (values.length < 2) return 0;

      return Math.hypot(
        values[0].x - values[1].x,
        values[0].y - values[1].y
      );
    }

    renderer.domElement.addEventListener("pointerdown", (event) => {
      renderer.domElement.setPointerCapture(event.pointerId);
      pointers.set(event.pointerId, {
        x: event.clientX,
        y: event.clientY
      });

      if (pointers.size === 2) {
        lastPinchDistance = getPinchDistance();
      }
    });

    renderer.domElement.addEventListener("pointermove", (event) => {
      const pointer = pointers.get(event.pointerId);
      if (!pointer) return;

      const dx = event.clientX - pointer.x;
      const dy = event.clientY - pointer.y;

      pointer.x = event.clientX;
      pointer.y = event.clientY;

      if (pointers.size === 1) {
        view.theta -= dx * 0.006;
        view.phi = clamp(view.phi - dy * 0.005, 0.22, 1.48);
      } else if (pointers.size === 2) {
        const distance = getPinchDistance();

        if (lastPinchDistance > 0 && distance > 0) {
          view.radius = clamp(
            view.radius * lastPinchDistance / distance,
            20,
            72
          );
        }

        lastPinchDistance = distance;
      }
    });

    function releasePointer(event) {
      pointers.delete(event.pointerId);
      if (pointers.size < 2) lastPinchDistance = 0;
    }

    renderer.domElement.addEventListener("pointerup", releasePointer);
    renderer.domElement.addEventListener("pointercancel", releasePointer);

    renderer.domElement.addEventListener(
      "wheel",
      (event) => {
        event.preventDefault();
        view.radius = clamp(
          view.radius * Math.exp(event.deltaY * 0.001),
          20,
          72
        );
      },
      { passive: false }
    );

    function resetView() {
      view.target.set(-1, 4, 0);
      view.radius = 38;
      view.theta = 0.58;
      view.phi = 1.18;
      updateCamera();
    }

    document.getElementById("reset").addEventListener("click", resetView);

    window.addEventListener("keydown", (event) => {
      if (event.key.toLowerCase() === "r") resetView();
    });

    window.addEventListener("resize", () => {
      camera.aspect = window.innerWidth / window.innerHeight;
      camera.updateProjectionMatrix();
      renderer.setSize(window.innerWidth, window.innerHeight);
      renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.75));
    });

    // -------------------------------------------------------------------------
    // Анимация
    // -------------------------------------------------------------------------

    function animate() {
      const dt = Math.min(clock.getDelta(), 0.05);

      updateCamera();

      // Облака.
      for (const cloud of clouds) {
        cloud.position.x += cloud.userData.speed * dt;
        cloud.position.y += cloud.userData.drift * dt;

        if (cloud.position.x > 68) cloud.position.x = -68;
        if (cloud.position.y > 37) cloud.position.y = 22;
      }

      // Дождь.
      for (let i = 0; i < rainCount; i++) {
        const index = i * 3;

        rainPositions[index] += rainVelocities[index] * dt;
        rainPositions[index + 1] -= rainVelocities[index + 1] * dt;
        rainPositions[index + 2] += rainVelocities[index + 2] * dt;

        if (rainPositions[index + 1] < 0) {
          rainPositions[index] = randomRange(-43, 43);
          rainPositions[index + 1] = randomRange(35, 42);
          rainPositions[index + 2] = randomRange(-45, 40);
        }
      }

      rainGeometry.attributes.position.needsUpdate = true;

      // Автотриггер молнии.
      nextLightning -= dt;
      if (nextLightning <= 0) {
        triggerLightning();
        nextLightning = 5 + Math.random() * 8;
      }

      // Молния.
      lightningTime += dt * 1.65;
      const lightningLife = clamp(lightningTime / 4.6, 0, 1);

      lightningMeshes.forEach((mesh, index) => {
        const t = lightningLife * (index + 1) / lightningMeshes.length;
        const visibility = 1 - t;

        mesh.position.copy(lightningPath[index]);
        mesh.scale.setScalar(0.35 + t * 2.8);
        mesh.material.opacity = Math.max(0, Math.sin(t * Math.PI) * 0.9 * visibility);
        mesh.visible = mesh.material.opacity > 0.01;
      });

      if (lightningLife >= 1) {
        for (const m of lightningMeshes) m.visible = false;
      }

      stormLight.intensity = Math.max(0, stormLight.intensity - dt * 5.5);
      stormLight.position.y += dt * 0.35;

      gateLight.intensity = 12 + Math.sin(clock.elapsedTime * 2.1) * 1.4;

      renderer.render(scene, camera);
    }

    updateCamera();
    renderer.setAnimationLoop(animate);

    requestAnimationFrame(() => {
      loading.classList.add("hidden");
      setTimeout(() => loading.remove(), 600);
    });
  </script>
</body>
</html>
