SEPARATORS = ["\n\n", "\n", ". ", "? ", "! ", "; ", " ", ""]


def _recursive_split(
    text: str,
    separators: list[str],
    chunk_size: int,
) -> list[str]:
    """Split text at the coarsest available boundary until every piece fits."""
    if not text.strip():
        return []

    if len(text) <= chunk_size:
        return [text.strip()]

    for index, separator in enumerate(separators):
        if separator and separator in text:
            splits: list[str] = []
            for part in text.split(separator):
                splits.extend(
                    _recursive_split(part, separators[index + 1 :], chunk_size)
                )
            return [split for split in splits if split]

    step = chunk_size
    return [
        text[position : position + step].strip()
        for position in range(0, len(text), step)
        if text[position : position + step].strip()
    ]


def _merge_splits(
    splits: list[str],
    chunk_size: int,
    overlap: int,
    joiner: str = " ",
) -> list[str]:
    """Greedily merge small splits into chunks, keeping overlap between them."""
    chunks = []
    current: list[str] = []
    current_length = 0

    for split in splits:
        split = split.strip()
        if not split:
            continue

        extra = len(joiner) if current else 0

        if current and current_length + extra + len(split) > chunk_size:
            chunks.append(joiner.join(current))

            while current and current_length > overlap:
                removed = current.pop(0)
                current_length -= len(removed) + len(joiner)

            if not current:
                current_length = 0

        if current:
            current_length += len(joiner)
        current.append(split)
        current_length += len(split)

    if current:
        chunks.append(joiner.join(current))

    return chunks


def chunk_text(
    text: str,
    chunk_size: int = 1000,
    overlap: int = 200,
) -> list[str]:

    if overlap >= chunk_size:
        raise ValueError("overlap must be smaller than chunk_size")

    splits = _recursive_split(
        text=text,
        separators=SEPARATORS,
        chunk_size=chunk_size,
    )

    return _merge_splits(
        splits=splits,
        chunk_size=chunk_size,
        overlap=overlap,
    )


def chunk_pages(
    pages: list[dict],
    chunk_size: int = 1000,
    overlap: int = 200,
) -> list[dict]:

    chunks = []

    global_chunk_index = 0

    for page in pages:

        page_number = page["page_number"]
        text = page["text"]

        page_chunks = chunk_text(
            text=text,
            chunk_size=chunk_size,
            overlap=overlap,
        )

        for chunk in page_chunks:

            chunks.append(
                {
                    "page_number": page_number,
                    "chunk_index": global_chunk_index,
                    "content": chunk,
                }
            )

            global_chunk_index += 1

    return chunks
