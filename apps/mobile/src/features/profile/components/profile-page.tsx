import { ApiError, type Person, type OwnerPage, type PageChange } from '@heloyu/api-client';
import { space, tone } from '@heloyu/design-tokens';
import { useQuery, useQueryClient, useMutation } from '@tanstack/react-query';
import { useRouter } from 'expo-router';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { View, StyleSheet } from 'react-native';

import { useAppLanguage } from '@/features/auth/public';
import { api } from '@/lib/api';
import { Button, Card, Chip, Sheet, VisibilityPill, Text, TextField } from '@/ui';

const fields = ['headline', 'about', 'topics', 'style', 'partner', 'reason', 'ask'] as const;
type Field = (typeof fields)[number];
type Sections = Record<string, string>;

const topicTones = ['peach', 'sky', 'sun', 'aiSoft'] as const;
function Section({ field, text }: { field: Field; text: string }) {
  const { t } = useTranslation();
  if (field === 'topics' || field === 'ask') {
    return (
      <View style={styles.stack}>
        <Text variant="label">{t(`aiProfile.page.sections.${field}`)}</Text>
        {text.split('\n').map((line, index) => {
          const question = field === 'ask';
          const surface = question ? 'ink' : (topicTones[index % topicTones.length] ?? 'peach');
          const [title, ...detail] = line.split(' · ');
          return (
            <Card
              key={index}
              testID={question ? 'page-question' : 'page-topic'}
              tone={surface}
              tail={question ? 'bottomStart' : 'none'}>
              <Text variant={question ? 'body' : 'bodyStrong'} color={tone[surface].foreground}>
                {question ? line : title}
              </Text>
              {!question && detail.length ? (
                <Text color={tone[surface].foreground}>{detail.join(' · ')}</Text>
              ) : null}
            </Card>
          );
        })}
      </View>
    );
  }
  const surface = field === 'headline' ? 'partner' : field === 'reason' ? 'sun' : 'surface';
  return (
    <Card tone={surface} style={styles.stack}>
      {field !== 'headline' ? <Text variant="label">{t(`aiProfile.page.sections.${field}`)}</Text> : null}
      <Text variant={field === 'headline' ? 'title' : 'body'} color={tone[surface].foreground}>
        {text}
      </Text>
    </Card>
  );
}

/** Render only lines supplied by the relationship-filtered person response. */
export function PersonLines({
  lines,
  language,
  place,
}: {
  lines: Person['lines'];
  language?: string | null;
  place: 'room' | 'introduction';
}) {
  const { t } = useTranslation();
  return (
    <>
      {lines.map((line) => (
        <Card key={line.field} testID={`${place}-line-${line.field}`}>
          <Text variant="overline" tone="muted">
            {line.field === 'reason'
              ? language
                ? t('profile.lines.reason', { language })
                : t('profile.lines.reasonGeneric')
              : t(`profile.lines.${line.field}`, { defaultValue: line.field })}
          </Text>
          <Text variant="bodyStrong">{line.value}</Text>
        </Card>
      ))}
    </>
  );
}
export function PublishedProfile({
  sections,
  name,
  expanded = false,
}: {
  sections: Sections | undefined;
  name: string;
  expanded?: boolean;
}) {
  const { t } = useTranslation();
  const [full, setFull] = useState(expanded);
  if (!sections || !Object.keys(sections).length) return null;
  return (
    <View style={styles.stack} testID="page-public">
      <Card tone="ai" testID="page-credit">
        <Text variant="note">{t('aiProfile.page.credit', { name })}</Text>
      </Card>
      {fields.map((field) =>
        sections[field] && (full || field === 'headline' || field === 'about') ? (
          <Section key={field} field={field} text={sections[field]} />
        ) : null,
      )}
      {!full && fields.slice(2).some((k) => sections[k]) ? (
        <Button
          label={t('aiProfile.page.full')}
          variant="secondary"
          onPress={() => setFull(true)}
          testID="page-full"
        />
      ) : null}
    </View>
  );
}

