import React from 'react';
import {AbsoluteFill} from 'remotion';
import {evolvePath} from '@remotion/paths';
import {useScene} from '../timeline';
import {Backdrop} from '../components/Backdrop';
import {GradientText} from '../components/Kinetic';
import {I} from '../components/Icons';
import {Burst} from './S2Logo';
import {C, FONT} from '../theme';
import {easeInOut, easeOut, lerp, pop, range} from '../lib/anim';

const SHIELD = 'M210 20 L380 82 L380 250 C380 370 300 440 210 480 C120 440 40 370 40 250 L40 82 Z';

const Card: React.FC<{frame: number; at: number; icon: React.ReactNode; title: string; sub: string; color: string; children?: React.ReactNode; from: number}> = ({
	frame,
	at,
	icon,
	title,
	sub,
	color,
	children,
	from,
}) => {
	const p = pop(frame, at, {damping: 14, stiffness: 160});
	return (
		<div
			style={{
				width: 470,
				padding: '24px 26px',
				borderRadius: 24,
				background: 'linear-gradient(160deg, rgba(22,50,79,.92), rgba(11,27,49,.92))',
				border: `2px solid ${color}66`,
				boxShadow: `0 30px 60px -20px rgba(0,0,0,.7), 0 0 40px -14px ${color}`,
				fontFamily: FONT,
				opacity: Math.min(1, p * 1.5),
				transform: `perspective(1400px) translateX(${(1 - Math.min(p, 1)) * from}px) rotateY(${(1 - Math.min(p, 1)) * (from > 0 ? -35 : 35)}deg) scale(${lerp(0.85, 1, Math.min(p, 1))})`,
			}}
		>
			<div style={{display: 'flex', alignItems: 'center', gap: 16}}>
				<div style={{width: 58, height: 58, borderRadius: 16, background: `${color}26`, display: 'flex', alignItems: 'center', justifyContent: 'center'}}>
					{icon}
				</div>
				<div>
					<div style={{fontSize: 27, fontWeight: 800, color: '#fff'}}>{title}</div>
					<div style={{fontSize: 19, color: '#9DB3CC', fontWeight: 600, marginTop: 2}}>{sub}</div>
				</div>
			</div>
			{children}
		</div>
	);
};

