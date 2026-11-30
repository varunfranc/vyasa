'use client'
// Choose the daily call time later, from the card on Home ("Roz subah kis samay baat karein?").
import { useRouter } from 'next/navigation'
import { DailyTimePicker } from '@/components/DailyTimePicker'

export default function Page() {
  const router = useRouter()
  return <DailyTimePicker afterCall={false} onDone={() => router.replace('/home')} />
}
