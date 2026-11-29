import { Check, Copy } from '@phosphor-icons/react'
import { useState } from 'react'

// The clipboard API only exists on secure origins, and a tailnet install is
// often plain http, so fall back to the legacy copy command and report
// honestly whether anything landed on the clipboard.
async function copyText(text: string): Promise<boolean> {
  try {
    if (navigator.clipboard) {
      await navigator.clipboard.writeText(text)
      return true
    }
  } catch {
    // fall through to the legacy path
  }
  const ta = document.createElement('textarea')
  ta.value = text
  ta.style.position = 'fixed'
  ta.style.opacity = '0'
  document.body.appendChild(ta)
  ta.select()
  let ok = false
  try {
    ok = document.execCommand('copy')
  } catch {
    ok = false
  }
  ta.remove()
  return ok
}

export function CopyButton({ text, label }: { text: string; label: string }) {
  const [state, setState] = useState<'idle' | 'copied' | 'failed'>('idle')
  return (
    <button
      className="btn-accent"
      style={{ flex: 1 }}
      onClick={() => void copyText(text).then((ok) => setState(ok ? 'copied' : 'failed'))}
    >
      {state === 'copied' ? <Check size={15} weight="bold" /> : <Copy size={15} />}
      {state === 'copied' ? 'Copied' : state === 'failed' ? 'Select the text to copy' : label}
    </button>
  )
}
