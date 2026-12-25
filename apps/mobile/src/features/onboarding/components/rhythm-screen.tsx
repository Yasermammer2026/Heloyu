import type { Comfort, FreeTime, Gender, Mode, Onboarding, Scope, WaitlistFormat } from '@heloyu/api-client';
import { space, type ToneName } from '@heloyu/design-tokens';
import { useQuery } from '@tanstack/react-query';
import { useRouter } from 'expo-router';
import { useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View, type ScrollViewInstance } from 'react-native';

import { errorMessage, useAppLanguage } from '@/features/auth/public';
import { campusActive, useCampus } from '@/features/campus';
import { api } from '@/lib/api';
import { BubbleOption, Button, ChipGroup, Segmented, Sheet, Text } from '@/ui';
import {
  AlignLeft,
  CircleGroup,
  Flag,
  Globe,
  GraduationCap,
  UsersRound,
  Mic,
  PartnerRings,
  Video,
} from '@/ui/icons';

import { deviceTimeZone, useOnboarding, useSaveStep } from '../data';
import { CountrySheet, useCountries } from './country-sheet';
import { OnboardingFrame, StepLoader } from './onboarding-frame';

const INTEREST_TONES: readonly ToneName[] = ['you', 'sun', 'ai', 'sky'];
const FIRST_INTERESTS = 8;
type Way = Mode | WaitlistFormat;
const WAYS = [
  ['text', AlignLeft, 'ink'],
  ['voice', Mic, 'ink'],
  ['video', Video, 'ink'],
  ['partner', PartnerRings, 'partner'],
  ['circle', CircleGroup, 'partner'],
] as const;
const isMode = (way: Way): way is Mode => way === 'text' || way === 'voice' || way === 'video';

/** V3 p. 6: what to talk about, how, with whom, when, and where to look first. */
export function RhythmScreen() {
  const state = useOnboarding();
  return (
    <StepLoader step="rhythm" state={state}>
      {(data) => <RhythmForm saved={data} />}
    </StepLoader>
  );
}

