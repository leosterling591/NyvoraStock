import React, {useMemo} from 'react';
import {AbsoluteFill} from 'remotion';
import {ThreeCanvas} from '@remotion/three';
import * as THREE from 'three';
import {useScene} from '../timeline';
import {Backdrop} from '../components/Backdrop';
import {Chip, RiseText, SlamWords} from '../components/Kinetic';
import {CameraRig, StudioEnv, V3} from '../components/Logo';
import {I} from '../components/Icons';
import {C, FONT} from '../theme';
import {easeInOut, H, lerp, pop, range, W} from '../lib/anim';

const R = 3.9;
const ANGLES = [Math.PI * 0.25, Math.PI * 0.75, Math.PI * 1.25, Math.PI * 1.75];
const OFFLINE = 0;
const SHIFT = 300;
const stationPos = (i: number): V3 => [Math.sin(ANGLES[i]) * R, 0, Math.cos(ANGLES[i]) * R];

const camAt = (frame: number, length: number) => {
	const t = easeInOut(range(frame, -10, length));
	const phi = lerp(-0.75, 0.65, t);
	const rad = lerp(10.2, 8.6, t);
	return {pos: [Math.sin(phi) * rad, lerp(4.6, 3.6, t), Math.cos(phi) * rad] as V3, target: [0, 0.9, 0] as V3};
};

const screenTexture = () => {
	const c = document.createElement('canvas');
	c.width = 512;
	c.height = 300;
	const g = c.getContext('2d')!;
	g.fillStyle = '#F1F4F9';
	g.fillRect(0, 0, 512, 300);
	g.fillStyle = '#0B1B31';
	g.fillRect(0, 0, 110, 300);
	g.fillStyle = '#2777C4';
	g.fillRect(14, 50, 82, 18);
	g.fillStyle = '#3B5575';
	for (let i = 0; i < 6; i++) g.fillRect(14, 84 + i * 26, 70, 10);
	const kpi = ['#2777C4', '#17B6A7', '#8257D6', '#17A57C'];
	kpi.forEach((col, i) => {
		g.fillStyle = '#FFFFFF';
		g.fillRect(124 + i * 96, 20, 86, 54);
		g.fillStyle = col;
		g.fillRect(132 + i * 96, 30, 22, 22);
		g.fillStyle = '#17222F';
		g.fillRect(132 + i * 96, 58, 56, 8);
	});
	g.fillStyle = '#FFFFFF';
	g.fillRect(124, 88, 170, 196);
	g.fillRect(304, 88, 196, 196);
	[60, 90, 70, 120, 100, 80].forEach((h, i) => {
		g.fillStyle = i % 2 ? '#3CD8C6' : '#2777C4';
		g.fillRect(138 + i * 25, 270 - h, 16, h);
	});
	for (let i = 0; i < 6; i++) {
		g.fillStyle = '#E6ECF4';
		g.fillRect(316, 104 + i * 29, 170, 12);
		g.fillStyle = ['#17A57C', '#F2A93B', '#E5484D'][i % 3];
		g.fillRect(450, 104 + i * 29, 36, 12);
	}
	const tex = new THREE.CanvasTexture(c);
	tex.colorSpace = THREE.SRGBColorSpace;
	return tex;
};

const glowTexture = () => {
	const c = document.createElement('canvas');
	c.width = c.height = 128;
	const g = c.getContext('2d')!;
	const grd = g.createRadialGradient(64, 64, 0, 64, 64, 64);
	grd.addColorStop(0, 'rgba(255,255,255,1)');
	grd.addColorStop(0.25, 'rgba(255,255,255,.55)');
	grd.addColorStop(1, 'rgba(255,255,255,0)');
	g.fillStyle = grd;
	g.fillRect(0, 0, 128, 128);
	return new THREE.CanvasTexture(c);
};

