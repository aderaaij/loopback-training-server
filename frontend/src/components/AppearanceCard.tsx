/**
 * The dashboard's colours in Settings, as the phone app offers them: light and
 * dark, and a theme shown as the two halves of a small screen. The choice
 * shows at once, on this page too.
 */
import { MODES, type Mode, THEMES, type Theme, setAppearance, useAppearance } from '../lib/appearance'
import { t } from '../lib/language'
import { PreferenceToggle } from './PreferenceToggle'

/** Loopback and Volt are names, and the same in every language. */
function themeName(theme: Theme): string {
  switch (theme) {
    case 'loopback':
      return 'Loopback'
    case 'wildRose':
      return t('Wild Rose')
    case 'sea':
      return t('Sea')
    case 'dusk':
      return t('Dusk')
    case 'volt':
      return 'Volt'
    case 'ink':
      return t('Ink')
  }
}

/** Half a small screen: a title, a card with the week's bar in it, and a button. */
function Sample({ theme, mode }: { theme: Theme; mode: 'light' | 'dark' }) {
  return (
    <span className="theme-sample" data-theme={theme} data-mode={mode}>
      <i style={{ width: 34, background: 'var(--text)' }} />
      <span className="ts-card">
        <i style={{ width: 18, background: 'var(--accent)' }} />
        <i style={{ width: 28, background: 'var(--muted)' }} />
        <span className="ts-week">
          {['green', 'green', 'accent', 'blue', 'track'].map((name, day) => (
            <i key={day} style={{ flex: 1, background: `var(--${name})` }} />
          ))}
        </span>
      </span>
      <span className="ts-button">
        <i style={{ width: 20, background: 'var(--accent-text-on)' }} />
      </span>
    </span>
  )
}

export function AppearanceCard() {
  const { theme, mode } = useAppearance()
  const modeLabels: Record<Mode, string> = { system: t('System'), light: t('Light'), dark: t('Dark') }

  return (
    <div className="profile-card">
      <div style={{ flex: 1, minWidth: 160 }}>
        <div className="display" style={{ fontSize: 16, fontWeight: 600 }}>
          {t('Light and dark')}
        </div>
        <div className="mono-meta" style={{ marginTop: 3 }}>
          {t('kept in this browser · the phone app has its own')}
        </div>
      </div>
      <PreferenceToggle
        label={t('Light and dark')}
        values={MODES}
        labels={modeLabels}
        value={mode}
        onChange={(next) => setAppearance({ mode: next })}
      />
      {/* Radio buttons underneath, so the arrow keys and a screen reader treat it as one choice. */}
      <fieldset className="theme-choices">
        <legend className="display">{t('Theme')}</legend>
        {THEMES.map((one) => (
          <label key={one} className="theme-choice">
            <input
              type="radio"
              name="theme"
              value={one}
              checked={theme === one}
              onChange={() => setAppearance({ theme: one })}
            />
            <span className="theme-samples" aria-hidden="true">
              <Sample theme={one} mode="light" />
              <Sample theme={one} mode="dark" />
            </span>
            <span className="theme-name">{themeName(one)}</span>
          </label>
        ))}
      </fieldset>
    </div>
  )
}
