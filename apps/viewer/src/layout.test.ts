import { describe, expect, test } from 'bun:test'

const css = await Bun.file(new URL('./app.css', import.meta.url)).text()
const html = await Bun.file(new URL('../index.html', import.meta.url)).text()

/** The body of the first `@media (max-width: …)` block, braces balanced. */
function narrowBlock(source: string): { width: number; body: string } | null {
  const match = /@media\s*\(max-width:\s*(\d+)px\)\s*\{/.exec(source)
  if (!match) return null
  let depth = 1
  let i = match.index + match[0].length
  const start = i
  while (i < source.length && depth > 0) {
    if (source[i] === '{') depth += 1
    if (source[i] === '}') depth -= 1
    i += 1
  }
  return { width: Number(match[1]), body: source.slice(start, i - 1) }
}

describe('narrow-screen layout', () => {
  const block = narrowBlock(css)

  test('there is a small-screen block wide enough to cover phones and small tablets', () => {
    expect(block).not.toBeNull()
    // The two side panels alone are 308 + 340 = 648 px wide on a desktop.
    expect(block?.width).toBeGreaterThanOrEqual(648)
  })

  test('the list, map and sheet stack instead of sitting side by side', () => {
    expect(block?.body).toMatch(/\.alerts\s*\{[^}]*flex-direction:\s*column/)
  })

  test('the side panels drop their fixed desktop widths', () => {
    expect(block?.body).toMatch(/\.queue,\s*\.inspector\s*\{[^}]*width:\s*auto/)
  })

  test('the map keeps a real height when stacked', () => {
    expect(block?.body).toMatch(/\.map-pane\s*\{[^}]*height:\s*\d+vh/)
  })
})

describe('page head', () => {
  test('the page names its own tab icon, so the browser does not ask the server for one', () => {
    expect(html).toMatch(/<link\s+rel="icon"\s+href="data:image\/svg\+xml,/)
  })
})
