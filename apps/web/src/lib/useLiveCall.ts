'use client'
// Live morning call over LiveKit WebRTC. Vyas ji's agent speaks first.
// Captions arrive on the "lk.transcription" text stream (both speakers), and the
// agent sets participant attribute "vj.stage" at the start of each of its turns.
import { Room, RoomEvent, Track, type Participant, type RemoteTrack } from 'livekit-client'
import { useCallback, useEffect, useRef, useState } from 'react'
import type { CallJoin, Stage } from './types'

export type Line = { who: 'vyas' | 'you'; text: string }

export function useLiveCall(join: CallJoin | null) {
  const [state, setState] = useState<'connecting' | 'live' | 'ended' | 'error'>('connecting')
  // Unknown until the agent sets "vj.stage": a call the person starts opens on "baatcheet",
  // a scheduled one on "saans", so don't guess.
  const [stage, setStage] = useState<Stage | null>(null)
  const [vyas, setVyas] = useState('')
  const [you, setYou] = useState('')
  const [speaking, setSpeaking] = useState(false)
  // Browsers (iPhone Safari above all) block audio until a tap on the page.
  const [canPlay, setCanPlay] = useState(true)
  const room = useRef<Room | null>(null)

  useEffect(() => {
    if (!join) return
    const r = new Room({ adaptiveStream: true, dynacast: true })
    room.current = r
    const audioEls: HTMLMediaElement[] = []
    const myIdentity = () => r.localParticipant.identity

    r.on(RoomEvent.TrackSubscribed, (track: RemoteTrack) => {
      if (track.kind === Track.Kind.Audio) {
        const el = track.attach()
        el.style.display = 'none'
        document.body.appendChild(el)
        audioEls.push(el)
      }
    })
    r.on(RoomEvent.ParticipantAttributesChanged, (changed: Record<string, string>, p: Participant) => {
      if (p.identity !== myIdentity() && changed['vj.stage']) setStage(changed['vj.stage'] as Stage)
    })
    r.on(RoomEvent.ActiveSpeakersChanged, (speakers: Participant[]) => {
      setSpeaking(speakers.some((s) => s.identity !== myIdentity()))
    })
    r.on(RoomEvent.Disconnected, () => setState('ended'))
    r.on(RoomEvent.AudioPlaybackStatusChanged, () => setCanPlay(r.canPlaybackAudio))

    r.registerTextStreamHandler('lk.transcription', async (reader, info) => {
      const mine = info.identity === myIdentity()
      let text = ''
      for await (const chunk of reader) {
        text += chunk
        if (mine) setYou(text)
        else setVyas(text)
      }
    })

    r.connect(join.livekit_url, join.token)
      .then(async () => {
        await r.startAudio().catch(() => {})
        setCanPlay(r.canPlaybackAudio)
        await r.localParticipant.setMicrophoneEnabled(true)
        const agent = [...r.remoteParticipants.values()][0]
        const s = agent?.attributes?.['vj.stage']
        if (s) setStage(s as Stage)
        setState('live')
      })
      .catch(() => setState('error'))

    return () => {
      audioEls.forEach((el) => el.remove())
      r.disconnect()
    }
  }, [join])

  const hangUp = useCallback(async () => {
    await room.current?.disconnect()
    setState('ended')
  }, [])

  const unlockAudio = useCallback(async () => {
    await room.current?.startAudio().catch(() => {})
    if (room.current) setCanPlay(room.current.canPlaybackAudio)
  }, [])

  return { state: join ? state : ('idle' as const), stage, vyas, you, speaking, hangUp, needsTap: !canPlay, unlockAudio }
}
