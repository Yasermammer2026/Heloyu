import { Redirect } from 'expo-router';

/**
 * The browser returns here after Google or Apple sign-in (heloyu://auth/callback?code=…). The sign-in
 * itself already took the one-time code from the browser session; this route only stops the router from
 * showing it as an unknown page, and hands over to the entry gate. If the app was restarted mid-sign-in,
 * the code is useless without its PKCE verifier, so it is ignored.
 */
export default function OAuthCallback() {
  return <Redirect href="/" />;
}
