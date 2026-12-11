import { useEffect, useMemo, useState, type FormEvent, type ReactNode } from 'react'
import {
  Activity,
  ArrowDownLeft,
  ArrowLeftRight,
  ArrowRight,
  ArrowUpRight,
  Check,
  ChevronDown,
  CircleHelp,
  CreditCard,
  Home,
  Layers3,
  LoaderCircle,
  LogOut,
  Plus,
  RefreshCw,
  Search,
  ShieldCheck,
  Sparkles,
  Wallet,
  X,
} from 'lucide-react'
import './FinanceDashboard.css'
import { apiRequest } from '../lib/api'
import { formatDate, formatDateTime, formatMoney } from '../lib/format'
import type { Account, Transaction, User } from '../types'

type View = 'overview' | 'accounts' | 'activity'
type Action = 'deposit' | 'transfer' | 'account'

interface FinanceDashboardProps {
  user: User
  onSignOut: () => void
}

const CURRENCIES = ['USD', 'EUR', 'GBP', 'CAD', 'AUD']

export function FinanceDashboard({ user, onSignOut }: FinanceDashboardProps) {
  const [accounts, setAccounts] = useState<Account[]>([])
  const [transactions, setTransactions] = useState<Transaction[]>([])
  const [view, setView] = useState<View>('overview')
  const [action, setAction] = useState<Action | null>(null)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [refreshKey, setRefreshKey] = useState(0)
  const [loadError, setLoadError] = useState('')
  const [actionError, setActionError] = useState('')
  const [notice, setNotice] = useState('')
  const [search, setSearch] = useState('')

  useEffect(() => {
    let active = true

    async function loadPortfolio() {
      setLoading(true)
      setLoadError('')
      try {
        const nextAccounts = await apiRequest<Account[]>(
          `/api/accounts/user/${user.id}`,
        )
        const transactionLists = await Promise.all(
          nextAccounts.map((account) =>
            apiRequest<Transaction[]>(
              `/api/transactions/account/${account.id}?limit=30`,
            ),
          ),
        )
        const uniqueTransactions = new Map(
          transactionLists
            .flat()
            .map((transaction) => [transaction.transaction_id, transaction]),
        )
        const nextTransactions = [...uniqueTransactions.values()]
          .sort(
            (left, right) =>
              new Date(right.created_at).getTime() -
              new Date(left.created_at).getTime(),
          )

        if (active) {
          setAccounts(nextAccounts)
          setTransactions(nextTransactions)
        }
      } catch (requestError) {
        if (active) {
          setLoadError(
            requestError instanceof Error
              ? requestError.message
              : 'Unable to load your accounts.',
          )
        }
      } finally {
        if (active) setLoading(false)
      }
    }

    void loadPortfolio()
    return () => {
      active = false
    }
  }, [user.id, refreshKey])

  const currencyBalances = useMemo(() => {
    const balances = new Map<string, number>()
    for (const account of accounts) {
      balances.set(
        account.currency,
        (balances.get(account.currency) ?? 0) +
          Number(account.available_balance),
      )
    }
    return [...balances.entries()].sort(([left], [right]) =>
      left.localeCompare(right),
    )
  }, [accounts])

  const filteredTransactions = useMemo(() => {
    const query = search.trim().toLowerCase()
    if (!query) return transactions
    return transactions.filter(
      (transaction) =>
        transaction.reference_reason.toLowerCase().includes(query) ||
        transaction.reference.toLowerCase().includes(query) ||
        transaction.currency.toLowerCase().includes(query),
    )
  }, [search, transactions])

  function openAction(nextAction: Action) {
    setActionError('')
    setAction(nextAction)
  }

  async function submitAction(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!action) return

    setActionError('')
    setSaving(true)
    const values = new FormData(event.currentTarget)

    try {
      if (action === 'account') {
        await apiRequest<Account>('/api/accounts', {
          method: 'POST',
          body: JSON.stringify({
            user_id: user.id,
            currency: String(values.get('currency') ?? 'USD'),
          }),
        })
        setNotice('Your new account is ready.')
      } else if (action === 'deposit') {
        const accountId = String(values.get('account_id') ?? '')
        const account = accounts.find((item) => item.id === accountId)
        const idempotencyKey = crypto.randomUUID()
        await apiRequest<Transaction>('/api/transactions/deposit', {
          method: 'POST',
          headers: { 'Idempotency-Key': idempotencyKey },
          body: JSON.stringify({
            account_id: accountId,
            amount: String(values.get('amount') ?? ''),
            currency: account?.currency ?? '',
            reference_reason: String(values.get('reference_reason') ?? ''),
          }),
        })
        setNotice('Demo funds were added to your account.')
      } else {
        const senderId = String(values.get('sender_account_id') ?? '')
        const sender = accounts.find((item) => item.id === senderId)
        const idempotencyKey = crypto.randomUUID()
        await apiRequest<Transaction>('/api/transactions/transfer', {
          method: 'POST',
          headers: { 'Idempotency-Key': idempotencyKey },
          body: JSON.stringify({
            sender_account_id: senderId,
            receiver_account_id: String(values.get('receiver_account_id') ?? ''),
            amount: String(values.get('amount') ?? ''),
            currency: sender?.currency ?? '',
            reference: crypto.randomUUID(),
            idempotency_key: idempotencyKey,
            reference_reason: String(values.get('reference_reason') ?? ''),
          }),
        })
        setNotice('Your transfer is complete.')
      }

      setAction(null)
      setRefreshKey((current) => current + 1)
    } catch (requestError) {
      setActionError(
        requestError instanceof Error
          ? requestError.message
          : 'The request could not be completed.',
      )
    } finally {
      setSaving(false)
    }
  }

  const activeTitle =
    view === 'overview'
      ? 'Overview'
      : view === 'accounts'
        ? 'Your accounts'
        : 'Activity'
  const greetingName = user.name.trim().split(/\s+/)[0] || 'there'
  const initials = user.name
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase())
    .join('')

  return (
    <div className="app-shell">
      <header className="topbar">
        <button className="brand brand-button" onClick={() => setView('overview')}>
          <span className="brand-mark"><Wallet size={19} /></span>
          <span>pocket ledger</span>
        </button>
        <nav className="main-nav" aria-label="Main navigation">
          <NavButton active={view === 'overview'} onClick={() => setView('overview')}>
            <Home size={17} /> Overview
          </NavButton>
          <NavButton active={view === 'accounts'} onClick={() => setView('accounts')}>
            <CreditCard size={17} /> Accounts
          </NavButton>
          <NavButton active={view === 'activity'} onClick={() => setView('activity')}>
            <Activity size={17} /> Activity
          </NavButton>
        </nav>
        <div className="topbar-actions">
          <span className="sandbox-pill"><ShieldCheck size={14} /> Sandbox</span>
          <div className="profile-menu">
            <span className="profile-avatar">{initials || 'PL'}</span>
            <span className="profile-name">{user.name}</span>
            <ChevronDown size={15} />
          </div>
          <button className="icon-button signout-button" onClick={onSignOut} title="Sign out">
            <LogOut size={17} />
            <span className="sr-only">Sign out</span>
          </button>
        </div>
      </header>

      <main className="dashboard-main">
        <div className="page-heading">
          <div>
            <div className="eyebrow">YOUR PERSONAL SNAPSHOT</div>
            <h1>{view === 'overview' ? `Good to see you, ${greetingName}.` : activeTitle}</h1>
            <p className="page-subtitle">
              {view === 'overview'
                ? 'A simple snapshot of your everyday finances.'
                : view === 'accounts'
                  ? 'Keep track of the accounts you have set up.'
                  : 'A clear history of what has moved.'}
            </p>
          </div>
          <button
            className="button button-outline refresh-button"
            onClick={() => setRefreshKey((current) => current + 1)}
            disabled={loading}
          >
            <RefreshCw size={16} className={loading ? 'spin' : ''} />
            Refresh
          </button>
        </div>

        {notice && (
          <div className="notice-banner" role="status">
            <Check size={17} />
            <span>{notice}</span>
            <button onClick={() => setNotice('')} aria-label="Dismiss message">
              <X size={16} />
            </button>
          </div>
        )}

        {loadError && (
          <div className="error-banner" role="alert">
            <span>{loadError}</span>
            <button onClick={() => setRefreshKey((current) => current + 1)}>
              Try again
            </button>
          </div>
        )}

        {view === 'overview' && (
          <>
            <section className="overview-hero">
              <div className="hero-copy">
                <span className="hero-kicker"><Sparkles size={15} /> YOUR FINANCES, AT A GLANCE</span>
                <h2>Make room for<br />the bigger picture.</h2>
                <p>Every account. Every move. One clear view.</p>
                <button className="hero-link" onClick={() => setView('accounts')}>
                  Explore accounts <ArrowRight size={16} />
                </button>
              </div>
              <div className="hero-art" aria-hidden="true">
                <div className="orbit orbit-one" />
                <div className="orbit orbit-two" />
                <div className="hero-card hero-card-back"><span /><span /><span /></div>
                <div className="hero-card hero-card-front">
                  <div className="mini-card-top"><span>POCKET LEDGER</span><Layers3 size={17} /></div>
                  <div className="mini-card-dots">•••• &nbsp; •••• &nbsp; ••••</div>
                  <div className="mini-card-bottom"><span>YOUR MONEY</span><span>•• 28</span></div>
                </div>
              </div>
            </section>

            <section className="summary-section">
              <div className="section-heading">
                <div>
                  <span className="eyebrow">YOUR SNAPSHOT</span>
                  <h2>Balances by currency</h2>
                </div>
                <span className="data-note">Available balance · holds excluded</span>
              </div>
              <div className="summary-grid">
                {loading && accounts.length === 0 ? (
                  <div className="loading-card"><LoaderCircle className="spin" /> Loading your accounts…</div>
                ) : currencyBalances.length ? (
                  currencyBalances.map(([currency, amount], index) => (
                    <article className={`balance-card balance-card-${index % 3}`} key={currency}>
                      <div className="balance-card-top">
                        <span className="currency-badge">{currency.slice(0, 2)}</span>
                        <span className="currency-code">{currency}</span>
                        <ArrowUpRight size={16} />
                      </div>
                      <strong>{formatMoney(amount, currency)}</strong>
                      <span className="balance-caption">
                        Across {accounts.filter((account) => account.currency === currency).length}{' '}
                        {accounts.filter((account) => account.currency === currency).length === 1
                          ? 'account'
                          : 'accounts'}
                      </span>
                    </article>
                  ))
                ) : (
                  <div className="empty-card empty-balance">
                    <span className="empty-icon"><Wallet size={20} /></span>
                    <div><strong>Your first account starts here</strong><span>Open an account to see a live balance.</span></div>
                    <button className="button button-primary" onClick={() => openAction('account')}>
                      <Plus size={16} /> Open account
                    </button>
                  </div>
                )}
              </div>
            </section>

            <section className="quick-actions">
              <div>
                <span className="eyebrow">MAKE A MOVE</span>
                <h2>What would you like to do?</h2>
              </div>
              <div className="action-grid">
                <ActionCard
                  icon={<ArrowDownLeft size={19} />}
                  title="Add demo funds"
                  description="Top up a sandbox account"
                  onClick={() => openAction('deposit')}
                />
                <ActionCard
                  icon={<ArrowLeftRight size={19} />}
                  title="Move money"
                  description="Transfer between accounts"
                  onClick={() => openAction('transfer')}
                />
                <ActionCard
                  icon={<Plus size={19} />}
                  title="Open an account"
                  description="Add another currency"
                  onClick={() => openAction('account')}
                />
              </div>
            </section>

            <section className="activity-section">
              <div className="section-heading">
                <div>
                  <span className="eyebrow">LATEST MOVES</span>
                  <h2>Recent activity</h2>
                </div>
                <button className="text-button" onClick={() => setView('activity')}>
                  View all <ArrowRight size={15} />
                </button>
              </div>
              <TransactionList
                transactions={transactions.slice(0, 5)}
                accounts={accounts}
                loading={loading}
              />
            </section>
          </>
        )}

        {view === 'accounts' && (
          <section className="content-card accounts-view">
            <div className="section-heading">
              <div>
                <span className="eyebrow">YOUR MONEY, ORGANIZED</span>
                <h2>{accounts.length} {accounts.length === 1 ? 'account' : 'accounts'}</h2>
              </div>
              <button className="button button-primary" onClick={() => openAction('account')}>
                <Plus size={17} /> Open account
              </button>
            </div>
            {loading && accounts.length === 0 ? (
              <div className="empty-state"><LoaderCircle className="spin" /> Loading accounts…</div>
            ) : accounts.length ? (
              <div className="account-list">
                {accounts.map((account, index) => (
                  <article className="account-row" key={account.id}>
                    <span className={`account-symbol account-symbol-${index % 4}`}><CreditCard size={19} /></span>
                    <div className="account-details">
                      <strong>{account.currency} everyday account</strong>
                      <span>Created {formatDate(account.created_at)} · {account.status}</span>
                    </div>
                    <div className="account-amounts">
                      <strong>{formatMoney(account.balance, account.currency)}</strong>
                      <span>{formatMoney(account.available_balance, account.currency)} available</span>
                    </div>
                    <button
                      className="button button-small button-soft"
                      onClick={() => openAction('deposit')}
                      disabled={account.status !== 'active'}
                    >
                      Add funds
                    </button>
                  </article>
                ))}
              </div>
            ) : (
              <div className="empty-state">
                <span className="empty-icon"><Wallet size={22} /></span>
                <strong>No accounts yet</strong>
                <p>Create a sandbox account to start exploring.</p>
                <button className="button button-primary" onClick={() => openAction('account')}>
                  <Plus size={16} /> Open your first account
                </button>
              </div>
            )}
          </section>
        )}

        {view === 'activity' && (
          <section className="content-card activity-view">
            <div className="section-heading">
              <div>
                <span className="eyebrow">YOUR LEDGER</span>
                <h2>All activity</h2>
              </div>
              <label className="search-field">
                <Search size={16} />
                <input
                  type="search"
                  placeholder="Search activity"
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                />
              </label>
            </div>
            <TransactionList
              transactions={filteredTransactions}
              accounts={accounts}
              loading={loading}
              showAccount
            />
          </section>
        )}

        <footer className="dashboard-footer">
          <span><ShieldCheck size={14} /> This is a demo environment. No real money is held or transferred.</span>
          <button onClick={onSignOut}><LogOut size={14} /> Sign out</button>
        </footer>
      </main>

      {action && (
        <ActionDialog
          action={action}
          accounts={accounts.filter((account) => account.status === 'active')}
          saving={saving}
          error={actionError}
          onClose={() => {
            if (!saving) {
              setAction(null)
              setActionError('')
            }
          }}
          onSubmit={submitAction}
        />
      )}
    </div>
  )
}

