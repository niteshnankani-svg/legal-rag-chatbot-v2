export type AnswerPart =
  | { type: "text"; text: string }
  | { type: "citation"; label: string; id: string };

const BRACKET = /\[([^\[\]]+)\]/g;
const SECTION_REF = /^((?:BNS|BNSS|BSA|DPDP)-[0-9]+[A-Z]?)(?:\([^)]*\))*$/;
const ACT_ID = /^(?:BNS|BNSS|BSA|DPDP)-[0-9A-Za-z-]+$/;

function citationsInBracket(inside: string): AnswerPart[] {
  const items = inside
    .split(/[,;]/)
    .map((item) => item.trim())
    .filter((item) => item.length > 0);
  if (items.length === 0) return [];

  const citations: AnswerPart[] = [];
  for (const item of items) {
    const section = SECTION_REF.exec(item);
    if (section) {
      const id = section[1];
      if (id) citations.push({ type: "citation", label: item, id });
      continue;
    }
    if (ACT_ID.test(item)) {
      citations.push({ type: "citation", label: item, id: item });
      continue;
    }
    return [];
  }
  return citations;
}

export function parseAnswer(text: string): AnswerPart[] {
  const parts: AnswerPart[] = [];
  let last = 0;

  for (const match of text.matchAll(BRACKET)) {
    const index = match.index ?? 0;
    const inside = match[1] ?? "";
    const citations = citationsInBracket(inside);
    if (citations.length === 0) continue;
    if (index > last) parts.push({ type: "text", text: text.slice(last, index) });
    parts.push(...citations);
    last = index + match[0].length;
  }

  if (last < text.length) parts.push({ type: "text", text: text.slice(last) });
  if (parts.length === 0) parts.push({ type: "text", text });
  return parts;
}
