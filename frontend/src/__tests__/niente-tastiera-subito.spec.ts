import { mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { defineComponent, h, ref } from 'vue'

import { DURATA_MS, useNienteTastieraSubito } from '@/composables/useNienteTastieraSubito'

const Pagina = defineComponent({
  setup() {
    const pagina = ref<HTMLElement | null>(null)
    useNienteTastieraSubito(pagina)
    return () => h('section', { ref: pagina }, [h('input'), h('button', 'Sblocca')])
  },
})

describe('useNienteTastieraSubito', () => {
  beforeEach(() => vi.useFakeTimers())
  afterEach(() => vi.useRealTimers())

  const apri = () => {
    const pagina = mount(Pagina, { attachTo: document.body })
    return { pagina, campo: pagina.find('input').element }
  }

  it('takes away a focus nobody asked for, when the page opens or comes back', () => {
    const { pagina, campo } = apri()
    campo.focus()
    expect(document.activeElement).not.toBe(campo)

    vi.advanceTimersByTime(DURATA_MS + 1)
    document.dispatchEvent(new Event('visibilitychange'))
    campo.focus()
    expect(document.activeElement).not.toBe(campo)
    pagina.unmount()
  })

  it.each(['pointerdown', 'touchstart', 'keydown'])('leaves it after a %s', (gesto) => {
    const { pagina, campo } = apri()
    campo.dispatchEvent(new Event(gesto, { bubbles: true }))
    campo.focus()
    expect(document.activeElement).toBe(campo)
    pagina.unmount()
  })

  it('leaves one that comes later, and the buttons', () => {
    const { pagina, campo } = apri()
    pagina.find('button').element.focus()
    expect(document.activeElement).toBe(pagina.find('button').element)
    vi.advanceTimersByTime(DURATA_MS + 1)
    campo.focus()
    expect(document.activeElement).toBe(campo)
    pagina.unmount()
  })
})
