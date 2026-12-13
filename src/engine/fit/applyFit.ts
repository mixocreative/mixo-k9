// Fit (spec §04B `applyFit`): finds the fit sliders a breed offers from its shape keys, and turns slider
// values into morph weights. Pure.
// Code never lists the sliders: a breed whose manifest gains `fit.body-length.min/.max` gains the slider.

/** A fit slider: `<id>.min` and `<id>.max` are two shape keys of the breed. */
export interface FitControl { id: string }

const PAIR_END = /\.(min|max)$/;

/** The fit sliders of a breed, in the order its manifest lists them: every id that has both a .min and a .max key. */
export function listFitControls(shapeKeys: readonly string[]): FitControl[] {
  const ids = [...new Set(shapeKeys.filter((key) => PAIR_END.test(key)).map((key) => key.replace(PAIR_END, '')))];
  return ids.filter((id) => shapeKeys.includes(`${id}.min`) && shapeKeys.includes(`${id}.max`)).map((id) => ({ id }));
}

/**
 * Input: the names of a mesh's morphs, in the mesh's order, and the slider values by control id (each −1…1).
 * Output: one weight per morph, same order. A value v puts max(0, −v) on the "min" morph and max(0, v) on the
 * "max" morph; values past the ends are clamped; a morph no slider drives stays 0.
 */
export function resolveMorphWeights(morphNames: readonly string[], fit: Readonly<Record<string, number>>): number[] {
  return morphNames.map((name) => {
    const end = PAIR_END.exec(name)?.[1];
    if (!end) return 0;
    const value = fit[name.replace(PAIR_END, '')];
    if (!Number.isFinite(value)) return 0;
    return Math.min(1, Math.max(0, end === 'min' ? -value : value));
  });
}