function RhythmForm({ saved: state }: { saved: Onboarding }) {
  const { t } = useTranslation();
  const router = useRouter();
  const language = useAppLanguage();
  const prefs = state.preferences;
  const save = useSaveStep(api.putPreferences);
  const interests = useQuery({
    queryKey: ['interests', language],
    queryFn: () => api.interests(language),
    staleTime: 60 * 60_000,
  });
  const countries = useCountries(language);

  const [chosen, setChosen] = useState<string[]>(prefs?.interests ?? []);
  const [ways, setWays] = useState<Way[]>(prefs ? [...prefs.modes, ...prefs.formats] : ['text', 'partner']);
  const [comfort, setComfort] = useState<Comfort>(prefs?.comfortable_with ?? 'anyone');
  const [gender, setGender] = useState<Gender | 'none'>(state.profile.gender ?? 'none');
  const [free, setFree] = useState<FreeTime[]>(prefs?.usually_free ?? []);
  const campus = useCampus();
  const member = campusActive(campus.data);
  // Campus is kept only with a current university membership; otherwise the person chooses again.
  const [scope, setScope] = useState<Scope>(prefs?.scope ?? 'world');
  const [country, setCountry] = useState<string | null>(state.profile.home_country);
  const [showAll, setShowAll] = useState(false);
  const [explainCampus, setExplainCampus] = useState<'students' | 'campus' | null>(null);
  const blocked =
    (scope === 'campus' || scope === 'students') && (!member || campus.isFetching || campus.isError);
  const [pickCountry, setPickCountry] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const scroller = useRef<ScrollViewInstance>(null);
  const scopeY = useRef(0);

  // Android can scroll the step back to the top when a sheet with the keyboard closes: bring the chosen
  // country back into view once the sheet has gone.
  function revealScope() {
    setTimeout(
      () => scroller.current?.scrollTo({ y: Math.max(0, scopeY.current - space.lg), animated: true }),
      450,
    );
  }
  const options = (interests.data ?? []).map((item, index) => ({
    value: item.code,
    label: item.name,
    tone: INTEREST_TONES[index % INTEREST_TONES.length],
  }));
  const visible = showAll
    ? options
    : options.filter((o, i) => i < FIRST_INTERESTS || chosen.includes(o.value));
  const countryName = countries.data?.find((c) => c.code === country)?.name;

  function chooseScope(value: Scope) {
    if ((value === 'campus' || value === 'students') && !member) {
      setExplainCampus(value);
      return;
    }
    if (value === 'country' && !country) {
      setPickCountry(true);
      return;
    }
    setScope(value);
  }

  async function next() {
    if (blocked) return;
    const modes = ways.filter(isMode);
    const formats = ways.filter((way): way is WaitlistFormat => !isMode(way));
    if (!modes.length || !formats.length) {
      setProblem(!modes.length ? t('onboarding.rhythm.needMode') : t('onboarding.rhythm.needFormat'));
      return;
    }
    setProblem(null);
    setError(null);
    try {
      await save.mutateAsync({
        interests: chosen,
        modes,
        formats,
        usually_free: free,
        comfortable_with: comfort,
        // Offered to everyone (brief §2.1): only used for others' "Comfortable with", never shown.
        gender: gender !== 'none' ? gender : null,
        scope,
        home_country: country,
        timezone: deviceTimeZone(),
      });
      router.push('/onboarding/promise');
    } catch (caught) {
      setError(errorMessage(caught, t));
    }
  }

  return (
    <OnboardingFrame
      step="rhythm"
      title={t('onboarding.rhythm.title')}
      error={error}
      scrollRef={scroller}
      testID="onboarding-rhythm"
      footer={
        <View style={styles.footer}>
          <Button
            label={t('onboarding.next')}
            chevron
            size="lg"
            loading={save.isPending}
            disabled={blocked}
            onPress={() => void next()}
            testID="rhythm-next"
          />
        </View>
      }>
      <ChipGroup
        multiple
        label={t('onboarding.rhythm.love')}
        options={visible}
        value={chosen}
        onChange={setChosen}
        testID="rhythm-interests"
      />
      {options.length > FIRST_INTERESTS ? (
        <View style={styles.row}>
          <Button
            label={showAll ? t('onboarding.rhythm.fewer') : t('onboarding.rhythm.more')}
            variant="ghost"
            onPress={() => setShowAll(!showAll)}
            testID="rhythm-more"
          />
        </View>
      ) : null}

      <View accessibilityLabel={t('onboarding.rhythm.ways')} style={styles.ways}>
        {WAYS.map(([value, icon, tone]) => (
          <BubbleOption
            key={value}
            label={t(`onboarding.rhythm.modes.${value}`)}
            icon={icon}
            tone={tone}
            selected={ways.includes(value)}
            onPress={() =>
              setWays((current) =>
                current.includes(value) ? current.filter((w) => w !== value) : [...current, value],
              )
            }
            testID={`way-${value}`}
          />
        ))}
      </View>
      {problem ? (
        <Text tone="danger" accessibilityRole="alert" testID="rhythm-problem">
          {problem}
        </Text>
      ) : null}

      <Segmented
        label={t('onboarding.rhythm.comfortable')}
        value={comfort}
        onChange={setComfort}
        options={(['anyone', 'women', 'men'] as const).map((value) => ({
          value,
          label: t(`onboarding.rhythm.comfort.${value}`),
        }))}
        testID="rhythm-comfort"
      />
      <View style={styles.gender}>
        <ChipGroup
          label={t('onboarding.rhythm.youAre')}
          value={gender}
          onChange={setGender}
          options={(['woman', 'man', 'another', 'none'] as const).map((value) => ({
            value,
            label: t(`onboarding.rhythm.gender.${value}`),
            tone: 'ink' as const,
          }))}
          testID="rhythm-gender"
        />
        <Text variant="note" tone="muted">
          {t('onboarding.rhythm.genderWhy')}
        </Text>
        {gender === 'none' ? (
          <Text variant="note" tone="muted" testID="rhythm-gender-none">
            {t('onboarding.rhythm.genderNone')}
          </Text>
        ) : null}
      </View>

      <ChipGroup
        multiple
        label={t('onboarding.rhythm.free')}
        value={free}
        onChange={setFree}
        options={(['mornings', 'afternoons', 'evenings', 'weekends'] as const).map((value) => ({
          value,
          label: t(`onboarding.rhythm.times.${value}`),
          tone: 'sun' as const,
        }))}
        testID="rhythm-free"
      />

      <View
        style={styles.section}
        onLayout={(event) => {
          scopeY.current = event.nativeEvent.layout.y;
        }}>
        <ChipGroup
          label={t('onboarding.rhythm.lookFirst')}
          shape="bubble"
          value={scope}
          onChange={chooseScope}
          options={[
            { value: 'campus', label: t('onboarding.rhythm.scope.campus'), tone: 'ink', icon: GraduationCap },
            {
              value: 'students',
              label: t('onboarding.rhythm.scope.students'),
              tone: 'ink',
              icon: UsersRound,
            },
            { value: 'country', label: t('onboarding.rhythm.scope.country'), tone: 'ink', icon: Flag },
            { value: 'world', label: t('onboarding.rhythm.scope.world'), tone: 'ink', icon: Globe },
          ]}
          testID="rhythm-scope"
        />
        {blocked && !campus.isFetching ? (
          <Text accessibilityRole="alert">{t('onboarding.rhythm.chooseAgain')}</Text>
        ) : null}
        {scope === 'country' && countryName ? (
          <View style={styles.row}>
            <Button
              label={t('onboarding.rhythm.countryChange', { country: countryName })}
              variant="ghost"
              onPress={() => setPickCountry(true)}
              testID="rhythm-country"
            />
          </View>
        ) : null}
      </View>

      <Sheet
        visible={!!explainCampus}
        onClose={() => setExplainCampus(null)}
        title={t(
          explainCampus === 'students' ? 'onboarding.rhythm.studentsTitle' : 'onboarding.rhythm.campusTitle',
        )}
        testID="campus-sheet">
        <Text>
          {t(
            explainCampus === 'students' ? 'onboarding.rhythm.studentsBody' : 'onboarding.rhythm.campusBody',
          )}
        </Text>
        <Button
          label={t('onboarding.rhythm.campusVerify')}
          variant="sun"
          onPress={() => {
            setExplainCampus(null);
            router.push({ pathname: '/campus', params: { from: 'step' } });
          }}
          testID="campus-verify"
        />
        <Button
          label={t('onboarding.rhythm.campusOk')}
          variant="ghost"
          onPress={() => setExplainCampus(null)}
          testID="campus-ok"
        />
      </Sheet>
      <CountrySheet
        visible={pickCountry}
        locale={language}
        onClose={() => setPickCountry(false)}
        onPick={(code) => {
          setCountry(code);
          setScope('country');
          setPickCountry(false);
          revealScope();
        }}
      />
    </OnboardingFrame>
  );
}

const styles = StyleSheet.create({
  footer: { flexDirection: 'row', justifyContent: 'flex-end' },
  row: { flexDirection: 'row' },
  section: { gap: space.md },
  gender: { gap: space.xs },
  ways: { flexDirection: 'row', justifyContent: 'space-between', flexWrap: 'wrap', rowGap: space.sm },
});
