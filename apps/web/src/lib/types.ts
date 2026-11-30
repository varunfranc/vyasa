// Shapes from the backend contract (FastAPI, /v1/*). Keep in sync with
// backend/ OpenAPI at http://localhost:8000/openapi.json.

export type Language = 'hinglish' | 'hindi' | 'en'

export type Status = { llm: boolean; stt: boolean; tts: boolean; whatsapp: boolean; livekit: boolean }

export type AuthStart = { code: string; poll_secret: string; wa_link: string; expires_at: string }

export type AuthPoll = {
  status: 'pending' | 'verified' | 'expired'
  token?: string
  phone_masked?: string
  vyas_ji_number?: string
  needs_onboarding?: boolean
}

export type Onboarding = {
  name: string
  city?: string
  household?: string
  morning?: string
  on_mind?: string
  comfort?: string
  call_time?: string // asked after the first call now (DailyTimePicker), not in onboarding
  wants_panchang: boolean
  language?: Language
}

export type Me = {
  id: string
  phone_masked: string
  display_name: string
  language: Language
  city?: string | null
  call_time: string | null // null until chosen after the first call
  days: boolean[] // Ravivaar first
  call_channel: string
  include_tithi: boolean
  include_rahu_kaal: boolean
  include_reminders: boolean
  include_food: boolean
  include_faith: boolean // devotional lines and faith questions in calls; off unless chosen
  onboarded: boolean
  next_call_at: string | null
  day_number: number
  trial_days: number
}

export type Settings = Partial<
  Pick<Me, 'call_time' | 'days' | 'language' | 'include_tithi' | 'include_rahu_kaal' | 'include_reminders' | 'include_food' | 'include_faith' | 'city'>
> & { lat?: number; lon?: number }

export type TodayItem = { kind: 'tithi' | 'rahu_kaal' | 'reminder'; label: string; value?: string }

export type Home = {
  greeting: string
  day_number: number
  trial_days: number
  next_call_label: string
  next_call_at: string | null
  today: TodayItem[]
  notice?: string | null
  festival_nudge?: string | null
  live_call_id?: string | null
}

export type Memories = { groups: { category: string; title: string; items: { id: string; text: string }[] }[] }

export type CallJoin = { call_id: string; livekit_url: string; token: string; room: string }

export type CallSummary = {
  id: string
  kind: string
  status: string
  scheduled_for: string | null
  duration_s: number | null
  day_number: number
  thought: string | null
  evening_prompt: string | null
  reminders: { text: string; remind_at: string }[]
  next_call_label: string
}

export type Stage = 'saans' | 'vichaar' | 'baatcheet' | 'aaj' | 'shaam' | 'closing'

export type BlessingCreated = { slug: string; text: string; audio_url: string; audio_seconds: number; share_url: string }

export type PublicBlessing = {
  sender_name: string
  recipient_name: string
  occasion: string | null
  text: string
  language: Language
  audio_url: string | null
  audio_seconds: number
  trial_days: number
}

export type GiftInput = {
  relation: 'Mummy' | 'Papa' | 'Dadi / Nani' | 'Dadaji / Nanaji'
  recipient_name: string
  recipient_phone: string
  giver_name: string
  giver_relation_word?: 'bete' | 'beti'
  consent: true
}
