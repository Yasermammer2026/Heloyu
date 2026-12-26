import type {
  Frequency,
  LegalKind,
  LineField,
  MyProfile,
  Notifications,
  ProfileLine,
  Scope,
  Settings,
  VisibilityField,
  VisibilityTier,
} from '@heloyu/api-client';
import { color, radius, space, tone as tones, type ToneName } from '@heloyu/design-tokens';
import { useMutation } from '@tanstack/react-query';
import { useRouter, useLocalSearchParams } from 'expo-router';
import { useState, type ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { Pressable, StyleSheet, View } from 'react-native';

import { languageLabel, levelLabel } from '@/lib/language-label';
import { OwnerProfilePage, useOwnerPage } from './profile-page';
import { LegalSheet, endSession, useAppLanguage } from '@/features/auth/public';
import { campusActive, useCampus } from '@/features/campus';
import { CountrySheet, useCountries, useOnboarding } from '@/features/onboarding';
import {
  BlockedSheet,
  ConsentsSheet,
  DeleteAccountDialog,
  ExportSheet,
  SupportSheet,
  safetyError,
} from '@/features/safety';
import { api } from '@/lib/api';
import { setLanguage } from '@/providers/i18n';
import {
  Avatar,
  Card,
  Button,
  IconButton,
  ListGroup,
  ListRow,
  Screen,
  ScreenState,
  Sheet,
  Text,
  Toggle,
  VisibilityPill,
  useTextScale,
} from '@/ui';
import {
  ALargeSmall,
  Ban,
  Bell,
  ChevronDown,
  ChevronLeft,
  ChevronUp,
  Download,
  FileText,
  Globe,
  GraduationCap,
  Languages,
  LifeBuoy,
  Lock,
  LogOut,
  MessageCircle,
  Pause,
  Shield,
  Trash,
  UsersRound,
  type IconComponent,
} from '@/ui/icons';

import {
  usePhotoUri,
  usePreview,
  useSetVisibility,
  useSettings,
  useMyProfile,
  useUpdateSettings,
} from '../data';
import { profileError } from '../errors';
import { PhotoSheet } from './photo-sheet';
import { QuietHoursSheet } from './quiet-hours-sheet';
import { RadioSheet } from './radio-sheet';

/** The lines shown as cards, in V3 p. 27 order. The university line is the badge in the header. */
const CARD_LINES: readonly LineField[] = [
  'home_country',
  'home_region',
  'days',
  'reason',
  'age',
  'three_words',
];
const NOTIFICATIONS: readonly (keyof Notifications)[] = [
  'partner_messages',
  'circle_replies',
  'gathering_reminders',
  'reading_nudges',
  'new_introductions',
];
const FREQUENCIES: readonly Frequency[] = ['weekly', 'few_times_a_week', 'daily'];

/** V3 p. 27: the person's own profile with who sees each line, then settings. */
export function ProfileScreen() {
  const { t } = useTranslation();
  const profile = useMyProfile();
  const settings = useSettings();
  if (profile.isError || settings.isError) {
    return (
      <Screen scroll={false} testID="profile-screen">
        <ScreenState
          kind="error"
          title={t('profile.errors.load')}
          onRetry={() => {
            void profile.refetch();
            void settings.refetch();
          }}
        />
      </Screen>
    );
  }
  if (!profile.data || !settings.data) {
    return (
      <Screen scroll={false} testID="profile-screen">
        <ScreenState kind="loading" />
      </Screen>
    );
  }
  return <ProfileContent profile={profile.data} settings={settings.data} />;
}

function ProfileContent({ profile, settings }: { profile: MyProfile; settings: Settings }) {
  const { t } = useTranslation();
  const router = useRouter();
  const language = useAppLanguage();
  const campus = useCampus();
  const countries = useCountries(language);
  const setVisibility = useSetVisibility();
  const update = useUpdateSettings();
  const setLarger = useTextScale((state) => state.setLarger);
  const signOut = useMutation({ mutationFn: (everywhere: boolean) => endSession(api.signOut, everywhere) });

  const [editing, setEditing] = useState<VisibilityField | null>(null);
  const [previewing, setPreviewing] = useState(false);
  const [photoOpen, setPhotoOpen] = useState(false);
  const photoUri = usePhotoUri(profile.photo);
  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const initial = useLocalSearchParams<{ sheet?: string }>();
  const [sheet, setSheet] = useState<
    'home' | 'students' | 'scope' | 'frequency' | 'country' | 'rules' | 'quiet' | null
  >(initial.sheet === 'scope' ? 'scope' : null);
  const [legal, setLegal] = useState<LegalKind | null>(null);
  const [privacy, setPrivacy] = useState<'blocked' | 'consents' | 'export' | 'support' | 'delete' | null>(
    null,
  );
  const [problem, setProblem] = useState<string | null>(null);

  const lines = Object.fromEntries(profile.lines.map((line) => [line.field, line])) as Record<
    LineField,
    ProfileLine
  >;
  const languageName = profile.active_language?.name;
  const fieldLabel = (field: VisibilityField) =>
    field === 'photo'
      ? t('profile.lines.photo')
      : field === 'reason'
        ? languageName
          ? t('profile.lines.reason', { language: languageName })
          : t('profile.lines.reasonGeneric')
        : t(`profile.lines.${field}`);

  function save(body: Parameters<typeof update.mutate>[0]) {
    setProblem(null);
    update.mutate(body, {
      onError: (error) => setProblem(profileError(error, t)),
    });
  }

  const member = campusActive(campus.data);
  const university = lines.university;
  const owner = useOwnerPage();
  const headline = owner.preview ? undefined : owner.state.data?.draft.headline;
  const headerTone = headline ? tones.partner : tones.you;
  const draft = owner.state.data?.state === 'draft';
  const languages = useOnboarding().data?.languages;
  const target = languages?.targets.find((entry) => entry.active);
  const notificationsOn = NOTIFICATIONS.filter((name) => settings.notifications[name]).length;
  const homeCountry = countries.data?.find((c) => c.code === settings.home_country)?.name;

  return (
    <Screen
      header={
        <View style={styles.header}>
          <View style={styles.headerTop}>
            {router.canGoBack() ? (
              <IconButton
                icon={ChevronLeft}
                mirrored
                accessibilityLabel={t('ui.back')}
                onPress={() => router.back()}
                testID="profile-back"
              />
            ) : (
              <View />
            )}
            <Pressable
              accessibilityRole="button"
              accessibilityHint={t('profile.preview.open')}
              onPress={() => setPreviewing(true)}
              style={styles.onlyMatches}
              testID="profile-preview-open">
              <Lock size={16} color={color.text} />
              <Text variant="note" weight={700}>
                {t(draft ? 'profile.onlyYou' : 'profile.onlyMatches')}
              </Text>
            </Pressable>
          </View>
          <View style={styles.identity}>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={t('profile.photo.label')}
              onPress={() => setPhotoOpen(true)}
              testID="profile-photo">
              <Avatar
                name={profile.display_name ?? '?'}
                imageUri={photoUri.data}
                size={96}
                ringTone="surface"
                testID="profile-avatar"
              />
            </Pressable>
            {profile.photo ? (
              <VisibilityPill
                tier={profile.photo_visibility}
                field={fieldLabel('photo')}
                onPress={() => setEditing('photo')}
                testID="visibility-photo"
              />
            ) : null}
            <View style={styles.nameBlock}>
              <Text variant="display" color={headerTone.foreground} testID="profile-name">
                {profile.display_name ?? ''}
              </Text>
              {target && languages?.spoken.length ? (
                <Text variant="note" testID="profile-languages" color={headerTone.foreground}>
                  {t('profile.languages', {
                    spoken: languages.spoken
                      .map((l) => languageLabel(l, t))
                      .join(language === 'ar' ? '، ' : ', '),
                    target: languageLabel(target.language, t),
                    level: levelLabel(target.level, t),
                  })}
                </Text>
              ) : null}
              {university.value ? (
                <Pressable
                  accessibilityRole="button"
                  accessibilityLabel={t('ui.visibility.label', {
                    field: t('profile.lines.university'),
                    tier: t(`ui.visibility.${university.visibility}`),
                  })}
                  onPress={() => setEditing('university')}
                  style={styles.universityBadge}
                  testID="profile-university">
                  <GraduationCap size={14} color={tones.university.foreground} />
                  <Text variant="note" weight={700} color={tones.university.foreground}>
                    {university.value}
                  </Text>
                </Pressable>
              ) : null}
            </View>
          </View>
          {headline ? (
            <Text variant="title" color={headerTone.foreground} testID="profile-headline">
              {headline}
            </Text>
          ) : null}
          <Text variant="note" weight={500} color={headerTone.foreground}>
            {t('profile.tapEye')}
          </Text>
        </View>
      }
      footer={
        draft && !owner.preview ? (
          <View style={{ flex: 1 }}>
            <Button
              fullWidth
              label={t('aiProfile.page.approve')}
              disabled={
                owner.mutation.isPending || owner.state.isFetching || !!owner.editing || !!owner.visibility
              }
              onPress={() => owner.mutation.mutate({ action: 'approve' })}
              testID="page-approve"
            />
          </View>
        ) : undefined
      }
      headerColor={headerTone.background}
      scrollHeader
      testID="profile-screen">
      <OwnerProfilePage controller={owner} name={profile.display_name ?? ''} />
      {CARD_LINES.map((field) => {
        const line = lines[field];
        return (
          <Card key={field} style={styles.line} testID={`profile-line-${field}`}>
            <View style={styles.lineText}>
              <Text variant="overline" tone="muted">
                {fieldLabel(field)}
              </Text>
              <Text variant="bodyStrong" tone={line.value ? 'default' : 'muted'}>
                {line.value ?? t('profile.notAdded')}
              </Text>
            </View>
            <VisibilityPill
              tier={line.visibility}
              field={fieldLabel(field)}
              onPress={() => setEditing(field)}
              testID={`visibility-${field}`}
            />
          </Card>
        );
      })}

      <Text variant="overline" tone="muted" style={styles.section}>
        {t('profile.settings.title')}
      </Text>
      {problem ? (
        <Text tone="danger" accessibilityRole="alert" testID="profile-problem">
          {problem}
        </Text>
      ) : null}
      <View style={styles.tiles}>
        <Tile
          tone="surface"
          icon={Pause}
          title={t('profile.settings.pause.title')}
          body={t('profile.settings.pause.body')}
          value={settings.matching_paused}
          onChange={(value) => save({ matching_paused: value })}
          testID="setting-pause"
        />
        <Tile
          tone="ink"
          icon={Bell}
          title={t('profile.settings.quiet.title')}
          body={t('profile.settings.quiet.range', {
            start: settings.quiet_hours.start,
            end: settings.quiet_hours.end,
          })}
          value={settings.quiet_hours.enabled}
          onChange={(value) => save({ quiet_hours: { ...settings.quiet_hours, enabled: value } })}
          testID="setting-quiet"
        />
        <Tile
          tone="surface"
          icon={ALargeSmall}
          title={t('profile.settings.larger.title')}
          body={t('profile.settings.larger.body')}
          value={settings.larger_text}
          onChange={(value) => {
            setLarger(value);
            save({ larger_text: value });
          }}
          testID="setting-larger"
        />
      </View>

      <Card style={styles.notifications} testID="notifications">
        <Pressable
          accessibilityRole="button"
          accessibilityState={{ expanded: notificationsOpen }}
          onPress={() => setNotificationsOpen((open) => !open)}
          style={styles.notificationsHead}
          testID="notifications-toggle">
          <Bell size={22} color={color.text} />
          <Text variant="label" style={styles.grow}>
            {t('profile.settings.notifications.title')}
          </Text>
          <Text variant="note" tone="muted">
            {t('profile.settings.notifications.count', { on: notificationsOn, total: NOTIFICATIONS.length })}
          </Text>
          {notificationsOpen ? (
            <ChevronUp size={20} color={color.text} />
          ) : (
            <ChevronDown size={20} color={color.text} />
          )}
        </Pressable>
        {notificationsOpen
          ? NOTIFICATIONS.map((name) => (
              <View key={name} style={styles.notificationRow}>
                <Text style={styles.grow}>{t(`profile.settings.notifications.${name}`)}</Text>
                <Toggle
                  value={settings.notifications[name]}
                  onValueChange={(value) =>
                    save({ notifications: { ...settings.notifications, [name]: value } })
                  }
                  accessibilityLabel={t(`profile.settings.notifications.${name}`)}
                  testID={`notify-${name}`}
                />
              </View>
            ))
          : null}
      </Card>

      <Card style={styles.localTime} testID="local-time">
        <View style={styles.notificationRow}>
          <View style={styles.grow}>
            <Text variant="label">{t('profile.settings.localTime.title')}</Text>
            <Text variant="note" tone="muted">
              {t('profile.settings.localTime.body')}
            </Text>
          </View>
          <Toggle
            value={settings.share_local_time}
            onValueChange={(value) => save({ share_local_time: value })}
            accessibilityLabel={t('profile.settings.localTime.title')}
            testID="setting-local-time"
          />
        </View>
      </Card>

      <ListGroup>
        <ListRow
          icon={GraduationCap}
          title={t('onboarding.languages.speak')}
          onPress={() => router.push('/spoken-languages')}
          testID="row-spoken"
        />
        <ListRow
          icon={UsersRound}
          title={t('questions.how.title')}
          onPress={() => router.push('/how-we-match')}
          testID="row-how-we-match"
        />
        <ListRow
          icon={GraduationCap}
          title={t('profile.settings.university')}
          value={
            member ? campus.data?.membership?.university.short_name : t('profile.settings.universityAdd')
          }
          onPress={() => router.push('/campus')}
          testID="row-university"
        />
        <ListRow
          icon={Globe}
          title={t('profile.settings.scope')}
          value={settings.scope ? t(`onboarding.rhythm.scope.${settings.scope}`) : undefined}
          onPress={() => setSheet('scope')}
          testID="row-scope"
        />
        <ListRow
          icon={Globe}
          title={t('profile.lines.home_country')}
          value={homeCountry}
          onPress={() => setSheet('home')}
          testID="row-home-country"
        />
        <ListRow
          icon={Bell}
          title={t('profile.settings.quiet.change')}
          value={t('profile.settings.quiet.range', {
            start: settings.quiet_hours.start,
            end: settings.quiet_hours.end,
          })}
          onPress={() => setSheet('quiet')}
          testID="row-quiet-hours"
        />
        <ListRow
          icon={MessageCircle}
          title={t('profile.settings.frequency.title')}
          value={
            settings.frequency
              ? t(`profile.settings.frequency.${settings.frequency}`)
              : t('profile.settings.frequency.notSet')
          }
          onPress={() => setSheet('frequency')}
          testID="row-frequency"
        />
        <ListRow
          icon={Languages}
          title={t('profile.settings.appLanguage')}
          value="English · عربي"
          onPress={() => {
            const next = language === 'ar' ? 'en' : 'ar';
            void api
              .updateMe({ language: next })
              .catch(() => undefined)
              .finally(() => void setLanguage(next));
          }}
          testID="row-language"
        />
        <ListRow
          icon={FileText}
          title={t('profile.settings.rules')}
          onPress={() => setSheet('rules')}
          testID="row-rules"
        />
      </ListGroup>

      <ListGroup>
        <ListRow
          icon={Ban}
          title={t('safety.blocked.title')}
          onPress={() => setPrivacy('blocked')}
          testID="row-blocked"
        />
        <ListRow
          icon={Shield}
          title={t('safety.consents.title')}
          onPress={() => setPrivacy('consents')}
          testID="row-consents"
        />
        <ListRow
          icon={Download}
          title={t('safety.export.title')}
          onPress={() => setPrivacy('export')}
          testID="row-export"
        />
        <ListRow
          icon={LifeBuoy}
          title={t('safety.support.title')}
          onPress={() => setPrivacy('support')}
          testID="row-support"
        />
        <ListRow
          icon={Trash}
          title={t('safety.deletion.title')}
          tone="danger"
          onPress={() => setPrivacy('delete')}
          testID="row-delete"
        />
      </ListGroup>

      {/* Moved here from the old signed-in placeholder (UI refinement 2026-12): same actions, same ids. */}
      <ListGroup>
        <ListRow
          icon={LogOut}
          title={t('auth.home.signOut')}
          onPress={() => {
            if (!signOut.isPending) signOut.mutate(false);
          }}
          testID="sign-out"
        />
        <ListRow
          icon={LogOut}
          title={t('auth.home.signOutEverywhere')}
          onPress={() => {
            if (!signOut.isPending) signOut.mutate(true);
          }}
          testID="sign-out-everywhere"
        />
      </ListGroup>

      <RadioSheet<VisibilityTier>
        visible={editing !== null}
        title={editing ? t('profile.sheet.title', { field: fieldLabel(editing) }) : ''}
        value={editing === 'photo' ? profile.photo_visibility : editing ? lines[editing].visibility : null}
        options={(['matches', 'close', 'hidden'] as const).map((tier) => ({
          value: tier,
          label: t(`ui.visibility.${tier}`),
          description: t(`profile.sheet.${tier}`),
        }))}
        onPick={(tier) => {
          if (editing) setVisibility.mutate({ field: editing, tier });
          setEditing(null);
        }}
        onClose={() => setEditing(null)}
        testID="visibility-sheet"
      />

      <Sheet
        visible={sheet === 'students'}
        onClose={() => setSheet(null)}
        title={t('onboarding.rhythm.studentsTitle')}
        testID="students-sheet">
        <Text>{t('onboarding.rhythm.studentsBody')}</Text>
        <Button
          label={t('onboarding.rhythm.campusVerify')}
          variant="sun"
          testID="students-verify"
          onPress={() => {
            setSheet(null);
            router.push('/campus');
          }}
        />
      </Sheet>
      <RadioSheet<Scope>
        visible={sheet === 'scope'}
        title={t('profile.settings.scope')}
        value={settings.scope}
        options={[
          {
            value: 'campus',
            label: t('onboarding.rhythm.scope.campus'),
            icon: GraduationCap,
            disabled: !member,
            description: member
              ? campus.data?.membership?.university.name
              : t('profile.errors.campus_needs_membership'),
          },
          {
            value: 'students',
            icon: UsersRound,
            label: t('onboarding.rhythm.scope.students'),
            description: t('onboarding.rhythm.studentsBody'),
          },
          {
            value: 'country',
            label: t('onboarding.rhythm.scope.country'),
            icon: Globe,
            description: homeCountry ?? t('profile.errors.home_country'),
          },
          { value: 'world', label: t('onboarding.rhythm.scope.world'), icon: Globe },
        ]}
        onPick={(scope) => {
          if (scope === 'students' && !member) {
            setSheet('students');
            return;
          }
          if (scope === 'country' && !settings.home_country) {
            setSheet('country');
            return;
          }
          setSheet(null);
          save({ scope });
        }}
        onClose={() => setSheet(null)}
        testID="scope-sheet"
      />

      <CountrySheet
        visible={sheet === 'country' || sheet === 'home'}
        locale={language}
        onClose={() => setSheet(null)}
        onPick={(code) => {
          setSheet(null);
          save(sheet === 'home' ? { home_country: code } : { scope: 'country', home_country: code });
        }}
      />

      <RadioSheet<Frequency>
        visible={sheet === 'frequency'}
        title={t('profile.settings.frequency.title')}
        value={settings.frequency}
        options={FREQUENCIES.map((value) => ({ value, label: t(`profile.settings.frequency.${value}`) }))}
        onPick={(frequency) => {
          setSheet(null);
          save({ frequency });
        }}
        onClose={() => setSheet(null)}
        testID="frequency-sheet"
      />

      {sheet === 'quiet' ? (
        <QuietHoursSheet
          visible
          value={settings.quiet_hours}
          onSave={(hours) => {
            setSheet(null);
            save({ quiet_hours: { ...settings.quiet_hours, ...hours } });
          }}
          onClose={() => setSheet(null)}
        />
      ) : null}

      <Sheet
        visible={sheet === 'rules'}
        title={t('profile.settings.rules')}
        onClose={() => setSheet(null)}
        testID="rules-sheet">
        <ListGroup>
          {(['community_rules', 'privacy', 'terms'] as const).map((kind) => (
            <ListRow
              key={kind}
              title={t(`profile.settings.documents.${kind}`)}
              onPress={() => {
                setSheet(null);
                setLegal(kind);
              }}
              testID={`rules-${kind}`}
            />
          ))}
        </ListGroup>
      </Sheet>
      <LegalSheet kind={legal} onClose={() => setLegal(null)} />

      <PhotoSheet
        visible={photoOpen}
        hasPhoto={profile.photo !== null}
        onClose={() => setPhotoOpen(false)}
        onUploaded={() => setEditing('photo')}
      />
      <PreviewSheet visible={previewing} onClose={() => setPreviewing(false)} fieldLabel={fieldLabel} />
      <BlockedSheet visible={privacy === 'blocked'} onClose={() => setPrivacy(null)} />
      <ConsentsSheet visible={privacy === 'consents'} onClose={() => setPrivacy(null)} />
      <ExportSheet visible={privacy === 'export'} onClose={() => setPrivacy(null)} />
      <SupportSheet visible={privacy === 'support'} onClose={() => setPrivacy(null)} />
      <DeleteAccountDialog
        visible={privacy === 'delete'}
        onClose={() => setPrivacy(null)}
        onFailed={(error) => setProblem(safetyError(error, t))}
      />
    </Screen>
  );
}

type TileProps = {
  tone: ToneName;
  icon: IconComponent;
  title: string;
  body: string;
  value: boolean;
  onChange: (value: boolean) => void;
  testID: string;
};

/** A settings tile with a switch (V3 p. 27: Pause matching, Quiet hours, Larger text). */
function Tile({ tone, icon: Icon, title, body, value, onChange, testID }: TileProps) {
  const colours = tones[tone];
  return (
    <View
      style={[styles.tile, { backgroundColor: colours.background }, tone === 'surface' && styles.tileBorder]}
      testID={testID}>
      <View style={styles.tileTop}>
        <Icon size={22} color={colours.foreground} />
        <Toggle
          value={value}
          onValueChange={onChange}
          accessibilityLabel={title}
          testID={`${testID}-switch`}
        />
      </View>
      <Text variant="label" color={colours.foreground}>
        {title}
      </Text>
      <Text variant="note" color={colours.foreground}>
        {body}
      </Text>
    </View>
  );
}

function PreviewSheet({
  visible,
  onClose,
  fieldLabel,
}: {
  visible: boolean;
  onClose: () => void;
  fieldLabel: (field: LineField) => string;
}) {
  const { t } = useTranslation();
  const [viewer, setViewer] = useState<'match' | 'close'>('match');
  const preview = usePreview(viewer, visible);
  let body: ReactNode = null;
  if (preview.data) {
    body =
      preview.data.lines.length === 0 ? (
        <Text tone="muted" testID="preview-nothing">
          {t('profile.preview.nothing')}
        </Text>
      ) : (
        preview.data.lines.map((line) => (
          <View key={line.field} style={styles.previewLine} testID={`preview-${line.field}`}>
            <Text variant="overline" tone="muted">
              {fieldLabel(line.field)}
            </Text>
            <Text variant="bodyStrong">{line.value ?? ''}</Text>
          </View>
        ))
      );
  }
  return (
    <Sheet visible={visible} onClose={onClose} title={t('profile.preview.title')} testID="preview-sheet">
      <View accessibilityRole="tablist" style={styles.previewTabs}>
        {(['match', 'close'] as const).map((option) => (
          <Pressable
            key={option}
            accessibilityRole="tab"
            accessibilityState={{ selected: viewer === option }}
            onPress={() => setViewer(option)}
            style={[styles.previewTab, viewer === option && styles.previewTabOn]}
            testID={`preview-as-${option}`}>
            <Text variant="label" color={viewer === option ? color.textInverse : color.text}>
              {t(option === 'match' ? 'profile.preview.asMatch' : 'profile.preview.asClose')}
            </Text>
          </Pressable>
        ))}
      </View>
      {preview.data?.display_name ? <Text variant="headline">{preview.data.display_name}</Text> : null}
      {body}
      <Text variant="note" tone="muted">
        {t('profile.preview.note')}
      </Text>
    </Sheet>
  );
}

const styles = StyleSheet.create({
  header: { gap: space.md },
  headerTop: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  onlyMatches: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.xs,
    backgroundColor: color.surface,
    borderRadius: radius.full,
    paddingHorizontal: space.md,
    minHeight: 40,
  },
  identity: { flexDirection: 'row', alignItems: 'center', gap: space.md },
  nameBlock: { flex: 1, gap: space.xs, alignItems: 'flex-start' },
  universityBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: space.xs,
    backgroundColor: tones.university.background,
    borderRadius: radius.full,
    paddingHorizontal: space.sm,
    minHeight: 32,
  },
  line: { flexDirection: 'row', alignItems: 'center', gap: space.md },
  lineText: { flex: 1, gap: space.xxs },
  section: { marginTop: space.md },
  tiles: { flexDirection: 'row', flexWrap: 'wrap', gap: space.sm },
  tile: { flexBasis: '47%', flexGrow: 1, borderRadius: radius.lg, padding: space.md, gap: space.xxs },
  tileBorder: { borderWidth: 1, borderColor: color.border },
  tileTop: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: space.sm,
  },
  localTime: { gap: space.xs },
  notifications: { gap: space.sm },
  notificationsHead: { flexDirection: 'row', alignItems: 'center', gap: space.md, minHeight: 48 },
  notificationRow: { flexDirection: 'row', alignItems: 'center', gap: space.md, minHeight: 48 },
  grow: { flex: 1 },
  previewTabs: { flexDirection: 'row', gap: space.sm },
  previewTab: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    minHeight: 44,
    borderRadius: radius.full,
    backgroundColor: color.surfaceMuted,
  },
  previewTabOn: { backgroundColor: color.text },
  previewLine: { gap: space.xxs },
});
