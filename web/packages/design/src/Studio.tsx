import type { ElementType, ReactNode } from 'react'

import { Icon, type IconName } from './Icon'

export interface CardProps {
  title?: string
  /** Buttons beside the title. */
  actions?: ReactNode
  children: ReactNode
}

export function Card({ title, actions, children }: CardProps) {
  return (
    <section className="ws-card">
      {(title ?? actions) && (
        <header className="ws-card-head">
          {title && <h2>{title}</h2>}
          {actions}
        </header>
      )}
      {children}
    </section>
  )
}

export interface BadgeProps {
  kind?: 'neutral' | 'success' | 'warning' | 'error'
  /** Tells states apart without colour. A dot if there is none. */
  icon?: IconName
  children: ReactNode
}

/** The state of something in one or two words. */
export function Badge({ kind = 'neutral', icon, children }: BadgeProps) {
  return (
    <span className="ws-badge" data-kind={kind} data-icon={icon !== undefined}>
      {icon && <Icon name={icon} />}
      {children}
    </span>
  )
}

export interface NavigationProps {
  label: string
  items: readonly { href: string; label: string; current: boolean; icon?: IconName }[]
  /** What a link is made of, for apps that change pages without loading them again. */
  link?: ElementType<{ href: string; children: ReactNode; 'aria-current'?: 'page' | undefined }>
}

/** The pages of a project. Scrolls sideways where there is no room. */
export function Navigation({ label, items, link: Link = 'a' }: NavigationProps) {
  return (
    <nav className="ws-navigation" aria-label={label}>
      <ul>
        {items.map((item) => (
          <li key={item.href}>
            <Link href={item.href} aria-current={item.current ? 'page' : undefined}>
              {item.icon && <Icon name={item.icon} />}
              {item.label}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  )
}

/** Holds a table with its usual rows and cells. Wide ones scroll by themselves. */
export function Table({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="ws-table" role="region" aria-label={label}>
      <table>{children}</table>
    </div>
  )
}

export interface SortHeadProps {
  children: ReactNode
  /** Null when the table is sorted by another column. */
  sorted: 'ascending' | 'descending' | null
  onSort: () => void
}

export function SortHead({ children, sorted, onSort }: SortHeadProps) {
  return (
    <th scope="col" aria-sort={sorted ?? 'none'}>
      <button type="button" className="ws-sort" onClick={onSort}>
        {children}
        <Icon name="arrowDown" />
      </button>
    </th>
  )
}

export interface EmptyProps {
  title: string
  icon?: IconName
  children: ReactNode
  /** The button for the first step. */
  action?: ReactNode
}

/** Where a list will be: says what belongs here and how to start. */
export function Empty({ title, icon, children, action }: EmptyProps) {
  return (
    <div className="ws-empty">
      {icon && <Icon name={icon} />}
      <h3>{title}</h3>
      <p>{children}</p>
      {action}
    </div>
  )
}
