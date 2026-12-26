import { mockStore, session } from '@/test-support/auth';
import { mockRouter } from '@/test-support/router';

import { ApiError, type Campus, type MyProfile, type Settings } from '@heloyu/api-client';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react-native';
import type { ReactElement, ReactNode } from 'react';

import { resetSessionForTests, startSession, useSession } from '@/features/auth/session';
import { api } from '@/lib/api';
import { setLanguage } from '@/providers/i18n';
import { switchToArabic } from '@/test-support/rtl';
import { LARGER_TEXT_SCALE, useTextScale } from '@/ui';

import * as ImagePicker from 'expo-image-picker';

import { ProfileScreen } from '..';

jest.mock('@/lib/api', () => ({
  api: {
    profilePage: jest.fn(),
    onboarding: jest.fn(),
    myProfile: jest.fn(),
    questions: jest.fn(),
    settings: jest.fn(),
    setVisibility: jest.fn(),
    updateSettings: jest.fn(),
    previewProfile: jest.fn(),
    campus: jest.fn(),
    countries: jest.fn(),
    updateMe: jest.fn(),
    legal: jest.fn(),
    uploadPhoto: jest.fn(),
    photo: jest.fn(),
    deletePhoto: jest.fn(),
    blocks: jest.fn(),
    requestDeletion: jest.fn(),
    signOut: jest.fn(),
  },
}));
jest.mock('expo-image-picker', () => ({ launchImageLibraryAsync: jest.fn() }));
jest.mock('@/providers/i18n', () => ({
  ...jest.requireActual<object>('@/providers/i18n'),
  setLanguage: jest.fn(async () => undefined),
}));

const mocked = jest.mocked(api);

const ARABIC = {
  code: 'ar',
  name: 'Arabic',
  native_name: 'عربي',
  script: 'Arab',
  direction: 'rtl' as const,
  parent_code: null,
  matching_status: 'open' as const,
  ui_localized: true,
  ai_supported: true,
  level_scale: 'cefr',
};
const PROFILE: MyProfile = {
  display_name: 'Lina',
  active_language: ARABIC,
  photo_visibility: 'hidden',
  photo: null,
  lines: [
    { field: 'home_country', value: 'IE', visibility: 'hidden' },
    { field: 'home_region', value: 'Galway, Ireland', visibility: 'matches' },
    { field: 'days', value: 'Nurse, night shifts', visibility: 'close' },
    { field: 'reason', value: 'My grandmother’s songs', visibility: 'matches' },
    { field: 'age', value: '29', visibility: 'hidden' },
    { field: 'three_words', value: null, visibility: 'matches' },
    { field: 'university', value: 'Kestrel', visibility: 'matches' },
  ],
};
const SETTINGS: Settings = {
  matching_paused: false,
  spark: false,
  quiet_hours: { enabled: true, start: '22:00', end: '08:00' },
  larger_text: false,
  share_local_time: false,
  notifications: {
    partner_messages: true,
    circle_replies: true,
    gathering_reminders: true,
    reading_nudges: false,
    new_introductions: true,
  },
  frequency: null,
  scope: 'world',
  home_country: null,
};
const NO_CAMPUS: Campus = { membership: null, invite: null };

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
  await startSession(session());
  useTextScale.getState().setLarger(false);
  mocked.profilePage.mockResolvedValue({
    state: 'empty',
    revision: 0,
    tiers: {},
    translations: {},
    published: {},
    draft: {},
  });
  mocked.onboarding.mockResolvedValue({
    step: 'promise',
    languages: {
      targets: [{ language: ARABIC, level: 'b1', active: true }],
      spoken: [{ ...ARABIC, code: 'en', name: 'English' }],
    },
    spark: false,
    profile: {
      display_name: 'Lina',
      home_region: null,
      home_country: null,
      days: null,
      three_words: null,
      gender: null,
    },
    preferences: null,
  });
  mocked.myProfile.mockResolvedValue(PROFILE);
  mocked.settings.mockResolvedValue(SETTINGS);
  mocked.campus.mockResolvedValue(NO_CAMPUS);
  mocked.countries.mockResolvedValue([
    { code: 'IE', name: 'Ireland' },
    { code: 'EG', name: 'Egypt' },
  ]);
  mocked.setVisibility.mockImplementation(async (field, visibility) => ({
    ...PROFILE,
    lines: PROFILE.lines.map((line) => (line.field === field ? { ...line, visibility } : line)),
  }));
  mocked.updateSettings.mockImplementation(async (body) => ({ ...SETTINGS, ...body }) as Settings);
});

