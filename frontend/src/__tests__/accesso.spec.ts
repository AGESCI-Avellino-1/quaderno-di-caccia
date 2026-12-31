import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import AccessoView from '@/views/AccessoView.vue'
import ReimpostaPasswordView from '@/views/ReimpostaPasswordView.vue'

const richiediCodice = vi.hoisted(() => vi.fn())
vi.mock('@/api/allauth', async (vero) => ({
  ...(await vero<typeof import('@/api/allauth')>()),
  allauth: { richiediCodice, richiediRecuperoPassword: vi.fn(async () => undefined) },
}))

const pagina = { template: '<p />' }
function monta(vista: typeof AccessoView | typeof ReimpostaPasswordView) {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', component: pagina },
      { path: '/accesso', component: pagina },
      { path: '/lista-attesa', component: pagina },
      { path: '/peg', component: pagina },
      { path: '/password', name: 'reimposta-password', component: pagina },
    ],
  })
  return mount(vista, { global: { plugins: [router, createPinia()] } })
}

describe('la pagina di accesso', () => {
  it('non dice se l’indirizzo ha un account e lascia correggerlo', async () => {
    richiediCodice.mockResolvedValue({
      status: 401,
      data: { flows: [{ id: 'login_by_code', is_pending: true }] },
      meta: { is_authenticated: false },
    })
    const vista = monta(AccessoView)
    await vista.get('input[type=email]').setValue('marta@example.invalid')
    await vista.get('form').trigger('submit')
    await flushPromises()
    expect(vista.text()).toContain('Se marta@example.invalid ha un account')
    expect(vista.text()).toContain('chiedilo ai capi')

    const cambia = vista.findAll('button').find((b) => b.text() === 'Cambia indirizzo')!
    await cambia.trigger('click')
    expect(vista.get<HTMLInputElement>('input[type=email]').element.value).toBe(
      'marta@example.invalid',
    )
  })

  it('lo stesso per una nuova password', async () => {
    const vista = monta(ReimpostaPasswordView)
    await vista.get('input[type=email]').setValue('marta@example.invalid')
    await vista.get('form').trigger('submit')
    await flushPromises()
    expect(vista.text()).toContain('Se l’indirizzo ha un account')
    expect(vista.text()).toContain('chiedilo ai capi')
  })
})
