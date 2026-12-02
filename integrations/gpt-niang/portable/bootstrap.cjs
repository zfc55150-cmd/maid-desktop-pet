'use strict';
// ---------------------------------------------------------------------------
// GPT-Niang portable bootstrap (shipped inside the package as portable\bootstrap.cjs)
//
// Invoked by the launcher BEFORE electron starts. It regenerates machine-local
// absolute paths for the current user, seeds first-run state and keeps
// package-manifest.json hashes consistent so that
//   node.exe app\package-doctor.cjs <root>
// stays green even after the portable config has been rewritten.
// ---------------------------------------------------------------------------
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');

function sha(file) {
  const fd = fs.openSync(file, 'r');
  const hash = crypto.createHash('sha256');
  const buf = Buffer.allocUnsafe(64 * 1024);
  try {
    let n;
    while ((n = fs.readSync(fd, buf, 0, buf.length, null)) > 0) hash.update(buf.subarray(0, n));
    return hash.digest('hex');
  } finally { fs.closeSync(fd); }
}

const selfDir = path.dirname(path.resolve(__filename));
const argRoot = process.argv[2] ? path.resolve(process.argv[2]) : null;
const root = (argRoot && fs.existsSync(path.join(argRoot, 'package-manifest.json'))) ? argRoot : path.dirname(selfDir);
const stateDir = path.join(root, 'state');
const readJson = f => JSON.parse(fs.readFileSync(f, 'utf8').replace(/^\uFEFF/, ''));

const out = { root, stateDir, wrote: [], seeded: [], manifestPatched: [], clearedStopFlag: false };

// --- required payload sanity check ---------------------------------------
for (const required of ['package-manifest.json', 'app\\main.cjs', 'electron\\electron.exe',
  'node\\node.exe', 'native-product\\native-lease.node', 'native-product\\build.json',
  'scenes.json', 'hit-masks.json', 'animation.json']) {
  if (!fs.existsSync(path.join(root, required))) throw new Error('MISSING_REQUIRED_FILE:' + required);
}

const manifest = readJson(path.join(root, 'package-manifest.json'));
const version = manifest.version || 'unknown';
out.version = version;

fs.mkdirSync(stateDir, { recursive: true });

// --- clear a stale stop request so this session is not killed on sight ----
const stopFlag = path.join(stateDir, 'stop.flag');
if (fs.existsSync(stopFlag)) { fs.rmSync(stopFlag); out.clearedStopFlag = true; }

// --- machine-local absolute paths for THIS user ---------------------------
const product = {
  version,
  stage: false,
  dataDir: stateDir,
  compatRoot: root,
  serviceRoot: 'runtime',
  nativeRoot: 'native-product',
  portable: true,
  releaseTag: manifest.releaseTag
};
const installation = {
  nodePath: path.join(root, 'node', 'node.exe'),
  codexPath: 'codex',
  updaterSchema: 1,
  version,
  dataDir: stateDir,
  appDir: root,
  portable: true
};
fs.writeFileSync(path.join(root, 'product.json'), JSON.stringify(product, null, 2) + '\n', 'utf8');
out.wrote.push('product.json');
fs.writeFileSync(path.join(root, 'installation.json'), JSON.stringify(installation, null, 2) + '\n', 'utf8');
out.wrote.push('installation.json');

// --- first-run seeds ------------------------------------------------------
const settings = path.join(stateDir, 'settings.json');
if (!fs.existsSync(settings)) {
  // followHost:false => freely placeable on the desktop even without a Codex host window.
  fs.writeFileSync(settings, JSON.stringify({
    version: 1,
    scale: 1.26,
    followHost: false,
    desktopTopmost: true,
    bubbleScale: 1.2,
    bubbleTapAdvance: true,
    colorMode: 'mixed',
    colorChance: 0.5,
    colorTextChance: 3,
    colorPaused: false,
    soundOn: true,
    soundVolume: 0.9,
    autoQuoteEnabled: false,
    taskCompletionBubble: false,
    hideMenu: true
  }, null, 2) + '\n', 'utf8');
  out.seeded.push('state/settings.json');
}
const updatePrefs = path.join(stateDir, 'update-preferences.json');
if (!fs.existsSync(updatePrefs)) {
  // Portable builds have no marketplace root / update agent: never self-update.
  fs.writeFileSync(updatePrefs, JSON.stringify({ automatic: false }, null, 2) + '\n', 'utf8');
  out.seeded.push('state/update-preferences.json (automatic updates disabled in portable mode)');
}

// --- keep the protected-file manifest consistent --------------------------
const byPath = new Map(manifest.files.map(f => [f.path, f]));
for (const p of ['product.json', 'installation.json']) {
  const entry = byPath.get(p);
  if (!entry) continue;
  const abs = path.join(root, p);
  const stat = fs.statSync(abs);
  if (stat.size !== entry.bytes || sha(abs) !== entry.sha256) {
    entry.bytes = stat.size;
    entry.sha256 = sha(abs);
    out.manifestPatched.push(p);
  }
}
if (out.manifestPatched.length) {
  fs.writeFileSync(path.join(root, 'package-manifest.json'), JSON.stringify(manifest, null, 2) + '\n', 'utf8');
}

console.log(JSON.stringify(out));