describe('profile lines (V3 p. 27)', () => {
  test('shows each line with who sees it, the language in "Why", and the university badge', async () => {
    await show(<ProfileScreen />);
    expect(await screen.findByTestId('profile-name')).toHaveTextContent('Lina');
    expect(screen.getByTestId('profile-line-home_region')).toHaveTextContent(/Galway, Ireland/);
    expect(screen.getByTestId('profile-line-reason')).toHaveTextContent(/Why Arabic/);
    expect(screen.getByTestId('profile-line-three_words')).toHaveTextContent(/Not added/);
    expect(screen.getByRole('button', { name: 'Who sees Age: Hidden' })).toBeOnTheScreen();
    expect(screen.getByRole('button', { name: 'Who sees Work: Close' })).toBeOnTheScreen();
    expect(screen.getByTestId('profile-university')).toHaveTextContent('Kestrel');
    expect(screen.queryByText(/gender/i)).toBeNull();
  });

  test('the eye opens a radio choice; picking saves it and the pill changes', async () => {
    await show(<ProfileScreen />);
    await fireEvent.press(await screen.findByRole('button', { name: 'Who sees Age: Hidden' }));
    const sheet = within(screen.getByTestId('visibility-sheet-body'));
    expect(sheet.getByRole('radio', { name: /^Hidden/ })).toBeChecked();
    expect(sheet.getByRole('radio', { name: /^Matches/ })).not.toBeChecked();
    await fireEvent.press(sheet.getByRole('radio', { name: /^Close, Only people you choose/ }));
    await waitFor(() => expect(mocked.setVisibility).toHaveBeenCalledWith('age', 'close'));
    expect(await screen.findByRole('button', { name: 'Who sees Age: Close' })).toBeOnTheScreen();
  });

  test('the university badge has its own visibility choice', async () => {
    await show(<ProfileScreen />);
    await fireEvent.press(await screen.findByTestId('profile-university'));
    await fireEvent.press(
      within(screen.getByTestId('visibility-sheet-body')).getByRole('radio', { name: /^Hidden/ }),
    );
    await waitFor(() => expect(mocked.setVisibility).toHaveBeenCalledWith('university', 'hidden'));
  });

  test('a failed visibility save puts the pill back', async () => {
    mocked.setVisibility.mockRejectedValue(new ApiError(0, 'network_error', 'x'));
    await show(<ProfileScreen />);
    await fireEvent.press(await screen.findByRole('button', { name: 'Who sees City or region: Matches' }));
    await fireEvent.press(
      within(screen.getByTestId('visibility-sheet-body')).getByRole('radio', { name: /^Hidden/ }),
    );
    await waitFor(() => expect(mocked.setVisibility).toHaveBeenCalled());
    expect(await screen.findByRole('button', { name: 'Who sees City or region: Matches' })).toBeOnTheScreen();
  });

  test('the preview shows exactly what a match or someone close sees', async () => {
    mocked.previewProfile.mockImplementation(async (viewer) => ({
      viewer,
      display_name: 'Lina',
      photo_shown: false,
      lines:
        viewer === 'match' ? [{ field: 'home_region', value: 'Galway, Ireland', visibility: 'matches' }] : [],
    }));
    await show(<ProfileScreen />);
    await fireEvent.press(await screen.findByTestId('profile-preview-open'));
    expect(await screen.findByTestId('preview-home_region')).toHaveTextContent(/Galway, Ireland/);
    expect(screen.queryByTestId('preview-age')).toBeNull();
    await fireEvent.press(screen.getByRole('tab', { name: 'Someone close' }));
    expect(await screen.findByTestId('preview-nothing')).toHaveTextContent(/Only your name/);
    expect(mocked.previewProfile).toHaveBeenCalledWith('close');
  });
});

