import { mockStore, session } from '@/test-support/auth';
import '@/test-support/router';

import { ApiError, type Consent, type MyRestriction } from '@heloyu/api-client';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react-native';
import type { ReactElement, ReactNode } from 'react';
import { Linking } from 'react-native';

import { resetSessionForTests, startSession, useSession } from '@/features/auth/session';
import { api } from '@/lib/api';
import { switchToArabic } from '@/test-support/rtl';

import {
  BlockedSheet,
  ConsentsSheet,
  DeleteAccountDialog,
  DeletionScreen,
  ExportSheet,
  PersonSheet,
  RestrictedScreen,
  SupportSheet,
  watchAccountStatus,
} from '..';

jest.mock('@/lib/api', () => ({
  api: {
    block: jest.fn(),
    unblock: jest.fn(),
    blocks: jest.fn(),
    report: jest.fn(),
    restriction: jest.fn(),
    appeal: jest.fn(),
    askSupport: jest.fn(),
    consents: jest.fn(),
    revokeConsent: jest.fn(),
    requestExport: jest.fn(),
    exportStatus: jest.fn(),
    exportLink: jest.fn(),
    deletion: jest.fn(),
    requestDeletion: jest.fn(),
    cancelDeletion: jest.fn(),
    me: jest.fn(),
    signOut: jest.fn(),
  },
}));

const mocked = jest.mocked(api);
const MAYA = { user_id: '00000000-0000-4000-8000-0000000000aa', display_name: 'Maya' };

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
  resetSessionForTests();
  mockStore.clear();
  for (const fn of Object.values(mocked)) fn.mockReset();
  await startSession(session({}, { status: 'active' }));
});

