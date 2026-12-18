import { reloadAppAsync } from 'expo';
import { getLocales } from 'expo-localization';
import { I18nManager } from 'react-native';

jest.mock('expo-localization', () => ({ getLocales: jest.fn() }));

type I18nModule = typeof import('../i18n');
type Storage = { getItemSync(key: string): string | null; setItemSync(key: string, value: string): void };

const deviceLocales = (...tags: string[]) =>
  jest.mocked(getLocales).mockReturnValue(tags.map((languageTag) => ({ languageTag })) as never);

/** Loads the provider fresh, with an optional stored language in a fresh key-value store. */
function load(stored?: string): { module: I18nModule; storage: Storage } {
  let result!: { module: I18nModule; storage: Storage };
  jest.isolateModules(() => {
    const storage = (jest.requireMock('expo-sqlite/kv-store') as { default: Storage }).default;
    if (stored) storage.setItemSync('heloyu.language', stored);
    result = { module: jest.requireActual<I18nModule>('../i18n'), storage };
  });
  return result;
}

const setRTL = (value: boolean) => Object.defineProperty(I18nManager, 'isRTL', { value, configurable: true });

beforeEach(() => {
  deviceLocales('en-IE');
  setRTL(false);
  jest.spyOn(I18nManager, 'allowRTL').mockImplementation(() => {});
  jest.spyOn(I18nManager, 'forceRTL').mockImplementation(() => {});
});

describe('initial language', () => {
  test('a stored choice wins over the device language', () => {
    deviceLocales('en-US');
    expect(load('ar').module.i18n.language).toBe('ar');
  });

  test('without a stored choice, the first supported device language is used', () => {
    deviceLocales('fr-FR', 'ar-EG', 'en-US');
    expect(load().module.i18n.language).toBe('ar');
  });

  test('an invalid stored value is ignored', () => {
    deviceLocales('en-GB');
    expect(load('klingon').module.i18n.language).toBe('en');
  });

  test('unsupported device languages fall back to English', () => {
    deviceLocales('de-DE');
    expect(load().module.i18n.language).toBe('en');
  });
});

describe('syncLayoutDirection', () => {
  test('Arabic on an LTR layout forces RTL and asks for a reload', () => {
    expect(load().module.syncLayoutDirection('ar')).toBe(true);
    expect(I18nManager.allowRTL).toHaveBeenCalledWith(true);
    expect(I18nManager.forceRTL).toHaveBeenCalledWith(true);
  });

  test('English on an RTL layout forces LTR', () => {
    setRTL(true);
    expect(load().module.syncLayoutDirection('en')).toBe(true);
    expect(I18nManager.forceRTL).toHaveBeenCalledWith(false);
  });

  test('a matching direction changes nothing', () => {
    expect(load().module.syncLayoutDirection('en')).toBe(false);
    setRTL(true);
    expect(load().module.syncLayoutDirection('ar')).toBe(false);
    expect(I18nManager.forceRTL).not.toHaveBeenCalled();
  });
});

describe('setLanguage', () => {
  test('switching to Arabic stores the choice, translates and reloads into RTL', async () => {
    const { module, storage } = load();
    await module.setLanguage('ar');
    expect(storage.getItemSync('heloyu.language')).toBe('ar');
    expect(module.i18n.t('apiStatus.ok')).toBe('الخادم: يعمل');
    expect(reloadAppAsync).toHaveBeenCalledTimes(1);
  });

  test('a choice that keeps the direction does not reload', async () => {
    const { module, storage } = load('ar');
    await module.setLanguage('en');
    expect(storage.getItemSync('heloyu.language')).toBe('en');
    expect(module.i18n.language).toBe('en');
    expect(reloadAppAsync).not.toHaveBeenCalled();
  });
});
