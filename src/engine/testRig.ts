// A two-bone test rig and a closed box skinned to it: the smallest mesh the pose, fit and export tests can share.
// Imported only by tests.
import type { MeshData } from '../contracts/meshData';
import { makeBox } from './export/testMeshes';

const IDENTITY = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];

/**
 * A box 0.2 × 1 × 0.2 m standing on the floor (y 0…1), with a `hip` joint at the origin and a `knee` joint
 * 0.5 m above it. Vertices below the knee follow `hip`, the rest follow `knee`. One fit pair, `fit.tall`,
 * whose max morph raises the top by 0.5 m and whose min morph lowers it by 0.25 m.
 */
export function makeTestRig(): MeshData {
  const box = makeBox([-0.1, 0, -0.1], [0.1, 1, 0.1]);
  const count = box.positions.length / 3;
  const isTop = (vertex: number) => box.positions[vertex * 3 + 1] > 0.5;
  const tall = (lift: number) => Float32Array.from({ length: count * 3 }, (_, i) => (i % 3 === 1 && isTop(Math.floor(i / 3)) ? lift : 0));
  return {
    positions: box.positions,
    indices: box.indices,
    colours: null,
    joints: Uint16Array.from({ length: count * 4 }, (_, i) => (i % 4 === 0 && isTop(i / 4) ? 1 : 0)),
    weights: Float32Array.from({ length: count * 4 }, (_, i) => (i % 4 === 0 ? 1 : 0)),
    morphs: [{ name: 'fit.tall.min', deltas: tall(-0.25) }, { name: 'fit.tall.max', deltas: tall(0.5) }],
    skeleton: {
      names: ['hip', 'knee'],
      parents: [-1, 0],
      order: [0, 1],
      restT: Float32Array.from([0, 0, 0, 0, 0.5, 0]),
      restR: Float32Array.from([0, 0, 0, 1, 0, 0, 0, 1]),
      restS: Float32Array.from([1, 1, 1, 1, 1, 1]),
      // Model space to each joint's rest space: the knee's undoes its 0.5 m rise.
      inverseBinds: Float32Array.from([...IDENTITY, ...IDENTITY.slice(0, 13), -0.5, 0, 1]),
      parentMatrix: Float32Array.from(IDENTITY),
      parentRotation: [0, 0, 0, 1],
    },
  };
}
