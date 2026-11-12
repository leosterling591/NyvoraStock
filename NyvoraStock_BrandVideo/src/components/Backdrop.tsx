import React, {useMemo} from 'react';
import {AbsoluteFill, random} from 'remotion';
import {noise2D} from '@remotion/noise';
import {C} from '../theme';
import {H, W} from '../lib/anim';

type Props = {
	frame: number;
	/** couleur dominante des halos */
	tint?: string;
	accent?: string;
	grid?: boolean;
	gridSpeed?: number;
	particles?: number;
	seed?: string;
	dim?: number;
};

const Orb: React.FC<{x: number; y: number; size: number; color: string; opacity: number}> = ({x, y, size, color, opacity}) => (
	<div
		style={{
			position: 'absolute',
			left: x - size / 2,
			top: y - size / 2,
			width: size,
			height: size,
			borderRadius: '50%',
			background: `radial-gradient(circle at 50% 50%, ${color} 0%, transparent 68%)`,
			opacity,
		}}
	/>
);

export const Backdrop: React.FC<Props> = ({
	frame,
	tint = C.blue500,
	accent = C.teal,
	grid = true,
	gridSpeed = 1.6,
	particles = 70,
	seed = 'bg',
	dim = 0,
}) => {
	const dots = useMemo(
		() =>
			new Array(particles).fill(0).map((_, i) => ({
				x: random(`${seed}x${i}`) * W,
				y: random(`${seed}y${i}`) * H,
				s: 1.2 + random(`${seed}s${i}`) * 2.8,
				v: 0.25 + random(`${seed}v${i}`) * 0.9,
				p: random(`${seed}p${i}`) * Math.PI * 2,
				teal: random(`${seed}c${i}`) > 0.7,
			})),
		[particles, seed],
	);
	const n = (k: string, amp: number) => noise2D(seed + k, frame * 0.004, 0) * amp;
	return (
		<AbsoluteFill style={{overflow: 'hidden'}}>
			<AbsoluteFill
				style={{
					background: `radial-gradient(ellipse 85% 75% at 50% 42%, ${C.navy800} 0%, ${C.navy900} 48%, ${C.navy950} 100%)`,
				}}
			/>
			<Orb x={380 + n('a', 160)} y={260 + n('b', 90)} size={1100} color={tint} opacity={0.42} />
			<Orb x={1560 + n('c', 150)} y={330 + n('d', 110)} size={900} color={C.blue400} opacity={0.24} />
			<Orb x={1100 + n('e', 200)} y={980 + n('f', 60)} size={1200} color={accent} opacity={0.16} />
			{grid ? (
				<div
					style={{
						position: 'absolute',
						left: -1200,
						width: W + 2400,
						top: H * 0.52,
						height: 1400,
						transformOrigin: '50% 0%',
						transform: 'perspective(620px) rotateX(74deg)',
						backgroundImage: `linear-gradient(rgba(91,147,219,.28) 2px, transparent 2px), linear-gradient(90deg, rgba(91,147,219,.28) 2px, transparent 2px)`,
						backgroundSize: '90px 90px',
						backgroundPosition: `0px ${frame * gridSpeed}px`,
						maskImage: 'linear-gradient(to bottom, transparent 0%, black 22%, black 60%, transparent 100%)',
						WebkitMaskImage: 'linear-gradient(to bottom, transparent 0%, black 22%, black 60%, transparent 100%)',
						opacity: 0.55,
					}}
				/>
			) : null}
			{dots.map((d, i) => {
				const y = (((d.y - frame * d.v) % H) + H) % H;
				const tw = 0.35 + 0.65 * (0.5 + 0.5 * Math.sin(frame * 0.07 + d.p));
				return (
					<div
						key={i}
						style={{
							position: 'absolute',
							left: d.x + Math.sin(frame * 0.01 + d.p) * 20,
							top: y,
							width: d.s,
							height: d.s,
							borderRadius: '50%',
							background: d.teal ? C.tealLight : '#CFE3FA',
							boxShadow: `0 0 ${d.s * 4}px ${d.teal ? C.tealLight : C.blue400}`,
							opacity: tw * 0.75,
						}}
					/>
				);
			})}
			<AbsoluteFill
				style={{
					background: 'radial-gradient(ellipse 75% 70% at 50% 48%, transparent 55%, rgba(2,6,14,.62) 100%)',
				}}
			/>
			{dim > 0 ? <AbsoluteFill style={{background: C.navy950, opacity: dim}} /> : null}
		</AbsoluteFill>
	);
};