describe('person sheet (V3 p. 19 pattern)', () => {
  test('Block is chosen first, says what it does, and blocking hides the person', async () => {
    mocked.block.mockResolvedValue(undefined);
    const onBlocked = jest.fn();
    const onClose = jest.fn();
    await show(<PersonSheet visible person={MAYA} onClose={onClose} onBlocked={onBlocked} />);
    expect(screen.getByRole('radio', { name: 'Block Maya' })).toBeChecked();
    expect(screen.getByRole('radio', { name: 'Report Maya' })).not.toBeChecked();
    expect(screen.getByTestId('person-note')).toHaveTextContent('They aren’t told.', { exact: false });
    await fireEvent.press(screen.getByTestId('person-confirm'));
    await waitFor(() => expect(onBlocked).toHaveBeenCalledWith(MAYA.user_id));
    expect(mocked.block).toHaveBeenCalledWith(MAYA.user_id);
    expect(onClose).toHaveBeenCalled();
  });

  test('a refused block says why and keeps the sheet open', async () => {
    mocked.block.mockRejectedValue(new ApiError(429, 'rate_limited', 'x'));
    const onClose = jest.fn();
    await show(<PersonSheet visible person={MAYA} onClose={onClose} />);
    await fireEvent.press(screen.getByTestId('person-confirm'));
    expect(await screen.findByTestId('person-error')).toHaveTextContent(/Too many tries/);
    expect(onClose).not.toHaveBeenCalled();
  });

  test('Report opens the report form: a category is required, details are trimmed, block is on', async () => {
    mocked.report.mockResolvedValue({
      id: 'r1',
      category: 'harassment',
      status: 'received',
      created_at: '2026-12-20T09:00:00Z',
    });
    const onBlocked = jest.fn();
    await show(<PersonSheet visible person={MAYA} onClose={jest.fn()} onBlocked={onBlocked} />);
    await fireEvent.press(screen.getByRole('radio', { name: 'Report Maya' }));
    expect(screen.getByTestId('person-note')).toHaveTextContent(/won’t know it was you/);
    await fireEvent.press(screen.getByTestId('person-confirm'));
    const form = within(await screen.findByTestId('report-sheet'));
    expect(form.getAllByRole('radio')).toHaveLength(11);
    expect(form.getByTestId('report-send')).toBeDisabled();
    await fireEvent.press(form.getByRole('radio', { name: 'Harassment or bullying' }));
    await fireEvent.changeText(form.getByTestId('report-details'), '  rude every call  ');
    expect(form.getByRole('checkbox', { name: 'Also block Maya' })).toBeChecked();
    await fireEvent.press(form.getByTestId('report-send'));
    expect(await screen.findByTestId('report-sent')).toBeOnTheScreen();
    expect(mocked.report).toHaveBeenCalledWith({
      user_id: MAYA.user_id,
      category: 'harassment',
      also_block: true,
      details: 'rude every call',
    });
    expect(onBlocked).toHaveBeenCalledWith(MAYA.user_id);
  });

  test('a report without blocking leaves the person visible and sends no empty details', async () => {
    mocked.report.mockResolvedValue({
      id: 'r1',
      category: 'spam',
      status: 'received',
      created_at: '2026-12-20T09:00:00Z',
    });
    const onBlocked = jest.fn();
    await show(<PersonSheet visible person={MAYA} onClose={jest.fn()} onBlocked={onBlocked} />);
    await fireEvent.press(screen.getByRole('radio', { name: 'Report Maya' }));
    await fireEvent.press(screen.getByTestId('person-confirm'));
    await fireEvent.press(await screen.findByRole('radio', { name: 'Spam or advertising' }));
    await fireEvent.press(screen.getByRole('checkbox', { name: 'Also block Maya' }));
    await fireEvent.press(screen.getByTestId('report-send'));
    await screen.findByTestId('report-sent');
    expect(mocked.report).toHaveBeenCalledWith({
      user_id: MAYA.user_id,
      category: 'spam',
      also_block: false,
    });
    expect(onBlocked).not.toHaveBeenCalled();
  });

  test('a report from a room says where it happened', async () => {
    mocked.report.mockResolvedValue({
      id: 'r1',
      category: 'spam',
      status: 'received',
      created_at: '2026-12-20T09:00:00Z',
    });
    await show(
      <PersonSheet
        visible
        person={MAYA}
        onClose={jest.fn()}
        place={{ context: 'room', room_id: 'room-1' }}
      />,
    );
    await fireEvent.press(screen.getByRole('radio', { name: 'Report Maya' }));
    await fireEvent.press(screen.getByTestId('person-confirm'));
    await fireEvent.press(await screen.findByRole('radio', { name: 'Spam or advertising' }));
    await fireEvent.press(screen.getByTestId('report-send'));
    await screen.findByTestId('report-sent');
    expect(mocked.report).toHaveBeenCalledWith({
      context: 'room',
      room_id: 'room-1',
      user_id: MAYA.user_id,
      category: 'spam',
      also_block: true,
    });
  });

  test('a refused report shows the reason', async () => {
    mocked.report.mockRejectedValue(new ApiError(404, 'not_found', 'x'));
    await show(<PersonSheet visible person={MAYA} onClose={jest.fn()} />);
    await fireEvent.press(screen.getByRole('radio', { name: 'Report Maya' }));
    await fireEvent.press(screen.getByTestId('person-confirm'));
    await fireEvent.press(await screen.findByRole('radio', { name: 'Something else' }));
    await fireEvent.press(screen.getByTestId('report-send'));
    expect(await screen.findByTestId('report-error')).toHaveTextContent('That didn’t work. Try again.');
  });

  test('Arabic: the tiles, note and categories are translated', async () => {
    await switchToArabic();
    await show(<PersonSheet visible person={{ ...MAYA, display_name: 'مايا' }} onClose={jest.fn()} />);
    expect(screen.getByRole('radio', { name: 'حظر مايا' })).toBeChecked();
    expect(screen.getByTestId('person-note')).toHaveTextContent(/لن نخبره بذلك/);
    await fireEvent.press(screen.getByRole('radio', { name: 'الإبلاغ عن مايا' }));
    await fireEvent.press(screen.getByTestId('person-confirm'));
    expect(await screen.findByRole('radio', { name: 'تحرش أو تنمّر' })).toBeOnTheScreen();
  });
});

