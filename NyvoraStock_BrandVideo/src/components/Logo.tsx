import React, {useLayoutEffect, useMemo} from 'react';
import * as THREE from 'three';
import {useThree} from '@react-three/fiber';
import {RoomEnvironment} from 'three/examples/jsm/environments/RoomEnvironment.js';

export type V3 = [number, number, number];

// Tracés du logo (assets/demarrage.html), repère SVG 120 x 100
const CHEVRONS: {pts: [number, number][]; color: string}[] = [
	{pts: [[60, 6], [112, 50], [90, 50], [60, 24], [30, 50], [8, 50]], color: '#5B93DB'},
	{pts: [[60, 32], [112, 76], [90, 76], [60, 50], [30, 76], [8, 76]], color: '#1F4E8E'},
	{pts: [[60, 58], [92, 86], [78, 86], [60, 70], [42, 86], [28, 86]], color: '#17B6A7'},
];

export const LogoMark: React.FC<{size: number; style?: React.CSSProperties}> = ({size, style}) => (
	<svg width={size} height={size * (100 / 120)} viewBox="0 0 120 100" style={style}>
		<path d="M60 6 L112 50 L90 50 L60 24 L30 50 L8 50 Z" fill="#5B93DB" />
		<path d="M60 32 L112 76 L90 76 L60 50 L30 76 L8 76 Z" fill="#2A5C9E" />
		<path d="M60 58 L92 86 L78 86 L60 70 L42 86 L28 86 Z" fill="#17B6A7" />
	</svg>
);

const chevronGeometry = (pts: [number, number][]) => {
	const shape = new THREE.Shape();
	pts.forEach(([x, y], i) => {
		const X = (x - 60) / 40;
		const Y = (46 - y) / 40;
		if (i === 0) shape.moveTo(X, Y);
		else shape.lineTo(X, Y);
	});
	shape.closePath();
	const g = new THREE.ExtrudeGeometry(shape, {
		depth: 0.3,
		bevelEnabled: true,
		bevelThickness: 0.06,
		bevelSize: 0.03,
		bevelSegments: 6,
		curveSegments: 1,
	});
	g.translate(0, 0, -0.15);
	return g;
};

/** Reflets de type studio pour les matériaux physiques (sans fichier HDR externe). */
export const StudioEnv: React.FC<{intensity?: number}> = ({intensity = 1}) => {
	const gl = useThree((s) => s.gl);
	const scene = useThree((s) => s.scene);
	const env = useMemo(() => {
		const pmrem = new THREE.PMREMGenerator(gl);
		const tex = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
		pmrem.dispose();
		return tex;
	}, [gl]);
	useLayoutEffect(() => {
		scene.environment = env;
		scene.environmentIntensity = intensity;
	}, [scene, env, intensity]);
	return null;
};

/** Caméra pilotée image par image (position, cible, focale). */
export const CameraRig: React.FC<{pos: V3; target?: V3; fov?: number; roll?: number}> = ({pos, target = [0, 0, 0], fov, roll = 0}) => {
	const camera = useThree((s) => s.camera) as THREE.PerspectiveCamera;
	camera.position.set(pos[0], pos[1], pos[2]);
	camera.up.set(Math.sin(roll), Math.cos(roll), 0);
	camera.lookAt(target[0], target[1], target[2]);
	if (fov !== undefined && camera.fov !== fov) {
		camera.fov = fov;
		camera.updateProjectionMatrix();
	}
	return null;
};

export type ChevronPose = {pos: V3; rot: V3; scale?: number};

export const Logo3D: React.FC<{
	parts: ChevronPose[];
	position?: V3;
	rotation?: V3;
	scale?: number;
	sweepX: number;
	emissive?: number;
}> = ({parts, position = [0, 0, 0], rotation = [0, 0, 0], scale = 1, sweepX, emissive = 0}) => {
	const geos = useMemo(() => CHEVRONS.map((c) => chevronGeometry(c.pts)), []);
	return (
		<>
			<StudioEnv intensity={0.9} />
			<ambientLight intensity={0.25} />
			<directionalLight position={[2, 4, 6]} intensity={1.4} />
			<directionalLight position={[-6, 3, -5]} intensity={3} color="#3F94D9" />
			<directionalLight position={[6, -3, -5]} intensity={2.2} color="#3CD8C6" />
			<pointLight position={[sweepX, 1.0, 2.0]} intensity={26} distance={7} decay={2} color="#EAF4FF" />
			<group position={position} rotation={rotation} scale={scale}>
				{CHEVRONS.map((c, i) => (
					<mesh key={i} geometry={geos[i]} position={parts[i].pos} rotation={parts[i].rot} scale={parts[i].scale ?? 1}>
						<meshPhysicalMaterial
							color={c.color}
							metalness={0.35}
							roughness={0.22}
							clearcoat={1}
							clearcoatRoughness={0.08}
							emissive={c.color}
							emissiveIntensity={emissive}
						/>
					</mesh>
				))}
			</group>
		</>
	);
};
