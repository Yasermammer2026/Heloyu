import { Redirect } from 'expo-router';

/** Unknown links (old or mistyped) go to the entry gate rather than a technical error page. */
export default function NotFound() {
  return <Redirect href="/" />;
}
