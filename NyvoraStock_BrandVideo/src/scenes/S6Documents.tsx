import React from 'react';
import {AbsoluteFill} from 'remotion';
import {useScene} from '../timeline';
import {Backdrop} from '../components/Backdrop';
import {GradientText} from '../components/Kinetic';
import {I} from '../components/Icons';
import {LogoMark} from '../components/Logo';
import {C, FONT, Strings} from '../theme';
import {easeInOut, easeOut, lerp, pop, range} from '../lib/anim';

type Kind = 'proforma' | 'delivery' | 'warranty' | 'report';
const KINDS: Kind[] = ['proforma', 'delivery', 'warranty', 'report'];
const COLORS = [C.blue500, C.navy700, C.teal, C.green];
const ICONS = [I.file, I.truck, I.shield, I.table];

const Lines: React.FC<{n: number; w?: number[]}> = ({n, w = [92, 78, 85, 64, 88, 70]}) => (
	<div style={{display: 'flex', flexDirection: 'column', gap: 9}}>
		{new Array(n).fill(0).map((_, i) => (
			<div key={i} style={{height: 9, width: `${w[i % w.length]}%`, borderRadius: 5, background: '#E6ECF4'}} />
		))}
	</div>
);

const Paper: React.FC<{kind: Kind; s: Strings; color: string}> = ({kind, s, color}) => {
	const t = s.docs;
	const title = {proforma: t.proforma, delivery: t.delivery, warranty: t.warranty, report: t.report}[kind];
	return (
		<div
			style={{
				width: 380,
				height: 500,
				borderRadius: 18,
				background: '#fff',
				overflow: 'hidden',
				fontFamily: FONT,
				boxShadow: '0 40px 80px -24px rgba(0,0,0,.65)',
				display: 'flex',
				flexDirection: 'column',
			}}
		>
			<div style={{background: color, padding: '18px 22px', color: '#fff'}}>
				<div style={{display: 'flex', alignItems: 'center', gap: 8, fontSize: 14, fontWeight: 800, opacity: 0.9}}>
					<div style={{background: '#fff', borderRadius: 7, padding: '3px 4px', display: 'flex'}}>
						<LogoMark size={24} />
					</div>
					NyvoraStock
					{kind === 'report' ? (
						<span style={{marginLeft: 'auto', background: '#fff', color: C.green, borderRadius: 6, padding: '2px 8px', fontSize: 13}}>XLSX</span>
					) : (
						<span style={{marginLeft: 'auto', background: 'rgba(255,255,255,.2)', borderRadius: 6, padding: '2px 8px', fontSize: 13}}>PDF</span>
					)}
				</div>
				<div style={{fontSize: 21, fontWeight: 900, marginTop: 12, letterSpacing: '0.02em'}}>{title}</div>
			</div>
			<div style={{padding: '18px 22px', flex: 1, display: 'flex', flexDirection: 'column', gap: 14}}>
				{kind === 'proforma' ? (
					<>
						<div style={{fontSize: 14, fontWeight: 700, color: C.text}}>{t.client}</div>
						<div style={{fontSize: 12, color: C.muted, fontWeight: 600}}>N° PF-2026-0142</div>
						{[
							['Riz 25 kg', '40', '520 000'],
							['Huile 1 L', '120', '300 000'],
							['Sucre 1 kg', '80', '72 000'],
							['Savon', '150', '353 000'],
						].map((r) => (
							<div key={r[0]} style={{display: 'grid', gridTemplateColumns: '1.5fr .6fr 1fr', fontSize: 13.5, color: C.text, borderBottom: '1px solid #EEF1F6', paddingBottom: 7}}>
								<span>{r[0]}</span>
								<span style={{color: C.muted}}>{r[1]}</span>
								<span style={{textAlign: 'right', fontWeight: 700}}>{r[2]}</span>
							</div>
						))}
						<div style={{marginTop: 'auto', display: 'flex', justifyContent: 'space-between', background: `${color}14`, borderRadius: 10, padding: '10px 12px'}}>
							<span style={{fontSize: 14, fontWeight: 700, color: C.muted}}>{t.total}</span>
							<span style={{fontSize: 16, fontWeight: 900, color}}>1 245 000 FCFA</span>
						</div>
					</>
				) : null}
				{kind === 'delivery' ? (
					<>
						<Lines n={2} w={[70, 50]} />
						{[0, 1, 2, 3].map((i) => (
							<div key={i} style={{display: 'flex', alignItems: 'center', gap: 10}}>
								<div style={{width: 20, height: 20, borderRadius: 6, background: C.green, display: 'flex', alignItems: 'center', justifyContent: 'center'}}>
									<I.check size={14} color="#fff" stroke={3.4} />
								</div>
								<div style={{flex: 1, height: 9, borderRadius: 5, background: '#E6ECF4'}} />
								<span style={{fontSize: 13, fontWeight: 700, color: C.muted}}>
									{t.qty} {[40, 120, 80, 150][i]}
								</span>
							</div>
						))}
						<div style={{marginTop: 'auto', border: '2px dashed #CBD5E1', borderRadius: 10, height: 74, padding: 8, fontSize: 12, color: C.muted, fontWeight: 600}}>
							{t.signature}
							<svg width="160" height="40" viewBox="0 0 160 40">
								<path d="M5 30 C 25 5, 35 40, 55 18 S 85 30, 100 12 S 130 35, 155 10" fill="none" stroke={C.navy700} strokeWidth="2.5" />
							</svg>
						</div>
					</>
				) : null}
				{kind === 'warranty' ? (
					<>
						<div style={{display: 'flex', justifyContent: 'center', margin: '6px 0'}}>
							<div
								style={{
									width: 112,
									height: 112,
									borderRadius: '50%',
									background: `conic-gradient(from 0deg, ${color}, ${C.tealLight}, ${color})`,
									display: 'flex',
									alignItems: 'center',
									justifyContent: 'center',
									boxShadow: `0 10px 24px -8px ${color}`,
								}}
							>
								<div style={{width: 86, height: 86, borderRadius: '50%', background: '#fff', display: 'flex', alignItems: 'center', justifyContent: 'center'}}>
									<I.shield size={46} color={color} stroke={2.6} />
								</div>
							</div>
						</div>
						<div style={{textAlign: 'center', fontSize: 18, fontWeight: 800, color}}>{t.warrantyText}</div>
						<Lines n={4} w={[100, 88, 94, 60]} />
					</>
				) : null}
				{kind === 'report' ? (
					<>
						<div style={{display: 'grid', gridTemplateColumns: '1.6fr 1fr 1fr 1fr', gap: 3}}>
							{new Array(24).fill(0).map((_, i) => (
								<div
									key={i}
									style={{
										height: 22,
										borderRadius: 3,
										background: i < 4 ? `${color}33` : i % 4 === 0 ? '#EEF3F8' : '#F6F8FB',
										fontSize: 11,
										color: C.text,
										fontWeight: i < 4 ? 800 : 600,
										padding: '3px 5px',
									}}
								>
									{i < 4 ? ['A', 'B', 'C', 'D'][i] : i % 4 === 0 ? '' : String((i * 37) % 900)}
								</div>
							))}
						</div>
						<div style={{display: 'flex', alignItems: 'flex-end', gap: 10, height: 110, padding: '0 8px', marginTop: 'auto'}}>
							{[45, 70, 55, 90, 65, 80].map((h, i) => (
								<div key={i} style={{flex: 1, height: `${h}%`, borderRadius: 5, background: i % 2 ? color : `${color}88`}} />
							))}
						</div>
					</>
				) : null}
			</div>
		</div>
	);
};

