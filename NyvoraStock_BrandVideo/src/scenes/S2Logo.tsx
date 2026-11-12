import React from 'react';
import {AbsoluteFill, random} from 'remotion';
import {ThreeCanvas} from '@remotion/three';
import {useScene} from '../timeline';
import {Backdrop} from '../components/Backdrop';
import {Chip, RiseText, Shine, TrackIn} from '../components/Kinetic';
import {CameraRig, ChevronPose, Logo3D, V3} from '../components/Logo';
import {I} from '../components/Icons';
import {C, FONT} from '../theme';
import {easeInOut, easeOut, H, lerp, pop, range, W} from '../lib/anim';

const FROM: {pos: V3; rot: V3}[] = [
	{pos: [0.4, 3.4, -6], rot: [-1.3, 0.7, 0.4]},
	{pos: [-5.2, -0.4, -3], rot: [0.5, -1.7, -0.5]},
	{pos: [3.6, -3.8, -5], rot: [1.2, 0.7, -0.8]},
];

export const assemble = (frame: number, start: number, stiffness = 110): ChevronPose[] =>
	FROM.map((f, i) => {
		const p = pop(frame, start + i * 4, {damping: 15, stiffness, mass: 1});
		return {
			pos: [lerp(f.pos[0], 0, p), lerp(f.pos[1], 0, p), lerp(f.pos[2], 0, p)],
			rot: [lerp(f.rot[0], 0, p), lerp(f.rot[1], 0, p), lerp(f.rot[2], 0, p)],
		};
	});

export const Burst: React.FC<{frame: number; at: number; x: number; y: number; count?: number; seed: string}> = ({
	frame,
	at,
	x,
	y,
	count = 28,
	seed,
}) => {
	if (frame < at) return null;
	const t = frame - at;
	return (
		<>
			{[0, 7].map((d) => {
				const k = range(t, d, d + 34);
				return (
					<div
						key={d}
						style={{
							position: 'absolute',
							left: x,
							top: y,
							width: 10,
							height: 10,
							borderRadius: '50%',
							border: `${lerp(6, 1, k)}px solid ${d ? C.blue400 : C.tealLight}`,
							transform: `translate(-50%, -50%) scale(${lerp(10, 150, easeOut(k))})`,
							opacity: (1 - k) * (t >= d ? 1 : 0),
							boxShadow: `0 0 12px ${C.tealLight}`,
						}}
					/>
				);
			})}
			{new Array(count).fill(0).map((_, i) => {
				const a = random(`${seed}a${i}`) * Math.PI * 2;
				const dist = 260 + random(`${seed}d${i}`) * 520;
				const k = easeOut(range(t, 0, 40));
				const sz = 3 + random(`${seed}s${i}`) * 6;
				return (
					<div
						key={i}
						style={{
							position: 'absolute',
							left: x + Math.cos(a) * dist * k,
							top: y + Math.sin(a) * dist * k,
							width: sz,
							height: sz,
							borderRadius: '50%',
							background: i % 3 ? '#CFE6FF' : C.tealLight,
							boxShadow: `0 0 ${sz * 3}px ${C.blue400}`,
							opacity: 1 - range(t, 18, 46),
						}}
					/>
				);
			})}
		</>
	);
};

export const S2Logo: React.FC = () => {
	const {frame, cue, s} = useScene();
	const name = cue('c0');
	const pillars = [cue('c1'), cue('c2'), cue('c3')];
	const lock = 14;
	const camT = easeOut(range(frame, -10, 75));
	const lift = easeInOut(range(frame, name - 14, name + 16));
	const glow = 0.55 + 0.6 * (frame >= lock ? Math.exp(-(frame - lock) / 12) : 0);
	const icons = [I.sparkle, I.check, I.bolt];
	const colors = [C.blue400, C.tealLight, C.amber];
	return (
		<AbsoluteFill>
			<Backdrop frame={frame + 300} seed="s2" />
			<div
				style={{
					position: 'absolute',
					left: W / 2 - 700,
					top: lerp(540, 372, lift) - 700,
					width: 1400,
					height: 1400,
					borderRadius: '50%',
					background: `radial-gradient(circle, rgba(63,148,217,.75) 0%, rgba(39,119,196,.32) 28%, transparent 62%)`,
					opacity: glow,
				}}
			/>
			<Burst frame={frame} at={lock} x={W / 2} y={540} seed="s2b" />
			<ThreeCanvas width={W} height={H} style={{position: 'absolute', inset: 0}} camera={{fov: 30, position: [0, 0, 7]}}>
				<CameraRig pos={[lerp(3.4, 0, camT), lerp(1.5, 0.05, camT), lerp(8.4, 6.6, camT) - 0.35 * range(frame, 75, 190)]} fov={30} />
				<Logo3D
					parts={assemble(frame, -9)}
					position={[0, lerp(0, 0.55, lift), 0]}
					scale={lerp(1, 0.55, lift)}
					rotation={[0.05 * Math.sin(frame / 30), lerp(0.75, 0, easeOut(range(frame, -10, 60))) + 0.1 * Math.sin(frame / 28), 0]}
					sweepX={lerp(-5, 5, easeInOut(range(frame, 16, 70)))}
					emissive={0.12 + 0.5 * (frame >= lock ? Math.exp(-(frame - lock) / 8) : 0)}
				/>
			</ThreeCanvas>
			<AbsoluteFill style={{alignItems: 'center', top: 548, flexDirection: 'column'}}>
				<div style={{position: 'relative'}}>
					<RiseText
						frame={frame}
						at={name - 4}
						parts={[{text: 'Nyvora'}, {text: 'Stock', color: C.blue400}]}
						size={150}
						weight={800}
						stagger={1.4}
					/>
					<Shine frame={frame} at={name + 30} dur={36} style={{fontFamily: FONT, fontSize: 150, fontWeight: 800, letterSpacing: '-0.02em', lineHeight: 1.05, padding: '9px 0 21px'}}>
						NyvoraStock
					</Shine>
				</div>
				<TrackIn frame={frame} at={name + 14} text={s.smart} size={34} weight={700} style={{marginTop: -6}} />
				<div style={{display: 'flex', gap: 30, marginTop: 52}}>
					{s.pillars.map((label, i) => {
						const Icon = icons[i];
						return <Chip key={label} frame={frame} at={pillars[i] - 2} label={label} color={colors[i]} size={32} icon={<Icon size={30} color={colors[i]} />} />;
					})}
				</div>
			</AbsoluteFill>
		</AbsoluteFill>
	);
};
