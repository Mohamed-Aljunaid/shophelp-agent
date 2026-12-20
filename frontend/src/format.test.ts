import assert from 'node:assert/strict'
import { test } from 'node:test'
import { textParts } from './format.ts'

test('bold and code become parts, the rest stays as it is', () => {
  assert.deepEqual(textParts('- **Order ID:** `#W1`\nok?'), [
    { kind: 'text', text: '- ' },
    { kind: 'bold', text: 'Order ID:' },
    { kind: 'text', text: ' ' },
    { kind: 'code', text: '#W1' },
    { kind: 'text', text: '\nok?' },
  ])
})

test('unfinished marks and HTML are plain text', () => {
  for (const s of ['2 ** 3', '**open', '`', '<b>hi</b>']) assert.deepEqual(textParts(s), [{ kind: 'text', text: s }])
})
