import {spring} from 'remotion';
import {noise2D} from '@remotion/noise';

export const FPS = 30;
export const W = 1920;
export const H = 1080;

export const clamp01 = (x: number) => Math.min(1, Math.max(0, x));
export const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
export const range = (x: number, a: number, b: number) => clamp01((x - a) / (b - a));
export const smooth = (a: number, b: number, x: number) => {
	const t = range(x, a, b);
	return t * t * (3 - 2 * t);
};
export const easeOut = (t: number) => 1 - Math.pow(1 - clamp01(t), 3);
export const easeIn = (t: number) => Math.pow(clamp01(t), 3);
export const easeInOut = (t: number) => {
	const x = clamp01(t);
	return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
};
export const easeOutBack = (t: number, s = 1.6) => {
	const x = clamp01(t) - 1;
	return 1 + x * x * ((s + 1) * x + s);
};

type SpringCfg = {damping?: number; stiffness?: number; mass?: number};

/** Ressort qui démarre à `at` (0 avant). */
export const pop = (frame: number, at: number, cfg: SpringCfg = {}) =>
	frame < at
		? 0
		: spring({
				frame: frame - at,
				fps: FPS,
				config: {damping: 13, stiffness: 170, mass: 0.85, ...cfg},
			});

/** Tremblement de caméra amorti après un impact. */
export const shake = (frame: number, at: number, amp = 14, decay = 9, seed = 'shake') => {
	if (frame < at) return {x: 0, y: 0, r: 0};
	const k = amp * Math.exp(-(frame - at) / decay);
	return {
		x: noise2D(seed + 'x', frame * 0.45, 0) * k,
		y: noise2D(seed + 'y', frame * 0.45, 3) * k,
		r: noise2D(seed + 'r', frame * 0.3, 7) * k * 0.05,
	};
};

/** Dérive lente (caméra « à l'épaule »). */
export const drift = (frame: number, seed: string, amp = 1) => ({
	x: noise2D(seed + 'dx', frame * 0.008, 0) * 18 * amp,
	y: noise2D(seed + 'dy', frame * 0.008, 5) * 12 * amp,
	r: noise2D(seed + 'dr', frame * 0.006, 9) * 0.6 * amp,
});