describe('blocked people', () => {
  test('lists them with Unblock; unblocking calls the server', async () => {
    mocked.blocks.mockResolvedValue([
      { user_id: MAYA.user_id, display_name: 'Maya', blocked_at: '2026-12-20T09:00:00Z' },
      { user_id: 'gone', display_name: null, blocked_at: '2026-12-20T09:00:00Z' },
    ]);
    mocked.unblock.mockResolvedValue(undefined);
    await show(<BlockedSheet visible onClose={jest.fn()} />);
    expect(await screen.findByTestId(`blocked-${MAYA.user_id}`)).toHaveTextContent(/Maya/);
    expect(screen.getByTestId('blocked-gone')).toHaveTextContent(/Someone/);
    await fireEvent.press(screen.getByRole('button', { name: 'Unblock Maya' }));
    await waitFor(() => expect(mocked.unblock).toHaveBeenCalledWith(MAYA.user_id));
  });

  test('says so when nobody is blocked, and shows a failed unblock', async () => {
    mocked.blocks.mockResolvedValueOnce([]);
    const { unmount } = await show(<BlockedSheet visible onClose={jest.fn()} />);
    expect(await screen.findByTestId('blocked-empty')).toHaveTextContent('You haven’t blocked anyone.');
    expect(screen.getByTestId('blocked-empty-art', { includeHiddenElements: true })).toHaveProp(
      'accessibilityElementsHidden',
      true,
    );
    await unmount();
    mocked.blocks.mockResolvedValue([
      { user_id: 'x', display_name: 'Omar', blocked_at: '2026-12-20T09:00:00Z' },
    ]);
    mocked.unblock.mockRejectedValue(new ApiError(0, 'network_error', 'x'));
    await show(<BlockedSheet visible onClose={jest.fn()} />);
    await fireEvent.press(await screen.findByRole('button', { name: 'Unblock Omar' }));
    expect(await screen.findByRole('alert')).toBeOnTheScreen();
  });

  test('a failed list offers a retry', async () => {
    mocked.blocks.mockRejectedValue(new ApiError(0, 'network_error', 'x'));
    await show(<BlockedSheet visible onClose={jest.fn()} />);
    expect(await screen.findByTestId('screen-state-error')).toBeOnTheScreen();
  });
});

describe('consents (SAF-07)', () => {
  const CONSENTS: Consent[] = [
    {
      kind: 'terms',
      version: '2026-12',
      source: 'registration',
      granted_at: '2026-12-19T09:00:00Z',
      revoked_at: null,
      optional: false,
    },
    {
      kind: 'ai_assist',
      version: null,
      source: 'settings',
      granted_at: '2026-12-19T09:00:00Z',
      revoked_at: null,
      optional: true,
    },
    {
      kind: 'waitlist_contact',
      version: null,
      source: 'waitlist',
      granted_at: '2026-12-18T09:00:00Z',
      revoked_at: '2026-12-19T10:00:00Z',
      optional: true,
    },
  ];

  test('optional, active consents can be withdrawn; core ones say how to leave instead', async () => {
    mocked.consents.mockResolvedValue(CONSENTS);
    mocked.revokeConsent.mockResolvedValue(
      CONSENTS.map((c) => ({ ...c, revoked_at: c.revoked_at ?? '2026-12-20T09:00:00Z' })),
    );
    await show(<ConsentsSheet visible onClose={jest.fn()} />);
    const terms = within(await screen.findByTestId('consent-terms-0'));
    expect(terms.getByText(/Needed to use Heloyu/)).toBeOnTheScreen();
    expect(terms.queryByRole('button')).toBeNull();
    expect(within(screen.getByTestId('consent-waitlist_contact-2')).getByText(/Withdrawn/)).toBeOnTheScreen();
    expect(screen.queryByTestId('withdraw-waitlist_contact')).toBeNull();
    await fireEvent.press(screen.getByTestId('withdraw-ai_assist'));
    await waitFor(() => expect(mocked.revokeConsent).toHaveBeenCalledWith('ai_assist'));
    await waitFor(() => expect(screen.queryByTestId('withdraw-ai_assist')).toBeNull());
  });

  test('a refused withdrawal is shown', async () => {
    mocked.consents.mockResolvedValue(CONSENTS);
    mocked.revokeConsent.mockRejectedValue(new ApiError(409, 'core_consent', 'x'));
    await show(<ConsentsSheet visible onClose={jest.fn()} />);
    await fireEvent.press(await screen.findByTestId('withdraw-ai_assist'));
    expect(await screen.findByRole('alert')).toHaveTextContent('That didn’t work. Try again.');
  });
});

