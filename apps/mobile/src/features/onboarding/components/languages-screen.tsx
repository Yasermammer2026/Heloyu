import type { CatalogueLanguage, Level, Onboarding } from '@heloyu/api-client';
import { color, space } from '@heloyu/design-tokens';
import { useRouter } from 'expo-router';
import { useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Pressable, StyleSheet, View } from 'react-native';

import { errorMessage, useAppLanguage } from '@/features/auth/public';
import { api } from '@/lib/api';
import { Button, Card, Checkbox, Chip, Text, TextField } from '@/ui';
import { Plus, Search } from '@/ui/icons';

import { FEATURED, stepHref, useCatalogue, useOnboarding, useSaveStep } from '../data';
import { LanguageCard } from './language-card';
import { LanguageResults } from './language-search';
import { LevelPicker } from './level-picker';
import { OnboardingFrame, StepLoader } from './onboarding-frame';
import { SpokenSheet } from './spoken-sheet';

/** V3 p. 4: the language to speak (cards or search), the level, and the languages already spoken. */
export function LanguagesScreen({ editing = false }: { editing?: boolean } = {}) {
  const state = useOnboarding();
  return (
    <StepLoader step="languages" state={state}>
      {(data) => <LanguagesForm saved={data} editing={editing} />}
    </StepLoader>
  );
}

