import { useReturn } from './use-return';
import type { Room } from '@heloyu/api-client';
import { color, radius, size, space } from '@heloyu/design-tokens';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Pressable, StyleSheet, View } from 'react-native';

import { PersonSheet, ReportSheet } from '@/features/safety';
import { Dialog, Sheet, Text } from '@/ui';
import { Ban, Bell, Coffee, DoorOpen, Flag, Undo2, VolumeX, type IconComponent } from '@/ui/icons';

import { useLeaveRoom, useMuteRoom } from '../data';
import { TakeBreakSheet } from './take-break-sheet';

type Person = { user_id: string; display_name: string };

export type YourCallSheetProps = {
  visible: boolean;
  room: Room;
  onClose: () => void;
  /** After leaving or blocking: the room is gone for this person. */
  onGone: () => void;
};

/**
 * "Your call" (V3 p. 19): Mute, Leave, Report and Block as large tiles, each saying what it does
 * before it happens. Mute acts at once (and is private); Leave asks once; Report and Block open the
 * existing safety sheets, with the room attached as the place. A partner room adds "Take a break"
 * between mute and leave (CIR-10): its sheet says what stays; "I'm back" ends it at once.
 */
export function YourCallSheet({ visible, room, onClose, onGone }: YourCallSheetProps) {
  const { t } = useTranslation();
  const mute = useMuteRoom(room.id);
  const leave = useLeaveRoom(room.id);
  const { change: setBreak, label: returnLabel, error, canRespond, respond } = useReturn(room);
  const [confirmLeave, setConfirmLeave] = useState(false);
  const [breakSheet, setBreakSheet] = useState(false);
  const [choosing, setChoosing] = useState<'report' | 'block' | null>(null);
  const [person, setPerson] = useState<Person | null>(null);
  const [mode, setMode] = useState<'report' | 'block' | null>(null);
  const others: Person[] = room.members
    .filter((member) => !member.me)
    .map((member) => ({ user_id: member.person.user_id, display_name: member.person.display_name ?? '' }));
  const partnerName = '\u2068' + (others[0]?.display_name ?? '') + '\u2069';
  const partner = room.kind === 'partner';

  function about(action: 'report' | 'block') {
    if (others.length === 1) {
      setPerson(others[0] ?? null);
      setMode(action);
      return;
    }
    setChoosing(action);
  }

  const tiles: {
    key: string;
    icon: IconComponent;
    label: string;
    body: string;
    onPress: () => void;
    danger?: boolean;
  }[] = [
    room.muted
      ? {
          key: 'unmute',
          icon: Bell,
          label: t('people.yourCall.unmute'),
          body: t('people.yourCall.unmuteBody'),
          onPress: () => mute.mutate(false),
        }
      : {
          key: 'mute',
          icon: VolumeX,
          label: t('people.yourCall.mute'),
          body: t('people.yourCall.muteBody'),
          onPress: () => mute.mutate(true),
        },
    ...(partner
      ? [
          canRespond
            ? {
                key: 'end-break',
                icon: Undo2,
                label: returnLabel,
                body: t('people.yourCall.endBreakBody'),
                onPress: respond,
              }
            : {
                key: 'take-break',
                icon: Coffee,
                label: t('people.yourCall.takeBreak'),
                body: t('people.yourCall.takeBreakBody', { name: partnerName }),
                onPress: () => {
                  setBreak.reset(); // a new attempt starts clean: no error left from the last one
                  setBreakSheet(true);
                },
              },
        ]
      : []),
    {
      key: 'leave',
      icon: DoorOpen,
      label: t('people.yourCall.leave'),
      body: partner ? t('people.yourCall.leavePartnerBody') : t('people.yourCall.leaveCircleBody'),
      onPress: () => setConfirmLeave(true),
    },
    {
      key: 'report',
      icon: Flag,
      label: t('people.yourCall.report'),
      body: t('people.yourCall.reportBody'),
      onPress: () => about('report'),
    },
    {
      key: 'block',
      icon: Ban,
      label: t('people.yourCall.block'),
      body: t('people.yourCall.blockBody'),
      onPress: () => about('block'),
      danger: true,
    },
  ];

  const place = { context: 'room' as const, room_id: room.id };
  const sheetOpen = visible && !confirmLeave && !breakSheet && choosing === null && mode === null;
  return (
    <>
      <Sheet visible={sheetOpen} onClose={onClose} title={t('people.yourCall.title')} testID="your-call">
        <Text tone="muted">{t('people.yourCall.lead')}</Text>
        {leave.isError || mute.isError || (setBreak.isError && !breakSheet) ? (
          <Text tone="danger" accessibilityRole="alert" testID="your-call-error">
            {setBreak.isError ? error : t('people.failed')}
          </Text>
        ) : null}
        <View style={styles.grid}>
          {tiles.map(({ key, icon: Icon, label, body, onPress, danger }) => (
            <Pressable
              key={key}
              accessibilityRole="button"
              accessibilityLabel={`${label}. ${body}`}
              onPress={onPress}
              testID={`your-call-${key}`}
              style={({ pressed }) => [styles.tile, pressed && styles.pressed]}>
              <Icon size={size.iconLarge} color={danger ? color.danger : color.text} />
              <Text variant="bodyStrong" tone={danger ? 'danger' : 'default'}>
                {label}
              </Text>
              <Text variant="note" tone="muted">
                {body}
              </Text>
            </Pressable>
          ))}
        </View>
      </Sheet>
      <Sheet
        visible={visible && choosing !== null}
        onClose={() => setChoosing(null)}
        title={t('people.yourCall.choosePerson')}
        testID="your-call-person">
        {others.map((other) => (
          <Pressable
            key={other.user_id}
            accessibilityRole="button"
            onPress={() => {
              setPerson(other);
              setMode(choosing);
              setChoosing(null);
            }}
            testID={`your-call-person-${other.user_id}`}
            style={({ pressed }) => [styles.row, pressed && styles.pressed]}>
            <Text variant="bodyStrong">{`\u2068${other.display_name}\u2069`}</Text>
          </Pressable>
        ))}
      </Sheet>
      <TakeBreakSheet
        name={partnerName}
        visible={visible && breakSheet}
        onClose={() => {
          setBreakSheet(false);
          setBreak.reset();
        }}
        pending={setBreak.isPending}
        failed={setBreak.isError}
        onConfirm={() =>
          setBreak.mutate(true, {
            onSuccess: () => {
              setBreakSheet(false);
              onClose();
            },
          })
        }
      />
      <Dialog
        visible={visible && confirmLeave}
        title={t('people.yourCall.leaveConfirmTitle')}
        message={partner ? t('people.yourCall.leavePartnerConfirm') : t('people.yourCall.leaveCircleConfirm')}
        confirmLabel={t('people.yourCall.leaveConfirm')}
        cancelLabel={t('people.yourCall.cancel')}
        destructive
        onCancel={() => setConfirmLeave(false)}
        onConfirm={() =>
          leave.mutate(undefined, {
            onSuccess: () => {
              setConfirmLeave(false);
              onGone();
            },
            // Back to the tiles, where the failure is said; nothing has changed.
            onError: () => setConfirmLeave(false),
          })
        }
        testID="leave-dialog"
      />
      <PersonSheet
        visible={visible && mode === 'block'}
        person={person}
        place={place}
        onClose={() => setMode(null)}
        onBlocked={onGone}
      />
      <ReportSheet
        visible={visible && mode === 'report'}
        person={person}
        place={place}
        onClose={() => setMode(null)}
        onBlocked={onGone}
      />
    </>
  );
}

const styles = StyleSheet.create({
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm },
  tile: {
    flexBasis: '47%',
    flexGrow: 1,
    minHeight: 132,
    gap: space.xs,
    padding: space.md,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: color.border,
    backgroundColor: color.surface,
  },
  row: { minHeight: size.touchTarget, justifyContent: 'center', paddingVertical: space.sm },
  pressed: { opacity: 0.85 },
});
