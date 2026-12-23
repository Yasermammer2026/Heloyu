import { session } from '@/test-support/auth';
import '@/test-support/router';

import { onlineManager } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react-native';

import { resetSessionForTests, startSession } from '@/features/auth/session';
import { api } from '@/lib/api';

import { PEOPLE_STATES, PeopleStateView } from '../people-states';

// Every API method fails loudly if called: the gallery must never reach a server.
jest.mock('@/lib/api', () => ({
  api: new Proxy(
    {},
    {
      get: (target: Record<string, jest.Mock>, name: string) =>
        (target[name] ??= jest.fn(() => Promise.reject(new Error(name)))),
    },
  ),
}));

beforeEach(async () => {
  resetSessionForTests();
  await startSession(session());
});

test.each(PEOPLE_STATES.map((state) => [state.key, state] as const))(
  'the %s state shows its screen with fictional data and asks the API for nothing',
  async (_key, state) => {
    const view = await render(<PeopleStateView state={state} />);
    expect(screen.getByTestId(`people-state-${state.key}`)).toBeOnTheScreen();
    expect(onlineManager.isOnline()).toBe(false);
    expect(screen.queryByRole('button', { name: 'Try again' })).toBeNull();
    // Seeded, so the screen is already showing its state: no skeletons waiting for data.
    expect(screen.queryAllByTestId(/-loading$/)).toHaveLength(0);
    for (const fn of Object.values(api as unknown as Record<string, jest.Mock>))
      expect(fn).not.toHaveBeenCalled();
    await view.unmount();
    expect(onlineManager.isOnline()).toBe(true);
  },
);

test('the states are unique and cover every Phase 4 screen', () => {
  const keys = PEOPLE_STATES.map((state) => state.key);
  expect(new Set(keys).size).toBe(keys.length);
  const screens = new Set(PEOPLE_STATES.map((state) => state.screen.name));
  for (const name of [
    'HomeScreen',
    'FindingScreen',
    'IntroductionScreen',
    'RoomScreen',
    'TalkScreen',
    'ExploreScreen',
    'HelloScreen',
  ])
    expect(screens).toContain(name);
});