const Network: React.FC<{frame: number; length: number; offAt: number; syncAt: number}> = ({frame, length, offAt, syncAt}) => {
	const screen = useMemo(screenTexture, []);
	const glow = useMemo(glowTexture, []);
	const curves = useMemo(
		() =>
			ANGLES.map((_, i) => {
				const p = stationPos(i);
				const a = new THREE.Vector3(0, 2.25, 0);
				const b = new THREE.Vector3(p[0] * 0.93, 1.55, p[2] * 0.93);
				const m = a.clone().lerp(b, 0.5).add(new THREE.Vector3(0, 1.4, 0));
				return new THREE.QuadraticBezierCurve3(a, m, b);
			}),
		[],
	);
	const tubes = useMemo(() => curves.map((c) => new THREE.TubeGeometry(c, 64, 0.028, 8, false)), [curves]);
	const cam = camAt(frame, length);
	const offline = frame >= offAt && frame < syncAt;
	const synced = frame >= syncAt;
	const burst = synced ? Math.exp(-(frame - syncAt) / 14) : 0;
	return (
		<>
			<CameraRig pos={cam.pos} target={cam.target} fov={38} />
			<StudioEnv intensity={0.6} />
			<fog attach="fog" args={['#0B1B31', 12, 26]} />
			<ambientLight intensity={0.5} />
			<directionalLight position={[5, 8, 6]} intensity={2} />
			<pointLight position={[0, 3.2, 0]} intensity={30 + 40 * burst} color="#3F94D9" distance={10} decay={1.6} />
			<gridHelper args={[16, 32, '#2777C4', '#1D5FA3']} position={[0, 0.001, 0]} />
			<mesh rotation={[-Math.PI / 2, 0, 0]}>
				<circleGeometry args={[6.5, 64]} />
				<meshBasicMaterial map={glow} color="#2777C4" transparent opacity={0.35} depthWrite={false} />
			</mesh>
			{/* serveur */}
			<mesh position={[0, 1.1, 0]}>
				<boxGeometry args={[1.05, 2.2, 1.05]} />
				<meshPhysicalMaterial color="#16324F" metalness={0.6} roughness={0.3} clearcoat={0.6} />
			</mesh>
			{[0, 1, 2, 3].map((face) =>
				[0, 1, 2, 3, 4].map((k) => {
					const on = Math.sin(frame * 0.5 + k * 1.7 + face) > -0.2;
					const ang = (face * Math.PI) / 2;
					return (
						<mesh key={`${face}-${k}`} position={[Math.sin(ang) * 0.53, 0.45 + k * 0.36, Math.cos(ang) * 0.53]} rotation={[0, ang, 0]}>
							<boxGeometry args={[0.72, 0.06, 0.02]} />
							<meshBasicMaterial color={on ? (k % 2 ? '#3CD8C6' : '#5BB4FF') : '#1D3A5C'} />
						</mesh>
					);
				}),
			)}
			<sprite position={[0, 2.35, 0]} scale={[2.4 + burst * 2, 2.4 + burst * 2, 1]}>
				<spriteMaterial map={glow} color="#5BB4FF" transparent opacity={0.8} blending={THREE.AdditiveBlending} depthWrite={false} />
			</sprite>
			{/* postes */}
			{ANGLES.map((ang, i) => {
				const p = stationPos(i);
				const isOff = i === OFFLINE && offline;
				return (
					<group key={i} position={p} rotation={[0, ang, 0]}>
						<mesh position={[0, 0.03, 0]}>
							<boxGeometry args={[0.6, 0.05, 0.36]} />
							<meshStandardMaterial color="#1B2F48" metalness={0.5} roughness={0.4} />
						</mesh>
						<mesh position={[0, 0.42, -0.05]}>
							<cylinderGeometry args={[0.045, 0.045, 0.75, 12]} />
							<meshStandardMaterial color="#2A4466" metalness={0.6} roughness={0.35} />
						</mesh>
						<mesh position={[0, 1.12, 0]}>
							<boxGeometry args={[1.45, 0.88, 0.07]} />
							<meshPhysicalMaterial color="#0B1B31" metalness={0.5} roughness={0.25} clearcoat={1} />
						</mesh>
						<mesh position={[0, 1.12, 0.04]}>
							<planeGeometry args={[1.34, 0.78]} />
							<meshBasicMaterial map={screen} color={isOff ? '#8a6a50' : '#ffffff'} toneMapped={false} />
						</mesh>
					</group>
				);
			})}
			{/* liaisons et paquets de données */}
			{curves.map((curve, i) => {
				const isOff = i === OFFLINE && offline;
				const syncing = i === OFFLINE && synced;
				const col = isOff ? '#E5484D' : syncing && burst > 0.2 ? '#3CD8C6' : '#3F94D9';
				const n = syncing ? 3 + Math.round(5 * burst) : 3;
				const speed = syncing ? 0.03 + 0.05 * burst : 0.022;
				return (
					<group key={i}>
						<mesh geometry={tubes[i]}>
							<meshBasicMaterial
								color={col}
								transparent
								opacity={isOff ? 0.25 + 0.2 * Math.abs(Math.sin(frame * 0.4)) : 0.75}
								toneMapped={false}
							/>
						</mesh>
						{isOff
							? null
							: new Array(n).fill(0).map((_, k) => {
									const raw = (frame * speed + k / n + i * 0.13) % 1;
									const t = k % 2 ? 1 - raw : raw;
									const pt = curve.getPoint(t);
									return (
										<group key={k} position={[pt.x, pt.y, pt.z]}>
											<mesh>
												<sphereGeometry args={[0.075, 16, 16]} />
												<meshBasicMaterial color={k % 2 ? '#A8F5EC' : '#CFE6FF'} toneMapped={false} />
											</mesh>
											<sprite scale={[0.55, 0.55, 1]}>
												<spriteMaterial map={glow} color={k % 2 ? '#3CD8C6' : '#5BB4FF'} transparent blending={THREE.AdditiveBlending} depthWrite={false} />
											</sprite>
										</group>
									);
								})}
					</group>
				);
			})}
		</>
	);
};

