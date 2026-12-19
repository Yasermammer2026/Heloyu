import { useState } from 'react';
import { useTranslation } from 'react-i18next';

import { Button, TextField, type TextFieldProps } from '@/ui';

/** A password field with a show/hide control (helps people with motor or vision impairments). */
export function PasswordField({ testID, ...props }: Omit<TextFieldProps, 'secureTextEntry'>) {
  const { t } = useTranslation();
  const [visible, setVisible] = useState(false);
  return (
    <>
      <TextField
        {...props}
        secureTextEntry={!visible}
        autoCapitalize="none"
        autoCorrect={false}
        testID={testID}
      />
      <Button
        label={visible ? t('auth.signUp.hidePassword') : t('auth.signUp.showPassword')}
        variant="ghost"
        accessibilityState={{ checked: visible }}
        onPress={() => setVisible((shown) => !shown)}
        testID={testID ? `${testID}-toggle` : undefined}
      />
    </>
  );
}
