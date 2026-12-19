import type { ComponentType } from 'react';

/** The props every icon accepts: lucide icons and Heloyu's own (e.g. CircleGroup). */
export type IconProps = {
  color?: string;
  size?: number;
  strokeWidth?: number;
  testID?: string;
};

/** Any icon component: pass lucide icons or Heloyu's custom icons where an icon is expected. */
export type IconComponent = ComponentType<IconProps>;
