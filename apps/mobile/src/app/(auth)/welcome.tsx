import { WelcomeScreen } from '@/features/auth';
import { pendingCampus } from '@/features/campus';

export default function Welcome() {
  return <WelcomeScreen onStudent={() => void pendingCampus.setWantsCampus()} />;
}
