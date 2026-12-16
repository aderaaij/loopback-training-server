import { Check, Copy } from '@phosphor-icons/react'
import { useState } from 'react'
import { copyText } from '../lib/clipboard'
import { t } from '../lib/language'

export function CopyButton({ text, label }: { text: string; label: string }) {
  const [state, setState] = useState<'idle' | 'copied' | 'failed'>('idle')
  return (
    <button
      className="btn-accent"
      style={{ flex: 1 }}
      onClick={() => void copyText(text).then((ok) => setState(ok ? 'copied' : 'failed'))}
    >
      {state === 'copied' ? <Check size={15} weight="bold" /> : <Copy size={15} />}
      {state === 'copied' ? t('Copied') : state === 'failed' ? t('Select the text to copy') : label}
    </button>
  )
}
