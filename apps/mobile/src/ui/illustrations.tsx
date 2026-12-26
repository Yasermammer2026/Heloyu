import { color, palette } from '@heloyu/design-tokens';
import type { ReactNode } from 'react';
import { StyleSheet, View } from 'react-native';
import Svg, { Circle, G, Path, Rect } from 'react-native-svg';

import { isRTL } from './direction';

/**
 * Original Heloyu illustrations (2026-12), drawn in code from V3's "people are bubbles" motif.
 * Abstract shapes only: no people, no text, no third-party artwork. Colours come from the tokens;
 * compositions that carry direction (a conversation, something arriving) mirror in Arabic.
 * All are decorative: hidden from screen readers, the screen's text says what matters.
 */

type Tail = 'bottomStart' | 'bottomEnd' | 'none';

/** A speech-bubble path: three round corners and a tight "tail" corner, as the app's bubbles. */
export function bubblePath(
  x: number,
  y: number,
  w: number,
  h: number,
  tail: Tail = 'bottomStart',
  round?: number,
) {
  const r = Math.min(round ?? Math.min(w, h) / 2.4, w / 2, h / 2);
  const t = Math.min(6, r);
  const bl = tail === 'bottomStart' ? t : r;
  const br = tail === 'bottomEnd' ? t : r;
  return [
    `M${x + r},${y}`,
    `H${x + w - r}`,
    `A${r},${r} 0 0 1 ${x + w},${y + r}`,
    `V${y + h - br}`,
    `A${br},${br} 0 0 1 ${x + w - br},${y + h}`,
    `H${x + bl}`,
    `A${bl},${bl} 0 0 1 ${x},${y + h - bl}`,
    `V${y + r}`,
    `A${r},${r} 0 0 1 ${x + r},${y}`,
    'Z',
  ].join(' ');
}

const VIEW_W = 240;
const VIEW_H = 160;

export type IllustrationProps = {
  /** Rendered width in dp; height keeps the 3:2 frame. */
  width?: number;
  testID?: string;
};

function Frame({
  width = 200,
  mirror = false,
  testID,
  children,
}: IllustrationProps & { mirror?: boolean; children: ReactNode }) {
  const flip = mirror && isRTL();
  return (
    <View
      accessibilityElementsHidden
      importantForAccessibility="no-hide-descendants"
      style={[styles.frame, { width, height: (width * VIEW_H) / VIEW_W }]}
      testID={testID}>
      <Svg width="100%" height="100%" viewBox={`0 0 ${VIEW_W} ${VIEW_H}`}>
        <G
          testID={testID ? `${testID}-drawing` : undefined}
          transform={flip ? `translate(${VIEW_W} 0) scale(-1 1)` : undefined}>
          {children}
        </G>
      </Svg>
    </View>
  );
}

/** Lines of "text" inside a bubble, as rounded bars. */
function Lines({ x, y, widths, fill }: { x: number; y: number; widths: number[]; fill: string }) {
  return (
    <>
      {widths.map((w, i) => (
        <Rect key={i} x={x} y={y + i * 15} width={w} height={8} rx={4} fill={fill} />
      ))}
    </>
  );
}

/** Two people talking: you (tangerine) and a partner (teal). Languages, home. */
export function ConversationArt(props: IllustrationProps) {
  return (
    <Frame {...props} mirror>
      <Circle cx={206} cy={34} r={12} fill={palette.sun} />
      <Path d={bubblePath(20, 22, 128, 66, 'bottomStart')} fill={palette.tangerine} />
      <Lines x={40} y={42} widths={[78, 50]} fill={palette.paper} />
      <Path d={bubblePath(96, 80, 124, 60, 'bottomEnd')} fill={palette.deepTeal} />
      <Lines x={116} y={98} widths={[70, 44]} fill={palette.paper} />
      <Circle cx={36} cy={128} r={6} fill={palette.ink} />
    </Frame>
  );
}

/** A code on its way: an envelope in an ink bubble, the code's dots answering. Verify, reset. */
export function MailArt(props: IllustrationProps) {
  return (
    <Frame {...props} mirror>
      <Path d={bubblePath(28, 24, 116, 86, 'bottomStart')} fill={palette.ink} />
      <Rect x={58} y={46} width={56} height={40} rx={6} fill={palette.paper} />
      <Path
        d="M60 50 L86 70 L112 50"
        stroke={palette.ink}
        strokeWidth={5}
        strokeLinecap="round"
        strokeLinejoin="round"
        fill="none"
      />
      <Path d={bubblePath(116, 88, 100, 48, 'bottomEnd')} fill={palette.tangerine} />
      {[0, 1, 2].map((i) => (
        <Circle key={i} cx={146 + i * 20} cy={112} r={5.5} fill={palette.ink} />
      ))}
      <Circle cx={210} cy={40} r={8} fill={palette.sun} />
    </Frame>
  );
}

