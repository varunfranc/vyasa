/**
 * Vyasa Ji on WhatsApp: a single linked number over Baileys (ported from Hooly, ~/Work/ferry).
 *
 * The Python backend owns all logic. This process only:
 *   - keeps the WhatsApp Web session alive (login stored in AUTH_DIR, a Docker volume)
 *   - forwards each inbound 1:1 message to POST {API_URL}/v1/webhooks/baileys
 *   - sends text and voice notes when the backend asks (POST /send/text, /send/voice)
 *   - serves the pairing QR at GET /qr?token=...
 *
 * Sender guard (lesson from Hooly, 26 Jul 2026): it refuses to run as any number not in
 * ALLOWED_NUMBERS, so a personal phone that scans the QR by mistake is unlinked at once
 * instead of answering strangers from someone's personal account.
 */
import { createServer, type IncomingMessage, type ServerResponse } from 'node:http'
import { rmSync } from 'node:fs'
import makeWASocket, {
    DisconnectReason,
    downloadMediaMessage,
    fetchLatestBaileysVersion,
    makeCacheableSignalKeyStore,
    useMultiFileAuthState,
    type WAMessage,
    type WASocket,
} from '@whiskeysockets/baileys'
import QRCode from 'qrcode'

const PORT = Number(process.env.PORT ?? 3100)
const AUTH_DIR = process.env.AUTH_DIR ?? '/data/auth'
const API_URL = (process.env.API_URL ?? 'http://api:8000').replace(/\/$/, '')
const TOKEN = process.env.VYASA_WA_SIDECAR_TOKEN ?? ''
// Hooly's number by default: Vyasa Ji takes over the number Hooly was linked to.
const ALLOWED = new Set(
    (process.env.VYASA_WA_ALLOWED_NUMBERS ?? '+917892249654')
        .split(',')
        .map((n) => n.replace(/\D/g, ''))
        .filter(Boolean),
)
const STALE_MS = 2 * 60 * 1000 // ignore messages replayed after a reconnect
const MAX_AUDIO_BYTES = 5 * 1024 * 1024

const quiet = {
    level: 'error',
    trace() {}, debug() {}, info() {}, warn() {},
    error: console.error, fatal: console.error,
    child() { return quiet },
} as any // eslint-disable-line @typescript-eslint/no-explicit-any

let sock: WASocket | null = null
let qr: string | null = null
let connected = false
let ownNumber: string | null = null
let attempts = 0

const log = (event: string, data: Record<string, unknown> = {}) =>
    console.log(JSON.stringify({ t: new Date().toISOString(), event, ...data }))

const digits = (jid: string) => jid.split('@')[0].split(':')[0]

async function connect(): Promise<void> {
    const { state, saveCreds } = await useMultiFileAuthState(AUTH_DIR)
    const { version } = await fetchLatestBaileysVersion()
    sock = makeWASocket({
        version,
        auth: { creds: state.creds, keys: makeCacheableSignalKeyStore(state.keys, quiet) },
        logger: quiet,
        markOnlineOnConnect: false,
        printQRInTerminal: false,
    })
    sock.ev.on('creds.update', saveCreds)

    sock.ev.on('connection.update', async ({ connection, lastDisconnect, qr: code }) => {
        if (code) {
            qr = code
            log('qr_ready', { hint: `open /qr?token=... on port ${PORT} and scan with the Vyasa Ji phone` })
        }
        if (connection === 'open') {
            ownNumber = sock?.user?.id ? digits(sock.user.id) : null
            if (!ownNumber || !ALLOWED.has(ownNumber)) {
                log('sender_not_allowed', { number: ownNumber, allowed: [...ALLOWED] })
                await sock?.logout().catch(() => undefined)
                rmSync(AUTH_DIR, { recursive: true, force: true })
                return
            }
            connected = true
            qr = null
            attempts = 0
            log('connected', { number: ownNumber })
        }
        if (connection === 'close') {
            connected = false
            sock = null
            const code = (lastDisconnect?.error as any)?.output?.statusCode // eslint-disable-line @typescript-eslint/no-explicit-any
            if (code === DisconnectReason.loggedOut) {
                log('logged_out', { note: 'session cleared; a new QR will be shown' })
                rmSync(AUTH_DIR, { recursive: true, force: true })
            }
            const delay = [2000, 4000, 8000, 16000, 30000][Math.min(attempts++, 4)]
            log('reconnecting', { code, delay })
            setTimeout(() => void connect().catch((e) => log('connect_error', { error: String(e) })), delay)
        }
    })

    sock.ev.on('messages.upsert', async ({ messages, type }) => {
        if (type !== 'notify') return // history sync
        for (const m of messages) {
            try {
                await forward(m)
            } catch (e) {
                log('forward_error', { error: String(e) })
            }
        }
    })
}

/** The sender's phone number. Baileys 7 may address people by LID; map it back to a number. */
async function senderPhone(m: WAMessage): Promise<string | null> {
    const key = m.key as typeof m.key & { remoteJidAlt?: string }
    for (const jid of [key.remoteJid, key.remoteJidAlt]) {
        if (jid?.endsWith('@s.whatsapp.net')) return '+' + digits(jid)
    }
    const lid = [key.remoteJid, key.remoteJidAlt].find((j) => j?.endsWith('@lid'))
    if (lid && sock) {
        const pn = await sock.signalRepository.lidMapping.getPNForLID(lid)
        if (pn) return '+' + digits(pn)
    }
    return null
}