function NavButton({
  active,
  children,
  onClick,
}: {
  active: boolean
  children: ReactNode
  onClick: () => void
}) {
  return (
    <button
      type="button"
      className={`nav-button${active ? ' active' : ''}`}
      aria-current={active ? 'page' : undefined}
      onClick={onClick}
    >
      {children}
    </button>
  )
}

function ActionCard({
  icon,
  title,
  description,
  onClick,
}: {
  icon: ReactNode
  title: string
  description: string
  onClick: () => void
}) {
  return (
    <button className="action-card" onClick={onClick}>
      <span className="action-icon">{icon}</span>
      <span className="action-card-copy"><strong>{title}</strong><span>{description}</span></span>
      <ArrowRight className="action-arrow" size={16} />
    </button>
  )
}

function TransactionList({
  transactions,
  accounts,
  loading,
  showAccount = false,
}: {
  transactions: Transaction[]
  accounts: Account[]
  loading: boolean
  showAccount?: boolean
}) {
  if (loading && transactions.length === 0) {
    return <div className="empty-state"><LoaderCircle className="spin" /> Loading activity…</div>
  }
  if (transactions.length === 0) {
    return (
      <div className="empty-state compact-empty">
        <span className="empty-icon"><Activity size={20} /></span>
        <strong>No activity yet</strong>
        <p>When you add demo funds or make a transfer, it will appear here.</p>
      </div>
    )
  }

  return (
    <div className="transaction-list">
      {transactions.map((transaction) => {
        const credit = transaction.type.toLowerCase() === 'credit'
        const account = accounts.find((item) => item.id === transaction.account_id)
        return (
          <article className="transaction-row" key={transaction.transaction_id}>
            <span className={`transaction-icon${credit ? ' incoming' : ''}`}>
              {credit ? <ArrowDownLeft size={18} /> : <ArrowUpRight size={18} />}
            </span>
            <div className="transaction-description">
              <strong>{transaction.reference_reason || (credit ? 'Funds added' : 'Transfer')}</strong>
              <span>
                {showAccount && account ? `${account.currency} account · ` : ''}
                {formatDateTime(transaction.created_at)}
              </span>
            </div>
            <span className={`transaction-status status-${transaction.status.toLowerCase()}`}>
              {transaction.status}
            </span>
            <strong className={`transaction-amount${credit ? ' positive' : ''}`}>
              {credit ? '+' : '−'}{formatMoney(transaction.amount, transaction.currency)}
            </strong>
          </article>
        )
      })}
    </div>
  )
}