const project = (p: V3, frame: number, length: number) => {
	const cam = camAt(frame, length);
	const c = new THREE.PerspectiveCamera(38, W / H, 0.1, 100);
	c.position.set(...cam.pos);
	c.lookAt(...cam.target);
	c.updateMatrixWorld();
	const v = new THREE.Vector3(...p).project(c);
	return {x: ((v.x + 1) / 2) * W + SHIFT, y: ((1 - v.y) / 2) * H};
};

export const S7Reseau: React.FC = () => {
	const {frame, cue, s, duration} = useScene();
	const [c1, c2, c3] = ['c1', 'c2', 'c3'].map(cue);
	const off = stationPos(OFFLINE);
	const badgePos = project([off[0], 2.0, off[2]], frame, duration);
	const serverPos = project([0, 3.0, 0], frame, duration);
	const synced = frame >= c3;
	const badgeP = synced ? pop(frame, c3) : pop(frame, c2);
	return (
		<AbsoluteFill>
			<Backdrop frame={frame + 1800} grid={false} seed="s7" />
			<ThreeCanvas width={W} height={H} style={{position: 'absolute', left: SHIFT, top: 0}} camera={{fov: 38, position: [0, 4, 10]}}>
				<Network frame={frame} length={duration} offAt={c2} syncAt={c3} />
			</ThreeCanvas>
			<div
				style={{
					position: 'absolute',
					left: serverPos.x,
					top: serverPos.y,
					transform: `translate(-50%, -100%) scale(${pop(frame, 4)})`,
					padding: '8px 18px',
					borderRadius: 12,
					background: 'rgba(11,27,49,.85)',
					border: `2px solid ${C.blue400}`,
					color: '#fff',
					fontFamily: FONT,
					fontWeight: 800,
					fontSize: 24,
					whiteSpace: 'nowrap',
				}}
			>
				{s.server}
			</div>
			{frame >= c2 ? (
				<div
					style={{
						position: 'absolute',
						left: badgePos.x,
						top: badgePos.y,
						transform: `translate(-50%, -100%) scale(${badgeP})`,
						display: 'flex',
						alignItems: 'center',
						gap: 10,
						padding: '10px 18px',
						borderRadius: 14,
						background: synced ? C.green : C.amber,
						color: '#fff',
						fontFamily: FONT,
						fontWeight: 800,
						fontSize: 24,
						whiteSpace: 'nowrap',
						boxShadow: `0 12px 30px -8px ${synced ? C.green : C.amber}`,
					}}
				>
					{synced ? <I.check size={26} color="#fff" stroke={3.4} /> : <I.wifiOff size={26} color="#fff" />}
					{synced ? s.synced : s.offlineBadge}
				</div>
			) : null}
			<div style={{position: 'absolute', left: 110, top: 150, display: 'flex', flexDirection: 'column', gap: 4}}>
				<SlamWords frame={frame} at={c1} text={s.team} size={88} align="flex-start" stagger={4} />
				<RiseText frame={frame} at={c1 + 10} parts={[{text: s.network, color: C.tealLight}]} size={64} weight={800} stagger={1} />
				<div style={{display: 'flex', flexDirection: 'column', gap: 22, marginTop: 36, alignItems: 'flex-start'}}>
					<Chip frame={frame} at={c2} label={s.offline} color={C.amber} size={34} icon={<I.wifiOff size={32} color={C.amber} />} />
					<Chip frame={frame} at={c3} label={s.sync} color={C.tealLight} size={34} icon={<I.refresh size={30} color={C.tealLight} />} />
				</div>
			</div>
		</AbsoluteFill>
	);
};
