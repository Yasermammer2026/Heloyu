/** ArrayBuffer → base64 without Node's Buffer (Hermes has btoa). */
export function toBase64(bytes: ArrayBuffer): string {
  const view = new Uint8Array(bytes);
  let binary = '';
  for (let start = 0; start < view.length; start += 0x8000) {
    binary += String.fromCharCode(...view.subarray(start, start + 0x8000));
  }
  return btoa(binary);
}

/** A private photo fetched with the person's token, as a data URI (photos are never public URLs). */
export const toDataUri = (bytes: ArrayBuffer) => `data:image/webp;base64,${toBase64(bytes)}`;
