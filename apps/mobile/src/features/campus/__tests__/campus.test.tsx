import { mockStore, session } from '@/test-support/auth';
import { mockParams, mockRouter } from '@/test-support/router';

import { ApiError, type Campus, type University } from '@heloyu/api-client';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import type { ReactElement, ReactNode } from 'react';
import { Keyboard } from 'react-native';

import { resetSessionForTests, startSession } from '@/features/auth/session';
import { api } from '@/lib/api';
import { switchToArabic } from '@/test-support/rtl';

import { CampusCodeScreen, CampusDoneScreen, CampusScreen } from '..';
import { afterOnboardingHref, attributePendingInvite, pendingCampus } from '../data';

jest.mock('@/lib/api', () => ({
  api: {
    campus: jest.fn(),
    matchUniversity: jest.fn(),
    sendCampusCode: jest.fn(),
    verifyCampusCode: jest.fn(),
    attributeInvite: jest.fn(),
    invite: jest.fn(),
  },
}));

const mocked = jest.mocked(api);

const KESTREL: University = {
  id: 'u-1',
  name: 'Kestrel University',
  short_name: 'Kestrel',
  city: 'Dublin',
  country: 'IE',
};
const NONE: Campus = { membership: null, invite: null };
const INVITED: Campus = {
  membership: null,
  invite: { university: KESTREL, attributed_at: '2026-12-20T10:00:00Z' },
};
const MEMBER: Campus = {
  membership: {
    university: KESTREL,
    status: 'active',
    verified_at: '2026-12-20T10:00:00Z',
    expires_at: '2027-12-20T10:00:00Z',
  },
  invite: null,
};

function wrapper({ children }: { children: ReactNode }) {
  const client = new QueryClient({
    defaultOptions: {
      queries: { retry: false, gcTime: Infinity },
      mutations: { retry: false, gcTime: Infinity },
    },
  });
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}
const show = (ui: ReactElement) => render(ui, { wrapper });

beforeEach(async () => {
  jest.useFakeTimers({ doNotFake: ['nextTick', 'setImmediate', 'queueMicrotask'] });
  resetSessionForTests();
  mockStore.clear();
  for (const fn of Object.values(mocked)) fn.mockReset();
  await startSession(session());
  mocked.campus.mockResolvedValue(NONE);
  mocked.matchUniversity.mockImplementation(async (email: string) => {
    if (email.endsWith('kestrel.example')) return KESTREL;
    throw new ApiError(404, 'unknown_university', 'x');
  });
  mocked.sendCampusCode.mockResolvedValue({ university: KESTREL, expires_in: 600 });
  mocked.verifyCampusCode.mockResolvedValue(MEMBER);
});
afterEach(() => jest.useRealTimers());

async function type(text: string) {
  await fireEvent.changeText(screen.getByTestId('campus-email'), text);
  await act(async () => {
    jest.advanceTimersByTime(400); // the lookup waits until typing pauses
  });
}

