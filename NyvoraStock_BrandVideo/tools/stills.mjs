// Aperçu en UNE seule image (planche 3 colonnes) : une vignette par scène, ou les images demandées.
// node tools/stills.mjs NyvoraStock-FR [images...]   -> out/apercu-NyvoraStock-FR.jpg
// REMOTION_BROWSER=<chemin de msedge.exe/chrome.exe> pour utiliser un navigateur déjà installé.
import {spawnSync} from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {bundle} from '@remotion/bundler';
import {openBrowser, renderStill, selectComposition} from '@remotion/renderer';

const [id, ...args] = process.argv.slice(2);
const lang = id.endsWith('EN') ? 'en' : 'fr';
const timeline = JSON.parse(fs.readFileSync(`src/data/timeline-${lang}.json`, 'utf8'));
const frames = args.length ? args.map(Number) : timeline.scenes.map((s) => s.from + Math.round(s.duration * 0.6));

const chromiumOptions = {gl: 'angle'};
const browserExecutable = process.env.REMOTION_BROWSER || null;
const chromeMode = browserExecutable ? 'chrome-for-testing' : 'headless-shell';
const serveUrl = await bundle({entryPoint: path.resolve('src/index.ts')});
const browser = await openBrowser('chrome', {chromiumOptions, browserExecutable, chromeMode});
const composition = await selectComposition({serveUrl, id, puppeteerInstance: browser, chromiumOptions});

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'nyvora-apercu-'));
for (const [i, f] of frames.entries()) {
	const output = path.join(tmp, `${String(i).padStart(2, '0')}.jpg`);
	await renderStill({composition, serveUrl, frame: f, output, imageFormat: 'jpeg', jpegQuality: 88, scale: 1 / 3, puppeteerInstance: browser, chromiumOptions});
}
await browser.close({silent: true});

const ffmpeg = spawnSync('.venv/Scripts/python.exe', ['-c', 'import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())'], {encoding: 'utf8'}).stdout.trim();
const rows = Math.ceil(frames.length / 3);
const sheet = path.resolve(`out/apercu-${id}.jpg`);
fs.mkdirSync(path.dirname(sheet), {recursive: true});
const res = spawnSync(ffmpeg, ['-y', '-v', 'error', '-i', path.join(tmp, '%02d.jpg'), '-vf', `tile=3x${rows}:padding=6:color=0x0B1B31`, '-frames:v', '1', '-q:v', '3', sheet], {encoding: 'utf8'});
fs.rmSync(tmp, {recursive: true, force: true});
if (res.status !== 0) throw new Error(res.stderr);
console.log(`${sheet} (images ${frames.join(', ')})`);
// le navigateur headless retenait parfois le processus ouvert après la fermeture
process.exit(0);
