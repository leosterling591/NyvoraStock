import React, {useMemo} from 'react';
import {AbsoluteFill} from 'remotion';
import {ThreeCanvas} from '@remotion/three';
import {noise3D} from '@remotion/noise';
import * as THREE from 'three';
import {mergeVertices} from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import {useScene} from '../timeline';
import {Backdrop} from '../components/Backdrop';
import {SlamWords, typed} from '../components/Kinetic';
import {CameraRig, StudioEnv} from '../components/Logo';
import {I} from '../components/Icons';
import {C, FONT} from '../theme';
import {drift, easeOut, lerp, pop, range} from '../lib/anim';

const Orb: React.FC<{frame: number; energy: number}> = ({frame, energy}) => {
	const geo = useMemo(() => {
		const g = new THREE.IcosahedronGeometry(1.35, 36);
		g.deleteAttribute('normal');
		g.deleteAttribute('uv');
		return mergeVertices(g);
	}, []);
	const base = useMemo(() => Float32Array.from(geo.attributes.position.array as Float32Array), [geo]);
	const pos = geo.attributes.position as THREE.BufferAttribute;
	const t = frame * 0.022;
	const amp = 0.07 + 0.13 * energy;
	for (let i = 0; i < pos.count; i++) {
		const x = base[i * 3];
		const y = base[i * 3 + 1];
		const z = base[i * 3 + 2];
		const k = 1 + amp * noise3D('orb', x * 0.95 + t, y * 0.95 - t * 0.7, z * 0.95 + t * 0.4);
		pos.setXYZ(i, x * k, y * k, z * k);
	}
	pos.needsUpdate = true;
	geo.computeVertexNormals();
	const a = frame * 0.045;
	return (
		<>
			<CameraRig pos={[0, 0, 6.2]} fov={32} />
			<StudioEnv intensity={0.7} />
			<ambientLight intensity={0.3} />
			<pointLight position={[Math.cos(a) * 3.5, 1.8, Math.sin(a) * 3.5]} intensity={60} color="#3CD8C6" distance={12} decay={2} />
			<pointLight position={[Math.cos(a + 2.1) * 3.5, -1.5, Math.sin(a + 2.1) * 3.5]} intensity={70} color="#8257D6" distance={12} decay={2} />
			<pointLight position={[Math.cos(a + 4.2) * 3.5, 0.5, Math.sin(a + 4.2) * 3.5]} intensity={60} color="#3F94D9" distance={12} decay={2} />
			<mesh geometry={geo} rotation={[frame * 0.004, frame * 0.008, 0]}>
				<meshPhysicalMaterial
					color="#2A62C9"
					roughness={0.18}
					metalness={0.15}
					clearcoat={1}
					clearcoatRoughness={0.1}
					iridescence={1}
					iridescenceIOR={1.6}
					iridescenceThicknessRange={[180, 900]}
					emissive="#123C8C"
					emissiveIntensity={0.35 + 0.5 * energy}
				/>
			</mesh>
		</>
	);
};

const Dots: React.FC<{frame: number}> = ({frame}) => (
	<div style={{display: 'flex', gap: 8, padding: '18px 22px'}}>
		{[0, 1, 2].map((i) => (
			<i
				key={i}
				style={{
					width: 13,
					height: 13,
					borderRadius: '50%',
					background: C.blue400,
					transform: `translateY(${Math.sin(frame / 3 - i * 0.9) * 6}px)`,
					opacity: 0.5 + 0.5 * Math.sin(frame / 3 - i * 0.9),
				}}
			/>
		))}
	</div>
);

