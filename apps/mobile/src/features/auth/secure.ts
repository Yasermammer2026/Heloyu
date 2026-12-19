import * as Crypto from 'expo-crypto';
import * as SecureStore from 'expo-secure-store';

/** Keys in the platform keystore (Android Keystore / iOS Keychain). Never in plain storage. */
export const keys = {
  refreshToken: 'heloyu.auth.refresh',
  deviceBinding: 'heloyu.auth.device',
} as const;

const options: SecureStore.SecureStoreOptions = {
  keychainAccessible: SecureStore.AFTER_FIRST_UNLOCK_THIS_DEVICE_ONLY,
};

export const secure = {
  get: (key: string) => SecureStore.getItemAsync(key, options),
  set: (key: string, value: string) => SecureStore.setItemAsync(key, value, options),
  remove: (key: string) => SecureStore.deleteItemAsync(key, options),
};

/** URL-safe base64 without padding (RFC 4648 §5), as PKCE and the API's device binding expect. */
export function base64Url(bytes: Uint8Array): string {
  let binary = '';
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

export function randomToken(byteLength = 32): string {
  return base64Url(Crypto.getRandomBytes(byteLength));
}

/**
 * A random value that ties an emailed code to this install: the API keeps only its hash, so a code
 * copied to another device is refused. Kept in the keystore so it survives restarts mid-sign-up.
 */
export async function deviceBinding(): Promise<string> {
  const existing = await secure.get(keys.deviceBinding);
  if (existing) return existing;
  const created = randomToken();
  await secure.set(keys.deviceBinding, created);
  return created;
}
