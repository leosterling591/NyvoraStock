import React from 'react';
import {AbsoluteFill} from 'remotion';
import {useScene} from '../timeline';
import {Backdrop} from '../components/Backdrop';
import {SlamWords} from '../components/Kinetic';
import {I} from '../components/Icons';
import {C, FONT} from '../theme';
import {drift, easeInOut, easeOut, lerp, pop, range} from '../lib/anim';

const HIST = [90, 84, 79, 72, 66, 60, 53, 47, 100, 94, 88, 81, 75, 68, 62, 56, 49, 43, 37, 31, 26];
const FORE = [26, 22, 18.5, 15, 11.5, 8, 4.5, 2, 0.5, 0, 0];
const X = (day: number) => 50 + day * 27.5;
const Y = (v: number) => 380 - v * 3.2;
const line = (vals: number[], start: number) => vals.map((v, i) => `${i ? 'L' : 'M'}${X(start + i).toFixed(1)} ${Y(v).toFixed(1)}`).join(' ');

const Toast: React.FC<{frame: number; at: number; color: string; icon: React.ReactNode; title: string; body: string; now: string}> = ({
	frame,
	at,
	color,
	icon,
	title,
	body,
	now,
}) => {
	const p = pop(frame, at, {damping: 14, stiffness: 150});
	return (
		<div
			style={{
				display: 'flex',
				alignItems: 'center',
				gap: 20,
				width: 640,
				padding: '22px 26px',
				borderRadius: 22,
				background: '#fff',
				fontFamily: FONT,
				borderLeft: `10px solid ${color}`,
				boxShadow: `0 30px 60px -20px rgba(0,0,0,.55), 0 0 40px -10px ${color}88`,
				transform: `perspective(1400px) translateX(${(1 - p) * 260}px) rotateY(${(1 - Math.min(p, 1)) * -40}deg)`,
				opacity: Math.min(1, p * 1.4),
			}}
		>
			<div
				style={{
					width: 64,
					height: 64,
					borderRadius: 18,
					background: `${color}22`,
					display: 'flex',
					alignItems: 'center',
					justifyContent: 'center',
					flexShrink: 0,
				}}
			>
				{icon}
			</div>
			<div style={{flex: 1}}>
				<div style={{fontSize: 27, fontWeight: 800, color: C.text}}>{title}</div>
				<div style={{fontSize: 21, color: C.muted, marginTop: 4, fontWeight: 500}}>{body}</div>
			</div>
			<div style={{fontSize: 17, color: C.muted, fontWeight: 600, alignSelf: 'flex-start'}}>{now}</div>
		</div>
	);
};

