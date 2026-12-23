import { toBase64, toDataUri } from '@/lib/photo';

test('bytes become base64 the way btoa would, also past one chunk', () => {
  const small = new TextEncoder().encode('heloyu').buffer;
  expect(toBase64(small)).toBe('aGVsb3l1');
  expect(toDataUri(small)).toBe('data:image/webp;base64,aGVsb3l1');
  const big = new Uint8Array(0x8000 * 2 + 3).fill(65);
  expect(atob(toBase64(big.buffer))).toHaveLength(0x8000 * 2 + 3);
});

test('no bytes, no image data', () => {
  expect(toBase64(new ArrayBuffer(0))).toBe('');
});
