import React from 'react';

type P = {size?: number; color?: string; stroke?: number; style?: React.CSSProperties};

const make =
	(paths: React.ReactNode, fill = false) =>
	({size = 28, color = 'currentColor', stroke = 2.2, style}: P) => (
		<svg
			width={size}
			height={size}
			viewBox="0 0 24 24"
			fill={fill ? color : 'none'}
			stroke={fill ? 'none' : color}
			strokeWidth={stroke}
			strokeLinecap="round"
			strokeLinejoin="round"
			style={style}
		>
			{paths}
		</svg>
	);

export const I = {
	warning: make(
		<>
			<path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z" />
			<path d="M12 9v4M12 17h.01" />
		</>,
	),
	x: make(
		<>
			<circle cx="12" cy="12" r="10" />
			<path d="m15 9-6 6M9 9l6 6" />
		</>,
	),
	table: make(
		<>
			<rect x="3" y="3" width="18" height="18" rx="2" />
			<path d="M3 9h18M3 15h18M9 3v18M15 3v18" />
		</>,
	),
	grid: make(
		<>
			<rect x="3" y="3" width="7" height="7" rx="1.5" />
			<rect x="14" y="3" width="7" height="7" rx="1.5" />
			<rect x="3" y="14" width="7" height="7" rx="1.5" />
			<rect x="14" y="14" width="7" height="7" rx="1.5" />
		</>,
	),
	box: make(
		<>
			<path d="M21 8 12 3 3 8v8l9 5 9-5z" />
			<path d="m3 8 9 5 9-5M12 13v8" />
		</>,
	),
	plus: make(<path d="M12 5v14M5 12h14" />),
	minus: make(<path d="M5 12h14" />),
	bell: make(
		<>
			<path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9" />
			<path d="M13.7 21a2 2 0 0 1-3.4 0" />
		</>,
	),
	chat: make(<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />),
	chart: make(<path d="M3 3v18h18M7 15l4-4 3 3 5-6" />),
	file: make(
		<>
			<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
			<path d="M14 2v6h6M8 13h8M8 17h6" />
		</>,
	),
	doc: make(
		<>
			<rect x="4" y="2" width="16" height="20" rx="2" />
			<path d="M8 7h8M8 11h8M8 15h5" />
		</>,
	),
	tag: make(
		<>
			<path d="M20.6 13.4 13.4 20.6a2 2 0 0 1-2.8 0L2 12V2h10l8.6 8.6a2 2 0 0 1 0 2.8z" />
			<path d="M7 7h.01" />
		</>,
	),
	truck: make(
		<>
			<path d="M1 3h15v13H1zM16 8h4l3 3v5h-7z" />
			<circle cx="5.5" cy="18.5" r="2.5" />
			<circle cx="18.5" cy="18.5" r="2.5" />
		</>,
	),
	search: make(
		<>
			<circle cx="11" cy="11" r="8" />
			<path d="m21 21-4.3-4.3" />
		</>,
	),
	check: make(<path d="M20 6 9 17l-5-5" />),
	sparkle: make(<path d="M12 2l2.2 6.8L21 11l-6.8 2.2L12 20l-2.2-6.8L3 11l6.8-2.2z" />, true),
	bolt: make(<path d="M13 2 3 14h9l-1 8 10-12h-9z" />, true),
	shield: make(<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />),
	lock: make(
		<>
			<rect x="3" y="11" width="18" height="11" rx="2" />
			<path d="M7 11V7a5 5 0 0 1 10 0v4" />
		</>,
	),
	users: make(
		<>
			<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" />
			<circle cx="9" cy="7" r="4" />
			<path d="M23 21v-2a4 4 0 0 0-3-3.9M16 3.1a4 4 0 0 1 0 7.8" />
		</>,
	),
	clock: make(
		<>
			<circle cx="12" cy="12" r="10" />
			<path d="M12 6v6l4 2" />
		</>,
	),
	archive: make(
		<>
			<rect x="2" y="3" width="20" height="5" rx="1" />
			<path d="M4 8v11a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8M10 12h4" />
		</>,
	),
	refresh: make(
		<>
			<path d="M23 4v6h-6M1 20v-6h6" />
			<path d="M3.5 9a9 9 0 0 1 14.9-3.4L23 10M1 14l4.6 4.4A9 9 0 0 0 20.5 15" />
		</>,
	),
	wifiOff: make(
		<>
			<path d="m1 1 22 22M16.7 11.1A10.9 10.9 0 0 1 19 12.6M5 12.6a10.9 10.9 0 0 1 5.2-2.5M10.7 5.1A16 16 0 0 1 22.6 9M1.4 9a15.9 15.9 0 0 1 4.7-2.9M8.5 16.1a5 5 0 0 1 7 0M12 20h.01" />
		</>,
	),
	cursor: make(<path d="M4 2l16 7-7 2-2 7z" />, true),
	download: make(<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3" />),
	trend: make(<path d="M23 6l-9.5 9.5-5-5L1 18M17 6h6v6" />),
};
