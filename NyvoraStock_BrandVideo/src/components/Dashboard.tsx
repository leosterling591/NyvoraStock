import React from 'react';
import {C, FONT, Lang, Strings} from '../theme';
import {counter} from './Kinetic';
import {I} from './Icons';
import {LogoMark} from './Logo';
import {easeOut, lerp, pop, range} from '../lib/anim';

const NAV_ICONS = [I.grid, I.box, I.plus, I.minus, I.bell, I.chat, I.file, I.doc];

const statusColor = (row: string[]) => (row[2] === '0' ? C.red : Number(row[2]) < 10 ? C.amber : C.green);

/** Maquette animée du tableau de bord NyvoraStock (reprend les couleurs de l'application). */
export const Dashboard: React.FC<{
	frame: number;
	s: Strings;
	lang: Lang;
	inAt: number;
	outAt: number;
	activeNav: number;
}> = ({frame, s, lang, inAt, outAt, activeNav}) => {
	const d = s.dash;
	const kpis = [
		{v: 1248, color: C.blue500, icon: I.box},
		{v: 36, color: C.teal, icon: I.truck},
		{v: 18450000, color: C.purple, icon: I.trend, suffix: ' FCFA'},
		{v: 412, color: C.green, icon: I.users},
	];
	const bars = [
		[62, 40],
		[48, 55],
		[80, 38],
		[70, 62],
		[95, 45],
		[58, 30],
		[40, 22],
	];
	const stockOf = (i: number, base: string) => {
		const n = Number(base);
		if (i === 2) return Math.round(n + 120 * easeOut(range(frame, inAt, inAt + 18)));
		if (i === 3) return Math.round(n - 35 * easeOut(range(frame, outAt, outAt + 18)));
		return n;
	};
	return (
		<div
			style={{
				width: 1180,
				height: 700,
				borderRadius: 26,
				overflow: 'hidden',
				display: 'flex',
				background: C.bg,
				fontFamily: FONT,
				boxShadow: '0 60px 120px -30px rgba(0,0,0,.7), 0 0 0 1px rgba(255,255,255,.08)',
			}}
		>
			<div style={{width: 232, background: C.navy900, padding: '26px 18px', display: 'flex', flexDirection: 'column', gap: 6}}>
				<div style={{display: 'flex', alignItems: 'center', gap: 10, marginBottom: 22, paddingLeft: 6}}>
					<LogoMark size={40} />
					<div style={{color: '#fff', fontWeight: 800, fontSize: 21}}>
						Nyvora<span style={{color: C.blue400}}>Stock</span>
					</div>
				</div>
				{d.nav.map((label, i) => {
					const Icon = NAV_ICONS[i];
					const active = i === activeNav;
					return (
						<div
							key={label}
							style={{
								display: 'flex',
								alignItems: 'center',
								gap: 12,
								padding: '11px 12px',
								borderRadius: 11,
								color: active ? '#fff' : '#9DB3CC',
								background: active ? `linear-gradient(90deg, ${C.blue500}, ${C.blue600})` : 'transparent',
								fontSize: 15.5,
								fontWeight: active ? 700 : 500,
								boxShadow: active ? `0 8px 18px -8px ${C.blue400}` : undefined,
							}}
						>
							<Icon size={19} color={active ? '#fff' : '#7F98B4'} />
							{label}
						</div>
					);
				})}
			</div>
			<div style={{flex: 1, padding: '24px 28px', display: 'flex', flexDirection: 'column', gap: 18}}>
				<div style={{display: 'flex', alignItems: 'center', justifyContent: 'space-between'}}>
					<div style={{fontSize: 27, fontWeight: 800, color: C.text}}>{d.title}</div>
					<div style={{display: 'flex', alignItems: 'center', gap: 14}}>
						<div
							style={{
								width: 290,
								height: 42,
								borderRadius: 12,
								background: '#fff',
								border: `1px solid ${C.border}`,
								display: 'flex',
								alignItems: 'center',
								gap: 10,
								padding: '0 14px',
								color: C.muted,
								fontSize: 15,
							}}
						>
							<I.search size={18} color={C.muted} />
							{d.search}
						</div>
						<div
							style={{
								width: 42,
								height: 42,
								borderRadius: '50%',
								background: `linear-gradient(135deg, ${C.blue400}, ${C.teal})`,
								color: '#fff',
								fontWeight: 800,
								display: 'flex',
								alignItems: 'center',
								justifyContent: 'center',
							}}
						>
							A
						</div>
					</div>
				</div>
				<div style={{display: 'flex', gap: 14}}>
					{kpis.map((k, i) => {
						const p = pop(frame, 2 + i * 4, {damping: 16});
						const Icon = k.icon;
						return (
							<div
								key={i}
								style={{
									flex: i === 2 ? 1.45 : 1,
									background: '#fff',
									borderRadius: 16,
									padding: '16px 16px',
									border: `1px solid ${C.border}`,
									boxShadow: '0 2px 4px rgba(16,36,63,.05), 0 8px 20px -6px rgba(16,36,63,.14)',
									transform: `translateY(${(1 - p) * 30}px)`,
									opacity: Math.min(1, p * 1.5),
								}}
							>
								<div style={{display: 'flex', alignItems: 'center', gap: 10, color: C.muted, fontSize: 14, fontWeight: 600}}>
									<div
										style={{
											width: 32,
											height: 32,
											borderRadius: 9,
											background: `${k.color}1F`,
											display: 'flex',
											alignItems: 'center',
											justifyContent: 'center',
										}}
									>
										<Icon size={18} color={k.color} />
									</div>
									{d.kpis[i]}
								</div>
								<div style={{fontSize: i === 2 ? 27 : 31, fontWeight: 800, color: C.text, marginTop: 10, whiteSpace: 'nowrap'}}>
									{counter(frame, 4 + i * 4, k.v, lang, 46)}
									{k.suffix ? <span style={{fontSize: 17, color: C.muted, fontWeight: 700}}>{k.suffix}</span> : null}
								</div>
							</div>
						);
					})}
				</div>
				<div style={{display: 'flex', gap: 16, flex: 1}}>
					<div
						style={{
							width: 340,
							background: '#fff',
							borderRadius: 16,
							border: `1px solid ${C.border}`,
							padding: 18,
							display: 'flex',
							flexDirection: 'column',
						}}
					>
						<div style={{fontWeight: 800, fontSize: 17, color: C.text}}>{d.moves}</div>
						<div style={{display: 'flex', gap: 14, fontSize: 13, color: C.muted, marginTop: 6, fontWeight: 600}}>
							<span style={{display: 'flex', alignItems: 'center', gap: 6}}>
								<i style={{width: 10, height: 10, borderRadius: 3, background: C.blue500}} />
								{d.inLbl}
							</span>
							<span style={{display: 'flex', alignItems: 'center', gap: 6}}>
								<i style={{width: 10, height: 10, borderRadius: 3, background: C.tealLight}} />
								{d.outLbl}
							</span>
						</div>
						<div style={{flex: 1, display: 'flex', alignItems: 'flex-end', gap: 12, paddingTop: 12}}>
							{bars.map(([a, b], i) => {
								const g = easeOut(range(frame, 8 + i * 4, 34 + i * 4));
								const boost = i === 4 ? 1 + 0.25 * easeOut(range(frame, inAt, inAt + 14)) : 1;
								return (
									<div key={i} style={{flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 8}}>
										<div style={{display: 'flex', alignItems: 'flex-end', gap: 4, height: 230}}>
											<div style={{width: 12, height: `${a * g * boost * 0.92}%`, borderRadius: 5, background: `linear-gradient(${C.blue400}, ${C.blue600})`}} />
											<div style={{width: 12, height: `${b * g * 0.92}%`, borderRadius: 5, background: `linear-gradient(${C.tealLight}, ${C.teal})`}} />
										</div>
										<div style={{fontSize: 12, color: C.muted, fontWeight: 600}}>{d.days[i]}</div>
									</div>
								);
							})}
						</div>
					</div>
					<div style={{flex: 1, background: '#fff', borderRadius: 16, border: `1px solid ${C.border}`, padding: '18px 18px 8px'}}>
						<div style={{fontWeight: 800, fontSize: 17, color: C.text, marginBottom: 10}}>{d.products}</div>
						<div
							style={{
								display: 'grid',
								gridTemplateColumns: '1.7fr 1.1fr .6fr 1fr',
								fontSize: 13,
								color: C.muted,
								fontWeight: 700,
								padding: '8px 10px',
								background: '#F7FAFD',
								borderRadius: 9,
							}}
						>
							{d.cols.map((c) => (
								<div key={c}>{c}</div>
							))}
						</div>
						{d.rows.map((row, i) => {
							const p = easeOut(range(frame, 10 + i * 5, 26 + i * 5));
							const col = statusColor(row);
							const flash =
								(i === 2 ? Math.exp(-Math.max(0, frame - inAt) / 10) * (frame >= inAt ? 1 : 0) : 0) +
								(i === 3 ? Math.exp(-Math.max(0, frame - outAt) / 10) * (frame >= outAt ? 1 : 0) : 0);
							return (
								<div
									key={row[0]}
									style={{
										display: 'grid',
										gridTemplateColumns: '1.7fr 1.1fr .6fr 1fr',
										alignItems: 'center',
										fontSize: 15,
										color: C.text,
										padding: '11px 10px',
										borderBottom: `1px solid #EEF1F6`,
										transform: `translateX(${(1 - p) * 60}px)`,
										opacity: p,
										background: flash > 0.02 ? `rgba(${i === 2 ? '23,165,124' : '229,72,77'},${0.18 * flash})` : undefined,
									}}
								>
									<div style={{fontWeight: 700}}>{row[0]}</div>
									<div style={{color: C.muted}}>{row[1]}</div>
									<div style={{fontWeight: 800}}>{stockOf(i, row[2])}</div>
									<div>
										<span
											style={{
												display: 'inline-block',
												padding: '4px 11px',
												borderRadius: 999,
												fontSize: 12.5,
												fontWeight: 700,
												color: col,
												background: `${col}1F`,
											}}
										>
											{row[3]}
										</span>
									</div>
								</div>
							);
						})}
					</div>
				</div>
			</div>
		</div>
	);
};

export const tilt = (frame: number, length: number) => {
	const t = easeOut(range(frame, -10, length));
	return {
		rx: lerp(16, 5, t),
		ry: lerp(-30, -11, t),
		z: lerp(-260, 0, t),
	};
};