describe('university email (V3 p. 8)', () => {
  test('the header steps aside while the keyboard is open, so the recognised university stays in view', async () => {
    const listeners = new Map<string, () => void>();
    const spy = jest.spyOn(Keyboard, 'addListener').mockImplementation(((
      name: string,
      listener: () => void,
    ) => {
      listeners.set(name, listener);
      return { remove: () => listeners.delete(name) };
    }) as unknown as typeof Keyboard.addListener);
    try {
      await show(<CampusScreen />);
      expect(await screen.findByTestId('campus-bubble', { includeHiddenElements: true })).toBeOnTheScreen();
      await act(async () => listeners.get('keyboardDidShow')?.());
      expect(screen.queryByTestId('campus-bubble', { includeHiddenElements: true })).toBeNull();
      expect(screen.getByText('Your uni email')).toBeOnTheScreen(); // the title stays, smaller
      await act(async () => listeners.get('keyboardDidHide')?.());
      expect(screen.getByTestId('campus-bubble', { includeHiddenElements: true })).toBeOnTheScreen();
    } finally {
      spy.mockRestore();
    }
  });

  test('recognises the university as the address is typed, then sends a code', async () => {
    await show(<CampusScreen />);
    expect(await screen.findByText('Your uni email')).toBeOnTheScreen();
    expect(screen.getByTestId('campus-badge')).toHaveTextContent('Optional');
    await type('lina.moran@mail.kestrel.example');
    expect(await screen.findByText('Kestrel University, Dublin')).toBeOnTheScreen();
    expect(screen.getByText('Your Kestrel email')).toBeOnTheScreen();
    expect(mocked.matchUniversity).toHaveBeenCalledTimes(1); // only after typing paused
    await fireEvent.press(screen.getByTestId('campus-send'));
    await waitFor(() =>
      expect(mockRouter.push).toHaveBeenCalledWith({
        pathname: '/campus/code',
        params: { email: 'lina.moran@mail.kestrel.example', name: 'Kestrel University' },
      }),
    );
  });

  test('an unknown university says so and the code request explains the refusal', async () => {
    mocked.sendCampusCode.mockRejectedValue(new ApiError(422, 'unknown_university', 'x'));
    await show(<CampusScreen />);
    await type('lina@gmail.example');
    expect(await screen.findByTestId('campus-unknown')).toHaveTextContent(
      /We don’t know this university yet/,
    );
    await fireEvent.press(screen.getByTestId('campus-send'));
    expect(await screen.findByText('We don’t know this university yet.')).toBeOnTheScreen();
    expect(mockRouter.push).not.toHaveBeenCalled();
  });

  test('half-typed addresses are not looked up; the button waits for an address', async () => {
    await show(<CampusScreen />);
    expect(screen.getByTestId('campus-send')).toBeDisabled();
    await type('lina@kestrel');
    expect(mocked.matchUniversity).not.toHaveBeenCalled();
  });

  test('an invite names the university in the badge and the title', async () => {
    mocked.campus.mockResolvedValue(INVITED);
    await show(<CampusScreen />);
    expect(await screen.findByText('Kestrel invited you · optional')).toBeOnTheScreen();
    expect(screen.getByText('Your Kestrel email')).toBeOnTheScreen();
  });

  test('skipping after onboarding continues home without a university', async () => {
    await show(<CampusScreen />);
    await fireEvent.press(screen.getByTestId('campus-skip'));
    expect(mockRouter.replace).toHaveBeenCalledWith('/home');
  });

  test('skipping when opened from the rhythm step (p. 6) returns to it', async () => {
    mockParams.current = { from: 'step' };
    await show(<CampusScreen />);
    await fireEvent.press(screen.getByTestId('campus-skip'));
    expect(mockRouter.dismissTo).toHaveBeenCalledWith('/onboarding/rhythm');
  });

  test('says the address is used only to send a code', async () => {
    await show(<CampusScreen />);
    expect(
      screen.getByText('We only use this address to send you a code. We don’t keep it.'),
    ).toBeOnTheScreen();
  });

  test('in Arabic the copy is Arabic', async () => {
    await switchToArabic();
    await show(<CampusScreen />);
    expect(await screen.findByText('بريدك الجامعي')).toBeOnTheScreen();
    expect(screen.getByText('تخطَّ — انضم من دون جامعة')).toBeOnTheScreen();
  });
});

