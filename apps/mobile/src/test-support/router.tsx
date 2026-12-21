/** A stand-in for expo-router in screen tests: records navigation, renders redirects as text. */
export const mockRouter = {
  push: jest.fn(),
  replace: jest.fn(),
  back: jest.fn(),
  dismissTo: jest.fn(),
  canGoBack: jest.fn(() => true),
};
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
  mockRouter.dismissTo.mockReset();
  mockRouter.canGoBack.mockReset().mockReturnValue(true);
  mockParams.current = {};
  mockSegments.current = [];
});
