import {existsSync} from 'fs';
import {Config} from '@remotion/cli/config';

Config.setVideoImageFormat('jpeg');
Config.setJpegQuality(92);
Config.setOverwriteOutput(true);
// three.js : rendu WebGL par le GPU (recommandé par Remotion pour les scènes 3D)
Config.setChromiumOpenGlRenderer('angle');

// Edge déjà installé : évite le téléchargement (113 Mo, très lent ici) de Chrome Headless Shell
const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
if (existsSync(EDGE)) {
	Config.setBrowserExecutable(EDGE);
	Config.setChromeMode('chrome-for-testing');
}
