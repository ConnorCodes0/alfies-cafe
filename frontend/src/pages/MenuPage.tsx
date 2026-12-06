import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { errorMessage, isAbortError } from '../api/client'
import { getMenu, getPopular } from '../api/menu'
import type { CategoryOut, ItemSummary, MenuOut } from '../api/types'
import { Banner } from '../components/Banner'
import { ItemCard } from '../components/ItemCard'
import { SkeletonCard } from '../components/Spinner'
import { useDebouncedValue, useDocumentTitle } from '../lib/hooks'

export const SEARCH_DEBOUNCE_MS = 300

interface CategoryChip {
  code: string
  label: string
}

/** Empty categories are hidden (ui-design §5.2). */
function chipsFrom(categories: CategoryOut[]): CategoryChip[] {
  return categories
    .filter((category) => category.items.length > 0)
    .map(({ code, label }) => ({ code, label }))
}

/**
 * `/menu` (FR3, FR6-FR9, UC-1, UC-4, UC-5): browse by category, search and popular items.
 * `q` and `category` live in the URL so Back and reload restore the view.
 */
export function MenuPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const q = searchParams.get('q') ?? ''
  const category = searchParams.get('category') ?? ''
  const [searchText, setSearchText] = useState(q)
  const debouncedSearch = useDebouncedValue(searchText, SEARCH_DEBOUNCE_MS)

  const [reloadKey, setReloadKey] = useState(0)
  const requestKey = `${q}\u0000${category}\u0000${reloadKey}`
  // The answer for one request; anything older is treated as still loading.
  const [result, setResult] = useState<{ key: string; menu?: MenuOut; error?: string } | null>(
    null,
  )
  const current = result?.key === requestKey ? result : null
  const menu = current?.menu ?? null
  const error = current?.error ?? null
  const [syncedQ, setSyncedQ] = useState(q)
  const [chips, setChips] = useState<CategoryChip[] | null>(null)
  const [popular, setPopular] = useState<ItemSummary[]>([])
  useDocumentTitle('Menu')

  const filtered = q !== '' || category !== ''

  // The search box drives `?q=` once typing pauses.
  useEffect(() => {
    const trimmed = debouncedSearch.trim()
    if (trimmed === q) return
    setSearchParams(
      (previous) => {
        const next = new URLSearchParams(previous)
        if (trimmed) next.set('q', trimmed)
        else next.delete('q')
        return next
      },
      { replace: true },
    )
    // Only react to the debounced text; `q` changes are handled below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debouncedSearch])

  // Keep the box in step with the URL (Back/forward, "Clear search"): adjusted while
  // rendering, as React recommends, rather than in an effect.
  if (syncedQ !== q) {
    setSyncedQ(q)
    if (searchText.trim() !== q) setSearchText(q)
  }

  useEffect(() => {
    const controller = new AbortController()
    getMenu({ q, category }, controller.signal)
      .then((next) => {
        setResult({ key: requestKey, menu: next })
        if (!q && !category) setChips(chipsFrom(next.categories))
      })
      .catch((caught: unknown) => {
        if (!isAbortError(caught)) setResult({ key: requestKey, error: errorMessage(caught) })
      })
    return () => controller.abort()
  }, [q, category, requestKey])

  // Chips need the full category list even when the first view is filtered.
  useEffect(() => {
    if (chips !== null || !filtered) return
    const controller = new AbortController()
    getMenu({}, controller.signal)
      .then((result) => setChips(chipsFrom(result.categories)))
      .catch(() => undefined)
    return () => controller.abort()
  }, [chips, filtered])

  // FR9 is a "could": hide the section if it is empty or fails.
  useEffect(() => {
    const controller = new AbortController()
    getPopular(5, controller.signal)
      .then((result) => setPopular(result.items))
      .catch(() => setPopular([]))
    return () => controller.abort()
  }, [])

  const chooseCategory = (code: string) => {
    setSearchParams(
      (previous) => {
        const next = new URLSearchParams(previous)
        if (code) next.set('category', code)
        else next.delete('category')
        return next
      },
      { replace: false },
    )
  }

  const clearFilters = () => {
    setSearchText('')
    setSearchParams(new URLSearchParams(), { replace: false })
  }

  const visibleCategories = menu ? menu.categories.filter((c) => c.items.length > 0) : []

  return (
    <div className="page">
      <h1>{menu?.menu_name ?? 'Menu'}</h1>

      <form className="search" role="search" onSubmit={(event) => event.preventDefault()}>
        <label htmlFor="menu-search">Search the menu</label>
        <input
          id="menu-search"
          className="input"
          type="search"
          value={searchText}
          onChange={(event) => setSearchText(event.target.value)}
          placeholder="e.g. latte, vegan"
          autoComplete="off"
          maxLength={100}
        />
      </form>

      {chips && chips.length > 0 && (
        <nav aria-label="Menu categories">
          <ul className="chips">
            <li>
              <button
                type="button"
                className="chip"
                aria-pressed={category === ''}
                onClick={() => chooseCategory('')}
              >
                All
              </button>
            </li>
            {chips.map((chip) => (
              <li key={chip.code}>
                <button
                  type="button"
                  className="chip"
                  aria-pressed={category === chip.code}
                  onClick={() => chooseCategory(chip.code)}
                >
                  {chip.label}
                </button>
              </li>
            ))}
          </ul>
        </nav>
      )}

      {!filtered && popular.length > 0 && (
        <section aria-labelledby="popular-heading">
          <h2 id="popular-heading">Popular right now</h2>
          <ul className="popular-list">
            {popular.map((item) => (
              <li key={item.item_id}>
                <ItemCard item={item} variant="mini" />
              </li>
            ))}
          </ul>
        </section>
      )}

      {error ? (
        <Banner
          variant="error"
          title={error}
          action={
            <button type="button" className="button" onClick={() => setReloadKey((k) => k + 1)}>
              Retry
            </button>
          }
        />
      ) : !menu ? (
        <div aria-busy="true" aria-label="Loading the menu" className="item-grid">
          {[0, 1, 2, 3].map((index) => (
            <SkeletonCard key={index} />
          ))}
        </div>
      ) : menu.result_count === 0 ? (
        <div className="empty-state" role="status">
          <span className="empty-state__icon" aria-hidden="true">
            🔍
          </span>
          <p>{menu.message ?? 'No items match your search.'}</p>
          <button type="button" className="button button--secondary" onClick={clearFilters}>
            Clear search
          </button>
        </div>
      ) : (
        <>
          {filtered && (
            <p className="visually-hidden" role="status">
              {menu.result_count} {menu.result_count === 1 ? 'item' : 'items'} found
            </p>
          )}
          {visibleCategories.map((group) => (
            <section key={group.code} aria-labelledby={`category-${group.code}`}>
              <h2 id={`category-${group.code}`}>{group.label}</h2>
              <ul className="item-grid">
                {group.items.map((item) => (
                  <li key={item.item_id}>
                    <ItemCard item={item} />
                  </li>
                ))}
              </ul>
            </section>
          ))}
        </>
      )}
    </div>
  )
}
