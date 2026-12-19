/** A stand-in for expo-router in screen tests: records navigation, renders redirects as text. */
export const mockRouter = { push: jest.fn(), replace: jest.fn(), back: jest.fn() };
export const mockParams: { current: Record<string, string> } = { current: {} };
export const mockSegments: { current: string[] } = { current: [] };

jest.mock('expo-router', () => {
  const { Text } = jest.requireActual<typeof import('react-native')>('react-native');
  return {
    Redirect: ({ href }: { href: string }) => <Text>{`redirect:${href}`}</Text>,
    Stack: () => <Text>stack</Text>,
    useRouter: () => mockRouter,
    useLocalSearchParams: () => mockParams.current,
    useSegments: () => mockSegments.current,
  };
});

beforeEach(() => {
  mockRouter.push.mockReset();
  mockRouter.replace.mockReset();
  mockRouter.back.mockReset();
  mockParams.current = {};
  mockSegments.current = [];
});
