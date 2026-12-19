import { Search } from 'lucide-react'
import type { FormEvent } from 'react'
import { searchPlaceholder } from '../../copy'

export function SearchForm({ value = '', onSearch }: { value?: string; onSearch: (query: string) => void }) {
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const query = new FormData(event.currentTarget).get('q')
    onSearch(typeof query === 'string' ? query.trim() : '')
  }

  return (
    <form className="search-form" role="search" onSubmit={submit}>
      <label className="search-box">
        <Search size={20} aria-hidden="true" />
        <span className="sr-only">Search apps</span>
        <input
          type="search" name="q" maxLength={160} defaultValue={value} placeholder={searchPlaceholder}
          autoComplete="off" enterKeyHint="search"
        />
      </label>
      <button className="button primary" type="submit">Search</button>
    </form>
  )
}
