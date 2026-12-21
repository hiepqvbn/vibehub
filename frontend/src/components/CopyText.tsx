import { Check, Copy } from 'lucide-react'
import { useState } from 'react'

export function CopyText({ label, value, primary = false }: { label: string; value: string; primary?: boolean }) {
  const [copyState, setCopyState] = useState<{ value: string; result: 'copied' | 'manual' }>()
  const result = copyState?.value === value ? copyState.result : undefined

  async function copy() {
    try {
      await navigator.clipboard.writeText(value)
      setCopyState({ value, result: 'copied' })
    } catch {
      setCopyState({ value, result: 'manual' })
    }
  }

  return (
    <div className="form-stack">
      <button type="button" className={`button ${primary ? 'primary' : 'secondary'} compact`} onClick={() => void copy()}>
        {result === 'copied' ? <Check size={16} aria-hidden="true" /> : <Copy size={16} aria-hidden="true" />}{label}
      </button>
      {result === 'copied' && <span role="status" className="connection-hint">Copied to clipboard.</span>}
      {result === 'manual' && <label className="field"><span>Select and copy the text</span>
        <textarea readOnly rows={6} value={value} ref={element => { element?.focus(); element?.select() }} />
      </label>}
    </div>
  )
}