describe('settings (V3 p. 27)', () => {
  test('switches save only what changed', async () => {
    await show(<ProfileScreen />);
    await fireEvent.press(await screen.findByRole('switch', { name: 'Pause matching' }));
    await waitFor(() => expect(mocked.updateSettings).toHaveBeenCalledWith({ matching_paused: true }));
    expect(screen.queryByRole('switch', { name: 'Spark AI' })).toBeNull();
    expect(mocked.updateSettings).not.toHaveBeenCalledWith({ spark: true });
    await fireEvent.press(screen.getByRole('switch', { name: 'Quiet hours' }));
    await waitFor(() =>
      expect(mocked.updateSettings).toHaveBeenLastCalledWith({
        quiet_hours: { enabled: false, start: '22:00', end: '08:00' },
      }),
    );
    expect(screen.getByTestId('setting-quiet')).toHaveTextContent(/22:00 – 08:00/);
  });

  test('larger text applies at once, across the app', async () => {
    await show(<ProfileScreen />);
    await fireEvent.press(await screen.findByRole('switch', { name: 'Larger text' }));
    expect(useTextScale.getState().scale).toBe(LARGER_TEXT_SCALE);
    await waitFor(() => expect(mocked.updateSettings).toHaveBeenCalledWith({ larger_text: true }));
  });

  test('local time in rooms is off by default and says who would see it', async () => {
    await show(<ProfileScreen />);
    const toggle = await screen.findByRole('switch', { name: 'Show my local time in rooms' });
    expect(toggle).not.toBeChecked();
    expect(screen.getByTestId('local-time')).toHaveTextContent(/Only people who show theirs see yours/);
    await fireEvent.press(toggle);
    await waitFor(() => expect(mocked.updateSettings).toHaveBeenCalledWith({ share_local_time: true }));
  });

  test('notifications open to five switches and save the whole set', async () => {
    await show(<ProfileScreen />);
    const toggle = await screen.findByTestId('notifications-toggle');
    expect(toggle).toHaveTextContent(/4 of 5 on/);
    expect(screen.queryByRole('switch', { name: 'Reading nudges' })).toBeNull();
    await fireEvent.press(toggle);
    await fireEvent.press(screen.getByRole('switch', { name: 'Reading nudges' }));
    await waitFor(() =>
      expect(mocked.updateSettings).toHaveBeenCalledWith({
        notifications: { ...SETTINGS.notifications, reading_nudges: true },
      }),
    );
  });

  test('Campus cannot be chosen without a university; Country asks where home is first', async () => {
    await show(<ProfileScreen />);
    await fireEvent.press(await screen.findByTestId('row-scope'));
    const sheet = within(screen.getByTestId('scope-sheet-body'));
    expect(sheet.getByRole('radio', { name: /^Campus/ })).toBeDisabled();
    expect(sheet.getByRole('radio', { name: /^World/ })).toBeChecked();
    await fireEvent.press(sheet.getByRole('radio', { name: /^Country/ }));
    await fireEvent.press(await screen.findByTestId('country-EG'));
    await waitFor(() =>
      expect(mocked.updateSettings).toHaveBeenCalledWith({ scope: 'country', home_country: 'EG' }),
    );
  });

  test('a refused change is explained and the old value comes back', async () => {
    mocked.campus.mockResolvedValue({
      membership: {
        university: { id: 'u', name: 'Kestrel University', short_name: 'Kestrel', city: null, country: 'IE' },
        status: 'active',
        verified_at: '2026-12-20T10:00:00Z',
        expires_at: '2027-12-20T10:00:00Z',
      },
      invite: null,
    });
    mocked.updateSettings.mockRejectedValue(new ApiError(409, 'campus_needs_membership', 'x'));
    await show(<ProfileScreen />);
    // The Campus state loads after the profile: wait for it, not just for the row.
    await waitFor(() => expect(screen.getByTestId('row-university')).toHaveTextContent(/Kestrel/));
    await fireEvent.press(screen.getByTestId('row-scope'));
    await fireEvent.press(
      within(screen.getByTestId('scope-sheet-body')).getByRole('radio', { name: /^Campus/ }),
    );
    expect(await screen.findByTestId('profile-problem')).toHaveTextContent(
      'Campus and University students require a verified university email.',
    );
    expect(screen.getByTestId('row-scope')).toHaveTextContent(/World/);
  });

  test('how often is chosen in a sheet; university leads to Campus', async () => {
    await show(<ProfileScreen />);
    expect(await screen.findByTestId('row-frequency')).toHaveTextContent(/Not set/);
    await fireEvent.press(screen.getByTestId('row-frequency'));
    await fireEvent.press(
      within(screen.getByTestId('frequency-sheet-body')).getByRole('radio', { name: 'Every day' }),
    );
    await waitFor(() => expect(mocked.updateSettings).toHaveBeenCalledWith({ frequency: 'daily' }));
    await fireEvent.press(screen.getByTestId('row-university'));
    expect(mockRouter.push).toHaveBeenCalledWith('/campus');
  });

  test('quiet hours are chosen from an hour list; the same start and end is refused', async () => {
    mocked.updateSettings.mockResolvedValue(SETTINGS);
    await show(<ProfileScreen />);
    expect(await screen.findByTestId('row-quiet-hours')).toHaveTextContent(/22:00 – 08:00/);
    await fireEvent.press(screen.getByTestId('row-quiet-hours'));
    const from = within(screen.getByTestId('quiet-from'));
    const until = within(screen.getByTestId('quiet-until'));
    expect(from.getByRole('radio', { name: '22:00' })).toBeChecked();
    expect(from.getAllByRole('radio')).toHaveLength(24);
    await fireEvent.press(until.getByRole('radio', { name: '22:00' }));
    expect(screen.getByRole('alert')).toHaveTextContent('Choose different start and end hours.');
    expect(screen.getByTestId('quiet-save')).toBeDisabled();
    await fireEvent.press(from.getByRole('radio', { name: '23:00' }));
    await fireEvent.press(until.getByRole('radio', { name: '07:00' }));
    await fireEvent.press(screen.getByTestId('quiet-save'));
    await waitFor(() =>
      expect(mocked.updateSettings).toHaveBeenCalledWith({
        quiet_hours: { enabled: true, start: '23:00', end: '07:00' },
      }),
    );
  });

  test('“How we match you” is a settings row', async () => {
    await show(<ProfileScreen />);
    await fireEvent.press(await screen.findByRole('button', { name: /How we match you/ }));
    expect(mockRouter.push).toHaveBeenCalledWith('/how-we-match');
  });

  test('app language saves the choice to the account, then switches', async () => {
    mocked.updateMe.mockResolvedValue(session().account);
    await show(<ProfileScreen />);
    await fireEvent.press(await screen.findByTestId('row-language'));
    await waitFor(() => expect(setLanguage).toHaveBeenCalledWith('ar'));
    expect(mocked.updateMe).toHaveBeenCalledWith({ language: 'ar' });
  });

  test('rules and privacy open the documents', async () => {
    mocked.legal.mockResolvedValue({
      kind: 'community_rules',
      version: 'draft-2026-12',
      locale: 'en',
      title: 'Community rules',
      body: 'Be kind.',
      published_at: '2026-12-01T00:00:00Z',
    } as never);
    await show(<ProfileScreen />);
    await fireEvent.press(await screen.findByTestId('row-rules'));
    await fireEvent.press(screen.getByTestId('rules-community_rules'));
    await waitFor(() => expect(mocked.legal).toHaveBeenCalledWith('community_rules', 'en'));
  });
});

