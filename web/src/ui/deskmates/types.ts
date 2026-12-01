import type { ReactElement } from 'react';
import type { MATE_POSES } from './art';

/** A deskmate: lumen (Home), stacks (library), binder (modules), jot (notebook), pip-pod (forum), blink (calendar),
 *  loupe (search), or a career mate named by its role id ('data-analyst', Career Navigator). */
export type MateName = keyof typeof MATE_POSES;
/** The poses a deskmate is drawn in: idle and happy for all, sleepy for the section mates, plus Lumen's wave, Blink's
 *  countdown, Loupe's searching and the career mates' talking. */
export type MatePose<M extends MateName = MateName> = (typeof MATE_POSES)[M][number];
/** A deskmate's drawings, one per pose (the inside of a 200 × 200 SVG). */
export type MateArt<M extends MateName> = Record<MatePose<M>, ReactElement>;