export const S4Alertes: React.FC = () => {
	const {frame, cue, s, lang} = useScene();
	const [c1, c2, c3, c4] = ['c1', 'c2', 'c3', 'c4'].map(cue);
	const d = drift(frame, 's4', 0.8);
	const draw = easeInOut(range(frame, -4, 34));
	const fore = easeInOut(range(frame, c3, c3 + 30));
	const ring = frame >= c1 ? Math.sin((frame - c1) * 1.1) * 22 * Math.exp(-(frame - c1) / 14) : 0;
	const dotP = pop(frame, c3 + 26);
	const now = lang === 'fr' ? 'à l’instant' : 'just now';
	const crossX = X(25.3);
	return (
		<AbsoluteFill>
			<Backdrop frame={frame + 900} tint={C.blue600} accent={C.amber} seed="s4" />
			<AbsoluteFill style={{transform: `translate(${d.x}px, ${d.y}px) rotate(${d.r * 0.3}deg)`}}>
				<div style={{position: 'absolute', left: 110, top: 112}}>
					<SlamWords frame={frame} at={c3} text={s.forecasts} size={96} align="flex-start" gradient />
				</div>
				<div
					style={{
						position: 'absolute',
						left: 110,
						top: 250,
						width: 960,
						height: 640,
						borderRadius: 28,
						background: '#fff',
						fontFamily: FONT,
						padding: '30px 34px',
						boxShadow: '0 60px 120px -30px rgba(0,0,0,.7)',
						transform: `perspective(1800px) rotateY(${lerp(14, 6, easeOut(range(frame, -10, 160)))}deg) rotateX(4deg)`,
					}}
				>
					<div style={{display: 'flex', alignItems: 'center', gap: 12, fontSize: 25, fontWeight: 800, color: C.text}}>
						<I.trend size={30} color={C.blue500} stroke={2.6} />
						{s.chartTitle}
					</div>
					<svg width={892} height={470} viewBox="0 0 900 470" style={{marginTop: 18}}>
						<defs>
							<linearGradient id="area4" x1="0" y1="0" x2="0" y2="1">
								<stop offset="0" stopColor={C.blue400} stopOpacity=".35" />
								<stop offset="1" stopColor={C.blue400} stopOpacity="0" />
							</linearGradient>
							<clipPath id="histclip">
								<rect x="0" y="0" width={X(20) * draw} height="470" />
							</clipPath>
							<clipPath id="foreclip">
								<rect x={X(20)} y="0" width={(X(30) - X(20)) * fore} height="470" />
							</clipPath>
						</defs>
						{[0, 1, 2, 3, 4].map((k) => (
							<line key={k} x1="40" x2="880" y1={60 + k * 80} y2={60 + k * 80} stroke="#EEF1F6" strokeWidth="2" />
						))}
						<g clipPath="url(#histclip)">
							<path d={`${line(HIST, 0)} L${X(20)} ${Y(0)} L${X(0)} ${Y(0)} Z`} fill="url(#area4)" />
							<path d={line(HIST, 0)} fill="none" stroke={C.blue500} strokeWidth="5" strokeLinejoin="round" strokeLinecap="round" />
						</g>
						<g clipPath="url(#foreclip)">
							<path
								d={`${line(FORE.map((v, i) => v + i * 1.7), 20)} ${FORE.map((_, i) => `L${X(30 - i)} ${Y(Math.max(0, FORE[10 - i] - (10 - i) * 1.5))}`).join(' ')} Z`}
								fill={C.tealLight}
								opacity=".16"
							/>
							<path d={line(FORE, 20)} fill="none" stroke={C.teal} strokeWidth="5" strokeDasharray="14 12" strokeLinecap="round" />
						</g>
						<g opacity={range(frame, 16, 26)}>
							<line x1="40" x2={40 + 840 * easeOut(range(frame, 16, 36))} y1={Y(10)} y2={Y(10)} stroke={C.red} strokeWidth="3" strokeDasharray="10 8" />
							<text x="880" y={Y(10) - 12} textAnchor="end" fontFamily={FONT} fontSize="17" fontWeight="700" fill={C.red}>
								{s.threshold}
							</text>
						</g>
						<g opacity={range(frame, 26, 34)}>
							<line x1={X(20)} x2={X(20)} y1="40" y2={Y(0)} stroke={C.navy700} strokeWidth="2.5" strokeDasharray="4 6" />
							<rect x={X(20) - 62} y="12" width="124" height="32" rx="16" fill={C.navy900} />
							<text x={X(20)} y="34" textAnchor="middle" fontFamily={FONT} fontSize="16" fontWeight="700" fill="#fff">
								{s.today}
							</text>
						</g>
						{dotP > 0.01 ? (
							<g>
								<circle cx={crossX} cy={Y(10)} r={14 + 26 * ((frame / 18) % 1)} fill={C.red} opacity={0.35 * (1 - ((frame / 18) % 1))} />
								<circle cx={crossX} cy={Y(10)} r={12 * dotP} fill={C.red} stroke="#fff" strokeWidth="4" />
								<g transform={`translate(${crossX - 310 + 165}, ${Y(10) - 120 + 28}) scale(${Math.min(1, dotP)}) translate(-165, -28)`}>
									<rect width="330" height="56" rx="14" fill={C.red} />
									<text x="165" y="36" textAnchor="middle" fontFamily={FONT} fontSize="20" fontWeight="800" fill="#fff">
										{s.stockoutIn}
									</text>
								</g>
							</g>
						) : null}
						{[0, 5, 10, 15, 20, 25, 30].map((day) => (
							<text key={day} x={X(day)} y="425" textAnchor="middle" fontFamily={FONT} fontSize="15" fill={C.muted} fontWeight="600">
								{lang === 'fr' ? `J${day - 20 >= 0 ? '+' : ''}${day - 20}` : `D${day - 20 >= 0 ? '+' : ''}${day - 20}`}
							</text>
						))}
					</svg>
					<div
						style={{
							position: 'absolute',
							right: 40,
							bottom: 36,
							display: 'flex',
							alignItems: 'center',
							gap: 12,
							padding: '16px 26px',
							borderRadius: 16,
							background: `linear-gradient(90deg, ${C.teal}, ${C.blue500})`,
							color: '#fff',
							fontWeight: 800,
							fontSize: 24,
							boxShadow: `0 20px 40px -12px ${C.teal}`,
							transform: `scale(${pop(frame, c4)})`,
						}}
					>
						<I.truck size={28} color="#fff" />
						{s.orderNow}
					</div>
				</div>
				<div style={{position: 'absolute', left: 1150, top: 112, display: 'flex', alignItems: 'center', gap: 26}}>
					<div style={{transform: `rotate(${ring}deg) scale(${pop(frame, c1 - 4)})`, transformOrigin: '50% 10%'}}>
						<I.bell size={84} color={C.amber} stroke={2.4} />
					</div>
					<SlamWords frame={frame} at={c1} text={s.alerts} size={96} align="flex-start" />
				</div>
				<div style={{position: 'absolute', left: 1150, top: 290, display: 'flex', flexDirection: 'column', gap: 26}}>
					<Toast frame={frame} at={c1 + 2} color={C.amber} icon={<I.warning size={34} color={C.amber} />} title={s.toasts[0][0]} body={s.toasts[0][1]} now={now} />
					<Toast frame={frame} at={c2} color={C.red} icon={<I.x size={34} color={C.red} />} title={s.toasts[1][0]} body={s.toasts[1][1]} now={now} />
					<Toast frame={frame} at={c4 + 4} color={C.teal} icon={<I.refresh size={32} color={C.teal} />} title={s.toasts[2][0]} body={s.toasts[2][1]} now={now} />
				</div>
			</AbsoluteFill>
		</AbsoluteFill>
	);
};
