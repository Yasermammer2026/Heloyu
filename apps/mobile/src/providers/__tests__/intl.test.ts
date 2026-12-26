// Hermes (Android and iPhone) lacks Intl.PluralRules; Node has it, so it is taken away here to test what
// the phone runs. Without the polyfill Arabic counts fell back to the "other" form (a device-found bug).
describe('plural rules without the engine’s Intl.PluralRules', () => {
  const original = Intl.PluralRules;

  afterEach(() => {
    Object.defineProperty(Intl, 'PluralRules', { value: original, configurable: true, writable: true });
  });

  test('the app installs Arabic and English plural rules', () => {
    Object.defineProperty(Intl, 'PluralRules', { value: undefined, configurable: true, writable: true });
    jest.isolateModules(() => {
      require('../intl');
    });
    const arabic = new Intl.PluralRules('ar');
    expect([0, 1, 2, 3, 10, 11, 100].map((n) => arabic.select(n))).toEqual([
      'zero',
      'one',
      'two',
      'few',
      'few',
      'many',
      'other',
    ]);
    const english = new Intl.PluralRules('en');
    expect([1, 3].map((n) => english.select(n))).toEqual(['one', 'other']);
  });
});
