"""Heading tree (Step 7): give every section its address in the Act.

What: walk the stitched Blocks in order, remembering the current part,
      chapter and sub-heading, and stamp them onto each section.
Why: answers and search results must say where a section lives
     (Act > Part > Chapter > Sub-heading > Section), and a question about
     "criminal intimidation" should be able to find the whole chapter.
Fails: a section that appears before any chapter raises ValueError.
"""
from legal_rag.ingestion.parse_models import Block, BlockKind, Section


def build_tree(blocks: list[Block]) -> list[Section]:
    """Turn one Act's Blocks into Sections that know their part, chapter
    and sub-heading. A new chapter clears the sub-heading; a new part
    clears both."""
    part: str | None = None
    chapter: Block | None = None
    subheading: str | None = None
    sections: list[Section] = []
    for block in blocks:
        if block.kind == BlockKind.PART:
            part, chapter, subheading = f"PART {block.number}", None, None
        elif block.kind == BlockKind.CHAPTER:
            chapter, subheading = block, None
        elif block.kind == BlockKind.SUBHEADING:
            subheading = block.title
        elif block.kind == BlockKind.SECTION:
            if chapter is None:
                raise ValueError(
                    f"{block.act} section {block.number}: no chapter above it")
            sections.append(Section(
                act=block.act, number=block.number or "", title=block.title,
                text=block.text, start_page=block.start_page, end_page=block.end_page,
                citations=block.citations, part=part,
                chapter_number=chapter.number or "", chapter_title=chapter.title,
                subheading=subheading,
            ))
    return sections
