'use client';

import { useActionState } from 'react';

import { enrolAction, verifyAction, type EnrolState } from '../../actions';

interface Labels {
  lead: string;
  enrol: string;
  scan: string;
  key: string;
  code: string;
  verify: string;
}

/** First sign-in: set up the authenticator (QR code and key shown once), then confirm with a code. */
export function TotpEnrol({
  lang,
  labels,
  errors,
}: {
  lang: string;
  labels: Labels;
  errors: Record<string, string>;
}) {
  const [state, enrol, pending] = useActionState<EnrolState, FormData>(enrolAction, {
    enrolment: null,
    error: null,
  });
  if (!state.enrolment) {
    return (
      <form action={enrol} className="hy-form">
        <p className="hy-lead">{labels.lead}</p>
        {state.error ? (
          <p className="hy-notice error" role="alert">
            {errors[state.error] ?? errors.generic}
          </p>
        ) : null}
        <input type="hidden" name="lang" value={lang} />
        <button className="hy-button" type="submit" disabled={pending} data-testid="totp-enrol">
          {labels.enrol}
        </button>
      </form>
    );
  }
  const { factor_id, secret, qr_code } = state.enrolment;
  return (
    <form action={verifyAction} className="hy-form">
      <p>{labels.scan}</p>
      {/* eslint-disable-next-line @next/next/no-img-element -- a data URI from the API, not an optimisable asset */}
      <img className="hy-qr" src={qr_code} alt="" />
      <p>
        {labels.key}:{' '}
        <span className="hy-mono" data-testid="totp-secret">
          {secret}
        </span>
      </p>
      <input type="hidden" name="lang" value={lang} />
      <input type="hidden" name="factor_id" value={factor_id} />
      <label className="hy-field">
        {labels.code}
        <input
          className="hy-input hy-mono"
          name="code"
          inputMode="numeric"
          autoComplete="one-time-code"
          pattern="\d{6}"
          maxLength={6}
          required
          data-testid="totp-code"
        />
      </label>
      <button className="hy-button" type="submit">
        {labels.verify}
      </button>
    </form>
  );
}
