import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'

import AccountPersona from '@/components/AccountPersona.vue'
import AccountView from '@/views/AccountView.vue'

const json = (dati: unknown, stato = 200) =>
  new Response(JSON.stringify(dati), {
    status: stato,
    headers: { 'Content-Type': 'application/json' },
  })

const ACCOUNT = {
  id: 5,
  email: 'mario@example.invalid',
  attivo: true,
  persona: { id: 9, nome: 'Mario', cognome: 'Rossi' },
  creato_il: '2026-10-01T10:00:00Z',
  ultimo_accesso: null,
  password: true,
  passkey: 0,
  secondo_fattore: false,
  accessi_esterni: ['google'],
  dispositivi: 0,
  bloccato: false,
  amministratore_tecnico: false,
}

afterEach(() => vi.unstubAllGlobals())

describe('AccountView', () => {
  it('offers only what applies, and sends the action with its reason', async () => {
    const chiamate: { url: string; corpo: unknown }[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string, opzioni?: RequestInit) => {
        chiamate.push({ url, corpo: opzioni?.body ? JSON.parse(opzioni.body as string) : null })
        return json(url.includes('account-azioni') ? [] : [ACCOUNT])
      }),
    )
    const vista = mount(AccountView)
    await flushPromises()
    expect(vista.text()).toContain('entra con: password, Google')
    expect(vista.text()).toContain('ultimo accesso mai')

    await vista.get('button[aria-expanded]').trigger('click')
    const voci = vista.findAll('select option').map((o) => o.text())
    expect(voci).toContain('Disattiva l’account')
    expect(voci).not.toContain('Riattiva l’account')
    expect(voci).not.toContain('Togli le passkey')

    await vista.get('select').setValue('CAMBIA_EMAIL')
    const conferma = vista.get('button[type="submit"].btn-solid')
    expect(conferma.attributes('disabled')).toBeDefined()
    await vista.get('input[type="email"]').setValue('nuovo@example.invalid')
    await vista.get('input[maxlength="500"]').setValue('Ha cambiato casella')
    await vista.get('form.mt-3').trigger('submit')
    await flushPromises()
    expect(chiamate.find((c) => c.url === '/api/v1/amministrazione/account/5')?.corpo).toEqual({
      tipo: 'CAMBIA_EMAIL',
      motivo: 'Ha cambiato casella',
      email: 'nuovo@example.invalid',
    })
    expect(vista.text()).toContain('Cambia l’email: fatto per mario@example.invalid.')
  })

  it('shows the link for a new password once, and only after the reason', async () => {
    const link = 'https://qdc.example.invalid/account/reimposta-password/5-abc'
    const chiamate: { url: string; corpo: unknown }[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string, opzioni?: RequestInit) => {
        chiamate.push({ url, corpo: opzioni?.body ? JSON.parse(opzioni.body as string) : null })
        if (url.endsWith('/link-password')) return json({ link, scadenza: '2026-12-23T10:00:00Z' })
        return json(url.includes('account-azioni') ? [] : [ACCOUNT])
      }),
    )
    const vista = mount(AccountView)
    await flushPromises()
    await vista.get('button[aria-expanded]').trigger('click')
    await vista.get('select').setValue('LINK_PASSWORD')
    const conferma = vista.get('button[type="submit"].btn-solid')
    expect(conferma.attributes('disabled')).toBeDefined()
    await vista.get('input[maxlength="500"]').setValue('Non riceve le email')
    await vista.get('form.mt-3').trigger('submit')
    await flushPromises()
    expect(chiamate.find((c) => c.url.endsWith('/5/link-password'))?.corpo).toEqual({
      motivo: 'Non riceve le email',
    })
    expect(vista.get('[data-link-password]').text()).toContain(link)
    // Another account opened: the link goes.
    await vista.get('button[aria-expanded]').trigger('click')
    expect(vista.find('[data-link-password]').exists()).toBe(false)
  })
})

describe('AccountPersona', () => {
  it('sends the email for a new password, where the server allows it', async () => {
    const scheda = {
      id: 9,
      nome: 'Giulia',
      cognome: 'Rossi',
      ha_account: true,
      puo_invitare: false,
      richiede_consenso_genitore: false,
      email: null,
      inviti: [],
      puo_mandare_password: true,
    }
    const genitore = { ...scheda, id: 10, nome: 'Mario', ha_account: false }
    const chiamate: string[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string) => {
        chiamate.push(url)
        return url.endsWith('/nuova-password')
          ? json({ email: 'giulia@example.invalid' })
          : json({
              persona: scheda,
              genitori: [{ ...genitore, puo_mandare_password: false }],
              metodi_consenso: [],
            })
      }),
    )
    const vista = mount(AccountPersona, { props: { id: 9 } })
    await flushPromises()
    expect(vista.text().match(/Nessun account/g)).toHaveLength(1) // the parent only
    const pulsanti = vista.findAll('button').filter((b) => b.text().includes('nuova password'))
    expect(pulsanti).toHaveLength(1)
    await pulsanti[0]!.trigger('click')
    await flushPromises()
    expect(chiamate).toContain('/api/v1/persone/9/nuova-password')
    expect(vista.get('[role="status"]').text()).toContain('giulia@example.invalid')
  })
})
