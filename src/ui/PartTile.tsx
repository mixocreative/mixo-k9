// Draws one catalogue part to pick (an ear, a tail): its thumbnail over its name, shown as chosen with the
// accent ring (a pose uses it with picture="whole"). Use it for any choice that is a picture; a choice that is only a word is a Key.

export interface PartTileProps {
  /** The data-ui handle. */
  ui: string;
  /** The thumbnail's URL. Undefined for a choice with no picture ("Breed's own"): the tile shows the name alone. */
  image: string | undefined;
  name: string;
  chosen: boolean;
  /** 'whole': the picture is a whole-dog render, shown uncropped (a pose). Default: a part's render, cropped in. */
  picture?: 'part' | 'whole';
  onPress: () => void;
}

export function PartTile({ ui, image, name, chosen, picture = 'part', onPress }: PartTileProps) {
  return (
    <button type="button" className={picture === 'whole' ? 'part-tile part-tile-whole' : 'part-tile'} data-ui={ui} aria-pressed={chosen} onClick={onPress}>
      {/* alt is empty: the name is right under it, and read once. */}
      {image && <span className="part-thumb"><img src={image} alt="" width={64} height={64} loading="lazy" /></span>}
      <span>{name}</span>
    </button>
  );
}