describe('code', () => {
  beforeEach(() => {
    mockParams.current = { email: 'lina@kestrel.example', name: 'Kestrel University' };
  });

  test('the right code opens Campus and forgets the student intent', async () => {
    await pendingCampus.setWantsCampus();
    await show(<CampusCodeScreen />);
    expect(screen.getByTestId('campus-code-email')).toHaveTextContent(/lina@kestrel\.example/);
    expect(screen.getByTestId('campus-confirm')).toBeDisabled();
    await fireEvent.changeText(screen.getByTestId('campus-code'), '12a3456');
    expect(screen.getByTestId('campus-code')).toHaveDisplayValue('123456');
    await fireEvent.press(screen.getByTestId('campus-confirm'));
    await waitFor(() =>
      expect(mockRouter.replace).toHaveBeenCalledWith({ pathname: '/campus/done', params: {} }),
    );
    expect(mocked.verifyCampusCode).toHaveBeenCalledWith('123456');
    expect(await pendingCampus.wantsCampus()).toBe(false);
  });

  test('a wrong code says so; a new code can be sent', async () => {
    mocked.verifyCampusCode.mockRejectedValue(new ApiError(400, 'invalid_code', 'x'));
    await show(<CampusCodeScreen />);
    await fireEvent.changeText(screen.getByTestId('campus-code'), '000000');
    await fireEvent.press(screen.getByTestId('campus-confirm'));
    expect(await screen.findByText('That code isn’t right.')).toBeOnTheScreen();
    await fireEvent.press(screen.getByTestId('campus-resend'));
    expect(await screen.findByTestId('campus-code-notice')).toHaveTextContent('New code sent.');
    expect(mocked.sendCampusCode).toHaveBeenCalledWith('lina@kestrel.example');
    expect(screen.getByTestId('campus-code')).toHaveDisplayValue('');
  });

  test('an address already used by another account is explained', async () => {
    mocked.verifyCampusCode.mockRejectedValue(new ApiError(409, 'email_in_use', 'x'));
    await show(<CampusCodeScreen />);
    await fireEvent.changeText(screen.getByTestId('campus-code'), '123456');
    await fireEvent.press(screen.getByTestId('campus-confirm'));
    expect(
      await screen.findByText('This university email is already used by another Heloyu account.'),
    ).toBeOnTheScreen();
  });

  test('offline is explained', async () => {
    mocked.verifyCampusCode.mockRejectedValue(new ApiError(0, 'network_error', 'x'));
    await show(<CampusCodeScreen />);
    await fireEvent.changeText(screen.getByTestId('campus-code'), '123456');
    await fireEvent.press(screen.getByTestId('campus-confirm'));
    expect(await screen.findByText('You’re offline. Check your connection.')).toBeOnTheScreen();
  });

  test('another email goes back', async () => {
    await show(<CampusCodeScreen />);
    await fireEvent.press(screen.getByTestId('campus-other-email'));
    expect(mockRouter.back).toHaveBeenCalled();
  });
});

describe('done', () => {
  test('names the university and promises nothing about identity or safety', async () => {
    mocked.campus.mockResolvedValue(MEMBER);
    await show(<CampusDoneScreen />);
    expect(await screen.findByText('Kestrel University')).toBeOnTheScreen();
    const body = screen.getByText(/It shows where you study, nothing more\./);
    expect(body).toBeOnTheScreen();
    expect(screen.queryByText(/safe|trust|verified identity/i)).toBeNull();
    await fireEvent.press(screen.getByTestId('campus-done'));
    expect(mockRouter.replace).toHaveBeenCalledWith('/home');
  });
});

describe('remembered invite and student intent', () => {
  test('an invite is attributed once signed in, then forgotten; Campus is offered after onboarding', async () => {
    await pendingCampus.setInvite('kestrel-week');
    mocked.attributeInvite.mockResolvedValue({ university: KESTREL, attributed_at: '2026-12-20T10:00:00Z' });
    await attributePendingInvite();
    expect(mocked.attributeInvite).toHaveBeenCalledWith('kestrel-week');
    expect(await pendingCampus.invite()).toBeNull();
    expect(await afterOnboardingHref()).toBe('/campus');
  });

  test('a dead invite is forgotten; a network failure keeps it for later', async () => {
    await pendingCampus.setInvite('expired-one');
    mocked.attributeInvite.mockRejectedValueOnce(new ApiError(410, 'invite_expired', 'x'));
    await attributePendingInvite();
    expect(await pendingCampus.invite()).toBeNull();
    expect(await afterOnboardingHref()).toBe('/home');

    await pendingCampus.setInvite('kestrel-week');
    mocked.attributeInvite.mockRejectedValueOnce(new ApiError(0, 'network_error', 'x'));
    await attributePendingInvite();
    expect(await pendingCampus.invite()).toBe('kestrel-week');
  });

  test('nothing remembered: nothing sent, home after onboarding', async () => {
    await attributePendingInvite();
    expect(mocked.attributeInvite).not.toHaveBeenCalled();
    expect(await afterOnboardingHref()).toBe('/home');
  });
});
