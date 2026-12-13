// Draws a slider with its word and its value: one row, used for every continuous choice (fit, pose, lightness).
// The value is shown as a number so two people can talk about the same setting.

export interface SliderProps {
  /** The data-ui handle of the range input. */
  ui: string;
  label: string;
  value: number;
  min: number;
  max: number;
  step: number;
  onChange: (value: number) => void;
}

export function Slider({ ui, label, value, min, max, step, onChange }: SliderProps) {
  return (
    <label className="slider">
      <span className="slider-label">{label}</span>
      <input type="range" data-ui={ui} min={min} max={max} step={step} value={value} onChange={(event) => onChange(Number(event.target.value))} />
      <span className="num slider-value">{value.toFixed(2)}</span>
    </label>
  );
}