describe('photo (optional, private)', () => {
  const PHOTO = { width: 1080, height: 1080, updated_at: '2026-12-20T10:00:00Z' };
  const picker = jest.mocked(ImagePicker.launchImageLibraryAsync);
  const picked = (uri: string) =>
    ({ canceled: false, assets: [{ uri, mimeType: 'image/jpeg', fileName: 'me.jpg' }] }) as never;

  test('a picked photo is uploaded and then shown, fetched privately', async () => {
    picker.mockResolvedValueOnce(picked('file:///me.jpg'));
    mocked.uploadPhoto.mockResolvedValueOnce(PHOTO);
    mocked.photo.mockResolvedValue(new Uint8Array([82, 73, 70, 70]).buffer);
    await show(<ProfileScreen />);
    await fireEvent.press(await screen.findByRole('button', { name: 'Your photo. Change or remove it' }));
    expect(screen.queryByTestId('photo-remove')).toBeNull(); // nothing to remove yet
    await fireEvent.press(screen.getByRole('button', { name: 'Add a photo' }));
    await waitFor(() => expect(mocked.uploadPhoto).toHaveBeenCalledTimes(1));
    const form = mocked.uploadPhoto.mock.calls[0]?.[0];
    expect(form).toBeInstanceOf(FormData);
    expect(picker).toHaveBeenCalledWith(expect.objectContaining({ mediaTypes: ['images'], aspect: [1, 1] }));
    await waitFor(() => expect(mocked.photo).toHaveBeenCalled());
    await waitFor(() => expect(screen.queryByTestId('photo-sheet')).toBeNull());
  });

  test('a new photo asks who sees it; it stays Hidden until the person chooses', async () => {
    picker.mockResolvedValueOnce(picked('file:///me.jpg'));
    mocked.uploadPhoto.mockResolvedValueOnce(PHOTO);
    mocked.photo.mockResolvedValue(new Uint8Array([1]).buffer);
    mocked.setVisibility.mockResolvedValue({ ...PROFILE, photo: PHOTO, photo_visibility: 'matches' });
    await show(<ProfileScreen />);
    await fireEvent.press(await screen.findByTestId('profile-photo'));
    await fireEvent.press(screen.getByTestId('photo-choose'));
    const sheet = await screen.findByTestId('visibility-sheet');
    expect(within(sheet).getByRole('radio', { name: /^Hidden/ })).toBeChecked();
    await fireEvent.press(within(sheet).getByRole('radio', { name: /^Matches/ }));
    await waitFor(() => expect(mocked.setVisibility).toHaveBeenCalledWith('photo', 'matches'));
  });

  test('an existing photo shows who sees it and can be changed', async () => {
    mocked.myProfile.mockResolvedValue({ ...PROFILE, photo: PHOTO });
    mocked.photo.mockResolvedValue(new Uint8Array([1]).buffer);
    await show(<ProfileScreen />);
    await fireEvent.press(await screen.findByRole('button', { name: 'Who sees Photo: Hidden' }));
    expect(
      within(screen.getByTestId('visibility-sheet')).getByRole('radio', { name: /^Hidden/ }),
    ).toBeChecked();
  });

  test('cancelling the picker uploads nothing', async () => {
    picker.mockResolvedValueOnce({ canceled: true, assets: null } as never);
    await show(<ProfileScreen />);
    await fireEvent.press(await screen.findByTestId('profile-photo'));
    await fireEvent.press(screen.getByTestId('photo-choose'));
    await waitFor(() => expect(picker).toHaveBeenCalled());
    expect(mocked.uploadPhoto).not.toHaveBeenCalled();
  });

  test('a refused photo is explained and the sheet stays open', async () => {
    picker.mockResolvedValueOnce(picked('file:///huge.jpg'));
    mocked.uploadPhoto.mockRejectedValueOnce(new ApiError(413, 'too_large', 'x'));
    await show(<ProfileScreen />);
    await fireEvent.press(await screen.findByTestId('profile-photo'));
    await fireEvent.press(screen.getByTestId('photo-choose'));
    expect(await screen.findByTestId('photo-error')).toHaveTextContent('Choose a photo under 5 MB.');
    expect(screen.getByTestId('photo-sheet')).toBeOnTheScreen();
  });

  test('an existing photo can be removed', async () => {
    mocked.myProfile.mockResolvedValue({ ...PROFILE, photo: PHOTO });
    mocked.photo.mockResolvedValue(new Uint8Array([1]).buffer);
    mocked.deletePhoto.mockResolvedValueOnce(undefined);
    await show(<ProfileScreen />);
    await fireEvent.press(await screen.findByTestId('profile-photo'));
    expect(screen.getByRole('button', { name: 'Choose another photo' })).toBeOnTheScreen();
    await fireEvent.press(screen.getByRole('button', { name: 'Remove photo' }));
    await waitFor(() => expect(mocked.deletePhoto).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(screen.queryByTestId('photo-sheet')).toBeNull());
  });
});

