import {createContext, useContext} from 'react';
import {useCurrentFrame} from 'remotion';
import tlEn from './data/timeline-en.json';
import tlFr from './data/timeline-fr.json';
import {Lang, STRINGS, Strings} from './theme';

export type Cue = {frame: number; sfx: string};
export type Word = {w: string; f: number};
export type SceneData = {
	id: string;
	from: number;
	duration: number;
	voice: {src: string; from: number; duration: number};
	cues: Record<string, Cue>;
	words: Word[];
};
export type Timeline = {
	lang: Lang;
	fps: number;
	bpm: number;
	beatFrames: number;
	transitionFrames: number;
	durationInFrames: number;
	scenes: SceneData[];
};

export const TIMELINES: Record<Lang, Timeline> = {
	fr: tlFr as unknown as Timeline,
	en: tlEn as unknown as Timeline,
};

type SceneCtx = {scene: SceneData; pre: number; lang: Lang; transition: number};
export const SceneContext = createContext<SceneCtx | null>(null);

/** Image courante relative à la coupe d'entrée de la scène + repères de la voix off. */
export const useScene = () => {
	const ctx = useContext(SceneContext);
	if (!ctx) throw new Error('useScene() hors d’une scène');
	const frame = useCurrentFrame() - ctx.pre;
	const s: Strings = STRINGS[ctx.lang];
	const cue = (id: string) => {
		const c = ctx.scene.cues[id];
		if (!c) throw new Error(`Repère ${id} absent de la scène ${ctx.scene.id}`);
		return c.frame;
	};
	/** Images des mots prononcés à partir du repère `id` (pour les sous-titres cinétiques). */
	const wordsFrom = (id: string, count: number) => {
		const start = ctx.scene.words.findIndex((w) => w.f >= cue(id));
		return ctx.scene.words.slice(start, start + count).map((w) => w.f);
	};
	return {
		frame,
		cue,
		wordsFrom,
		s,
		lang: ctx.lang,
		duration: ctx.scene.duration,
		transition: ctx.transition,
		id: ctx.scene.id,
	};
};