export function useOwnerPage() {
  const [visibility, setVisibility] = useState<Field | null>(null);
  const language = useAppLanguage();
  const client = useQueryClient();
  const key = ['owner-page', language];
  const state = useQuery({
    queryKey: key,
    queryFn: () => api.profilePage({ action: 'prepare' }),
    retry: false,
  });
  const [editing, setEditing] = useState<Field | null>(null);
  const [value, setValue] = useState('');
  const [preview, setPreview] = useState(false);
  const [translated, setTranslated] = useState(false);
  const mutation = useMutation({
    mutationFn: (change: PageChange) => api.profilePage({ ...change, revision: state.data?.revision ?? 0 }),
    onSuccess: (result: OwnerPage, change) => {
      if (result.state !== 'unavailable') {
        client.setQueryData(key, result);
        setEditing(null);
        setVisibility(null);
        if (change.action === 'edit') void state.refetch();
      }
    },
  });
  return {
    state,
    editing,
    setEditing,
    value,
    setValue,
    preview,
    setPreview,
    translated,
    setTranslated,
    visibility,
    setVisibility,
    mutation,
  };
}
export function OwnerProfilePage({
  name,
  controller,
}: {
  name: string;
  controller: ReturnType<typeof useOwnerPage>;
}) {
  const { t } = useTranslation();
  const router = useRouter();
  const {
    state,
    editing,
    setEditing,
    value,
    setValue,
    preview,
    setPreview,
    translated,
    setTranslated,
    visibility,
    setVisibility,
    mutation,
  } = controller;
  const issues = ['contact', 'topic', 'length', 'topics', 'ask', 'about', 'single_line', 'empty'] as const;
  const error = mutation.error;
  const rule = error instanceof ApiError ? issues.find((code) => code === error.fields.text?.[0]) : undefined;
  const page = state.data;
  if (state.isLoading)
    return (
      <Card tone="muted" testID="page-loading">
        <Text>{t('aiProfile.page.loading')}</Text>
      </Card>
    );
  if (!page || page.state === 'unavailable')
    return (
      <Card>
        <Text>{t('aiProfile.page.unavailable')}</Text>
        <Button label={t('aiProfile.page.rewrite')} onPress={() => void state.refetch()} />
      </Card>
    );
  if (page.state === 'empty') return null;
  const busy = mutation.isPending;
  const failure =
    mutation.isError || mutation.data?.state === 'unavailable' ? (
      <Text tone="danger" accessibilityRole="alert">
        {rule ? t(`aiProfile.page.errors.${rule}`) : t('aiProfile.page.failed')}
      </Text>
    ) : null;
  const missingGoal =
    !page.draft.about || !page.draft.style
      ? 'about_you'
      : !page.draft.topics || !page.draft.ask
        ? 'enjoy_talking'
        : !page.draft.partner
          ? 'partner_qualities'
          : null;
  return (
    <View style={styles.stack} testID={`page-${page.state}`}>
      <Card tone="ai" style={styles.credit}>
        <Text accessibilityRole="header" variant="label">
          {t(`aiProfile.page.${page.state}`)}
        </Text>
      </Card>
      {preview ? (
        <PublishedProfile
          name={name}
          sections={Object.fromEntries(
            Object.entries(page.published).filter(([field]) => page.tiers[field] === 'matches'),
          )}
        />
      ) : (
        <>
          {fields.map((field) => {
            const text = page.draft[field];
            if (!text) return null;
            return (
              <View key={field} style={styles.stack}>
                {field !== 'headline' ? <Section field={field} text={text} /> : null}
                <View style={styles.row}>
                  <VisibilityPill
                    tier={page.tiers[field] ?? 'hidden'}
                    field={t(`aiProfile.page.sections.${field}`)}
                    onPress={() => {
                      mutation.reset();
                      setVisibility(field);
                    }}
                    testID={`page-visibility-${field}`}
                  />
                  <Button
                    variant="ghost"
                    label={t('aiProfile.page.edit')}
                    disabled={busy}
                    onPress={() => {
                      mutation.reset();
                      setValue(text);
                      setEditing(field);
                    }}
                    testID={`page-edit-${field}`}
                  />
                </View>
              </View>
            );
          })}
          {missingGoal ? (
            <Button
              variant="secondary"
              label={t('aiProfile.page.fill')}
              testID="page-fill"
              disabled={busy || !!editing}
              onPress={() => router.push({ pathname: '/questions', params: { only: missingGoal } })}
            />
          ) : null}
          {Object.keys(page.translations).length ? (
            <Button
              variant="ghost"
              label={t('aiProfile.page.other')}
              onPress={() => setTranslated(!translated)}
            />
          ) : null}
          {translated
            ? Object.entries(page.translations).map(([locale, sections]) => (
                <View key={locale} style={styles.stack}>
                  {fields.map((field) =>
                    sections[field] ? <Section key={field} field={field} text={sections[field]} /> : null,
                  )}
                </View>
              ))
            : null}
        </>
      )}
      {editing ? (
        <Sheet
          visible
          title={t('aiProfile.page.edit')}
          onClose={() => setEditing(null)}
          testID="page-edit-sheet">
          <View style={styles.stack}>
            <TextField
              multiline
              label={t(`aiProfile.page.sections.${editing}`)}
              value={value}
              onChangeText={setValue}
              testID="page-input"
            />
            <Button
              label={t('aiProfile.page.save')}
              disabled={busy}
              onPress={() => mutation.mutate({ action: 'edit', section: editing, text: value })}
              testID="page-save"
            />
            {failure}
            <Button
              variant="ghost"
              disabled={busy}
              label={t('aiProfile.page.rewrite')}
              onPress={() => mutation.mutate({ action: 'rewrite', section: editing })}
            />
            <Button
              variant="ghost"
              disabled={busy}
              label={t('aiProfile.page.remove')}
              onPress={() => mutation.mutate({ action: 'remove', section: editing })}
            />
          </View>
        </Sheet>
      ) : null}
      {visibility ? (
        <Sheet
          visible
          title={t(`aiProfile.page.sections.${visibility}`)}
          onClose={() => setVisibility(null)}
          testID="page-tier-sheet">
          <View
            accessibilityRole="radiogroup"
            accessibilityLabel={t(`aiProfile.page.sections.${visibility}`)}
            style={styles.row}>
            {(['hidden', 'matches', 'close'] as const).map((tier) => (
              <Chip
                key={tier}
                role="radio"
                disabled={busy}
                selected={page.tiers[visibility] === tier}
                label={t(`ui.visibility.${tier}`)}
                onPress={() => mutation.mutate({ action: 'visibility', section: visibility, tier })}
              />
            ))}
          </View>
          {failure}
        </Sheet>
      ) : null}
      {!editing && !visibility ? failure : null}
      <Button
        label={t(preview ? 'aiProfile.page.back' : 'aiProfile.page.preview')}
        variant="secondary"
        testID="page-preview"
        onPress={() => setPreview(!preview)}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  credit: { alignSelf: 'flex-start', paddingVertical: space.xs },
  stack: { gap: space.sm },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: space.xs },
});