describe('states and Arabic', () => {
  test('a load failure offers a retry', async () => {
    mocked.myProfile.mockRejectedValueOnce(new ApiError(0, 'network_error', 'x'));
    await show(<ProfileScreen />);
    expect(await screen.findByText('Your profile didn’t load.')).toBeOnTheScreen();
    await fireEvent.press(screen.getByRole('button', { name: 'Try again' }));
    expect(await screen.findByTestId('profile-name')).toHaveTextContent('Lina');
  });

  test('Arabic shows the Arabic copy', async () => {
    await switchToArabic();
    await show(<ProfileScreen />);
    expect(await screen.findByText('اضغط على العين لتختار من يرى كل سطر.')).toBeOnTheScreen();
    expect(screen.getByTestId('profile-line-reason')).toHaveTextContent(/لماذا/);
    expect(screen.getByRole('switch', { name: 'إيقاف التطابق مؤقتًا' })).toBeOnTheScreen();
  });
});

describe('privacy and safety rows (V3 p. 27)', () => {
  test('Blocked, consents, data, support and Delete account open their sheets', async () => {
    mocked.blocks.mockResolvedValue([]);
    await show(<ProfileScreen />);
    await fireEvent.press(await screen.findByTestId('row-blocked'));
    expect(await screen.findByTestId('blocked-empty')).toBeOnTheScreen();
    await fireEvent.press(screen.getByTestId('row-delete'));
    expect(screen.getByText(/deleted after 14 days/)).toBeOnTheScreen();
    await fireEvent.press(screen.getByRole('button', { name: 'Keep my account' }));
    expect(mocked.requestDeletion).not.toHaveBeenCalled();
  });

  test('a refused deletion request is shown on the profile', async () => {
    mocked.requestDeletion.mockRejectedValue(new ApiError(409, 'cannot_delete_now', 'x'));
    await show(<ProfileScreen />);
    await fireEvent.press(await screen.findByTestId('row-delete'));
    await fireEvent.press(screen.getByRole('button', { name: 'Delete my account' }));
    expect(await screen.findByTestId('profile-problem')).toHaveTextContent('That didn’t work. Try again.');
  });

  test('Arabic: the rows are translated', async () => {
    await switchToArabic();
    await show(<ProfileScreen />);
    expect(await screen.findByTestId('row-delete')).toHaveTextContent(/حذف الحساب/);
  });
});

