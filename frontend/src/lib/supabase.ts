import { createClient, type SupabaseClient } from '@supabase/supabase-js'

const supabaseUrl = import.meta.env.VITE_SUPABASE_URL as string | undefined
const publishableKey = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY as string | undefined

let client: SupabaseClient | null = null

export function getSupabaseClient(): SupabaseClient | null {
  if (!supabaseUrl || !publishableKey) return null
  if (!client) client = createClient(supabaseUrl, publishableKey)
  return client
}

export function hasSupabaseConfig(): boolean {
  return Boolean(supabaseUrl && publishableKey)
}
