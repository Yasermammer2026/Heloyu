import { color, palette, space, tone as tones, type ToneName } from '@heloyu/design-tokens';
import type { Language } from '@heloyu/localization';
import type { TOptions } from 'i18next';
import {
  AlignLeft,
  BadgeCheck,
  Bell,
  CircleGroup,
  Eye,
  Flag,
  Globe,
  GraduationCap,
  PartnerRings as Partner,
  Languages,
  MessagesSquare,
  Mic,
  Search,
  Shield,
  Sparkles,
  Trash,
  Video,
} from '@/ui/icons';
import { useState, type ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { PixelRatio, StyleSheet, useWindowDimensions, View } from 'react-native';

import { setLanguage } from '@/providers/i18n';
import {
  Avatar,
  BidiText,
  ChoicePair,
  CircleSeats,
  FloatingNavBar,
  HelloBubble,
  PairHero,
  PersonBubble,
  WaitingRings,
  type NavPlace,
  BubbleOption,
  Button,
  Card,
  ChatPrompt,
  Checkbox,
  ChipGroup,
  Dialog,
  IconButton,
  isolate,
  ListGroup,
  ListRow,
  OfflineBanner,
  Screen,
  ScreenState,
  Segmented,
  Sheet,
  StepHeader,
  Text,
  TextField,
  Toggle,
  VisibilityPill,
  type ScreenStateKind,
  type VisibilityTier,
} from '@/ui';

const swatches: { name: keyof typeof palette; tone: ToneName }[] = [
  { name: 'tangerine', tone: 'you' },
  { name: 'deepTeal', tone: 'partner' },
  { name: 'sun', tone: 'sun' },
  { name: 'lilac', tone: 'ai' },
  { name: 'ink', tone: 'ink' },
  { name: 'paper', tone: 'surface' },
];

const tierCycle: Record<VisibilityTier, VisibilityTier> = {
  matches: 'close',
  close: 'hidden',
  hidden: 'matches',
};

/**
 * Development-only gallery of every design-system component with V3 sample content, in the current
 * language. Used for visual review against Design V3 and for emulator screenshots.
 */
export default function ShowcaseScreen() {
  const { t, i18n } = useTranslation();
  const s = (key: string, options: TOptions = {}) => t(`devShowcase.${key}`, options);

  const [interests, setInterests] = useState<string[]>(['food', 'family', 'philosophy', 'books']);
  const [modes, setModes] = useState<string[]>(['text', 'voice', 'partner', 'circle']);
  const [place, setPlace] = useState<NavPlace>('people');
  const [comfort, setComfort] = useState<'anyone' | 'women' | 'men'>('anyone');
  const [scope, setScope] = useState<'campus' | 'country' | 'world' | null>('campus');
  const [spark, setSpark] = useState(false);
  const [quiet, setQuiet] = useState(true);
  const [adult, setAdult] = useState(true);
  const [name, setName] = useState('');
  const [touched, setTouched] = useState(false);
  const [homeTier, setHomeTier] = useState<VisibilityTier>('matches');
  const [state, setState] = useState<ScreenStateKind>('empty');
  const [sheetOpen, setSheetOpen] = useState(false);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [busy, setBusy] = useState(false);

  const nextLanguage: Language = i18n.language === 'ar' ? 'en' : 'ar';
  const fontScale = Math.round(PixelRatio.getFontScale() * 100) / 100;
  const largeText = useWindowDimensions().fontScale >= 1.5;

  return (
    <Screen testID="showcase">
      <View style={styles.header}>
        <View style={styles.flex}>
          <Text variant="title">{s('title')}</Text>
          <Text variant="note" tone="muted">
            {`${s('devOnly')} · ${s('fontScale', { scale: fontScale })}`}
          </Text>
        </View>
        <Button
          label={t('switchLanguage')}
          variant="secondary"
          onPress={() => void setLanguage(nextLanguage)}
          testID="showcase-language"
        />
      </View>

      <Section title={s('sections.type')}>
        <Text variant="display">{s('typeDisplay')}</Text>
        <Text>{s('typeBody')}</Text>
        <Text variant="note">{s('typeNote')}</Text>
        <Text variant="overline" tone="muted">
          {s('loveTalking')}
        </Text>
        <Text>{s('bidiSample', { quote: isolate(s('bidiQuote')) })}</Text>
        <BidiText text={s('bidiQuote')} tone="muted" />
      </Section>

      <Section title={s('sections.colour')}>
        <View style={styles.wrap}>
          {swatches.map((swatch) => (
            <View key={swatch.name} style={[styles.swatch, largeText && styles.swatchLarge]}>
              <Card
                tone={swatch.tone}
                tail="bottomStart"
                bordered={swatch.tone === 'surface'}
                style={[styles.swatchCard, { backgroundColor: palette[swatch.name] }]}
              />
              <Text variant="note" weight={700}>
                {s(`swatches.${swatch.name}`)}
              </Text>
              <Text variant="note" tone="muted">
                {palette[swatch.name]}
              </Text>
            </View>
          ))}
        </View>
        <View style={styles.wrap}>
          <IconButton icon={MessagesSquare} tone="surface" accessibilityLabel={s('icons.people')} />
          <IconButton icon={MessagesSquare} tone="you" accessibilityLabel={s('icons.talk')} />
          <IconButton icon={Sparkles} tone="ai" accessibilityLabel={s('icons.spark')} />
          <IconButton icon={Mic} tone="surface" accessibilityLabel={s('icons.voice')} />
          <IconButton icon={Shield} tone="surface" accessibilityLabel={s('icons.safety')} />
          <IconButton icon={GraduationCap} tone="sun" accessibilityLabel={s('icons.campus')} />
        </View>
      </Section>

      <Section title={s('sections.buttons')}>
        <Button label={s('meetSomeone')} variant="you" />
        <Button label={t('ui.state.retry')} />
        <Button label={s('thatsMe')} size="lg" chevron />
        <Button
          label={busy ? s('saving') : s('next')}
          loading={busy}
          chevron
          onPress={() => setBusy(true)}
          testID="showcase-busy"
        />
        <Button label={s('talkNow')} variant="ghost" />
        <View style={styles.wrap}>
          <Button label={s('next')} variant="sun" />
          <Button label={s('next')} variant="secondary" disabled />
          <Button label={s('deleteAccount')} variant="danger" icon={Trash} />
        </View>
      </Section>

      <Section title={s('sections.choices')}>
        <ChipGroup
          multiple
          label={s('loveTalking')}
          value={interests}
          onChange={setInterests}
          testID="showcase-interests"
          options={[
            { value: 'food', label: s('interests.food'), tone: 'you' },
            { value: 'family', label: s('interests.family'), tone: 'sun' },
            { value: 'philosophy', label: s('interests.philosophy'), tone: 'ai' },
            { value: 'books', label: s('interests.books'), tone: 'sky' },
            { value: 'music', label: s('interests.music'), tone: 'you' },
          ]}
        />
        <View style={styles.modes}>
          {(
            [
              ['text', AlignLeft, 'ink'],
              ['voice', Mic, 'ink'],
              ['video', Video, 'ink'],
              ['partner', Partner, 'partner'],
              ['circle', CircleGroup, 'partner'],
            ] as const
          ).map(([value, icon, tone]) => (
            <BubbleOption
              key={value}
              label={s(`modes.${value}`)}
              icon={icon}
              tone={tone}
              selected={modes.includes(value)}
              onPress={() =>
                setModes((current) =>
                  current.includes(value) ? current.filter((m) => m !== value) : [...current, value],
                )
              }
            />
          ))}
        </View>
        <Segmented
          label={s('comfortable')}
          value={comfort}
          onChange={setComfort}
          testID="showcase-comfort"
          options={[
            { value: 'anyone', label: s('comfort.anyone') },
            { value: 'women', label: s('comfort.women') },
            { value: 'men', label: s('comfort.men') },
          ]}
        />
        <ChipGroup
          label={s('lookFirst')}
          shape="bubble"
          value={scope}
          onChange={setScope}
          options={[
            { value: 'campus', label: s('scope.campus'), tone: 'ink', icon: GraduationCap },
            { value: 'country', label: s('scope.country'), tone: 'ink', icon: Flag },
            { value: 'world', label: s('scope.world'), tone: 'ink', icon: Globe },
          ]}
        />
        <Card tone="aiSoft" tail="bottomStart">
          <View style={styles.row}>
            <IconButton icon={Sparkles} tone="ai" accessibilityLabel={s('icons.spark')} />
            <View style={styles.flex}>
              <Text variant="bodyStrong">{s('sparkTitle')}</Text>
              <Text variant="note" tone="onAi">
                {s('sparkBody')}
              </Text>
            </View>
            <Toggle
              accessibilityLabel={s('sparkTitle')}
              value={spark}
              onValueChange={setSpark}
              testID="showcase-spark"
            />
          </View>
        </Card>
        <Checkbox label={s('adult')} checked={adult} onChange={setAdult} testID="showcase-adult" />
      </Section>

      <Section title={s('sections.inputs')}>
        <TextField
          label={s('nameLabel')}
          helper={s('nameHelper')}
          error={touched && name.trim() === '' ? s('nameError') : undefined}
          value={name}
          onChangeText={setName}
          onBlur={() => setTouched(true)}
          maxLength={40}
          testID="showcase-name"
        />
        <TextField label={s('search')} placeholder={s('search')} icon={Search} optional />
      </Section>

      <Section title={s('sections.cards')}>
        <Card tone="ink" tail="bottomStart">
          <Text variant="headline" tone="inverse">
            {s('promiseInvisible')}
          </Text>
        </Card>
        <Card tone="partner" tail="bottomStart">
          <Text variant="headline" color={tones.partner.foreground}>
            {s('promiseTwoYeses')}
          </Text>
        </Card>
        <Card tone="sun" tail="bottomStart">
          <Text variant="headline">{s('promiseLeave')}</Text>
        </Card>
        <ListGroup>
          <ListRow icon={Shield} title={s('verification')} value="ID ✓" onPress={() => undefined} />
          <ListRow icon={GraduationCap} title={s('university')} value="Kestrel" onPress={() => undefined} />
          <ListRow
            icon={Languages}
            title={s('appLanguage')}
            value={s('appLanguageValue')}
            onPress={() => undefined}
          />
          <ListRow
            icon={Bell}
            title={s('quietHours')}
            value="22:00 – 8:00"
            trailing={<Toggle accessibilityLabel={s('quietHours')} value={quiet} onValueChange={setQuiet} />}
          />
          <ListRow
            icon={Trash}
            title={s('deleteAccount')}
            tone="danger"
            onPress={() => setDialogOpen(true)}
            testID="showcase-delete-row"
          />
        </ListGroup>
      </Section>

      <Section title={s('sections.people')}>
        <View style={styles.wrap}>
          <Avatar name={s('people.lina')} ringTone="you" size={72} />
          <Avatar name={s('people.omar')} ringTone="partner" />
          <Avatar name={s('people.sam')} ringTone="sun" />
          <Avatar name="Mei Lin" ringTone="ai" />
          <Avatar name="Aoife" ringTone="sky" away />
        </View>
        <View style={styles.wrap}>
          <PersonBubble name={s('people.lina')} tone="you" />
          <PersonBubble name={s('people.omar')} tone="partner" tail="bottomStart" />
          <PersonBubble name={s('people.sam')} tone="sun" test />
          <PersonBubble name="Aoife" tone="sky" />
          <PersonBubble name="Mei Lin" tone="peach" />
        </View>
      </Section>

      <Section title={s('sections.together')}>
        <PairHero me={{ name: s('people.lina') }} them={{ name: s('people.omar') }} size={104} />
        <HelloBubble text={s('helloSample')} tone="partner" author={s('people.omar')} />
        <ChoicePair
          quiet={{ label: s('notNow'), onPress: () => undefined, testID: 'showcase-not-now' }}
          main={{ label: s('sayHello'), onPress: () => undefined, testID: 'showcase-say-hello' }}
        />
        <WaitingRings size={200}>
          <PersonBubble name={s('people.lina')} tone="you" size={72} decorative />
        </WaitingRings>
        <CircleSeats
          seats={[
            { name: s('people.lina'), tone: 'you' },
            { name: s('people.omar') },
            { name: s('people.sam') },
          ]}
          accessibilityLabel={s('seatsSample')}
          size={220}
          testID="showcase-seats"
        />
        <View style={styles.navPreview}>
          <FloatingNavBar current={place} onNavigate={setPlace} talkBadge={2} testID="showcase-nav" />
        </View>
      </Section>

      <Section title={s('sections.chat')}>
        <ChatPrompt question={s('questionHome')} answer={s('answerHome')} />
        <ChatPrompt question={s('questionWhy')} answer={s('answerWhy')} />
        <ChatPrompt question={s('questionPhoto')} optional />
      </Section>

      <Section title={s('sections.visibility')}>
        <Card>
          <View style={styles.row}>
            <View style={styles.flex}>
              <Text variant="overline" tone="muted">
                {s('fieldHome')}
              </Text>
              <BidiText text={s('fieldHomeValue')} variant="bodyStrong" />
            </View>
            <VisibilityPill
              tier={homeTier}
              field={s('fieldHome')}
              onPress={() => setHomeTier(tierCycle[homeTier])}
              testID="showcase-visibility"
            />
          </View>
        </Card>
        <Card>
          <View style={styles.row}>
            <View style={styles.flex}>
              <Text variant="overline" tone="muted">
                {s('fieldWork')}
              </Text>
              <BidiText text={s('fieldWorkValue')} variant="bodyStrong" />
            </View>
            <VisibilityPill tier="close" field={s('fieldWork')} onPress={() => undefined} />
          </View>
        </Card>
        <Card>
          <View style={styles.row}>
            <View style={styles.flex}>
              <Text variant="overline" tone="muted">
                {s('fieldAge')}
              </Text>
              <Text tone="muted">29</Text>
            </View>
            <VisibilityPill tier="hidden" field={s('fieldAge')} onPress={() => undefined} />
          </View>
        </Card>
      </Section>

      <Section title={s('sections.progress')}>
        <StepHeader total={4} current={2} onBack={() => undefined} />
        <StepHeader total={4} current={4} onBack={() => undefined} />
      </Section>

      <Section title={s('sections.states')}>
        <OfflineBanner offline />
        <Segmented
          value={state}
          onChange={setState}
          testID="showcase-state"
          options={(['loading', 'empty', 'offline', 'error'] as const).map((kind) => ({
            value: kind,
            label: s(`states.${kind}`),
          }))}
        />
        <Card style={styles.statePreview}>
          {state === 'empty' ? (
            <ScreenState
              kind="empty"
              action={{ label: s('meetSomeone'), onPress: () => undefined }}
              secondaryAction={{ label: s('talkNow'), onPress: () => undefined }}
            />
          ) : (
            <ScreenState kind={state} onRetry={state === 'error' ? () => undefined : undefined} />
          )}
        </Card>
      </Section>

      <Section title={s('sections.overlays')}>
        <View style={styles.wrap}>
          <Button
            label={s('openSheet')}
            variant="secondary"
            icon={Eye}
            onPress={() => setSheetOpen(true)}
            testID="showcase-open-sheet"
          />
          <Button
            label={s('openDialog')}
            variant="secondary"
            onPress={() => setDialogOpen(true)}
            testID="showcase-open-dialog"
          />
        </View>
        <View style={styles.row}>
          <BadgeCheck color={color.partner} size={20} />
          <Text variant="note" tone="muted" style={styles.flex}>
            {t('ui.visibility.hint')}
          </Text>
        </View>
      </Section>

      <Sheet
        visible={sheetOpen}
        onClose={() => setSheetOpen(false)}
        title={s('sheetTitle')}
        testID="showcase-sheet">
        {(['matches', 'close', 'hidden'] as const).map((tier) => (
          <ListRow
            key={tier}
            title={t(`ui.visibility.${tier}`)}
            testID={`showcase-sheet-${tier}`}
            onPress={() => {
              setHomeTier(tier);
              setSheetOpen(false);
            }}
          />
        ))}
      </Sheet>
      <Dialog
        visible={dialogOpen}
        destructive
        title={s('dialogTitle')}
        message={s('dialogBody')}
        confirmLabel={s('dialogConfirm')}
        cancelLabel={s('dialogCancel')}
        onConfirm={() => setDialogOpen(false)}
        onCancel={() => setDialogOpen(false)}
        testID="showcase-dialog"
      />
    </Screen>
  );
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <View style={styles.section}>
      <Text variant="overline" tone="muted" accessibilityRole="header">
        {title}
      </Text>
      {children}
    </View>
  );
}

const styles = StyleSheet.create({
  header: { flexDirection: 'row', alignItems: 'center', gap: space.md },
  flex: { flex: 1 },
  section: { gap: space.md, paddingTop: space.lg },
  wrap: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm, alignItems: 'center' },
  // The bar floats at the bottom of whatever holds it; here, a short preview strip.
  navPreview: { height: 160, marginHorizontal: -space.lg },
  modes: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', gap: space.sm },
  row: { flexDirection: 'row', alignItems: 'center', gap: space.md },
  swatch: { width: 100, gap: space.xxs },
  swatchLarge: { width: '47%' },
  swatchCard: { height: 56, padding: 0 },
  statePreview: { minHeight: 420, padding: 0 },
});
