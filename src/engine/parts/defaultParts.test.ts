import { describe, expect, it } from 'vitest';
import { carryParts } from './defaultParts';

describe('carryParts', () => {
  const bulldog = { ear: 'ear-erect@1', tail: 'tail-bob@1' };
  const shiba = { ear: 'ear-erect@1', tail: 'tail-curled@1' };

  it('gives a dog that chose nothing the new breed\'s defaults', () => {
    expect(carryParts({}, {}, bulldog)).toEqual(bulldog);
    expect(carryParts(bulldog, bulldog, shiba)).toEqual(shiba);
    expect(carryParts(bulldog, bulldog, {})).toEqual({});
  });

  it('carries over what the person changed, kind by kind', () => {
    expect(carryParts({ ear: 'ear-rose@1', tail: 'tail-bob@1' }, bulldog, shiba)).toEqual({ ear: 'ear-rose@1', tail: 'tail-curled@1' });
  });

  it('keeps "Breed\'s own" when it was chosen over a default', () => {
    expect(carryParts({ tail: 'tail-bob@1' }, bulldog, shiba)).toEqual({ tail: 'tail-curled@1' });
  });
});
