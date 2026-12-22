import { AiChoiceScreen } from '@/features/ai-profile';

/** After the questions and before the promise: optional AI help, its own choice, separate from Spark. */
export default function OnboardingAi() {
  return <AiChoiceScreen mode="onboarding" />;
}
