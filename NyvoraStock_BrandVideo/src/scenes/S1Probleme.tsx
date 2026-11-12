import React, {useMemo} from 'react';
import {AbsoluteFill, interpolateColors, random} from 'remotion';
import {ThreeCanvas} from '@remotion/three';
import * as THREE from 'three';
import {RoundedBoxGeometry} from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import {useScene} from '../timeline';
import {Backdrop} from '../components/Backdrop';
import {RiseText, SlamWords} from '../components/Kinetic';
import {CameraRig, V3} from '../components/Logo';
import {I} from '../components/Icons';
import {C} from '../theme';
import {easeInOut, H, lerp, pop, range, shake, W} from '../lib/anim';

const PROBLEM = ['#C23B34', '#D08A12', '#E5484D'];
const BRAND = ['#1D5FA3', '#2777C4', '#3F94D9', '#17B6A7', '#5B93DB'];

type Box = {p0: V3; r0: V3; w: V3; s: number; c0: string; c1: string; p1: V3};

const Boxes: React.FC<{frame: number; orderAt: number; hits: number[]; length: number}> = ({frame, orderAt, hits, length}) => {
	const geo = useMemo(() => new RoundedBoxGeometry(1, 1, 1, 4, 0.12), []);
	const boxes = useMemo<Box[]>(
		() =>
			Array.from({length: 42}, (_, i) => {
				const col = i % 7;
				const row = Math.floor(i / 7);
				const bad = random(`bad${i}`) < 0.35;
				return {
					p0: [(random(`x${i}`) - 0.5) * 20, (random(`y${i}`) - 0.5) * 11, -3 - random(`z${i}`) * 15],
					r0: [random(`rx${i}`) * 6, random(`ry${i}`) * 6, random(`rz${i}`) * 6],
					w: [(random(`wx${i}`) - 0.5) * 0.06, (random(`wy${i}`) - 0.5) * 0.06, (random(`wz${i}`) - 0.5) * 0.05],
					s: 0.5 + random(`s${i}`) * 0.8,
					c0: bad ? PROBLEM[i % 3] : BRAND[i % 5],
					c1: BRAND[(i * 3) % 5],
					p1: [(col - 3) * 1.45, -2.9, -4.5 - row * 1.45],
				};
			}),
		[],
	);
	const sh = hits.reduce(
		(acc, h) => {
			const s = shake(frame, h, 0.22, 8, `b${h}`);
			return {x: acc.x + s.x, y: acc.y + s.y, r: acc.r + s.r};
		},
		{x: 0, y: 0, r: 0},
	);
	const order = easeInOut(range(frame, orderAt, orderAt + 50));
	const alarm = hits.reduce((a, h) => a + (frame >= h ? 60 * Math.exp(-(frame - h) / 9) : 0), 10 * (1 - order));
	return (
		<>
			<CameraRig
				pos={[sh.x + Math.sin(frame / 60) * 0.5, lerp(0.3, 1.6, order) + sh.y, lerp(9.5, 7.6, easeInOut(range(frame, 0, length)))]}
				target={[0, lerp(0, -1.4, order), -7]}
				fov={50}
				roll={sh.r * 4 + Math.sin(frame / 80) * 0.04 * (1 - order)}
			/>
			<fog attach="fog" args={['#0B1B31', 8, 30]} />
			<ambientLight intensity={0.7} />
			<directionalLight position={[4, 7, 6]} intensity={2.6} />
			<directionalLight position={[-5, -2, 3]} intensity={0.8} color="#3F94D9" />
			<pointLight position={[-3, 1.5, 1]} intensity={alarm} color="#FF4D5E" distance={18} decay={1.4} />
			<pointLight position={[0, 2, -4]} intensity={40 * order} color="#3CD8C6" distance={18} decay={1.4} />
			{boxes.map((b, i) => {
				const o = easeInOut(range(frame, orderAt + i * 0.55, orderAt + i * 0.55 + 26));
				const fx = b.p0[0] + Math.sin(frame * 0.021 + i) * 0.35;
				const fy = b.p0[1] + Math.cos(frame * 0.017 + i * 1.7) * 0.3;
				const color = new THREE.Color(b.c0).lerp(new THREE.Color(b.c1), o);
				return (
					<mesh
						key={i}
						geometry={geo}
						position={[lerp(fx, b.p1[0], o), lerp(fy, b.p1[1], o), lerp(b.p0[2], b.p1[2], o)]}
						rotation={[
							lerp(b.r0[0] + b.w[0] * frame, 0, o),
							lerp(b.r0[1] + b.w[1] * frame, 0, o),
							lerp(b.r0[2] + b.w[2] * frame, 0, o),
						]}
						scale={lerp(b.s, 0.95, o)}
					>
						<meshStandardMaterial color={color} roughness={0.32} metalness={0.2} />
					</mesh>
				);
			})}
		</>
	);
};

