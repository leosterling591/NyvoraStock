import React from 'react';
import {C, FONT, GRADIENT, fmtNumber, Lang} from '../theme';
import {easeIn, easeOut, lerp, pop, range} from '../lib/anim';

const gradientText: React.CSSProperties = {
	backgroundImage: GRADIENT,
	WebkitBackgroundClip: 'text',
	backgroundClip: 'text',
	color: 'transparent',
};

type Base = {
	frame: number;
	at: number;
	size: number;
	color?: string;
	weight?: number;
	exitAt?: number;
	style?: React.CSSProperties;
};

/** Mots qui « claquent » : arrivent grossis et flous puis se posent avec rebond. */
export const SlamWords: React.FC<
	Base & {text: string; stagger?: number; gradient?: boolean; glitch?: boolean; align?: 'center' | 'flex-start'}
> = ({frame, at, text, size, color = C.white, weight = 900, exitAt, stagger = 3, gradient, glitch, align = 'center', style}) => (
	<div style={{display: 'flex', flexWrap: 'wrap', columnGap: size * 0.26, justifyContent: align, ...style}}>
		{text.split(' ').map((w, i) => {
			const t0 = at + i * stagger;
			const p = pop(frame, t0, {damping: 12, stiffness: 210, mass: 0.7});
			const vis = range(frame, t0, t0 + 3);
			const ex = exitAt === undefined ? 0 : easeIn(range(frame, exitAt + i * 1.5, exitAt + i * 1.5 + 9));
			const blur = (1 - Math.min(p, 1)) * 16 + ex * 14;
			const g = glitch && frame >= t0 ? 14 * Math.exp(-(frame - t0) / 5) : 0;
			return (
				<span
					key={i}
					style={{
						display: 'inline-block',
						fontFamily: FONT,
						fontSize: size,
						fontWeight: weight,
						lineHeight: 1.02,
						letterSpacing: '-0.025em',
						color,
						opacity: vis * (1 - ex),
						transform: `translateY(${-ex * 50}px) scale(${lerp(2.3, 1, p) * (1 - 0.12 * ex)})`,
						filter: blur > 0.3 ? `blur(${blur}px)` : undefined,
						textShadow: g > 0.5 ? `${-g}px 0 rgba(255,40,90,.85), ${g}px 0 rgba(0,220,255,.85)` : undefined,
						...(gradient ? gradientText : {}),
					}}
				>
					{w}
				</span>
			);
		})}
	</div>
);

/** Lettres qui montent une à une derrière un masque. */
export const RiseText: React.FC<Omit<Base, 'color'> & {parts: {text: string; color?: string}[]; stagger?: number; spacing?: string}> = ({
	frame,
	at,
	parts,
	size,
	weight = 800,
	exitAt,
	stagger = 1.3,
	spacing = '-0.02em',
	style,
}) => {
	let k = 0;
	return (
		<div style={{display: 'inline-flex', overflow: 'hidden', padding: `${size * 0.06}px 0 ${size * 0.14}px`, ...style}}>
			{parts.map((part, j) =>
				Array.from(part.text).map((ch) => {
					const i = k++;
					const p = pop(frame, at + i * stagger, {damping: 15, stiffness: 150});
					const ex = exitAt === undefined ? 0 : easeIn(range(frame, exitAt + i * 0.7, exitAt + i * 0.7 + 10));
					return (
						<span
							key={`${j}-${i}`}
							style={{
								display: 'inline-block',
								fontFamily: FONT,
								fontSize: size,
								fontWeight: weight,
								lineHeight: 1.05,
								letterSpacing: spacing,
								color: part.color ?? C.white,
								whiteSpace: 'pre',
								transform: `translateY(${(1 - p) * 115 - ex * 115}%) rotate(${(1 - Math.min(p, 1)) * 10}deg)`,
							}}
						>
							{ch}
						</span>
					);
				}),
			)}
		</div>
	);
};

/** Texte espacé qui se resserre (tracking). */
export const TrackIn: React.FC<Base & {text: string; from?: number; to?: number; dur?: number}> = ({
	frame,
	at,
	text,
	size,
	color = C.tealLight,
	weight = 700,
	from = 1.3,
	to = 0.34,
	dur = 28,
	exitAt,
	style,
}) => {
	const p = easeOut(range(frame, at, at + dur));
	const ex = exitAt === undefined ? 0 : easeIn(range(frame, exitAt, exitAt + 10));
	const sp = lerp(from, to, p);
	return (
		<div
			style={{
				fontFamily: FONT,
				fontSize: size,
				fontWeight: weight,
				color,
				letterSpacing: `${sp}em`,
				paddingLeft: `${sp}em`,
				opacity: p * (1 - ex),
				filter: p < 1 ? `blur(${(1 - p) * 8}px)` : undefined,
				whiteSpace: 'nowrap',
				...style,
			}}
		>
			{text}
		</div>
	);
};

/** Pastille qui apparaît avec un ressort. */
export const Chip: React.FC<{
	frame: number;
	at: number;
	label: string;
	color?: string;
	icon?: React.ReactNode;
	size?: number;
	light?: boolean;
	style?: React.CSSProperties;
}> = ({frame, at, label, color = C.blue400, icon, size = 30, light, style}) => {
	const p = pop(frame, at, {damping: 11, stiffness: 200, mass: 0.7});
	return (
		<div
			style={{
				display: 'inline-flex',
				alignItems: 'center',
				gap: size * 0.4,
				padding: `${size * 0.42}px ${size * 0.8}px`,
				borderRadius: 999,
				background: light ? '#fff' : 'rgba(13,32,56,.82)',
				border: `2px solid ${color}`,
				boxShadow: `0 14px 34px -10px ${color}aa, inset 0 0 22px ${color}26`,
				color: light ? C.text : '#fff',
				fontFamily: FONT,
				fontWeight: 700,
				fontSize: size,
				whiteSpace: 'nowrap',
				transform: `translateY(${(1 - Math.min(p, 1)) * 24}px) scale(${p})`,
				opacity: Math.min(1, p * 1.6),
				...style,
			}}
		>
			{icon}
			<span>{label}</span>
		</div>
	);
};

/** Reflet lumineux qui balaie un texte. */
export const Shine: React.FC<{frame: number; at: number; dur?: number; children: string; style: React.CSSProperties}> = ({
	frame,
	at,
	dur = 32,
	children,
	style,
}) => {
	const pos = lerp(130, -30, easeOut(range(frame, at, at + dur)));
	return (
		<span
			style={{
				...style,
				position: 'absolute',
				inset: 0,
				backgroundImage: 'linear-gradient(100deg, transparent 38%, rgba(255,255,255,.95) 50%, transparent 62%)',
				backgroundSize: '260% 100%',
				backgroundPosition: `${pos}% 0`,
				WebkitBackgroundClip: 'text',
				backgroundClip: 'text',
				color: 'transparent',
				pointerEvents: 'none',
			}}
		>
			{children}
		</span>
	);
};

export const counter = (frame: number, at: number, value: number, lang: Lang, dur = 42) =>
	fmtNumber(value * easeOut(range(frame, at, at + dur)), lang);

export const typed = (text: string, frame: number, at: number, cps = 1.5) =>
	Array.from(text)
		.slice(0, Math.max(0, Math.floor((frame - at) * cps)))
		.join('');

export const GradientText: React.FC<{children: React.ReactNode; style?: React.CSSProperties}> = ({children, style}) => (
	<span style={{...gradientText, ...style}}>{children}</span>
);