function LanguagesForm({ saved, editing }: { saved: Onboarding; editing: boolean }) {
  const { t } = useTranslation();
  const router = useRouter();
  const language = useAppLanguage();
  const catalogue = useCatalogue(language);
  const save = useSaveStep(api.putLanguages);
  const active = saved.languages.targets.find((entry) => entry.active);

  // Languages picked from search, so chips and cards can be named whatever their source.
  const [picked, setPicked] = useState<Record<string, CatalogueLanguage>>({});
  const [target, setTarget] = useState<string | null>(active?.language.code ?? null);
  const [level, setLevel] = useState<Level>(active?.level ?? 'b1');
  const [spoken, setSpoken] = useState<string[]>(() => {
    const codes = saved.languages.spoken.map((entry) => entry.code);
    if (codes.length) return codes;
    return active?.language.code === language ? [] : [language];
  });
  const [levels, setLevels] = useState(saved.languages.spoken_levels ?? {});
  const [query, setQuery] = useState('');
  const [adding, setAdding] = useState(false);
  const [notify, setNotify] = useState(false);
  const [problems, setProblems] = useState<{ target?: string; spoken?: string }>({});
  const [error, setError] = useState<string | null>(null);

  const known = useMemo(() => {
    const seen = [
      ...(catalogue.data?.items ?? []),
      ...saved.languages.spoken,
      ...saved.languages.targets.map((entry) => entry.language),
      ...Object.values(picked),
    ];
    return Object.fromEntries(seen.map((item) => [item.code, item])) as Record<string, CatalogueLanguage>;
  }, [catalogue.data, saved, picked]);

  const featured = useMemo(
    () => FEATURED[language].map((code) => known[code]).filter((l): l is CatalogueLanguage => Boolean(l)),
    [known, language],
  );
  const chosen = target ? known[target] : undefined;

  function pickTarget(choice: CatalogueLanguage) {
    setPicked((current) => ({ ...current, [choice.code]: choice }));
    setTarget(choice.code);
    setSpoken((current) => current.filter((code) => code !== choice.code));
    setNotify(false);
    setQuery('');
    setProblems((current) => ({ ...current, target: undefined }));
  }

  async function next() {
    const found = {
      ...(target ? {} : { target: t('onboarding.languages.needTarget') }),
      ...(!spoken.length
        ? { spoken: t('onboarding.languages.needSpoken') }
        : spoken.some((code) => !levels[code] || levels[code] === 'unknown')
          ? { spoken: t('onboarding.languages.needLevel') }
          : {}),
    };
    setProblems(found);
    if (!target || Object.keys(found).length) return;
    setError(null);
    try {
      await save.mutateAsync({
        targets: [
          { code: target, level },
          ...saved.languages.targets
            .filter((x) => !x.active && x.language.code !== target && !spoken.includes(x.language.code))
            .map((x) => ({ code: x.language.code, level: x.level })),
        ],
        active: target,
        spoken,
        spoken_levels: Object.fromEntries(Object.entries(levels).filter(([code]) => spoken.includes(code))),
      });
      if (notify && chosen?.matching_status === 'waitlist') {
        await api.joinWaitlist(target, 'partner', {
          level,
          offered_language: spoken[0] ?? null,
          contact_consent: true,
        });
      }
      if (editing) router.back();
      else router.push(stepHref('you'));
    } catch (caught) {
      setError(errorMessage(caught, t));
    }
  }

  return (
    <OnboardingFrame
      step="languages"
      title={t('onboarding.languages.title')}
      error={error}
      testID="onboarding-languages"
      footer={
        <View style={styles.footer}>
          <Button
            label={editing ? t('profile.settings.quiet.save') : t('onboarding.next')}
            chevron
            size="lg"
            loading={save.isPending}
            onPress={() => void next()}
            testID="languages-next"
          />
        </View>
      }>
      <TextField
        label={t('onboarding.languages.searchLabel')}
        hideLabel
        placeholder={t('onboarding.languages.search')}
        icon={Search}
        value={query}
        onChangeText={setQuery}
        autoCorrect={false}
        testID="language-search"
      />
      {query.trim() ? (
        <LanguageResults query={query} locale={language} onPick={pickTarget} testID="language-results" />
      ) : (
        <View
          accessibilityRole="radiogroup"
          accessibilityLabel={t('onboarding.languages.title')}
          style={styles.cards}>
          {featured.map((item) => (
            <LanguageCard
              key={item.code}
              language={item}
              selected={item.code === target}
              onPress={() => pickTarget(item)}
            />
          ))}
          {chosen && !FEATURED[language].includes(chosen.code) ? (
            <LanguageCard language={chosen} selected onPress={() => undefined} />
          ) : null}
        </View>
      )}
      {problems.target ? (
        <Text tone="danger" accessibilityRole="alert">
          {problems.target}
        </Text>
      ) : null}

      {chosen?.matching_status === 'waitlist' ? (
        <Card tone="surface" testID="waitlist-note">
          <Text variant="note">{t('onboarding.languages.waitlistNote', { language: chosen.name })}</Text>
          <Checkbox
            checked={notify}
            onChange={setNotify}
            label={t('onboarding.languages.waitlistConsent', { language: chosen.name })}
            testID="waitlist-consent"
          />
        </Card>
      ) : null}

      {chosen ? <LevelPicker value={level} onChange={setLevel} languageName={chosen.name} /> : null}

      <View style={styles.spoken}>
        <Text variant="label">{t('onboarding.languages.speak')}</Text>
        {spoken.map((code) => {
          const name = known[code]?.name ?? code;
          return (
            <Pressable
              key={code}
              accessibilityRole="button"
              accessibilityLabel={t('onboarding.languages.removeSpoken', { language: name })}
              onPress={() => setSpoken((current) => current.filter((c) => c !== code))}
              hitSlop={4}
              style={styles.spokenChip}
              testID={`spoken-${code}`}>
              <Text variant="label">{name}</Text>
            </Pressable>
          );
        })}
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={t('onboarding.languages.addSpoken')}
          onPress={() => setAdding(true)}
          style={styles.add}
          testID="spoken-add">
          <Plus color={color.text} size={20} />
        </Pressable>
      </View>
      <Text>{t('onboarding.languages.strength')}</Text>
      {spoken.map((code) => (
        <View key={code} accessibilityRole="radiogroup" accessibilityLabel={known[code]?.name ?? code}>
          <Text variant="label">{known[code]?.name ?? code}</Text>
          <View style={styles.spoken}>
            {(['native', 'c1', 'not_advanced'] as const).map((value) => (
              <Chip
                key={value}
                role="radio"
                label={t(`onboarding.languages.${value}`)}
                selected={levels[code] === value || (value === 'c1' && levels[code] === 'c2')}
                onPress={() => setLevels((old) => ({ ...old, [code]: value }))}
                testID={`spoken-level-${code}-${value}`}
              />
            ))}
          </View>
        </View>
      ))}
      {editing ? <Button label={t('ui.back')} onPress={() => router.back()} /> : null}
      {problems.spoken ? (
        <Text tone="danger" accessibilityRole="alert">
          {problems.spoken}
        </Text>
      ) : null}

      <SpokenSheet
        visible={adding}
        onClose={() => setAdding(false)}
        locale={language}
        exclude={[...spoken, ...(target ? [target] : [])]}
        onPick={(choice) => {
          setPicked((current) => ({ ...current, [choice.code]: choice }));
          setSpoken((current) => [...current, choice.code]);
          setProblems((current) => ({ ...current, spoken: undefined }));
        }}
      />
    </OnboardingFrame>
  );
}

const styles = StyleSheet.create({
  footer: { flexDirection: 'row', justifyContent: 'flex-end' },
  cards: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm },
  spoken: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: space.sm },
  spokenChip: {
    minHeight: 40,
    justifyContent: 'center',
    paddingHorizontal: space.md,
    borderRadius: 999,
    borderWidth: 1.5,
    borderColor: color.controlBorder,
    backgroundColor: color.surface,
  },
  add: {
    width: 40,
    height: 40,
    borderRadius: 20,
    borderWidth: 1.5,
    borderStyle: 'dashed',
    borderColor: color.text,
    alignItems: 'center',
    justifyContent: 'center',
  },
});