const FAN = [
	{x: -330, y: 34, z: 0, rz: -13, ry: 14},
	{x: -112, y: 4, z: 50, rz: -4.5, ry: 6},
	{x: 112, y: 4, z: 100, rz: 4.5, ry: -6},
	{x: 330, y: 34, z: 150, rz: 13, ry: -14},
];

export const S6Documents: React.FC = () => {
	const {frame, cue, s, duration} = useScene();
	const cues = ['c1', 'c2', 'c3', 'c4'].map(cue);
	const click = cue('c5');
	const orbit = easeInOut(range(frame, -10, duration));
	const cursorP = easeInOut(range(frame, click - 22, click - 2));
	const press = frame >= click ? Math.exp(-(frame - click) / 5) : 0;
	return (
		<AbsoluteFill>
			<Backdrop frame={frame + 1500} tint={C.blue600} accent={C.green} seed="s6" />
			<div style={{position: 'absolute', left: 110, top: 230, display: 'flex', flexDirection: 'column', gap: 22}}>
				{s.docsList.map((label, i) => {
					const p = pop(frame, cues[i], {damping: 13, stiffness: 190});
					const Icon = ICONS[i];
					return (
						<div
							key={label}
							style={{
								display: 'flex',
								alignItems: 'center',
								gap: 22,
								opacity: Math.min(1, p * 1.5),
								transform: `translateX(${(1 - Math.min(p, 1)) * -80}px)`,
							}}
						>
							<div
								style={{
									width: 76,
									height: 76,
									borderRadius: 22,
									background: `${COLORS[i] === C.navy700 ? C.blue600 : COLORS[i]}2E`,
									border: `2px solid ${COLORS[i] === C.navy700 ? C.blue400 : COLORS[i]}`,
									display: 'flex',
									alignItems: 'center',
									justifyContent: 'center',
									transform: `scale(${p})`,
								}}
							>
								<Icon size={40} color={COLORS[i] === C.navy700 ? C.blue400 : COLORS[i] === C.green ? '#3FD39E' : COLORS[i] === C.teal ? C.tealLight : '#7DB8EE'} />
							</div>
							<div style={{fontFamily: FONT, fontSize: 64, fontWeight: 800, color: '#fff', letterSpacing: '-0.02em'}}>{label}</div>
						</div>
					);
				})}
				<div style={{marginTop: 30, display: 'flex', gap: 22, fontFamily: FONT, fontSize: 104, fontWeight: 900, letterSpacing: '-0.03em'}}>
					{s.oneClick.map((w, i) => {
						const p = pop(frame, click - 3 + i * 4, {damping: 11, stiffness: 220, mass: 0.7});
						return (
							<span
								key={w}
								style={{
									display: 'inline-block',
									color: '#fff',
									opacity: Math.min(1, p * 2),
									transform: `scale(${lerp(2.2, 1, p)})`,
									filter: p < 0.95 ? `blur(${(1 - Math.min(p, 1)) * 14}px)` : undefined,
								}}
							>
								{i === 1 ? <GradientText>{w}</GradientText> : w}
							</span>
						);
					})}
				</div>
			</div>
			<div style={{position: 'absolute', left: 1240, top: 560, perspective: 2200}}>
				<div
					style={{
						transformStyle: 'preserve-3d',
						transform: `rotateX(${8 + Math.sin(frame / 40) * 2}deg) rotateY(${lerp(20, -12, orbit)}deg) translateY(${Math.sin(frame / 30) * 10}px)`,
					}}
				>
					{KINDS.map((kind, i) => {
						const f = FAN[i];
						const p = pop(frame, cues[i] - 2, {damping: 15, stiffness: 120});
						const pulse = frame >= click + 3 + i * 3 ? 1 + 0.06 * Math.exp(-(frame - click - 3 - i * 3) / 6) : 1;
						const badge = pop(frame, click + 4 + i * 3, {damping: 10, stiffness: 220});
						return (
							<div
								key={kind}
								style={{
									position: 'absolute',
									left: -190,
									top: -250,
									opacity: Math.min(1, p * 1.6),
									transform: `translate3d(${f.x}px, ${lerp(620, f.y, p)}px, ${lerp(-900, f.z, p)}px) rotateX(${lerp(75, 0, p)}deg) rotateY(${f.ry}deg) rotateZ(${lerp(f.rz * 3, f.rz, p)}deg) scale(${pulse})`,
									transformStyle: 'preserve-3d',
								}}
							>
								<Paper kind={kind} s={s} color={COLORS[i]} />
								<div
									style={{
										position: 'absolute',
										right: -16,
										top: -16,
										width: 52,
										height: 52,
										borderRadius: '50%',
										background: C.green,
										border: '4px solid #fff',
										display: 'flex',
										alignItems: 'center',
										justifyContent: 'center',
										transform: `scale(${badge})`,
										boxShadow: `0 8px 20px -6px ${C.green}`,
									}}
								>
									<I.check size={28} color="#fff" stroke={3.6} />
								</div>
							</div>
						);
					})}
					<div
						style={{
							position: 'absolute',
							left: -150,
							top: 300,
							transform: `translateZ(260px) scale(${(1 - 0.08 * press) * pop(frame, click - 26)})`,
							display: 'flex',
							alignItems: 'center',
							gap: 14,
							width: 300,
							justifyContent: 'center',
							padding: '20px 0',
							borderRadius: 18,
							background: `linear-gradient(90deg, ${C.blue500}, ${C.teal})`,
							color: '#fff',
							fontFamily: FONT,
							fontWeight: 800,
							fontSize: 26,
							boxShadow: `0 24px 50px -14px ${C.blue400}`,
						}}
					>
						<I.download size={28} color="#fff" />
						{s.docs.generate}
						{frame >= click ? (
							<div
								style={{
									position: 'absolute',
									left: 150 - 40,
									top: 37 - 40,
									width: 80,
									height: 80,
									borderRadius: '50%',
									border: '4px solid #fff',
									transform: `scale(${1 + 3 * easeOut(range(frame, click, click + 16))})`,
									opacity: 1 - range(frame, click, click + 16),
								}}
							/>
						) : null}
					</div>
					{frame >= click - 24 ? (
						<div
							style={{
								position: 'absolute',
								left: lerp(420, 20, cursorP),
								top: lerp(560, 360, cursorP),
								transform: `translateZ(300px) scale(${1 - 0.15 * press})`,
								filter: 'drop-shadow(0 6px 10px rgba(0,0,0,.5))',
							}}
						>
							<I.cursor size={54} color="#fff" />
						</div>
					) : null}
				</div>
			</div>
		</AbsoluteFill>
	);
};
