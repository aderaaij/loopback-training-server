import { useState } from 'react'
import { checkWatchAddress, watchHint } from '../lib/garminWatch'
import { t, tx } from '../lib/language'
import { useMintToken } from '../lib/queries'
import { CopyButton } from './CopyButton'
import { ErrorNote, Modal } from './ui'

/**
 * Makes a token for the Loopback app on a Garmin watch and shows the two
 * things its settings in Garmin Connect ask for. The token can read the
 * coming sessions and nothing else (backend/app/token_scope.py).
 */
export function ConnectGarminWatchModal({ onClose }: { onClose: () => void }) {
  const mint = useMintToken()
  const [address, setAddress] = useState(() => window.location.origin)
  const target = checkWatchAddress(address)
  const token = mint.data?.token

  return (
    <Modal label={t('Connect a Garmin watch')} onClose={onClose} width={480}>
      <div className="display" style={{ fontSize: 20, fontWeight: 600 }}>
        {t('Connect a Garmin watch')}
      </div>
      <div style={{ fontSize: 12.5, color: 'var(--muted)', margin: '5px 0 18px', lineHeight: 1.5 }}>
        {t(
          'The Loopback app on the watch shows your planned sessions from yesterday to a week ahead, and you open one there to train with it. It is a beta and has not been tried on a real watch yet.',
        )}
      </div>

      {token && (
        <ol className="connect-steps">
          <li>{t('Install the Loopback app on your watch.')}</li>
          <li>{t('Open the settings of that app in Garmin Connect on your phone.')}</li>
          <li>{t('Copy the server address and the watch token into them, and save.')}</li>
        </ol>
      )}

      <label className="field-label" htmlFor="watch-address">
        {t('Server address')}
      </label>
      <input
        id="watch-address"
        className="field-input"
        style={{ fontFamily: 'var(--font-mono)', fontSize: 12.5 }}
        spellCheck={false}
        autoCapitalize="off"
        autoCorrect="off"
        value={address}
        onChange={(e) => setAddress(e.target.value)}
      />
      <div className={target.problem ? 'pair-hint pair-hint-warn' : 'pair-hint'}>
        {target.problem ?? watchHint(target.url)}
      </div>

      {token ? (
        <>
          <div className="field-label" style={{ marginTop: 18 }}>
            {t('Watch token')}
          </div>
          <div className="cli-box connect-snippet" style={{ wordBreak: 'break-all', whiteSpace: 'pre-wrap' }}>
            {token}
          </div>
          <p className="connect-warn">
            {tx(
              'It is shown <b>only this once</b>. Revoke it under Devices & tokens to disconnect the watch.',
              { b: (text) => <strong style={{ color: 'var(--amber)' }}>{text}</strong> },
            )}
          </p>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, marginTop: 18 }}>
            {target.url && <CopyButton key={target.url} text={target.url} label={t('Copy address')} />}
            <CopyButton text={token} label={t('Copy token')} />
          </div>
          <button className="btn-ghost" style={{ width: '100%', marginTop: 10 }} onClick={onClose}>
            {t('Done')}
          </button>
        </>
      ) : (
        <>
          <p className="connect-note" style={{ marginTop: 16 }}>
            {t(
              'This creates a token for the watch. It can read your planned sessions and nothing else. You type it into Garmin Connect, so Garmin stores it with the settings of the app.',
            )}
          </p>
          {mint.error != null && <ErrorNote error={mint.error} />}
          <div style={{ display: 'flex', gap: 10, marginTop: 18 }}>
            <button className="btn-ghost" style={{ flex: 1 }} onClick={onClose}>
              {t('Cancel')}
            </button>
            <button
              className="btn-accent"
              style={{ flex: 1 }}
              disabled={!target.url || mint.isPending}
              // The name is stored, so it is the same in every language.
              onClick={() => mint.mutate({ name: 'Garmin watch', scope: 'watch' })}
            >
              {mint.isPending ? t('Creating…') : t('Create token')}
            </button>
          </div>
        </>
      )}
    </Modal>
  )
}
