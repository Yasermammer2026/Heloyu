import { useNetInfo } from '@react-native-community/netinfo';
import { act, fireEvent, render, screen, within } from '@testing-library/react-native';
import { AccessibilityInfo, Dimensions, Text as RNText, StyleSheet } from 'react-native';

import { switchToArabic } from '@/test-support/rtl';

import { Dialog } from '../dialog';
import { OfflineBanner } from '../offline-banner';
import { Screen } from '../screen';
import { ScreenState } from '../screen-state';
import { Sheet } from '../sheet';

const netInfo = jest.mocked(useNetInfo);
const online = {
  type: 'wifi',
  isConnected: true,
  isInternetReachable: true,
  details: null,
} as unknown as ReturnType<typeof useNetInfo>;
function network(state: Partial<{ isConnected: boolean | null; isInternetReachable: boolean | null }>) {
  netInfo.mockReturnValue({ ...online, ...state } as ReturnType<typeof useNetInfo>);
}

beforeEach(() => network({}));

describe('ScreenState', () => {
  test('loading: busy progress, V3 copy, no action', async () => {
    await render(<ScreenState kind="loading" />);
    const state = screen.getByTestId('screen-state-loading');
    expect(state).toHaveProp('accessibilityRole', 'progressbar');
    expect(state).toBeBusy();
    expect(screen.getByText('Gathering your people…')).toBeOnTheScreen();
    expect(screen.queryByRole('button')).toBeNull();
  });

  test('empty: title, message, tangerine action and a quiet alternative', async () => {
    const meet = jest.fn();
    const talk = jest.fn();
    await render(
      <ScreenState
        kind="empty"
        action={{ label: 'Meet someone', onPress: meet }}
        secondaryAction={{ label: 'Talk now instead', onPress: talk }}
      />,
    );
    expect(screen.getByRole('header', { name: 'Quiet, for now.' })).toBeOnTheScreen();
    expect(screen.getByText('First hellos land here.')).toBeOnTheScreen();
    await fireEvent.press(screen.getByRole('button', { name: 'Meet someone' }));
    await fireEvent.press(screen.getByRole('button', { name: 'Talk now instead' }));
    expect(meet).toHaveBeenCalled();
    expect(talk).toHaveBeenCalled();
  });

  test('error: "Try again" retries and reassures that nothing is lost', async () => {
    const retry = jest.fn();
    await render(<ScreenState kind="error" onRetry={retry} />);
    expect(screen.getByText('Lost in translation.')).toBeOnTheScreen();
    expect(screen.getByText('Nothing you wrote is lost.')).toBeOnTheScreen();
    expect(screen.getByTestId('screen-state-error-action')).toHaveStyle({ alignSelf: 'center' });
    await fireEvent.press(screen.getByRole('button', { name: 'Try again' }));
    expect(retry).toHaveBeenCalledTimes(1);
  });

  test('offline and custom copy', async () => {
    await render(<ScreenState kind="offline" title="Custom" message="Details" testID="s" />);
    expect(screen.getByText('Custom')).toBeOnTheScreen();
    expect(screen.getByText('Details')).toBeOnTheScreen();
    expect(screen.getByTestId('s')).not.toHaveProp('accessibilityRole', 'progressbar');
  });

  test('Arabic copy for every state', async () => {
    await switchToArabic();
    await render(
      <>
        <ScreenState kind="loading" />
        <ScreenState kind="empty" />
        <ScreenState kind="offline" />
        <ScreenState kind="error" onRetry={jest.fn()} />
      </>,
    );
    for (const text of [
      'نجمع ناسك…',
      'هدوء، حتى الآن.',
      'أنت غير متصل.',
      'ضاع في الترجمة.',
      'لم يضِع شيء مما كتبت.',
    ]) {
      expect(screen.getByText(text)).toBeOnTheScreen();
    }
    expect(screen.getByRole('button', { name: 'حاول مجدداً' })).toBeOnTheScreen();
  });

  test('loading animation stops when unmounted and is skipped with reduced motion', async () => {
    jest.spyOn(AccessibilityInfo, 'isReduceMotionEnabled').mockResolvedValue(true);
    await render(<ScreenState kind="loading" />);
    await act(async () => {});
    await screen.unmount();
  });
});

describe('OfflineBanner', () => {
  test('hidden while online or when reachability is unknown', async () => {
    await render(<OfflineBanner />);
    expect(screen.queryByTestId('offline-banner')).toBeNull();
    network({ isConnected: null, isInternetReachable: null });
    await render(<OfflineBanner />);
    expect(screen.queryByTestId('offline-banner')).toBeNull();
  });

  test.each([[{ isConnected: false }], [{ isConnected: true, isInternetReachable: false }]])(
    'announced when the device is offline: %p',
    async (state) => {
      network(state);
      await render(<OfflineBanner />);
      expect(screen.getByRole('alert')).toHaveTextContent('Offline · messages wait');
    },
  );

  test('override for previews, in Arabic', async () => {
    await switchToArabic();
    await render(<OfflineBanner offline />);
    expect(screen.getByRole('alert')).toHaveTextContent('غير متصل · الرسائل تنتظر');
  });
});

