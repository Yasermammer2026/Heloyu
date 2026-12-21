import { mockStore } from '@/test-support/auth';
import { mockParams } from '@/test-support/router';

import { render, screen, waitFor } from '@testing-library/react-native';

import NotFound from '@/app/+not-found';
import OAuthCallback from '@/app/auth/callback';
import InviteLink from '@/app/invite/[slug]';

test('the OAuth return link hands over to the entry gate without showing the code', async () => {
  await render(<OAuthCallback />);
  expect(screen.getByText('redirect:/')).toBeOnTheScreen();
  expect(screen.queryByText(/code=/)).toBeNull();
});

test('unknown links go to the entry gate', async () => {
  await render(<NotFound />);
  expect(screen.getByText('redirect:/')).toBeOnTheScreen();
});

test('an invite link is remembered on the device, then the normal entry follows', async () => {
  mockParams.current = { slug: 'kestrel-week' };
  await render(<InviteLink />);
  await waitFor(() => expect(screen.getByText('redirect:/')).toBeOnTheScreen());
  expect(mockStore.get('heloyu.campus.invite')).toBe('kestrel-week');
});

test('a malformed invite link is ignored', async () => {
  mockStore.clear();
  mockParams.current = { slug: '../../etc' };
  await render(<InviteLink />);
  await waitFor(() => expect(screen.getByText('redirect:/')).toBeOnTheScreen());
  expect(mockStore.has('heloyu.campus.invite')).toBe(false);
});
