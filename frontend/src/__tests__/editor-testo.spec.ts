import { flushPromises, mount } from '@vue/test-utils'
import { nextTick } from 'vue'
import { describe, expect, it } from 'vitest'

import EditorTesto from '@/components/EditorTesto.vue'
import { nonPermessi } from '@/sito/html'

describe('nonPermessi', () => {
  it('names what the server will drop', () => {
    expect(
      nonPermessi(
        '<p style="text-align: center">ok</p><div>x</div><p style="color:red" class="a">y</p>' +
          '<img src="https://x.it/a.png"><img src="/api/v1/immagini/a.png" width="120">',
      ),
    ).toEqual(['<div>', 'style="color:red"', 'class="a"', "un'immagine non caricata nell'app"])
    expect(nonPermessi('<h2 style="text-align:right">t</h2><p><strong>b</strong></p>')).toEqual([])
    // The styles of DEC-441.
    expect(
      nonPermessi(
        '<h4>t</h4><p class="qdc-risalto">r</p><p class="qdc-nota">n</p>' +
          '<blockquote><p>c</p></blockquote><hr><p><s>b</s></p>',
      ),
    ).toEqual([])
  })
})

// jsdom has no layout: ProseMirror scrolls to the cursor through a Range's rectangles.
Range.prototype.getClientRects ??= () => [] as unknown as DOMRectList
Range.prototype.getBoundingClientRect ??= () => new DOMRect()

// TipTap's Vue state follows the editor two animation frames later.
const aggiornato = async () => {
  await new Promise((fatto) => requestAnimationFrame(() => requestAnimationFrame(fatto)))
  await nextTick()
}

describe('EditorTesto', () => {
  const monta = (testo: string) => {
    const stato = { html: testo }
    const editor = mount(EditorTesto, {
      props: {
        etichetta: 'Piè di pagina',
        modelValue: testo,
        'onUpdate:modelValue': (v: string) => {
          stato.html = v
          void editor.setProps({ modelValue: v })
        },
      },
      attachTo: document.body,
    })
    return { editor, stato }
  }

  it('aligns the text and keeps it in the HTML', async () => {
    const { editor, stato } = monta('<p>Ciao</p>')
    await flushPromises()
    await editor.get('button[aria-label="Allinea al centro"]').trigger('click')
    expect(stato.html).toBe('<p style="text-align: center;">Ciao</p>')
    editor.unmount()
  })

  // DEC-441
  it('applies the styles of the menu and shows the one under the cursor', async () => {
    // TipTap keeps an empty paragraph after a heading, to go on writing.
    const senzaCoda = (html: string) => html.replace(/<p><\/p>$/, '')
    const { editor, stato } = monta('<p>Ciao</p>')
    await flushPromises()
    const stile = editor.get('select[data-stile]')
    expect((stile.element as HTMLSelectElement).value).toBe('paragrafo')
    await stile.setValue('titolo3')
    expect(senzaCoda(stato.html)).toBe('<h4>Ciao</h4>')
    await aggiornato()
    expect((stile.element as HTMLSelectElement).value).toBe('titolo3')
    await stile.setValue('risalto')
    expect(senzaCoda(stato.html)).toBe('<p class="qdc-risalto">Ciao</p>')
    await stile.setValue('citazione')
    expect(senzaCoda(stato.html)).toBe('<blockquote><p>Ciao</p></blockquote>')
    await aggiornato()
    expect((stile.element as HTMLSelectElement).value).toBe('citazione')
    await stile.setValue('nota')
    expect(senzaCoda(stato.html)).toBe('<p class="qdc-nota">Ciao</p>')
    await stile.setValue('paragrafo')
    expect(senzaCoda(stato.html)).toBe('<p>Ciao</p>')
    editor.unmount()
  })

  it('keeps the two heading levels written before as Titolo 1 and 2', async () => {
    const { editor } = monta('<h2>Uno</h2><h3>Due</h3>')
    await flushPromises()
    await aggiornato()
    expect((editor.get('select[data-stile]').element as HTMLSelectElement).value).toBe('titolo1')
    editor.unmount()
  })

  it('strikes text through and adds a dividing line', async () => {
    const { editor, stato } = monta('<p>Ciao</p>')
    await flushPromises()
    await editor.get('button[aria-label="Linea di separazione"]').trigger('click')
    expect(stato.html).toContain('<hr>')
    expect(editor.find('button[aria-label="Barrato"]').exists()).toBe(true)
    editor.unmount()
  })

  it('opens the HTML, keeps what is typed and says what will be dropped', async () => {
    const { editor, stato } = monta('<p>Ciao</p>')
    await flushPromises()
    const pulsante = editor.get('button[title="Modifica l\'HTML"]')
    await pulsante.trigger('click')
    const codice = editor.get('textarea')
    expect((codice.element as HTMLTextAreaElement).value).toBe('<p>Ciao</p>')
    await codice.setValue('<p>Nuovo</p><div style="color:red">x</div>')
    // Saving now keeps what was typed.
    expect(stato.html).toBe('<p>Nuovo</p><div style="color:red">x</div>')
    expect(editor.text()).toContain('<div>')
    await pulsante.trigger('click')
    expect(editor.find('textarea').exists()).toBe(false)
    expect(stato.html).toBe('<p>Nuovo</p><p>x</p>')
    expect(editor.get('[role="status"]').text()).toContain('<div>')
    editor.unmount()
  })
})
