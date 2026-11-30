// Demo data used when the backend is offline or no keys are set, so the app
// always boots and every screen can be shown (Build for Bharat: no keys needed).
import type { CallSummary, Home, Me, Memories, PublicBlessing, Status } from './types'

export const demoStatus: Status = { llm: false, stt: false, tts: false, whatsapp: false, livekit: false }

export const demoMe: Me = {
  id: 'demo',
  phone_masked: '+91 98390 12xxx',
  display_name: 'Sunita ji',
  language: 'hinglish',
  city: 'Lucknow',
  call_time: '06:30',
  days: [true, true, true, true, true, true, true],
  call_channel: 'app',
  include_tithi: true,
  include_rahu_kaal: true,
  include_reminders: true,
  include_food: false,
  include_faith: false,
  onboarded: true,
  next_call_at: null,
  day_number: 4,
  trial_days: 21,
}

export const demoHome: Home = {
  greeting: 'Suprabhat, Sunita ji',
  day_number: 4,
  trial_days: 21,
  next_call_label: 'Kal subah 6:30 par milte hain',
  next_call_at: null,
  today: [
    { kind: 'tithi', label: 'Ekadashi', value: 'tithi' },
    { kind: 'rahu_kaal', label: 'Rahu kaal', value: '10:30 – 12:00' },
    { kind: 'reminder', label: 'Riya ko lena', value: '4:00' },
  ],
  notice: 'Aapne teen din rahu kaal poochha. Ab se roz bataunga.',
  festival_nudge: 'Diwali par aashirvaad bhejiye',
}

export const demoMemories: Memories = {
  groups: [
    { category: 'family', title: 'Parivar', items: [{ id: 'm1', text: 'Beti Riya, roz 4 baje tuition' }, { id: 'm2', text: 'Beta Amit, Bengaluru mein' }] },
    { category: 'health', title: 'Sehat', items: [{ id: 'm3', text: 'BP ke liye doctor se milna' }, { id: 'm4', text: 'Shaam ko bees minute sair' }] },
    { category: 'likes', title: 'Pasand', items: [{ id: 'm5', text: 'Adrak wali chai, kam cheeni' }, { id: 'm6', text: 'Lata ji ke purane geet' }] },
  ],
}

export const demoCall: CallSummary = {
  id: 'demo-call',
  kind: 'morning',
  status: 'completed',
  scheduled_for: null,
  duration_s: 284,
  day_number: 4,
  thought: 'Purani aadatein ghar ki neev hoti hain. Unhe sambhal kar rakhiye.',
  evening_prompt: 'Maa ke haath ka kaunsa khaana sabse zyada yaad aata hai?',
  reminders: [{ text: 'Riya ko tuition se lena', remind_at: '15:30' }],
  next_call_label: 'Kal subah 6:30 par milte hain',
}

export const demoBlessing: PublicBlessing = {
  sender_name: 'Sharma ji',
  recipient_name: 'Sunita ji',
  occasion: null,
  text: 'Sunita ji, aapka har din sukoon se shuru ho. Ghar mein hansi bani rahe, aur aapki chai hamesha garam mile.',
  language: 'hinglish',
  audio_url: null,
  audio_seconds: 24,
  trial_days: 21,
}

// The scripted demo call: what Vyasa Ji says at each stage when no live voice is available.
export const demoScript: { stage: 'saans' | 'vichaar' | 'baatcheet' | 'aaj' | 'shaam' | 'closing'; vyas: string; user?: string; chips?: string[] }[] = [
  { stage: 'saans', vyas: 'Suprabhat Sunita ji. Aaiye, teen lambi saans lete hain. Andar… aur dheere se bahar.' },
  { stage: 'vichaar', vyas: 'Purani aadatein ghar ki neev hoti hain. Aapki koi aadat jo barson se chali aa rahi hai?' },
  {
    stage: 'baatcheet',
    user: 'Roz subah tulsi ko paani deti hoon, saasu maa bhi deti thin. Aaj chaar baje Riya ko tuition se lena hai.',
    vyas: 'Kitni sundar aadat hai. Riya ko chaar baje lena hai, main saadhe teen baje yaad dila dunga.',
    chips: ['Yaad rahega: tulsi ki aadat', 'Yaad dilaunga: 3:30'],
  },
  { stage: 'aaj', vyas: 'Aaj ekadashi hai. Rahu kaal saadhe das se baarah baje tak. Aur chaar baje Riya.', chips: ['Tithi', 'Rahu kaal', 'Riya, 4 baje'] },
  { stage: 'shaam', vyas: 'Aaj shaam sochiyega: maa ke haath ka kaunsa khaana sabse zyada yaad aata hai?' },
  { stage: 'closing', vyas: 'Aaj ke liye bas itna. Dhyan rakhiyega. Dhanyavaad.' },
]