const ICONS = [I.warning, I.x, I.table];

export const S1Probleme: React.FC = () => {
	const {frame, cue, s, duration} = useScene();
	const hits = [cue('c1'), cue('c2'), cue('c3')];
	const q = cue('c4');
	const order = easeInOut(range(frame, q, q + 50));
	const sh = hits.reduce(
		(acc, h) => {
			const k = shake(frame, h, 16, 7, `h${h}`);
			return {x: acc.x + k.x, y: acc.y + k.y, r: acc.r + k.r};
		},
		{x: 0, y: 0, r: 0},
	);
	const flashRed = hits.reduce((a, h) => a + (frame >= h ? Math.exp(-(frame - h) / 6) : 0), 0);
	return (
		<AbsoluteFill>
			<Backdrop frame={frame} tint={interpolateColors(order, [0, 1], ['#7A1D3C', C.blue500])} accent={C.blue600} seed="s1" />
			<ThreeCanvas width={W} height={H} style={{position: 'absolute', inset: 0}} camera={{fov: 50, position: [0, 0, 9]}}>
				<Boxes frame={frame} orderAt={q} hits={hits} length={duration} />
			</ThreeCanvas>
			<AbsoluteFill
				style={{
					background: 'radial-gradient(ellipse 70% 60% at 50% 50%, transparent 40%, rgba(229,72,77,.55) 100%)',
					opacity: Math.min(0.9, flashRed * 0.8) * (1 - order),
				}}
			/>
			<AbsoluteFill style={{transform: `translate(${sh.x}px, ${sh.y}px) rotate(${sh.r}deg)`}}>
				{s.problems.map((txt, i) => {
					const at = hits[i];
					const exitAt = (i < 2 ? hits[i + 1] : q) - 6;
					if (frame < at - 1 || frame > exitAt + 14) return null;
					const Icon = ICONS[i];
					const p = pop(frame, at, {damping: 10, stiffness: 220, mass: 0.6});
					const out = range(frame, exitAt, exitAt + 9);
					return (
						<AbsoluteFill key={txt} style={{alignItems: 'center', justifyContent: 'center', flexDirection: 'column', gap: 30}}>
							<div
								style={{
									width: 132,
									height: 132,
									borderRadius: 36,
									display: 'flex',
									alignItems: 'center',
									justifyContent: 'center',
									background: i === 2 ? 'rgba(242,169,59,.16)' : 'rgba(229,72,77,.16)',
									border: `3px solid ${i === 2 ? C.amber : C.red}`,
									boxShadow: `0 0 60px ${i === 2 ? C.amber : C.red}88`,
									transform: `scale(${p * (1 - out)}) rotate(${(1 - Math.min(p, 1)) * -25}deg)`,
								}}
							>
								<Icon size={74} color={i === 2 ? C.amber : C.red} stroke={2.4} />
							</div>
							<SlamWords frame={frame} at={at + 2} exitAt={exitAt} text={txt} size={128} glitch />
							<div
								style={{
									height: 10,
									width: 420,
									borderRadius: 10,
									background: `linear-gradient(90deg, ${C.red}, ${C.amber})`,
									transform: `scaleX(${range(frame, at + 6, at + 18) * (1 - out)})`,
									boxShadow: `0 0 30px ${C.red}`,
								}}
							/>
						</AbsoluteFill>
					);
				})}
				{frame >= q - 1 ? (
					<AbsoluteFill style={{alignItems: 'center', justifyContent: 'center', flexDirection: 'column', marginTop: -150}}>
						<RiseText frame={frame} at={q} parts={[{text: s.whatIf[0]}]} size={110} weight={800} />
						<RiseText frame={frame} at={q + 10} parts={[{text: s.whatIf[1], color: C.tealLight}]} size={124} weight={900} />
					</AbsoluteFill>
				) : null}
			</AbsoluteFill>
		</AbsoluteFill>
	);
};
