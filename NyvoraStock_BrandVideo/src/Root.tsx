import React from 'react';
import {Composition} from 'remotion';
import {BrandVideo} from './BrandVideo';
import {TIMELINES} from './timeline';

export const RemotionRoot: React.FC = () => (
	<>
		{(['fr', 'en'] as const).map((lang) => (
			<Composition
				key={lang}
				id={`NyvoraStock-${lang.toUpperCase()}`}
				component={BrandVideo}
				durationInFrames={TIMELINES[lang].durationInFrames}
				fps={TIMELINES[lang].fps}
				width={1920}
				height={1080}
				defaultProps={{lang}}
			/>
		))}
	</>
);