export const S8Securite: React.FC = () => {
	const {frame, cue, s, lang} = useScene();
	const [c1, c2, c3, c4] = ['c1', 'c2', 'c3', 'c4'].map(cue);
	const draw = evolvePath(easeInOut(range(frame, -6, 28)), SHIELD);
	const fill = range(frame, 14, 34);
	const close = pop(frame, c4 - 4, {damping: 9, stiffness: 260, mass: 0.6});
	const flash = frame >= c4 - 2 ? Math.exp(-(frame - c4 + 2) / 8) : 0;
	const tiltY = Math.sin(frame / 35) * 10;
	const titleP = [pop(frame, c4, {damping: 12, stiffness: 200}), pop(frame, c4 + 6, {damping: 12, stiffness: 200})];
	const backup = easeOut(range(frame, c3, c3 + 30));
	return (
		<AbsoluteFill>
			<Backdrop frame={frame + 2100} tint={C.blue600} accent={C.teal} seed="s8" />
			<div style={{position: 'absolute', left: 960, top: 470}}>
				{[0, 1, 2, 3].map((k) => (
					<div
						key={k}
						style={{
							position: 'absolute',
							left: -(260 + k * 70),
							top: -(260 + k * 70),
							width: 2 * (260 + k * 70),
							height: 2 * (260 + k * 70),
							borderRadius: '50%',
							border: `2px ${k % 2 ? 'dashed' : 'solid'} ${k % 2 ? C.tealLight : C.blue400}`,
							opacity: 0.32 - k * 0.05,
							transform: `rotate(${frame * (k % 2 ? -0.5 : 0.35) + k * 20}deg)`,
						}}
					/>
				))}
				<div
					style={{
						position: 'absolute',
						left: -520,
						top: -520,
						width: 1040,
						height: 1040,
						borderRadius: '50%',
						background: `conic-gradient(from ${frame * 4}deg, rgba(60,216,198,.28), transparent 18%, transparent 100%)`,
						maskImage: 'radial-gradient(circle, black 30%, transparent 70%)',
						WebkitMaskImage: 'radial-gradient(circle, black 30%, transparent 70%)',
					}}
				/>
			</div>
			<Burst frame={frame} at={c4} x={960} y={470} seed="s8b" count={22} />
			<div
				style={{
					position: 'absolute',
					left: 960 - 210,
					top: 470 - 250,
					width: 420,
					height: 500,
					transform: `perspective(1600px) rotateY(${tiltY}deg) scale(${1 + 0.05 * flash})`,
					filter: `drop-shadow(0 0 ${30 + 50 * flash}px ${C.blue400})`,
				}}
			>
				<svg width={420} height={500} viewBox="0 0 420 500">
					<defs>
						<linearGradient id="shieldfill" x1="0" y1="0" x2="1" y2="1">
							<stop offset="0" stopColor={C.blue400} />
							<stop offset="0.55" stopColor={C.blue600} />
							<stop offset="1" stopColor={C.teal} />
						</linearGradient>
					</defs>
					<path d={SHIELD} fill="url(#shieldfill)" opacity={fill} />
					<path d={SHIELD} fill="none" stroke="#CFE6FF" strokeWidth={8} strokeLinejoin="round" strokeDasharray={draw.strokeDasharray} strokeDashoffset={draw.strokeDashoffset} />
					<g transform="translate(210 255)" opacity={range(frame, 22, 32)}>
						<path
							d="M-48 -10 L-48 -52 A48 48 0 0 1 48 -52 L48 -10"
							fill="none"
							stroke="#fff"
							strokeWidth={18}
							strokeLinecap="round"
							transform={`translate(0 ${lerp(-34, 0, Math.min(close, 1.2))})`}
						/>
						<rect x={-78} y={-14} width={156} height={124} rx={22} fill="#fff" />
						<circle cx={0} cy={36} r={15} fill={C.blue600} />
						<rect x={-6} y={40} width={12} height={34} rx={6} fill={C.blue600} />
					</g>
				</svg>
			</div>
			<div style={{position: 'absolute', left: 120, top: 390}}>
				<Card frame={frame} at={c1} from={-160} color={C.blue400} icon={<I.users size={32} color={C.blue400} />} title={s.secCards[0][0]} sub={s.secCards[0][1]}>
					<div style={{display: 'flex', gap: 12, marginTop: 18}}>
						{(lang === 'fr' ? ['Administrateur', 'Opérateur'] : ['Administrator', 'Operator']).map((r, i) => (
							<span
								key={r}
								style={{
									padding: '8px 16px',
									borderRadius: 999,
									fontSize: 18,
									fontWeight: 700,
									color: i ? C.tealLight : '#9CCBF5',
									background: i ? 'rgba(60,216,198,.14)' : 'rgba(63,148,217,.16)',
									transform: `scale(${pop(frame, c1 + 8 + i * 5)})`,
								}}
							>
								{r}
							</span>
						))}
					</div>
				</Card>
			</div>
			<div style={{position: 'absolute', left: 1330, top: 190}}>
				<Card frame={frame} at={c2} from={160} color={C.purple} icon={<I.clock size={32} color="#B79BFF" />} title={s.secCards[1][0]} sub={s.secCards[1][1]}>
					<div style={{display: 'flex', flexDirection: 'column', gap: 10, marginTop: 16}}>
						{[0, 1, 2].map((i) => (
							<div key={i} style={{display: 'flex', alignItems: 'center', gap: 12, opacity: range(frame, c2 + 6 + i * 5, c2 + 12 + i * 5)}}>
								<i style={{width: 10, height: 10, borderRadius: '50%', background: ['#B79BFF', C.tealLight, C.blue400][i]}} />
								<div style={{height: 10, flex: 1, borderRadius: 5, background: 'rgba(255,255,255,.12)', maxWidth: [300, 240, 280][i]}} />
								<span style={{fontSize: 15, color: '#7F98B4', fontWeight: 700}}>{['12:04', '11:47', '11:30'][i]}</span>
							</div>
						))}
					</div>
				</Card>
			</div>
			<div style={{position: 'absolute', left: 1330, top: 520}}>
				<Card frame={frame} at={c3} from={160} color={C.tealLight} icon={<I.archive size={32} color={C.tealLight} />} title={s.secCards[2][0]} sub={s.secCards[2][1]}>
					<div style={{display: 'flex', alignItems: 'center', gap: 14, marginTop: 18}}>
						<div style={{flex: 1, height: 12, borderRadius: 6, background: 'rgba(255,255,255,.12)', overflow: 'hidden'}}>
							<div style={{width: `${backup * 100}%`, height: '100%', borderRadius: 6, background: `linear-gradient(90deg, ${C.teal}, ${C.tealLight})`}} />
						</div>
						<div
							style={{
								width: 34,
								height: 34,
								borderRadius: '50%',
								background: C.green,
								display: 'flex',
								alignItems: 'center',
								justifyContent: 'center',
								transform: `scale(${pop(frame, c3 + 28)})`,
							}}
						>
							<I.check size={20} color="#fff" stroke={3.6} />
						</div>
					</div>
				</Card>
			</div>
			<div
				style={{
					position: 'absolute',
					left: 0,
					right: 0,
					top: 800,
					display: 'flex',
					justifyContent: 'center',
					gap: 26,
					fontFamily: FONT,
					fontSize: 92,
					fontWeight: 900,
					letterSpacing: '-0.03em',
				}}
			>
				{s.security.map((w, i) => (
					<span
						key={w}
						style={{
							display: 'inline-block',
							color: '#fff',
							opacity: Math.min(1, titleP[i] * 2),
							transform: `translateY(${(1 - Math.min(titleP[i], 1)) * 40}px) scale(${lerp(1.8, 1, titleP[i])})`,
							filter: titleP[i] < 0.95 ? `blur(${(1 - Math.min(titleP[i], 1)) * 12}px)` : undefined,
						}}
					>
						{i === 1 ? <GradientText>{w}</GradientText> : w}
					</span>
				))}
			</div>
		</AbsoluteFill>
	);
};