describe('download my data', () => {
  test('prepares a copy, shows progress, then downloads through a one-time link', async () => {
    const open = jest.spyOn(Linking, 'openURL').mockResolvedValue(undefined);
    mocked.exportStatus.mockResolvedValueOnce({
      status: 'none',
      requested_at: null,
      ready_at: null,
      expires_at: null,
    });
    mocked.requestExport.mockResolvedValue({
      status: 'pending',
      requested_at: '2026-12-20T09:00:00Z',
      ready_at: null,
      expires_at: null,
    });
    mocked.exportStatus.mockResolvedValue({
      status: 'ready',
      requested_at: '2026-12-20T09:00:00Z',
      ready_at: '2026-12-20T09:00:05Z',
      expires_at: '2026-12-21T09:00:05Z',
    });
    mocked.exportLink.mockResolvedValue({ path: '/v1/exports/abc', expires_at: '2026-12-20T09:15:00Z' });
    await show(<ExportSheet visible onClose={jest.fn()} />);
    await fireEvent.press(await screen.findByTestId('export-start'));
    expect(mocked.requestExport).toHaveBeenCalled();
    expect(await screen.findByTestId('export-ready')).toHaveTextContent(/Ready until/);
    await fireEvent.press(screen.getByTestId('export-download'));
    await waitFor(() => expect(open).toHaveBeenCalledWith('http://localhost:8000/v1/exports/abc'));
  });

  test('shows the pending, failed and expired states', async () => {
    mocked.exportStatus.mockResolvedValueOnce({
      status: 'pending',
      requested_at: 'x',
      ready_at: null,
      expires_at: null,
    });
    const first = await show(<ExportSheet visible onClose={jest.fn()} />);
    expect(await screen.findByTestId('export-pending')).toHaveTextContent('Preparing your data…');
    await first.unmount();
    for (const status of ['failed', 'expired'] as const) {
      mocked.exportStatus.mockResolvedValueOnce({
        status,
        requested_at: null,
        ready_at: null,
        expires_at: null,
      });
      const view = await show(<ExportSheet visible onClose={jest.fn()} />);
      expect(await screen.findByTestId(`export-${status}`)).toBeOnTheScreen();
      expect(screen.getByTestId('export-start')).toBeOnTheScreen();
      await view.unmount();
    }
  });

  test('a link that cannot be made is reported', async () => {
    mocked.exportStatus.mockResolvedValue({
      status: 'ready',
      requested_at: 'x',
      ready_at: 'x',
      expires_at: '2026-12-21T09:00:05Z',
    });
    mocked.exportLink.mockRejectedValue(new ApiError(409, 'export_not_ready', 'x'));
    await show(<ExportSheet visible onClose={jest.fn()} />);
    await fireEvent.press(await screen.findByTestId('export-download'));
    expect(await screen.findByTestId('export-error')).toBeOnTheScreen();
  });
});