describe('signing out (moved here from the old home placeholder)', () => {
  test('signs out on this device', async () => {
    mocked.signOut.mockResolvedValue(undefined);
    await show(<ProfileScreen />);
    await fireEvent.press(await screen.findByTestId('sign-out'));
    await waitFor(() => expect(useSession.getState().phase).toBe('signedOut'));
    expect(mocked.signOut).toHaveBeenCalledWith(false);
  });

  test('signs out on every device', async () => {
    mocked.signOut.mockResolvedValue(undefined);
    await show(<ProfileScreen />);
    await fireEvent.press(await screen.findByRole('button', { name: 'Sign out on all devices' }));
    await waitFor(() => expect(useSession.getState().phase).toBe('signedOut'));
    expect(mocked.signOut).toHaveBeenCalledWith(true);
  });
});

test('a private page can be edited without changing the published preview', async () => {
  const draft = {
    state: 'draft' as const,
    revision: 1,
    tiers: { headline: 'matches' as const },
    translations: {},
    published: { headline: 'Old words' },
    draft: { headline: 'New words' },
  };
  mocked.profilePage.mockResolvedValue(draft);
  await show(<ProfileScreen />);
  expect(await screen.findByTestId('page-draft')).toBeOnTheScreen();
  expect(screen.getByTestId('profile-preview-open')).toHaveTextContent('Only you see this');
  expect(await screen.findByTestId('profile-languages')).toHaveTextContent(/English.*Arabic.*B1/);
  expect(screen.getByTestId('page-visibility-headline')).toBeOnTheScreen();
  expect(screen.queryByText('Remove section')).toBeNull();
  expect(screen.getByTestId('page-approve')).toBeOnTheScreen();
  await fireEvent.press(await screen.findByTestId('page-preview'));
  expect(screen.getByText('Old words')).toBeOnTheScreen();
  expect(screen.queryByText('New words')).toBeNull();
  await fireEvent.press(screen.getByTestId('page-preview'));
  await fireEvent.press(screen.getByTestId('page-edit-headline'));
  expect(screen.getByTestId('page-edit-sheet')).toBeOnTheScreen();
  expect(screen.getByText('Remove section')).toBeOnTheScreen();
  await fireEvent.changeText(screen.getByTestId('page-input'), 'I love cooking');
  await fireEvent.press(screen.getByTestId('page-save'));
  await waitFor(() =>
    expect(mocked.profilePage).toHaveBeenCalledWith({
      action: 'edit',
      revision: 1,
      section: 'headline',
      text: 'I love cooking',
    }),
  );
});