export const S5Assistant: React.FC = () => {
	const {frame, cue, s} = useScene();
	const [c1, c2, c3, c4] = ['c1', 'c2', 'c3', 'c4'].map(cue);
	const d = drift(frame, 's5', 0.6);
	const thinking = frame >= c3 - 6 && frame < c4;
	const energy = Math.min(1, range(frame, c3 - 10, c3 + 10) * (1 - 0.6 * range(frame, c4, c4 + 30)) + (frame >= c4 ? 0.3 * Math.exp(-(frame - c4) / 10) : 0));
	const answer = pop(frame, c4, {damping: 15});
	const qText = typed(s.aiQuestion, frame, c1, 1.7);
	return (
		<AbsoluteFill>
			<Backdrop frame={frame + 1200} tint={C.purple} accent={C.teal} seed="s5" />
			<div style={{position: 'absolute', left: 120, top: 112, display: 'flex', gap: 28}}>
				<SlamWords frame={frame} at={c2} text={s.ai[0]} size={100} align="flex-start" />
				<SlamWords frame={frame} at={c2 + 5} text={s.ai[1]} size={100} align="flex-start" gradient />
			</div>
			<div style={{position: 'absolute', left: 70, top: 200, width: 860, height: 860, transform: `translate(${d.x}px, ${d.y}px)`}}>
				<div
					style={{
						position: 'absolute',
						inset: 80,
						borderRadius: '50%',
						background: 'radial-gradient(circle, rgba(130,87,214,.55) 0%, rgba(63,148,217,.35) 35%, transparent 68%)',
						transform: `scale(${1 + 0.12 * energy + 0.03 * Math.sin(frame / 8)})`,
					}}
				/>
				{[0, 1, 2].map((k) => (
					<div
						key={k}
						style={{
							position: 'absolute',
							left: 430 - (270 + k * 55),
							top: 430 - (270 + k * 55),
							width: 2 * (270 + k * 55),
							height: 2 * (270 + k * 55),
							borderRadius: '50%',
							border: `${k === 1 ? 3 : 2}px ${k === 2 ? 'dashed' : 'solid'} ${k === 0 ? C.tealLight : C.blue400}`,
							opacity: 0.45 - k * 0.1,
							transform: `perspective(1200px) rotateX(${68 + k * 6}deg) rotateZ(${frame * (k % 2 ? -0.9 : 0.7) + k * 40}deg)`,
						}}
					/>
				))}
				<ThreeCanvas width={860} height={860} style={{position: 'absolute', inset: 0}} camera={{fov: 32, position: [0, 0, 6.2]}}>
					<Orb frame={frame} energy={energy} />
				</ThreeCanvas>
			</div>
			<div
				style={{
					position: 'absolute',
					left: 960,
					top: 175,
					width: 850,
					height: 760,
					borderRadius: 30,
					background: '#fff',
					fontFamily: FONT,
					boxShadow: '0 60px 120px -30px rgba(0,0,0,.75)',
					display: 'flex',
					flexDirection: 'column',
					overflow: 'hidden',
					transform: `perspective(1800px) rotateY(${lerp(-16, -6, easeOut(range(frame, -10, 150)))}deg) translateX(${(1 - pop(frame, -6)) * 200}px)`,
				}}
			>
				<div style={{display: 'flex', alignItems: 'center', gap: 16, padding: '24px 30px', borderBottom: `1px solid ${C.border}`}}>
					<div
						style={{
							width: 56,
							height: 56,
							borderRadius: 18,
							background: `linear-gradient(135deg, ${C.purple}, ${C.blue400})`,
							display: 'flex',
							alignItems: 'center',
							justifyContent: 'center',
						}}
					>
						<I.sparkle size={30} color="#fff" />
					</div>
					<div>
						<div style={{fontSize: 26, fontWeight: 800, color: C.text}}>{s.aiName}</div>
						<div style={{fontSize: 17, color: C.green, fontWeight: 700, display: 'flex', alignItems: 'center', gap: 8}}>
							<i style={{width: 10, height: 10, borderRadius: '50%', background: C.green}} />
							{s.aiOnline}
						</div>
					</div>
				</div>
				<div style={{flex: 1, padding: '26px 30px', display: 'flex', flexDirection: 'column', gap: 20, background: '#F7FAFD'}}>
					{frame >= c1 ? (
						<div
							style={{
								alignSelf: 'flex-end',
								maxWidth: 560,
								padding: '18px 24px',
								borderRadius: '22px 22px 6px 22px',
								background: `linear-gradient(135deg, ${C.blue500}, ${C.blue600})`,
								color: '#fff',
								fontSize: 25,
								fontWeight: 600,
								lineHeight: 1.35,
								boxShadow: `0 14px 30px -12px ${C.blue500}`,
								transform: `scale(${pop(frame, c1)})`,
								transformOrigin: '100% 100%',
							}}
						>
							{qText}
							{qText.length < s.aiQuestion.length ? <span style={{opacity: frame % 16 < 8 ? 1 : 0}}>|</span> : null}
						</div>
					) : null}
					{thinking ? (
						<div style={{alignSelf: 'flex-start', background: '#fff', borderRadius: '22px 22px 22px 6px', border: `1px solid ${C.border}`}}>
							<Dots frame={frame} />
						</div>
					) : null}
					{frame >= c4 ? (
						<div
							style={{
								alignSelf: 'flex-start',
								width: 700,
								padding: '20px 24px',
								borderRadius: '22px 22px 22px 6px',
								background: '#fff',
								border: `1px solid ${C.border}`,
								boxShadow: '0 14px 30px -18px rgba(16,36,63,.4)',
								transform: `scale(${answer})`,
								transformOrigin: '0% 100%',
							}}
						>
							<div style={{fontSize: 24, fontWeight: 700, color: C.text, marginBottom: 14}}>{typed(s.aiIntro, frame, c4, 2)}</div>
							{s.aiRows.map((row, i) => {
								const p = pop(frame, c4 + 6 + i * 6, {damping: 16});
								const col = [C.amber, C.red, C.green][i];
								return (
									<div
										key={row[0]}
										style={{
											display: 'grid',
											gridTemplateColumns: '1.5fr 1fr 1.1fr',
											alignItems: 'center',
											padding: '13px 4px',
											borderTop: i ? `1px solid ${C.border}` : undefined,
											fontSize: 21,
											transform: `translateX(${(1 - p) * 40}px)`,
											opacity: Math.min(1, p * 1.4),
										}}
									>
										<div style={{fontWeight: 700, color: C.text}}>{row[0]}</div>
										<div style={{fontWeight: 800, color: C.blue500}}>{row[1]}</div>
										<div>
											<span style={{padding: '5px 12px', borderRadius: 999, background: `${col}1F`, color: col, fontWeight: 700, fontSize: 17}}>{row[2]}</span>
										</div>
									</div>
								);
							})}
							<div
								style={{
									marginTop: 14,
									display: 'inline-flex',
									alignItems: 'center',
									gap: 10,
									padding: '8px 16px',
									borderRadius: 999,
									background: `${C.purple}14`,
									color: C.purple,
									fontWeight: 700,
									fontSize: 17,
									opacity: range(frame, c4 + 24, c4 + 30),
								}}
							>
								<I.bolt size={18} color={C.purple} />
								{s.aiStat}
							</div>
						</div>
					) : null}
				</div>
			</div>
		</AbsoluteFill>
	);
};