describe('restricted account (SAF-03)', () => {
  const RESTRICTED: MyRestriction = {
    restriction: {
      reason: 'harassment',
      message: 'Several reports about messages.',
      starts_at: '2026-12-19T09:00:00Z',
      ends_at: '2026-12-26T09:00:00Z',
      appeal: null,
    },
  };

  test('shows why and until when, and sends one appeal', async () => {
    mocked.restriction.mockResolvedValue(RESTRICTED);
    mocked.appeal.mockResolvedValue({
      restriction: {
        ...RESTRICTED.restriction!,
        appeal: { status: 'submitted', created_at: 'x', decided_at: null, decision_note: null },
      },
    });
    await show(<RestrictedScreen />);
    expect(await screen.findByTestId('restricted-reason')).toHaveTextContent(
      'Reason: Harassment or bullying',
    );
    expect(screen.getByTestId('restricted-message')).toHaveTextContent('Several reports about messages.');
    expect(screen.getByTestId('restricted-until')).toHaveTextContent(/Until .*2026/);
    expect(screen.getByTestId('appeal-send')).toBeDisabled();
    await fireEvent.changeText(screen.getByTestId('appeal-message'), '  It was a misunderstanding.  ');
    await fireEvent.press(screen.getByTestId('appeal-send'));
    expect(await screen.findByTestId('appeal-status')).toHaveTextContent('Appeal sent.', { exact: false });
    expect(mocked.appeal).toHaveBeenCalledWith('It was a misunderstanding.');
    expect(screen.queryByTestId('appeal-send')).toBeNull();
  });

  test('an upheld appeal and an open-ended restriction are explained', async () => {
    mocked.restriction.mockResolvedValue({
      restriction: {
        ...RESTRICTED.restriction!,
        ends_at: null,
        appeal: { status: 'upheld', created_at: 'x', decided_at: 'x', decision_note: null },
      },
    });
    await show(<RestrictedScreen />);
    expect(await screen.findByTestId('restricted-until')).toHaveTextContent(
      'Until our team reviews it again.',
    );
    expect(screen.getByTestId('appeal-status')).toHaveTextContent(/the pause stays/);
  });

  test('a refused appeal says why', async () => {
    mocked.restriction.mockResolvedValue(RESTRICTED);
    mocked.appeal.mockRejectedValue(new ApiError(409, 'already_appealed', 'x'));
    await show(<RestrictedScreen />);
    await fireEvent.changeText(await screen.findByTestId('appeal-message'), 'Please');
    await fireEvent.press(screen.getByTestId('appeal-send'));
    expect(await screen.findByTestId('appeal-error')).toHaveTextContent('You’ve already appealed this.');
  });

  test('when the restriction has ended the account is reloaded, so the app opens again', async () => {
    mocked.restriction.mockResolvedValue({ restriction: null });
    mocked.me.mockResolvedValue(session({}, { status: 'active' }).account);
    useSession.setState((state) => ({
      account: state.account && { ...state.account, status: 'restricted' },
    }));
    await show(<RestrictedScreen />);
    await waitFor(() => expect(useSession.getState().account?.status).toBe('active'));
  });

  test('support and sign-out stay available', async () => {
    mocked.restriction.mockResolvedValue(RESTRICTED);
    mocked.signOut.mockResolvedValue(undefined);
    await show(<RestrictedScreen />);
    await fireEvent.press(await screen.findByTestId('restricted-support'));
    expect(screen.getByTestId('support-sheet')).toBeOnTheScreen();
    await fireEvent.press(screen.getByTestId('restricted-sign-out'));
    await waitFor(() => expect(useSession.getState().phase).toBe('signedOut'));
  });

  test('Arabic: reason and actions are translated', async () => {
    await switchToArabic();
    mocked.restriction.mockResolvedValue(RESTRICTED);
    await show(<RestrictedScreen />);
    expect(await screen.findByTestId('restricted-reason')).toHaveTextContent('السبب: تحرش أو تنمّر', {
      exact: false,
    });
  });
});

describe('support', () => {
  test('sends a topic and a trimmed message', async () => {
    mocked.askSupport.mockResolvedValue({ id: '1', topic: 'privacy', status: 'open', created_at: 'x' });
    await show(<SupportSheet visible onClose={jest.fn()} />);
    expect(screen.getByTestId('support-send')).toBeDisabled();
    await fireEvent.press(screen.getByRole('radio', { name: 'Privacy and data' }));
    await fireEvent.changeText(screen.getByTestId('support-message'), ' Where is my data? ');
    await fireEvent.press(screen.getByTestId('support-send'));
    expect(await screen.findByTestId('support-sent')).toBeOnTheScreen();
    expect(mocked.askSupport).toHaveBeenCalledWith({ topic: 'privacy', message: 'Where is my data?' });
  });

  test('too many requests are explained', async () => {
    mocked.askSupport.mockRejectedValue(new ApiError(429, 'rate_limited', 'x'));
    await show(<SupportSheet visible onClose={jest.fn()} />);
    await fireEvent.changeText(screen.getByTestId('support-message'), 'Hello');
    await fireEvent.press(screen.getByTestId('support-send'));
    expect(await screen.findByTestId('support-error')).toHaveTextContent(/Too many tries/);
  });
});