async function forward(m: WAMessage): Promise<void> {
    if (!m.message || m.key.fromMe || !m.key.id) return
    const jid = m.key.remoteJid ?? ''
    if (!(jid.endsWith('@s.whatsapp.net') || jid.endsWith('@lid'))) return // 1:1 chats only
    const sentAt = Number(m.messageTimestamp ?? 0) * 1000
    if (sentAt && Date.now() - sentAt > STALE_MS) return

    const from = await senderPhone(m)
    if (!from) {
        log('unknown_sender', { jid })
        return
    }
    const msg = m.message
    const text = msg.conversation ?? msg.extendedTextMessage?.text ?? msg.buttonsResponseMessage?.selectedDisplayText
    const body: Record<string, unknown> = { message_id: m.key.id, from_e164: from, kind: 'other' }
    if (text) {
        Object.assign(body, { kind: 'text', text })
    } else if (msg.audioMessage) {
        const bytes = Number(msg.audioMessage.fileLength ?? 0)
        if (bytes > MAX_AUDIO_BYTES) return
        const audio = (await downloadMediaMessage(m, 'buffer', {})) as Buffer
        Object.assign(body, { kind: 'audio', audio_b64: audio.toString('base64'), mime: msg.audioMessage.mimetype })
    }
    await sock?.readMessages([m.key]).catch(() => undefined)
    const r = await fetch(`${API_URL}/v1/webhooks/baileys`, {
        method: 'POST',
        headers: { 'content-type': 'application/json', 'x-sidecar-token': TOKEN },
        body: JSON.stringify(body),
    })
    log('forwarded', { kind: body.kind, status: r.status })
}

function jidFor(e164: string): string {
    return `${e164.replace(/\D/g, '')}@s.whatsapp.net`
}

function assertReady(): WASocket {
    if (!sock || !connected) throw Object.assign(new Error('whatsapp not linked'), { status: 503 })
    if (!ownNumber || !ALLOWED.has(ownNumber)) throw Object.assign(new Error('sender not allowed'), { status: 503 })
    return sock
}

async function readJson(req: IncomingMessage): Promise<any> { // eslint-disable-line @typescript-eslint/no-explicit-any
    const chunks: Buffer[] = []
    for await (const c of req) chunks.push(c as Buffer)
    return JSON.parse(Buffer.concat(chunks).toString() || '{}')
}

function send(res: ServerResponse, status: number, body: unknown, type = 'application/json') {
    res.writeHead(status, { 'content-type': type })
    res.end(type === 'application/json' ? JSON.stringify(body) : String(body))
}

createServer(async (req, res) => {
    const url = new URL(req.url ?? '/', 'http://x')
    try {
        if (url.pathname === '/health') return send(res, 200, { ok: true })
        const token = req.headers['x-sidecar-token'] ?? url.searchParams.get('token')
        if (!TOKEN || token !== TOKEN) return send(res, 401, { error: 'unauthorized' })

        if (req.method === 'GET' && url.pathname === '/status') {
            return send(res, 200, { connected, number: ownNumber ? `+${ownNumber}` : null, waiting_for_qr: !!qr })
        }
        if (req.method === 'GET' && url.pathname === '/qr') {
            if (connected) return send(res, 200, `<h2>Linked as +${ownNumber}</h2>`, 'text/html')
            if (!qr) return send(res, 200, '<p>Starting... refresh in a few seconds.</p>', 'text/html')
            const img = await QRCode.toDataURL(qr, { width: 360 })
            return send(res, 200,
                `<meta http-equiv="refresh" content="20"><h2>Scan with the Vyasa Ji phone</h2>` +
                `<p>WhatsApp &rarr; Linked devices &rarr; Link a device</p><img src="${img}">`, 'text/html')
        }
        if (req.method === 'POST' && url.pathname === '/check') {
            // Is this number on WhatsApp? Lets sign-in fail clearly on a typo or a landline.
            const { to } = await readJson(req)
            const [hit] = (await assertReady().onWhatsApp(jidFor(to))) ?? []
            return send(res, 200, { exists: !!hit?.exists })
        }
        if (req.method === 'POST' && url.pathname === '/send/text') {
            const { to, text } = await readJson(req)
            const r = await assertReady().sendMessage(jidFor(to), { text })
            return send(res, 200, { id: r?.key.id })
        }
        if (req.method === 'POST' && url.pathname === '/send/voice') {
            const { to, audio_b64 } = await readJson(req)
            const r = await assertReady().sendMessage(jidFor(to), {
                audio: Buffer.from(audio_b64, 'base64'),
                mimetype: 'audio/ogg; codecs=opus',
                ptt: true, // shows as a voice note, not an audio file
            })
            return send(res, 200, { id: r?.key.id })
        }
        return send(res, 404, { error: 'not found' })
    } catch (e) {
        const status = (e as { status?: number }).status ?? 500
        log('request_error', { path: url.pathname, error: String(e) })
        return send(res, status, { error: String((e as Error).message ?? e) })
    }
}).listen(PORT, () => log('listening', { port: PORT, allowed: [...ALLOWED] }))

void connect().catch((e) => log('connect_error', { error: String(e) }))
