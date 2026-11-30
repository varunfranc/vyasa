'use client'
// Live morning call over LiveKit WebRTC. Vyasa's agent speaks first.
// The agent sets participant attribute "vj.stage" at the start of each of its turns;
// we read it whenever it might have changed or been missed (join, track, attributes,
// and a light poll), because a value set before we subscribed fires no event.
// Captions still arrive on "lk.transcription" but the screen shows who is talking,
// not the words; the agent's audio level drives Vyasa's mouth.
import { Room, RoomEvent, Track, type Participant, type RemoteTrack } from 'livekit-client'
import { useCallback, useEffect, useRef, useState } from 'react'
import type { CallJoin, Stage } from './types'

export function useLiveCall(join: CallJoin | null) {
  const [state, setState] = useState<'connecting' | 'live' | 'ended' | 'error'>('connecting')
  // Unknown until the agent sets "vj.stage": a call the person starts opens on "baatcheet",
  // a scheduled one on "saans", so don't guess.
  const [stage, setStage] = useState<Stage | null>(null)
  const [vyas, setVyas] = useState('')
  const [you, setYou] = useState('')
  const [speaking, setSpeaking] = useState(false)
  const [youSpeaking, setYouSpeaking] = useState(false)
  const [level, setLevel] = useState(0)
  // The mic starts on every call (Varun, 30 Nov); the person can mute it from the call screen.
  const [muted, setMuted] = useState(false)
  // Browsers (iPhone Safari above all) block audio until a tap on the page.
  const [canPlay, setCanPlay] = useState(true)
  const room = useRef<Room | null>(null)

  useEffect(() => {
    if (!join) return
    const r = new Room({ adaptiveStream: true, dynacast: true })
    room.current = r
    const audioEls: HTMLMediaElement[] = []
    const me = () => r.localParticipant.identity
    const agent = () => [...r.remoteParticipants.values()][0]
    const readStage = () => {
      const s = agent()?.attributes?.['vj.stage']
      if (s) setStage((cur) => (cur === s ? cur : (s as Stage)))
    }

    r.on(RoomEvent.TrackSubscribed, (track: RemoteTrack) => {
      if (track.kind === Track.Kind.Audio) {
        const el = track.attach()
        el.style.display = 'none'
        document.body.appendChild(el)
        audioEls.push(el)
      }
      readStage()
    })
    r.on(RoomEvent.ParticipantConnected, readStage)
    r.on(RoomEvent.ParticipantAttributesChanged, (changed: Record<string, string>, p: Participant) => {
      if (p.identity !== me() && changed['vj.stage']) setStage(changed['vj.stage'] as Stage)
    })
    r.on(RoomEvent.ActiveSpeakersChanged, (speakers: Participant[]) => {
      // The agent also plays a tanpura track, so its audio level never drops to zero: whether
      // Vyasa Ji is talking comes from the agent's own state (below), not from active speakers.
      setYouSpeaking(speakers.some((s) => s.identity === me()))
      readStage()
    })
    r.on(RoomEvent.Disconnected, () => setState('ended'))
    r.on(RoomEvent.AudioPlaybackStatusChanged, () => setCanPlay(r.canPlaybackAudio))

    r.registerTextStreamHandler('lk.transcription', async (reader, info) => {
      const mine = info.identity === me()
      let text = ''
      for await (const chunk of reader) {
        text += chunk
        if (mine) setYou(text)
        else setVyas(text)
      }
    })

    // Voice level for the mouth (~12 fps), plus a stage re-check once a second.
    let tick = 0
    const iv = setInterval(() => {
      const a = agent()
      const talking = a?.attributes?.['lk.agent.state'] === 'speaking'
      setSpeaking(talking)
      setLevel(a && talking ? Math.min(1, a.audioLevel * 3) : 0)
      if (++tick % 12 === 0) readStage()
    }, 80)

    r.connect(join.livekit_url, join.token)
      .then(async () => {
        await r.startAudio().catch(() => {})
        setCanPlay(r.canPlaybackAudio)
        await r.localParticipant.setMicrophoneEnabled(true)
        readStage()
        setState('live')
      })
      .catch(() => setState('error'))

    return () => {
      clearInterval(iv)
      audioEls.forEach((el) => el.remove())
      r.disconnect()
    }
  }, [join])

  const hangUp = useCallback(async () => {
    await room.current?.disconnect()
    setState('ended')
  }, [])

  const toggleMute = useCallback(async () => {
    const lp = room.current?.localParticipant
    if (!lp) return
    const next = !lp.isMicrophoneEnabled
    try {
      await lp.setMicrophoneEnabled(next) // a muted track: the agent sees it and never treats it as "away"
      setMuted(!next)
    } catch {
      /* permission revoked mid-call: leave the state as it was */
    }
  }, [])

  const unlockAudio = useCallback(async () => {
    await room.current?.startAudio().catch(() => {})
    if (room.current) setCanPlay(room.current.canPlaybackAudio)
  }, [])

  return {
    state: join ? state : ('idle' as const),
    stage, vyas, you, speaking, youSpeaking, level,
    hangUp, needsTap: !canPlay, unlockAudio, muted, toggleMute,
  }
}
