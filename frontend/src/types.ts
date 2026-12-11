export interface User {
  id: string
  name: string
  email: string
  created_at: string
  is_active: boolean
}

export interface AccessToken {
  access_token: string
  token_type: string
}

export interface Account {
  id: string
  user_id: string
  currency: string
  balance: string
  available_balance: string
  status: string
  created_at: string
}

export interface Transaction {
  transaction_id: string
  account_id: string
  amount: string
  type: string
  status: string
  currency: string
  reference: string
  reference_reason: string
  created_at: string
}