describe('account deletion (DATA-03)', () => {
  test('the dialog explains the grace period; confirming schedules deletion and signs this device out', async () => {
    mocked.requestDeletion.mockResolvedValue({ scheduled_for: '2027-01-03T09:00:00Z', requested_at: 'x' });
    const onClose = jest.fn();
    await show(<DeleteAccountDialog visible onClose={onClose} onFailed={jest.fn()} />);
    expect(screen.getByText(/deleted after 14 days/)).toBeOnTheScreen();
    await fireEvent.press(screen.getByRole('button', { name: 'Delete my account' }));
    await waitFor(() => expect(useSession.getState().phase).toBe('signedOut'));
    expect(mocked.requestDeletion).toHaveBeenCalled();
    expect(onClose).toHaveBeenCalled();
  });

  test('cancelling the dialog changes nothing; a refused request is reported and keeps the session', async () => {
    const onFailed = jest.fn();
    const onClose = jest.fn();
    await show(<DeleteAccountDialog visible onClose={onClose} onFailed={onFailed} />);
    await fireEvent.press(screen.getByRole('button', { name: 'Keep my account' }));
    expect(onClose).toHaveBeenCalled();
    expect(mocked.requestDeletion).not.toHaveBeenCalled();
    mocked.requestDeletion.mockRejectedValue(new ApiError(409, 'cannot_delete_now', 'x'));
    await fireEvent.press(screen.getByRole('button', { name: 'Delete my account' }));
    await waitFor(() => expect(onFailed).toHaveBeenCalled());
    expect(useSession.getState().phase).toBe('signedIn');
  });

  test('during the grace period: the date and the way back', async () => {
    useSession.setState((state) => ({
      account: state.account && { ...state.account, status: 'deletion_pending' },
    }));
    mocked.deletion.mockResolvedValue({
      scheduled_for: '2027-01-03T09:00:00Z',
      requested_at: '2026-12-20T09:00:00Z',
    });
    mocked.cancelDeletion.mockResolvedValue(undefined);
    mocked.me.mockResolvedValue(session({}, { status: 'active' }).account);
    await show(<DeletionScreen />);
    expect(await screen.findByTestId('deletion-date')).toHaveTextContent(/January 3, 2027/);
    await fireEvent.press(screen.getByTestId('deletion-cancel'));
    await waitFor(() => expect(useSession.getState().account?.status).toBe('active'));
  });

  test('a failed cancel is shown; sign-out still works', async () => {
    mocked.deletion.mockResolvedValue({ scheduled_for: '2027-01-03T09:00:00Z', requested_at: 'x' });
    mocked.cancelDeletion.mockRejectedValue(new ApiError(0, 'network_error', 'x'));
    mocked.signOut.mockResolvedValue(undefined);
    await show(<DeletionScreen />);
    await fireEvent.press(await screen.findByTestId('deletion-cancel'));
    expect(await screen.findByTestId('deletion-error')).toBeOnTheScreen();
    await fireEvent.press(screen.getByTestId('deletion-sign-out'));
    await waitFor(() => expect(useSession.getState().phase).toBe('signedOut'));
  });

  test('Arabic: the date is written in Arabic', async () => {
    await switchToArabic();
    mocked.deletion.mockResolvedValue({ scheduled_for: '2027-01-03T09:00:00Z', requested_at: 'x' });
    await show(<DeletionScreen />);
    expect(await screen.findByTestId('deletion-date')).toHaveTextContent(/يناير/);
  });
});

describe('account status watcher', () => {
  test('a "restricted" or "deletion pending" refusal reloads the account; other errors do not', async () => {
    mocked.me.mockResolvedValue(session({}, { status: 'restricted' }).account);
    watchAccountStatus(new ApiError(403, 'not_found', 'x'));
    watchAccountStatus(new Error('boom'));
    expect(mocked.me).not.toHaveBeenCalled();
    watchAccountStatus(new ApiError(403, 'account_restricted', 'x'));
    await waitFor(() => expect(useSession.getState().account?.status).toBe('restricted'));
    mocked.me.mockRejectedValue(new ApiError(0, 'network_error', 'x'));
    watchAccountStatus(new ApiError(403, 'deletion_pending', 'x'));
    await waitFor(() => expect(mocked.me).toHaveBeenCalledTimes(2));
  });
});