function ActionDialog({
  action,
  accounts,
  saving,
  error,
  onClose,
  onSubmit,
}: {
  action: Action
  accounts: Account[]
  saving: boolean
  error: string
  onClose: () => void
  onSubmit: (event: FormEvent<HTMLFormElement>) => void
}) {
  const title =
    action === 'account'
      ? 'Open a new account'
      : action === 'deposit'
        ? 'Add demo funds'
        : 'Move money'
  const description =
    action === 'account'
      ? 'Choose the currency for your new sandbox account.'
      : action === 'deposit'
        ? 'Add simulated funds to one of your accounts.'
        : 'Transfer demo funds between accounts in the same currency.'
  const [selectedAccountId, setSelectedAccountId] = useState(accounts[0]?.id ?? '')
  const defaultAccount =
    accounts.find((account) => account.id === selectedAccountId) ?? accounts[0]
  const matchingReceivers = accounts.filter(
    (account) => account.currency === defaultAccount?.currency && account.id !== defaultAccount?.id,
  )

  return (
    <div className="modal-backdrop" onMouseDown={(event) => {
      if (event.target === event.currentTarget) onClose()
    }}>
      <section
        className="action-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="dialog-title"
      >
        <div className="dialog-heading">
          <span className="dialog-icon">
            {action === 'account' ? <CreditCard size={20} /> : action === 'deposit' ? <ArrowDownLeft size={20} /> : <ArrowLeftRight size={20} />}
          </span>
          <button className="icon-button dialog-close" onClick={onClose} aria-label="Close dialog">
            <X size={18} />
          </button>
          <h2 id="dialog-title">{title}</h2>
          <p>{description}</p>
        </div>

        {action === 'transfer' && matchingReceivers.length === 0 && (
          <div className="form-error" role="alert">
            You need two active accounts in the same currency to make a transfer.
          </div>
        )}
        {action === 'deposit' && accounts.length === 0 && (
          <div className="form-error" role="alert">
            Open an active account before adding demo funds.
          </div>
        )}

        <form className="dialog-form" onSubmit={onSubmit}>
          {action === 'account' ? (
            <label>
              Currency
              <select name="currency" defaultValue="USD">
                {CURRENCIES.map((currency) => <option key={currency}>{currency}</option>)}
              </select>
            </label>
          ) : action === 'deposit' ? (
            <>
              <label>
                Deposit to
                <select
                  name="account_id"
                  value={defaultAccount?.id ?? ''}
                  onChange={(event) => setSelectedAccountId(event.currentTarget.value)}
                  required
                  disabled={accounts.length === 0}
                >
                  {accounts.map((account) => (
                    <option key={account.id} value={account.id}>
                      {account.currency} account · {formatMoney(account.available_balance, account.currency)}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Amount
                <div className="amount-input">
                  <span>{defaultAccount?.currency ?? '$'}</span>
                  <input name="amount" type="number" min="0.01" step="0.01" placeholder="0.00" required />
                </div>
              </label>
              <label>
                Note
                <input name="reference_reason" maxLength={100} placeholder="e.g. Monthly savings" required />
              </label>
            </>
          ) : (
            <>
              <label>
                From
                <select
                  name="sender_account_id"
                  value={defaultAccount?.id ?? ''}
                  onChange={(event) => setSelectedAccountId(event.currentTarget.value)}
                  required
                  disabled={accounts.length < 2}
                >
                  {accounts.map((account) => (
                    <option key={account.id} value={account.id}>
                      {account.currency} account · {formatMoney(account.available_balance, account.currency)}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                To
                <select name="receiver_account_id" required disabled={matchingReceivers.length === 0}>
                  {matchingReceivers.map((account) => (
                    <option key={account.id} value={account.id}>
                      {account.currency} account · {formatMoney(account.available_balance, account.currency)}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Amount
                <div className="amount-input">
                  <span>{defaultAccount?.currency ?? '$'}</span>
                  <input name="amount" type="number" min="0.01" step="0.01" placeholder="0.00" required />
                </div>
              </label>
              <label>
                Note
                <input name="reference_reason" maxLength={100} placeholder="e.g. Savings transfer" required />
              </label>
            </>
          )}

          {error && <p className="form-error" role="alert">{error}</p>}
          <div className="dialog-actions">
            <button className="button button-outline" type="button" onClick={onClose} disabled={saving}>
              Cancel
            </button>
            <button
              className="button button-primary"
              type="submit"
              disabled={
                saving ||
                (action === 'deposit' && accounts.length === 0) ||
                (action === 'transfer' && matchingReceivers.length === 0)
              }
            >
              {saving ? <LoaderCircle size={16} className="spin" /> : <Check size={16} />}
              {saving ? 'Working…' : action === 'account' ? 'Create account' : action === 'deposit' ? 'Add funds' : 'Transfer'}
            </button>
          </div>
        </form>

        <p className="dialog-disclaimer"><CircleHelp size={14} /> Demo actions only — no real money moves.</p>
      </section>
    </div>
  )
}
