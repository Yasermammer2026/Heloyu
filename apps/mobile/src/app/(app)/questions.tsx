import type { QuestionCode } from '@heloyu/api-client';
import { useLocalSearchParams } from 'expo-router';

import { QuestionsScreen } from '@/features/questions';

const CODES = new Set<string>([
  'about_you',
  'talk_style',
  'enjoy_talking',
  'partner_qualities',
  'motivation',
  'frequency',
]);

/** Existing accounts answer here before their first introduction; `?only=` edits one answer. */
export default function Questions() {
  const { only } = useLocalSearchParams<{ only?: string }>();
  return (
    <QuestionsScreen mode="standalone" only={only && CODES.has(only) ? (only as QuestionCode) : undefined} />
  );
}