/** Safety and privacy: a shield inside an ink bubble, a sun bubble keeping it company. */
export function SafetyArt(props: IllustrationProps) {
  return (
    <Frame {...props} mirror>
      <Path d={bubblePath(124, 28, 92, 70, 'bottomEnd')} fill={palette.sun} />
      <Path d={bubblePath(36, 44, 112, 96, 'bottomStart')} fill={palette.ink} />
      <Path d="M92 64 L118 74 V92 C118 108 106 118 92 124 C78 118 66 108 66 92 V74 Z" fill={palette.paper} />
      <Path
        d="M82 94 L90 102 L104 86"
        stroke={palette.deepTeal}
        strokeWidth={5}
        strokeLinecap="round"
        strokeLinejoin="round"
        fill="none"
      />
    </Frame>
  );
}

/** Coming soon / waiting: you are here, the seats for the people you will meet are drawn in dashes. */
export function WaitingArt(props: IllustrationProps) {
  const dashed = {
    stroke: color.controlBorder,
    strokeWidth: 3,
    strokeDasharray: '7 7',
    fill: 'none',
  } as const;
  return (
    <Frame {...props} mirror>
      <Path d={bubblePath(24, 56, 92, 64, 'bottomStart')} fill={palette.tangerine} />
      <Lines x={42} y={76} widths={[54, 34]} fill={palette.paper} />
      <Path d={bubblePath(132, 26, 84, 52, 'bottomEnd')} {...dashed} />
      <Path d={bubblePath(140, 94, 70, 46, 'bottomEnd')} {...dashed} />
      <Circle cx={208} cy={20} r={7} fill={palette.sun} />
    </Frame>
  );
}

/** Leaving: bubbles growing fainter as they float away. Deletion. */
export function FarewellArt(props: IllustrationProps) {
  return (
    <Frame {...props} mirror>
      <Path d={bubblePath(26, 76, 96, 66, 'bottomStart')} fill={palette.tangerine} />
      <Path d={bubblePath(112, 40, 72, 50, 'bottomStart')} fill={palette.tangerine} opacity={0.5} />
      <Path d={bubblePath(178, 14, 46, 34, 'bottomStart')} fill={palette.tangerine} opacity={0.22} />
    </Frame>
  );
}

/** A pause: a calm ink bubble with two bars. Restricted account. */
export function PauseArt(props: IllustrationProps) {
  return (
    <Frame {...props}>
      <Path d={bubblePath(70, 30, 100, 90, 'bottomStart')} fill={palette.ink} />
      <Rect x={102} y={56} width={12} height={38} rx={6} fill={palette.paper} />
      <Rect x={126} y={56} width={12} height={38} rx={6} fill={palette.paper} />
      <Circle cx={190} cy={110} r={10} fill={palette.sun} />
    </Frame>
  );
}

const styles = StyleSheet.create({
  frame: { alignSelf: 'center' },
});

/** Stories, words and reading on their way: an open book in a sun bubble, a word answering. Explore. */
export function ExploreArt(props: IllustrationProps) {
  return (
    <Frame {...props} mirror>
      <Path d={bubblePath(24, 20, 140, 96, 'bottomStart')} fill={palette.sun} />
      <Path d="M50 46 Q72 38 94 48 L94 98 Q72 88 50 96 Z" fill={palette.paper} />
      <Path d="M138 46 Q116 38 94 48 L94 98 Q116 88 138 96 Z" fill={palette.paper} />
      <Lines x={60} y={58} widths={[24, 18, 22]} fill={palette.pebble} />
      <Lines x={104} y={58} widths={[24, 20, 14]} fill={palette.pebble} />
      <Path d={bubblePath(140, 94, 84, 46, 'bottomEnd')} fill={palette.deepTeal} />
      <Lines x={158} y={112} widths={[48]} fill={palette.paper} />
      <Circle cx={212} cy={36} r={9} fill={palette.tangerine} />
    </Frame>
  );
}