describe('Screen', () => {
  test('scrolling content with a footer and the offline banner when offline', async () => {
    network({ isConnected: false });
    await render(
      <Screen footer={<RNText>footer</RNText>} testID="screen">
        <RNText>body</RNText>
      </Screen>,
    );
    expect(screen.getByText('body')).toBeOnTheScreen();
    expect(screen.getByText('footer')).toBeOnTheScreen();
    expect(screen.getByTestId('offline-banner')).toBeOnTheScreen();
  });

  test('fixed layout without the banner', async () => {
    network({ isConnected: false });
    await render(
      <Screen scroll={false} offlineBanner={false}>
        <RNText>state</RNText>
      </Screen>,
    );
    expect(screen.getByText('state')).toBeOnTheScreen();
    expect(screen.queryByTestId('offline-banner')).toBeNull();
  });

  test('a header band is pinned by default, or scrolls away with the content', async () => {
    await render(
      <Screen header={<RNText>band</RNText>} headerColor="#FF6B3D" testID="s">
        <RNText>body</RNText>
      </Screen>,
    );
    expect(screen.getByText('band')).toBeOnTheScreen();
    expect(screen.queryByTestId('screen-status-bar')).toBeNull();
    const pinned = screen.getByTestId('s-scroll');
    expect(within(pinned).queryByText('band')).toBeNull();

    await render(
      <Screen header={<RNText>band</RNText>} headerColor="#FF6B3D" scrollHeader testID="s">
        <RNText>body</RNText>
      </Screen>,
    );
    expect(screen.getByTestId('screen-status-bar')).toHaveStyle({ backgroundColor: '#FF6B3D' });
    const scrolling = screen.getByTestId('s-scroll');
    expect(within(scrolling).getByText('band')).toBeOnTheScreen();
    expect(within(scrolling).getByText('body')).toBeOnTheScreen();
  });
});

describe('Sheet', () => {
  test('hidden until visible; shows its title and content', async () => {
    const { rerender } = await render(
      <Sheet visible={false} onClose={jest.fn()} title="Who sees this line?">
        <RNText>options</RNText>
      </Sheet>,
    );
    expect(screen.queryByText('options')).toBeNull();
    await rerender(
      <Sheet visible onClose={jest.fn()} title="Who sees this line?" testID="sheet">
        <RNText>options</RNText>
      </Sheet>,
    );
    expect(screen.getByRole('header', { name: 'Who sees this line?' })).toBeOnTheScreen();
    expect(screen.getByText('options')).toBeOnTheScreen();
  });

  test('closes from the close button, the backdrop and the back button', async () => {
    const onClose = jest.fn();
    await render(
      <Sheet visible onClose={onClose} title="Sheet" testID="sheet">
        <RNText>content</RNText>
      </Sheet>,
    );
    // The panel is modal for screen readers, so only the close button is exposed; the backdrop is for touch.
    await fireEvent.press(screen.getByRole('button', { name: 'Dismiss' }));
    expect(onClose).toHaveBeenCalledTimes(1);
    await fireEvent.press(screen.getByTestId('sheet-backdrop', { includeHiddenElements: true }));
    expect(onClose).toHaveBeenCalledTimes(2);
    await fireEvent(screen.getByTestId('sheet-modal', { includeHiddenElements: true }), 'requestClose');
    expect(onClose).toHaveBeenCalledTimes(3);
  });

  // Regression: a sheet listing every country grew past the status bar, hiding its title and search.
  test('never grows past the screen; long content scrolls inside it', async () => {
    await render(
      <Sheet visible onClose={jest.fn()} title="Where’s home?" testID="sheet">
        {Array.from({ length: 200 }, (_, index) => (
          <RNText key={index}>{`row ${index}`}</RNText>
        ))}
      </Sheet>,
    );
    const panel = screen.getByTestId('sheet');
    const { height } = Dimensions.get('window');
    const style = StyleSheet.flatten(panel.props.style) as { maxHeight?: number };
    expect(style.maxHeight).toBeLessThan(height);
    expect(within(screen.getByTestId('sheet-body')).getByText('row 199')).toBeOnTheScreen();
    expect(screen.getByRole('header', { name: 'Where’s home?' })).toBeOnTheScreen();
  });
});

describe('Dialog', () => {
  test('confirm and cancel; destructive uses the danger button', async () => {
    const onConfirm = jest.fn();
    const onCancel = jest.fn();
    await render(
      <Dialog
        visible
        destructive
        title="Leave this chat?"
        message="You can come back any time."
        confirmLabel="Leave"
        cancelLabel="Stay"
        onConfirm={onConfirm}
        onCancel={onCancel}
      />,
    );
    expect(screen.getByRole('header', { name: 'Leave this chat?' })).toBeOnTheScreen();
    expect(screen.getByText('You can come back any time.')).toBeOnTheScreen();
    await fireEvent.press(screen.getByRole('button', { name: 'Stay' }));
    await fireEvent.press(screen.getByRole('button', { name: 'Leave' }));
    expect(onCancel).toHaveBeenCalledTimes(1);
    expect(onConfirm).toHaveBeenCalledTimes(1);
    expect(screen.getByRole('button', { name: 'Leave' })).toHaveStyle({ backgroundColor: '#9E2214' });
  });

  test('non-destructive confirm is ink; no message is fine; hidden when not visible', async () => {
    const { rerender } = await render(
      <Dialog
        visible
        title="Save?"
        confirmLabel="Save"
        cancelLabel="Cancel"
        onConfirm={jest.fn()}
        onCancel={jest.fn()}
      />,
    );
    expect(screen.getByRole('button', { name: 'Save' })).toHaveStyle({ backgroundColor: '#15161A' });
    await rerender(
      <Dialog
        visible={false}
        title="Save?"
        confirmLabel="Save"
        cancelLabel="Cancel"
        onConfirm={jest.fn()}
        onCancel={jest.fn()}
      />,
    );
    expect(screen.queryByText('Save?')).toBeNull();
  });
});
