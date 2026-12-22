import { Brain, Trash } from '@phosphor-icons/react'
import { Fragment, useMemo } from 'react'
import { fmtDayYear } from '../lib/format'
import { t } from '../lib/language'
import { type Span, parseLightMarkdown } from '../lib/lightMarkdown'
import { SectionLabel } from './ui'
import '../styles/workouts.css'

interface CoachText {
  headline: string | null
  summary: string
  created_at: string
  updated_at: string
}

function Line({ spans }: { spans: Span[] }) {
  return (
    <>
      {spans.map((s, i) =>
        s.bold ? <strong key={i}>{s.text}</strong> : s.italic ? <em key={i}>{s.text}</em> : <Fragment key={i}>{s.text}</Fragment>,
      )}
    </>
  )
}

/**
 * What the coach concluded and saved from a conversation: the analysis on a
 * workout, the review on a finished plan. The text is the coach's own and
 * stays in the language it was written in.
 */
export function CoachTextCard({ label, text, onRemove }: { label: string; text: CoachText; onRemove: () => void }) {
  const blocks = useMemo(() => parseLightMarkdown(text.summary), [text.summary])
  const replaced = text.updated_at !== text.created_at
  return (
    <div className="chart-card analysis-card">
      <div className="chart-head">
        <span className="analysis-label">
          <Brain size={15} color="var(--accent)" />
          <SectionLabel>{label}</SectionLabel>
        </span>
        <span className="mono-meta">
          {replaced
            ? t('Updated {date}', { date: fmtDayYear(text.updated_at) })
            : t('Written {date}', { date: fmtDayYear(text.created_at) })}
        </span>
      </div>
      {text.headline && <div className="analysis-headline">{text.headline}</div>}
      <div className="analysis-text">
        {blocks.map((block, i) =>
          block.kind === 'list' ? (
            <ul key={i}>
              {block.lines.map((line, j) => (
                <li key={j}>
                  <Line spans={line} />
                </li>
              ))}
            </ul>
          ) : (
            <p key={i}>
              {block.lines.map((line, j) => (
                <Fragment key={j}>
                  {j > 0 && <br />}
                  <Line spans={line} />
                </Fragment>
              ))}
            </p>
          ),
        )}
      </div>
      <div className="analysis-foot">
        <button className="analysis-remove" onClick={onRemove}>
          <Trash size={14} />
          {t('Remove')}
        </button>
      </div>
    </div>
  )
}
