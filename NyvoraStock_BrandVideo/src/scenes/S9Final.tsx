import React from 'react';
import {AbsoluteFill, random} from 'remotion';
import {ThreeCanvas} from '@remotion/three';
import {useScene} from '../timeline';
import {Backdrop} from '../components/Backdrop';
import {RiseText, Shine, TrackIn} from '../components/Kinetic';
import {CameraRig, Logo3D} from '../components/Logo';
import {assemble} from './S2Logo';
import {C, FONT, GRADIENT} from '../theme';
import {easeInOut, easeOut, H, lerp, pop, range, W} from '../lib/anim';

const Converge: React.FC<{frame: number}> = ({frame}) => (
	<>
		{new Array(46).fill(0).map((_, i) => {
			const a = random(`f${i}`) * Math.PI * 2;
			const d0 = 700 + random(`fd${i}`) * 700;
			const delay = random(`ft${i}`) * 14;
			const k = easeInOut(range(frame, -10 + delay, 26 + delay));
			const dist = lerp(d0, 0, k);
			const sz = 3 + random(`fs${i}`) * 5;
			return (
				<div
					key={i}
					style={{
						position: 'absolute',
						left: W / 2 + Math.cos(a + k * 1.2) * dist,
						top: 380 + Math.sin(a + k * 1.2) * dist * 0.75,
						width: sz,
						height: sz,
						borderRadius: '50%',
						background: i % 3 ? '#CFE6FF' : C.tealLight,
						boxShadow: `0 0 ${sz * 4}px ${C.blue400}`,
						opacity: (1 - range(k, 0.85, 1)) * range(frame, -10 + delay, -2 + delay),
					}}
				/>
			);
		})}
	</>
);

export const S9Final: React.FC = () => {
	const {frame, cue, wordsFrom, s, duration} = useScene();
	const name = cue('c0');
	const words = wordsFrom('c1', 6);
	const tagline = [...s.tagline[0].split(' ').map((w) => ({w, g: false})), ...s.tagline[1].split(' ').map((w) => ({w, g: true}))];
	const camT = easeOut(range(frame, -10, 60));
	const flare = frame >= 18 ? Math.exp(-(frame - 18) / 12) : 0;
	const fadeOut = range(frame, duration - 16, duration);
	return (
		<AbsoluteFill>
			<Backdrop frame={frame + 2400} seed="s9" />
			<div
				style={{
					position: 'absolute',
					left: W / 2 - 650,
					top: 380 - 650,
					width: 1300,
					height: 1300,
					borderRadius: '50%',
					background: 'radial-gradient(circle, rgba(63,148,217,.7) 0%, rgba(39,119,196,.28) 30%, transparent 62%)',
					opacity: 0.6 + 0.5 * flare + 0.08 * Math.sin(frame / 12),
				}}
			/>
			<Converge frame={frame} />
			<ThreeCanvas width={W} height={H} style={{position: 'absolute', inset: 0}} camera={{fov: 30, position: [0, 0, 7]}}>
				<CameraRig pos={[lerp(-3.6, 0, camT), lerp(-1.2, 0.05, camT), lerp(8, 6.8, camT) - 0.4 * easeInOut(range(frame, 60, duration))]} fov={30} />
				<Logo3D
					parts={assemble(frame, -10, 95)}
					position={[0, 0.52, 0]}
					scale={0.58}
					rotation={[0.04 * Math.sin(frame / 30), lerp(-Math.PI * 0.9, 0, easeOut(range(frame, -10, 40))) + 0.08 * Math.sin(frame / 32), 0]}
					sweepX={lerp(-5, 5, easeInOut(range(frame, cue('c2') + 6, cue('c2') + 50)))}
					emissive={0.1 + 0.45 * flare}
				/>
			</ThreeCanvas>
			<AbsoluteFill style={{alignItems: 'center', top: 560, flexDirection: 'column'}}>
				<div style={{position: 'relative'}}>
					<RiseText frame={frame} at={name - 4} parts={[{text: 'Nyvora'}, {text: 'Stock', color: C.blue400}]} size={140} weight={800} stagger={1.3} />
					<Shine frame={frame} at={cue('c2') + 10} dur={34} style={{fontFamily: FONT, fontSize: 140, fontWeight: 800, letterSpacing: '-0.02em', lineHeight: 1.05, padding: '8px 0 20px'}}>
						NyvoraStock
					</Shine>
				</div>
				<TrackIn frame={frame} at={name + 12} text={s.smart} size={30} />
				<div style={{display: 'flex', gap: 16, marginTop: 44, fontFamily: FONT, fontSize: 54, fontWeight: 800, letterSpacing: '-0.015em'}}>
					{tagline.map((t, i) => {
						const p = pop(frame, (words[i] ?? cue('c1') + i * 6) - 2, {damping: 14, stiffness: 190});
						return (
							<span
								key={i}
								style={{
									display: 'inline-block',
									color: '#fff',
									opacity: Math.min(1, p * 1.8),
									transform: `translateY(${(1 - Math.min(p, 1)) * 36}px) scale(${lerp(1.35, 1, Math.min(p, 1))})`,
									filter: p < 0.9 ? `blur(${(1 - Math.min(p, 1)) * 10}px)` : undefined,
									...(t.g ? {backgroundImage: GRADIENT, WebkitBackgroundClip: 'text', backgroundClip: 'text', color: 'transparent'} : {}),
								}}
							>
								{t.w}
							</span>
						);
					})}
				</div>
			</AbsoluteFill>
			<AbsoluteFill style={{background: '#02060E', opacity: fadeOut}} />
		</AbsoluteFill>
	);
};