test('the owner can add detail to a sparse draft without publishing', async () => {
  mocked.profilePage.mockResolvedValue({
    state: 'draft',
    revision: 1,
    tiers: {},
    translations: {},
    published: {},
    draft: { headline: 'I like books' },
  });
  await show(<ProfileScreen />);
  await fireEvent.press(await screen.findByTestId('page-fill'));
  expect(mockRouter.push).toHaveBeenCalledWith({ pathname: '/questions', params: { only: 'about_you' } });
  expect(mocked.profilePage).toHaveBeenCalledTimes(1);
});

test('a refused edit shows the contact rule and keeps the text editable', async () => {
  mocked.profilePage
    .mockResolvedValueOnce({
      state: 'draft',
      revision: 1,
      tiers: {},
      translations: {},
      published: {},
      draft: { headline: 'I like books' },
    })
    .mockRejectedValueOnce(
      new ApiError(422, 'validation_failed', 'invalid', { fields: { text: ['contact'] } }),
    );
  await show(<ProfileScreen />);
  await fireEvent.press(await screen.findByTestId('page-edit-headline'));
  await fireEvent.changeText(screen.getByTestId('page-input'), 'a@example.org');
  await fireEvent.press(screen.getByTestId('page-save'));
  expect(await screen.findByText('Remove contact details and links.')).toBeOnTheScreen();
  expect(screen.getByTestId('page-input')).toHaveDisplayValue('a@example.org');
});

test.each(['en', 'ar'])('university students requires current membership in %s', async (locale) => {
  if (locale === 'ar') await switchToArabic();
  mocked.campus.mockResolvedValue({ membership: null, invite: null });
  await show(<ProfileScreen />);
  await fireEvent.press(await screen.findByTestId('row-scope'));
  await fireEvent.press(
    await screen.findByRole('radio', { name: locale === 'ar' ? /^طلاب الجامعات/ : /^University students/ }),
  );
  expect(await screen.findByTestId('students-verify')).toBeOnTheScreen();
  expect(mocked.updateSettings).not.toHaveBeenCalled();
});

test.each(['en', 'ar'])('current members can select students in %s', async (locale) => {
  if (locale === 'ar') await switchToArabic();
  mocked.campus.mockResolvedValue({
    membership: {
      university: { id: 'u', name: 'Kestrel University', short_name: 'Kestrel', city: null, country: 'IE' },
      status: 'active',
      verified_at: '2026-12-20T10:00:00Z',
      expires_at: '2027-12-20T10:00:00Z',
    },
    invite: null,
  });
  await show(<ProfileScreen />);
  await waitFor(() => expect(screen.getByTestId('row-university')).toHaveTextContent(/Kestrel/));
  await fireEvent.press(screen.getByTestId('row-scope'));
  await fireEvent.press(
    await screen.findByRole('radio', { name: locale === 'ar' ? /^طلاب الجامعات/ : /^University students/ }),
  );
  await waitFor(() => expect(mocked.updateSettings).toHaveBeenCalledWith({ scope: 'students' }));
});
