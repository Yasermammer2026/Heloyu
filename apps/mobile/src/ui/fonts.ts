import {
  Figtree_400Regular,
  Figtree_500Medium,
  Figtree_700Bold,
  Figtree_800ExtraBold,
} from '@expo-google-fonts/figtree';
// One weight only: the package index would bundle every Bricolage weight.
import { BricolageGrotesque_800ExtraBold } from '@expo-google-fonts/bricolage-grotesque/800ExtraBold';
import {
  IBMPlexSansArabic_400Regular,
  IBMPlexSansArabic_500Medium,
  IBMPlexSansArabic_700Bold,
} from '@expo-google-fonts/ibm-plex-sans-arabic';
import { useFonts } from 'expo-font';

/** Every face the design system uses; names match `typography.families` in the design tokens. */
export const appFonts = {
  Figtree_400Regular,
  Figtree_500Medium,
  Figtree_700Bold,
  Figtree_800ExtraBold,
  BricolageGrotesque_800ExtraBold,
  IBMPlexSansArabic_400Regular,
  IBMPlexSansArabic_500Medium,
  IBMPlexSansArabic_700Bold,
};

/** Loads the app fonts. Returns true once they are ready, or if loading failed (system font fallback). */
export function useAppFonts(): boolean {
  const [loaded, error] = useFonts(appFonts);
  return loaded || error != null;
}
