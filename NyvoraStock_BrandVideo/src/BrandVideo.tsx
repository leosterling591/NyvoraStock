import React from 'react';
import {AbsoluteFill, Html5Audio, Sequence, staticFile} from 'remotion';
import {C, FONT, Lang} from './theme';
import {SceneContext, TIMELINES} from './timeline';
import {ENTER, SceneShell} from './components/Shell';
import {S1Probleme} from './scenes/S1Probleme';
import {S2Logo} from './scenes/S2Logo';
import {S3TempsReel} from './scenes/S3TempsReel';
import {S4Alertes} from './scenes/S4Alertes';
import {S5Assistant} from './scenes/S5Assistant';
import {S6Documents} from './scenes/S6Documents';
import {S7Reseau} from './scenes/S7Reseau';
import {S8Securite} from './scenes/S8Securite';
import {S9Final} from './scenes/S9Final';

const SCENES: Record<string, React.FC> = {
	probleme: S1Probleme,
	logo: S2Logo,
	'temps-reel': S3TempsReel,
	alertes: S4Alertes,
	'assistant-ia': S5Assistant,
	documents: S6Documents,
	reseau: S7Reseau,
	securite: S8Securite,
	final: S9Final,
};

export const BrandVideo: React.FC<{lang: Lang}> = ({lang}) => {
	const tl = TIMELINES[lang];
	const T = tl.transitionFrames;
	const n = tl.scenes.length;
	return (
		<AbsoluteFill style={{background: C.navy950, fontFamily: FONT}}>
			{tl.scenes.map((sc, i) => {
				const pre = i === 0 ? 0 : T / 2;
				const post = i === n - 1 ? 0 : T / 2;
				const Scene = SCENES[sc.id];
				return (
					<Sequence key={sc.id} name={sc.id} from={sc.from - pre} durationInFrames={sc.duration + pre + post} premountFor={30}>
						<SceneContext.Provider value={{scene: sc, pre, lang, transition: T}}>
							<SceneShell enter={i > 0 ? ENTER[sc.id] : null} exit={i < n - 1 ? ENTER[tl.scenes[i + 1].id] : null}>
								<Scene />
							</SceneShell>
						</SceneContext.Provider>
					</Sequence>
				);
			})}
			<Html5Audio src={staticFile(`audio/mix-${lang}.wav`)} />
		</AbsoluteFill>
	);
};
