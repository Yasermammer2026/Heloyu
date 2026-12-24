import type { AiProfile, SuggestionCategory } from '@heloyu/api-client';
import { color, radius, space } from '@heloyu/design-tokens';
import { useRouter } from 'expo-router';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Pressable, StyleSheet, View } from 'react-native';

import { Button, Checkbox, Dialog, Text } from '@/ui';
import { Sparkles, X } from '@/ui/icons';

import { useAiProfile, useRemoveSuggestion, useRestoreSuggestion, useSetAiConsent } from '../data';

const CATEGORIES: SuggestionCategory[] = ['topics', 'communication', 'motivations', 'partner_preferences'];

type Removed = { category: SuggestionCategory; value: string };

function hasAny(profile: AiProfile): boolean {
  return CATEGORIES.some((category) => profile.suggestions[category].length > 0);
}

/**
 * The AI part of How we match you (brief §5.3.3): off or on, its state, and its suggestions, each with a
 * small lilac mark and a remove button with undo. Turning it off deletes the suggestions at once.
 */
export function AiSuggestions() {
  const { t } = useTranslation();
  const router = useRouter();
  const state = useAiProfile();
  const consent = useSetAiConsent();
  const remove = useRemoveSuggestion();
  const restore = useRestoreSuggestion();
  const [removed, setRemoved] = useState<Removed | null>(null);
  const [erase, setErase] = useState(false);
  const [confirming, setConfirming] = useState(false);

  const profile = state.data;
  if (!profile) return null; // the answers above work on their own
  const label = (category: SuggestionCategory, value: string) =>
    t(`aiProfile.values.${category}.${value}`, { defaultValue: value });

  const onRemove = (item: Removed) => {
    remove.mutate(item);
    setRemoved(item);
  };
  const onUndo = () => {
    if (!removed) return;
    restore.mutate(removed);
    setRemoved(null);
  };

  const status =
    profile.state === 'ready'
      ? hasAny(profile)
        ? t('aiProfile.state.ready')
        : t('aiProfile.state.empty')
      : profile.state === 'off'
        ? null
        : t(`aiProfile.state.${profile.state}`);

  return (
    <View style={styles.section} testID="ai-section">
      <View style={styles.head}>
        <Sparkles color={color.textOnAi} size={18} />
        <Text variant="title" accessibilityRole="header" style={styles.flex}>
          {t('aiProfile.section.title')}
        </Text>
      </View>
      <Text tone="muted" testID="ai-section-status">
        {profile.consent ? t('aiProfile.section.on') : t('aiProfile.section.off')}
      </Text>
      {status ? (
        <Text variant="note" accessibilityLiveRegion="polite" testID={`ai-state-${profile.state}`}>
          {status}
        </Text>
      ) : null}

      {profile.consent
        ? CATEGORIES.filter((category) => profile.suggestions[category].length > 0).map((category) => (
            <View key={category} style={styles.group} testID={`ai-group-${category}`}>
              <Text variant="note" tone="muted">
                {t(`aiProfile.categories.${category}`)}
              </Text>
              <View style={styles.tags}>
                {profile.suggestions[category].map((value) => (
                  <View key={value} style={styles.tag} testID={`ai-tag-${category}-${value}`}>
                    <Sparkles color={color.textOnAi} size={14} />
                    <Text
                      variant="label"
                      style={styles.onAi}
                      accessibilityLabel={`${t('aiProfile.mark')}: ${label(category, value)}`}>
                      {label(category, value)}
                    </Text>
                    <Pressable
                      accessibilityRole="button"
                      accessibilityLabel={t('aiProfile.remove', { value: label(category, value) })}
                      hitSlop={12}
                      onPress={() => onRemove({ category, value })}
                      testID={`ai-remove-${category}-${value}`}>
                      <X color={color.textOnAi} size={16} />
                    </Pressable>
                  </View>
                ))}
              </View>
            </View>
          ))
        : null}

      {removed ? (
        <View style={styles.undo} accessibilityLiveRegion="polite" testID="ai-removed">
          <Text variant="note" style={styles.flex}>
            {t('aiProfile.removed')}
          </Text>
          <Button label={t('aiProfile.undo')} variant="ghost" onPress={onUndo} testID="ai-undo" />
        </View>
      ) : null}

      {profile.consent ? (
        <Checkbox
          label={t('aiProfile.section.erase')}
          checked={erase}
          onChange={setErase}
          testID="ai-delete-answers"
        />
      ) : null}
      {profile.consent ? (
        <Button
          label={t('aiProfile.section.turnOff')}
          variant="secondary"
          onPress={() => setConfirming(true)}
          testID="ai-turn-off"
        />
      ) : (
        <Button
          label={t('aiProfile.section.turnOn')}
          variant="secondary"
          onPress={() => router.push('/ai-help')}
          testID="ai-turn-on"
        />
      )}
      <Dialog
        visible={confirming}
        title={t('aiProfile.section.confirmTitle')}
        message={t('aiProfile.section.confirmBody')}
        confirmLabel={t('aiProfile.section.turnOff')}
        cancelLabel={t('aiProfile.section.cancel')}
        destructive
        onConfirm={() => {
          setConfirming(false);
          setRemoved(null);
          consent.mutate(erase ? 'erase' : false);
        }}
        onCancel={() => setConfirming(false)}
        testID="ai-turn-off-dialog"
      />
    </View>
  );
}

const styles = StyleSheet.create({
  section: {
    gap: space.sm,
    padding: space.md,
    borderRadius: radius.lg,
    backgroundColor: color.aiSurface,
  },
  head: { flexDirection: 'row', alignItems: 'center', gap: space.sm },
  group: { gap: space.xs },
  tags: { flexDirection: 'row', flexWrap: 'wrap', gap: space.xs },
  tag: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.xs,
    paddingStart: space.sm,
    paddingEnd: space.xs,
    paddingVertical: space.xs,
    borderRadius: radius.full,
    backgroundColor: color.surface,
    borderWidth: 1,
    borderColor: color.ai,
  },
  onAi: { color: color.text },
  undo: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.sm,
    padding: space.sm,
    borderRadius: radius.md,
    backgroundColor: color.surface,
  },
  flex: { flex: 1 },
});
