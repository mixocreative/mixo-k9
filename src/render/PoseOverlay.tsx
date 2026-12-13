// Draws the posing handles over the 3D view while a Pose mode is on (DECISIONS D-POSE-1): the skeleton as thin
// lines, a dot on every joint that can be turned (Rotate joints) or a larger mark on each paw, the head and the
// body (Drag paws), the selected one in the accent, a locked paw as a square, a joint at its stop and a place
// out of reach in the problem colour. A 2D canvas over the scene's own, redrawn after every frame the scene
// draws, so the handles follow the dog and stay the same size on screen at any zoom.
// It takes no pointer: presses go to the scene's canvas under it, and src/render/syncPose.ts picks the handle.
// Trap: the handles are always drawn over the dog, never hidden behind it. A joint on the far side is as
// pickable as a near one; the left and right colours are what tell them apart.
import { useEffect, useRef } from 'react';
import { projectPoint } from '../engine/colour/photoProjection';
import { isLocked } from '../engine/pose/editPose';
import { usePoseTool } from '../state/poseStore';
import { useProject } from '../state/projectStore';
import type { Viewport } from './renderScene';
import { readRole, type Role } from './roleColors';

const SIDE_ROLE: Record<string, Role> = { L: '--k9-left', R: '--k9-right', C: '--ink' };
/**
 * Radii in CSS pixels. Trap: the dot is NOT the touch target. A press takes the nearest handle within reach
 * (syncPose.ts: 26 px under a finger), so the dots stay small enough to see the dog between them on a phone,
 * where thirty joints share a few centimetres of screen.
 */
const DOT_PX = { fine: 6, coarse: 7 };
const TARGET_PX = { fine: 10, coarse: 14 };

export function PoseOverlay({ viewport }: { viewport: Viewport | null }) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const on = usePoseTool((tool) => tool.marks.length > 0);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!viewport || !canvas || !on) return;
    const size = matchMedia('(pointer: coarse)').matches ? 'coarse' : 'fine';
    const colour = Object.fromEntries((['--ink', '--surface', '--accent', '--k9-problem', '--k9-left', '--k9-right'] as Role[]).map((role) => [role, readRole(role)]));

    const draw = () => {
      const box = canvas.getBoundingClientRect();
      const ratio = window.devicePixelRatio || 1;
      // Setting the size clears the canvas, so set it only when it changed.
      if (canvas.width !== Math.round(box.width * ratio) || canvas.height !== Math.round(box.height * ratio)) [canvas.width, canvas.height] = [Math.round(box.width * ratio), Math.round(box.height * ratio)];
      const context = canvas.getContext('2d')!;
      context.setTransform(ratio, 0, 0, ratio, 0, 0);
      context.clearRect(0, 0, box.width, box.height);
      const { camera } = viewport.getView();
      const { marks, bones, selected, stop, missed } = usePoseTool.getState();
      const pose = useProject.getState().pose;
      const at = (place: readonly number[]) => projectPoint(camera, place[0], place[1], place[2]);
      const line = (from: number[], to: number[], width: number, style: string, dash: number[] = []) => {
        context.beginPath();
        context.setLineDash(dash);
        context.moveTo(from[0], from[1]);
        context.lineTo(to[0], to[1]);
        context.lineWidth = width;
        context.strokeStyle = style;
        context.stroke();
        context.setLineDash([]);
      };

      // A pale line under each bone, so it reads on a black coat as well as on a cream one.
      for (const bone of bones) line(at(bone.from), at(bone.to), 4, colour['--surface']);
      for (const bone of bones) line(at(bone.from), at(bone.to), 1.5, colour[SIDE_ROLE[bone.side ?? 'C']]);

      const handles: Record<string, [number, number]> = {};
      // The selected one last, so it is never under a neighbour.
      for (const mark of [...marks].sort((a, b) => Number(a.id === selected) - Number(b.id === selected))) {
        const [x, y, depth] = at(mark.at);
        if (depth <= 0) continue;
        handles[mark.id] = [Math.round(x), Math.round(y)];
        const chosen = mark.id === selected;
        const radius = (mark.kind === 'joint' ? DOT_PX : TARGET_PX)[size] + (chosen ? 2 : 0);
        context.beginPath();
        // A locked paw is a square (it is pinned), the body a diamond, everything else a dot.
        if (mark.kind === 'target' && isLocked(pose, mark.id)) context.rect(x - radius, y - radius, radius * 2, radius * 2);
        else if (mark.kind === 'body') { context.moveTo(x, y - radius * 1.3); context.lineTo(x + radius * 1.3, y); context.lineTo(x, y + radius * 1.3); context.lineTo(x - radius * 1.3, y); context.closePath(); }
        else context.arc(x, y, radius, 0, Math.PI * 2);
        context.fillStyle = chosen ? colour['--accent'] : colour[SIDE_ROLE[mark.side ?? 'C']];
        context.fill();
        context.lineWidth = 2;
        context.strokeStyle = colour['--surface'];
        context.stroke();
        if (chosen || mark.id === stop) {
          // The ring: the accent says "selected", the problem colour "this joint is at its stop".
          context.beginPath();
          context.arc(x, y, radius + 5, 0, Math.PI * 2);
          context.lineWidth = 2.5;
          context.strokeStyle = colour[mark.id === stop ? '--k9-problem' : '--accent'];
          context.stroke();
        }
      }
      for (const miss of missed) {
        const [from, to] = [at(miss.from), at(miss.to)];
        line(from, to, 2, colour['--k9-problem'], [5, 4]);
        context.beginPath();
        context.arc(to[0], to[1], TARGET_PX[size], 0, Math.PI * 2);
        context.lineWidth = 2.5;
        context.strokeStyle = colour['--k9-problem'];
        context.stroke();
      }
      // Where each handle is on screen, for `?where=1` and the walk test: a canvas has no elements to find.
      const text = JSON.stringify(handles);
      if (canvas.dataset.handles !== text) canvas.dataset.handles = text;
    };

    const stops = [viewport.onFrame(draw), usePoseTool.subscribe(draw)];
    draw();
    return () => {
      for (const stop of stops) stop();
      canvas.getContext('2d')!.clearRect(0, 0, canvas.width, canvas.height);
      canvas.dataset.handles = '{}';
    };
  }, [viewport, on]);

  return <canvas ref={canvasRef} className="pose-overlay" data-ui="viewport.pose" data-handles="{}" data-missed={usePoseTool((tool) => tool.missed.length)} data-stop={usePoseTool((tool) => tool.stop ?? '')} />;
}
