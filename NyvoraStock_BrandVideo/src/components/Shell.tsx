import React from 'react';
import {AbsoluteFill} from 'remotion';
import {useScene} from '../timeline';
import {C} from '../theme';
import {clamp01, easeIn, easeInOut, easeOut, H, smooth, W} from '../lib/anim';

export type TransitionKind = 'flash' | 'zoom' | 'whip' | 'whipUp' | 'iris' | 'chevron';

/** Transition utilisée pour ENTRER dans chaque scène. */
export const ENTER: Record<string, TransitionKind> = {
	logo: 'flash',
	'temps-reel': 'zoom',
	alertes: 'whip',
	'assistant-ia': 'iris',
	documents: 'chevron',
	reseau: 'zoom',
	securite: 'whipUp',
	final: 'flash',
};

const bell = (p: number, w: number) => Math.exp(-(((p - 0.5) / w) ** 2));
const CHEVRON_DROP = H * 0.42;
const chevronY = (p: number) => H + 40 - easeInOut(p) * (H + CHEVRON_DROP + 260);

const exitStyle = (kind: TransitionKind, p: number): React.CSSProperties => {
	switch (kind) {
		case 'zoom':
			return {transform: `scale(${1 + 1.6 * easeIn(p)})`, filter: `blur(${20 * easeIn(p)}px)`, opacity: 1 - smooth(0.35, 0.8, p)};
		case 'flash':
			return {transform: `scale(${1 + 0.12 * p})`, filter: `brightness(${1 + 2.4 * p})`, opacity: 1 - smooth(0.44, 0.56, p)};
		case 'whip':
			return {transform: `translateX(${-W * easeInOut(p)}px)`};
		case 'whipUp':
			return {transform: `translateY(${-H * easeInOut(p)}px)`};
		case 'iris':
			return {transform: `scale(${1 - 0.07 * p})`, filter: `brightness(${1 - 0.5 * p})`};
		case 'chevron':
			return {transform: `translateY(${-110 * easeIn(p)}px)`, filter: `brightness(${1 - 0.55 * p})`};
	}
};

const enterStyle = (kind: TransitionKind, p: number): React.CSSProperties => {
	switch (kind) {
		case 'zoom':
			return {transform: `scale(${0.5 + 0.5 * easeOut(p)})`, filter: `blur(${16 * (1 - easeOut(p))}px)`, opacity: smooth(0.12, 0.6, p)};
		case 'flash':
			return {transform: `scale(${1.1 - 0.1 * easeOut(p)})`, opacity: smooth(0.45, 0.55, p)};
		case 'whip':
			return {transform: `translateX(${W * (1 - easeInOut(p))}px)`};
		case 'whipUp':
			return {transform: `translateY(${H * (1 - easeInOut(p))}px)`};
		case 'iris':
			return {clipPath: `circle(${Math.hypot(W / 2, H / 2) * easeInOut(p)}px at 50% 50%)`};
		case 'chevron': {
			const y = chevronY(p);
			return {
				clipPath: `polygon(0px ${y + CHEVRON_DROP}px, ${W / 2}px ${y}px, ${W}px ${y + CHEVRON_DROP}px, ${W}px ${H + 600}px, 0px ${H + 600}px)`,
			};
		}
	}
};

const Overlay: React.FC<{kind: TransitionKind; p: number}> = ({kind, p}) => {
	if (kind === 'flash') {
		return (
			<AbsoluteFill
				style={{
					background: 'radial-gradient(circle at 50% 50%, #FFFFFF 0%, #CFE6FF 30%, rgba(63,148,217,.55) 60%, rgba(63,148,217,0) 100%)',
					opacity: bell(p, 0.14),
				}}
			/>
		);
	}
	if (kind === 'iris') {
		const r = Math.hypot(W / 2, H / 2) * easeInOut(p);
		return (
			<div
				style={{
					position: 'absolute',
					left: W / 2 - r,
					top: H / 2 - r,
					width: 2 * r,
					height: 2 * r,
					borderRadius: '50%',
					border: `8px solid ${C.tealLight}`,
					boxShadow: `0 0 60px 12px ${C.blue400}, inset 0 0 60px 8px ${C.tealLight}`,
					opacity: (1 - smooth(0.7, 1, p)) * smooth(0, 0.05, p),
				}}
			/>
		);
	}
	if (kind === 'chevron') {
		const y = chevronY(p);
		const bands = [
			{off: 0, color: C.sky},
			{off: 70, color: '#1F4E8E'},
			{off: 140, color: C.teal},
		];
		return (
			<svg width={W} height={H} style={{position: 'absolute', inset: 0}}>
				{bands.map((b) => (
					<polyline
						key={b.off}
						points={`-40,${y + CHEVRON_DROP + b.off + 18} ${W / 2},${y + b.off} ${W + 40},${y + CHEVRON_DROP + b.off + 18}`}
						fill="none"
						stroke={b.color}
						strokeWidth={48}
						strokeLinejoin="miter"
					/>
				))}
			</svg>
		);
	}
	return null;
};

const isWhip = (k: TransitionKind | null) => k === 'whip' || k === 'whipUp';
const joinFilters = (...f: (string | undefined)[]) => f.filter(Boolean).join(' ') || undefined;

export const SceneShell: React.FC<{enter: TransitionKind | null; exit: TransitionKind | null; children: React.ReactNode}> = ({
	enter,
	exit,
	children,
}) => {
	const {frame, duration, transition: T, id} = useScene();
	const pIn = enter ? clamp01((frame + T / 2) / T) : 1;
	const pOut = exit ? clamp01((frame - (duration - T / 2)) / T) : 0;
	const inStyle = enter && pIn < 1 ? enterStyle(enter, pIn) : {};
	const outStyle = exit && pOut > 0 ? exitStyle(exit, pOut) : {};
	const blurIn = isWhip(enter) && pIn < 1 ? 90 * bell(pIn, 0.22) : 0;
	const blurOut = isWhip(exit) && pOut > 0 ? 90 * bell(pOut, 0.22) : 0;
	const dev = (k: TransitionKind | null, b: number) => (k === 'whipUp' ? `0 ${b}` : `${b} 0`);
	return (
		<AbsoluteFill style={{...outStyle, filter: joinFilters(outStyle.filter, blurOut > 0.5 ? `url(#mbo-${id})` : undefined)}}>
			<AbsoluteFill style={{...inStyle, filter: joinFilters(inStyle.filter, blurIn > 0.5 ? `url(#mbi-${id})` : undefined)}}>
				{children}
			</AbsoluteFill>
			{enter && pIn < 1 ? <Overlay kind={enter} p={pIn} /> : null}
			<svg width={0} height={0} style={{position: 'absolute'}}>
				<defs>
					<filter id={`mbi-${id}`} x="-10%" y="-10%" width="120%" height="120%">
						<feGaussianBlur stdDeviation={dev(enter, blurIn)} />
					</filter>
					<filter id={`mbo-${id}`} x="-10%" y="-10%" width="120%" height="120%">
						<feGaussianBlur stdDeviation={dev(exit, blurOut)} />
					</filter>
				</defs>
			</svg>
		</AbsoluteFill>
	);
};
