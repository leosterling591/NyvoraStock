import React from 'react';
import {AbsoluteFill} from 'remotion';
import {useScene} from '../timeline';
import {Backdrop} from '../components/Backdrop';
import {Dashboard, tilt} from '../components/Dashboard';
import {Chip, RiseText, SlamWords} from '../components/Kinetic';
import {I} from '../components/Icons';
import {C, FONT} from '../theme';
import {drift, range} from '../lib/anim';

const Float3D: React.FC<{frame: number; x: number; y: number; z: number; children: React.ReactNode}> = ({frame, x, y, z, children}) => (
	<div
		style={{
			position: 'absolute',
			left: x,
			top: y,
			transform: `translateZ(${z}px) translateY(${Math.sin(frame / 18 + x) * 8}px)`,
			transformStyle: 'preserve-3d',
		}}
	>
		{children}
	</div>
);

export const S3TempsReel: React.FC = () => {
	const {frame, cue, s, lang, duration} = useScene();
	const [c1, c2, c3, c4, c5, c6] = ['c1', 'c2', 'c3', 'c4', 'c5', 'c6'].map(cue);
	const t = tilt(frame, duration);
	const d = drift(frame, 's3', 0.7);
	const pulse = 0.5 + 0.5 * Math.sin(frame / 4);
	return (
		<AbsoluteFill>
			<Backdrop frame={frame + 600} seed="s3" />
			<div style={{position: 'absolute', left: 110, top: 290, width: 560}}>
				<div
					style={{
						display: 'inline-flex',
						alignItems: 'center',
						gap: 12,
						padding: '8px 18px',
						borderRadius: 999,
						background: 'rgba(229,72,77,.14)',
						border: `2px solid ${C.red}`,
						color: '#fff',
						fontFamily: FONT,
						fontWeight: 800,
						fontSize: 22,
						letterSpacing: '0.18em',
						marginBottom: 26,
						opacity: range(frame, c1 - 8, c1),
					}}
				>
					<i style={{width: 14, height: 14, borderRadius: '50%', background: C.red, boxShadow: `0 0 ${8 + pulse * 14}px ${C.red}`}} />
					{lang === 'fr' ? 'EN DIRECT' : 'LIVE'}
				</div>
				<SlamWords frame={frame} at={c1} text={s.realtime[0]} size={132} align="flex-start" />
				<SlamWords frame={frame} at={c1 + 5} text={s.realtime[1]} size={132} align="flex-start" gradient />
				<div style={{marginTop: 34, display: 'flex', alignItems: 'center', gap: 14, opacity: range(frame, c6 - 4, c6 + 4)}}>
					<I.check size={38} color={C.tealLight} stroke={3} />
					<RiseText frame={frame} at={c6 - 2} parts={[{text: s.oneplace, color: '#DCEBFA'}]} size={40} weight={700} stagger={0.6} />
				</div>
			</div>
			<div style={{position: 'absolute', left: 660, top: 190, width: 1180, height: 700, perspective: 2000}}>
				<div
					style={{
						width: '100%',
						height: '100%',
						transformStyle: 'preserve-3d',
						transform: `translate(${d.x}px, ${d.y}px) translateZ(${t.z}px) rotateX(${t.rx}deg) rotateY(${t.ry}deg)`,
					}}
				>
					<Dashboard frame={frame} s={s} lang={lang} inAt={c2} outAt={c3} activeNav={frame >= c3 ? 3 : frame >= c2 ? 2 : 0} />
					<Float3D frame={frame} x={820} y={330} z={190}>
						<Chip frame={frame} at={c2} label={s.dash.chipIn} color={C.green} size={30} icon={<I.plus size={28} color={C.green} stroke={3} />} />
					</Float3D>
					<Float3D frame={frame} x={860} y={450} z={230}>
						<Chip frame={frame} at={c3} label={s.dash.chipOut} color={C.red} size={30} icon={<I.minus size={28} color={C.red} stroke={3} />} />
					</Float3D>
					<Float3D frame={frame} x={900} y={-34} z={260}>
						<Chip frame={frame} at={c4} label={s.dash.chipCat} color={C.purple} size={30} icon={<I.tag size={26} color="#B79BFF" />} />
					</Float3D>
					<Float3D frame={frame} x={330} y={630} z={280}>
						<Chip frame={frame} at={c5} label={s.dash.chipSup} color={C.tealLight} size={30} icon={<I.truck size={28} color={C.tealLight} />} />
					</Float3D>
				</div>
			</div>
		</AbsoluteFill>
	);
};
