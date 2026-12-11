import { CitationChip } from "@/components/CitationChip";
import { parseAnswer } from "@/lib/citations";

const BULLET = /^\s*[-*•]\s+(.*)$/;
const NUMBERED = /^\s*\d+[.)]\s+(.*)$/;
const HEADING = /^\s*#{1,6}\s+(.*)$/;

type Piece =
  | { kind: "paragraph"; text: string }
  | { kind: "heading"; text: string }
  | { kind: "list"; ordered: boolean; items: string[] };

// Groups the answer's lines into paragraphs, headings and lists.
function toPieces(text: string): Piece[] {
  const pieces: Piece[] = [];
  let paragraph: string[] = [];
  let list: { ordered: boolean; items: string[] } | null = null;

  const flushParagraph = () => {
    if (paragraph.length > 0) pieces.push({ kind: "paragraph", text: paragraph.join("\n") });
    paragraph = [];
  };
  const flushList = () => {
    if (list) pieces.push({ kind: "list", ...list });
    list = null;
  };

  for (const line of text.split("\n")) {
    if (line.trim() === "") {
      flushParagraph();
      flushList();
      continue;
    }
    const heading = HEADING.exec(line);
    if (heading) {
      flushParagraph();
      flushList();
      pieces.push({ kind: "heading", text: heading[1] ?? "" });
      continue;
    }
    const bullet = BULLET.exec(line);
    const numbered = bullet ? null : NUMBERED.exec(line);
    const item = bullet?.[1] ?? numbered?.[1];
    if (item !== undefined) {
      flushParagraph();
      const ordered = numbered !== null;
      if (list && list.ordered !== ordered) flushList();
      list ??= { ordered, items: [] };
      list.items.push(item);
      continue;
    }
    flushList();
    paragraph.push(line);
  }
  flushParagraph();
  flushList();
  return pieces;
}

function RichText({ text }: { text: string }) {
  const pieces = text.split(/(\*\*[^*]+\*\*)/g);
  return pieces.map((piece, index) => {
    if (piece.startsWith("**") && piece.endsWith("**") && piece.length > 4) {
      return (
        <strong key={index} className="font-semibold text-slate-950">
          {piece.slice(2, -2)}
        </strong>
      );
    }
    return <span key={index}>{piece}</span>;
  });
}

type AnswerBodyProps = {
  text: string;
  highlightedId: string | null;
  onToggleCitation: (id: string) => void;
};

export function AnswerBody({ text, highlightedId, onToggleCitation }: AnswerBodyProps) {
  const inline = (value: string) =>
    parseAnswer(value).map((part, index) =>
      part.type === "text" ? (
        <RichText key={index} text={part.text} />
      ) : (
        <CitationChip
          key={`${part.id}-${index}`}
          label={part.label}
          active={highlightedId === part.id}
          onSelect={() => onToggleCitation(part.id)}
        />
      ),
    );

  return (
    <div className="space-y-4 text-[1.0625rem] leading-[1.75] text-slate-800">
      {toPieces(text).map((piece, index) => {
        if (piece.kind === "heading") {
          return (
            <h3 key={index} className="pt-1 font-serif text-xl font-semibold text-navy">
              {inline(piece.text)}
            </h3>
          );
        }
        if (piece.kind === "list") {
          const Tag = piece.ordered ? "ol" : "ul";
          return (
            <Tag
              key={index}
              className={`space-y-2 pl-6 marker:font-semibold marker:text-brand ${
                piece.ordered ? "list-decimal" : "list-disc"
              }`}
            >
              {piece.items.map((item, itemIndex) => (
                <li key={itemIndex} className="pl-1">
                  {inline(item)}
                </li>
              ))}
            </Tag>
          );
        }
        return (
          <p key={index} className="whitespace-pre-wrap">
            {inline(piece.text)}
          </p>
        );
      })}
    </div>
  );
}
