export type TextPart = { kind: 'text' | 'bold' | 'code'; text: string }

/** Split an agent reply into plain, **bold** and `code` parts (the only Markdown the model uses inline). */
export function textParts(text: string): TextPart[] {
  return text
    .split(/(\*\*[^*\n]+\*\*|`[^`\n]+`)/)
    .filter(Boolean)
    .map((s) => {
      if (/^\*\*[^*\n]+\*\*$/.test(s)) return { kind: 'bold', text: s.slice(2, -2) }
      if (/^`[^`\n]+`$/.test(s)) return { kind: 'code', text: s.slice(1, -1) }
      return { kind: 'text', text: s }
    })
}
