// The Breed step's controls: the breeds the site offers, one key each; the chosen one is loaded and shown.
// The list comes from breeds/breeds.json (spec §01 rule 3: code never names a breed).
import { useBreeds } from '../state/breedStore';
import { useProject } from '../state/projectStore';
import { chooseBreed } from '../state/startApp';
import { Key } from '../ui/Key';
import { t } from '../ui/locale';

export function BreedPanel() {
  const breeds = useBreeds((state) => state.breeds);
  const chosen = useProject((project) => project.breed?.id);
  return (
    <div className="stage-body">
      <p className="controls-note">{t('breed.pick')}</p>
      <div className="choices">
        {breeds.map((breed) => (
          <Key key={breed.id} ui={`breed.choice.${breed.id}`} className="choice-key" icon={breed.id === chosen ? 'done' : 'go'} label={breed.title} pressed={breed.id === chosen} onPress={() => void chooseBreed(breed.id)} />
        ))}
      </div>
    </div>
  );
}
