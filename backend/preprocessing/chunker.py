import hashlib
import json
import re

from backend.config import (
    CHUNK_SIZE,
    CHUNK_OVERLAP
)

from backend.schemas.ingestion import (
    DocumentMetadata
)

from backend.schemas.preprocessing import (
    LayoutBlock,
    LayoutType,
    PreparedTable,
    EnrichedImage,
    PreparedChunk,
    ChunkType
)

from backend.preprocessing.tokenizer import (
    BGEM3Tokenizer
)


class MultimodalChunker:

    def __init__(
        self,
        document_metadata: DocumentMetadata
    ):

        self.document_metadata = document_metadata

        self.tokenizer = BGEM3Tokenizer()

        self.chunk_size = CHUNK_SIZE

        self.chunk_overlap = CHUNK_OVERLAP

        self.chunk_index = 0

        if not 0 <= self.chunk_overlap < self.chunk_size:

            raise ValueError(
                "Configuration chunking invalide."
            )

    def count_tokens(
        self,
        text: str
    ) -> int:

        return self.tokenizer.count_tokens(text)

    def validate_source(
        self,
        source
    ):

        if (
            source.document_id
            != self.document_metadata.document_id

            or source.revision
            != self.document_metadata.revision

            or set(source.access_groups)
            != set(self.document_metadata.access_groups)
        ):

            raise ValueError(
                "Source ou permissions incompatibles."
            )

    def build_prefix(
        self,
        section_title: str | None = None
    ) -> str:

        parts = [

            f"Document : {self.document_metadata.title}",

            f"Equipement : "
            f"{self.document_metadata.equipment_type}"
        ]

        if section_title:

            parts.append(
                f"Section : {section_title}"
            )

        return "\n".join(parts)

    @staticmethod
    def combine(
        prefix: str,
        content: str
    ) -> str:

        if prefix:

            return f"{prefix}\n\n{content}"

        return content

    def fits(
        self,
        prefix: str,
        content: str
    ) -> bool:

        return self.count_tokens(

            self.combine(prefix, content)

        ) <= self.chunk_size

    # ==========================================
    # TOKEN-BASED SLIDING WINDOW
    # ==========================================

    def split_by_tokens(
        self,
        text: str,
        prefix: str = ""
    ) -> list[str]:

        if not text.strip():

            return []

        if not self.fits(prefix, ""):

            raise ValueError(
                "Prefixe contextuel trop long."
            )

        if self.fits(prefix, text):

            return [text.strip()]

        offsets = self.tokenizer.get_offsets(text)

        if not offsets:

            return []

        budget = (

            self.chunk_size

            - self.count_tokens(prefix)

            - 4
        )

        if budget <= 0:

            raise ValueError(
                "Budget de tokens insuffisant."
            )

        results = []

        start = 0

        while start < len(offsets):

            end = min(

                start + budget,

                len(offsets)
            )

            while end > start:

                char_start = offsets[start][0]

                char_end = offsets[end - 1][1]

                segment = text[
                    char_start:char_end
                ].strip()

                if segment and self.fits(
                    prefix,
                    segment
                ):

                    break

                end -= 1

            if end <= start:

                raise RuntimeError(
                    "Impossible de construire un chunk."
                )

            results.append(segment)

            if end == len(offsets):

                break

            overlap = min(

                self.chunk_overlap,

                end - start - 1
            )

            start = end - overlap

        return results

    # ==========================================
    # RECURSIVE TEXT SPLITTING
    # ==========================================

    def split_text(
        self,
        text: str,
        prefix: str = ""
    ) -> list[str]:

        if not text.strip():

            return []

        if self.fits(prefix, text):

            return [text.strip()]

        separators = [

            r"\n\n+",

            r"\n",

            r"(?<=[.!?])\s+"
        ]

        for separator in separators:

            units = [

                unit.strip()

                for unit in re.split(
                    separator,
                    text
                )

                if unit.strip()
            ]

            if len(units) <= 1:

                continue

            chunks = []

            current = ""

            for unit in units:

                candidate = (

                    f"{current}\n{unit}"

                    if current

                    else unit
                )

                if self.fits(prefix, candidate):

                    current = candidate

                    continue

                if current:

                    chunks.append(current)

                    current = ""

                if self.fits(prefix, unit):

                    current = unit

                else:

                    chunks.extend(

                        self.split_text(
                            unit,
                            prefix
                        )
                    )

            if current:

                chunks.append(current)

            return chunks

        return self.split_by_tokens(
            text,
            prefix
        )

    # ==========================================
    # CHUNK CREATION
    # ==========================================

    def create_chunk(
        self,
        chunk_type: ChunkType,
        content: str,
        source_ids: list[str],
        page_numbers: list[int],
        section_title: str | None = None,
        storage_keys: list[str] | None = None,
        metadata: dict | None = None
    ) -> PreparedChunk:

        content = content.strip()

        token_count = self.count_tokens(content)

        if not content:

            raise ValueError(
                "Chunk vide."
            )

        if token_count > self.chunk_size:

            raise ValueError(
                f"Chunk trop long : {token_count} tokens."
            )

        self.chunk_index += 1

        identity = {

            "document_id":
                self.document_metadata.document_id,

            "revision":
                self.document_metadata.revision,

            "chunk_type":
                chunk_type.value,

            "chunk_index":
                self.chunk_index,

            "source_ids":
                source_ids,

            "content":
                content
        }

        digest = hashlib.sha256(

            json.dumps(

                identity,

                sort_keys=True,

                ensure_ascii=False

            ).encode("utf-8")

        ).hexdigest()[:24]

        chunk_id = f"CHK-{digest}"

        return PreparedChunk(

            chunk_id=chunk_id,

            document_id=(
                self.document_metadata.document_id
            ),

            revision=(
                self.document_metadata.revision
            ),

            chunk_type=chunk_type,

            chunk_index=self.chunk_index,

            content=content,

            token_count=token_count,

            source_ids=list(
                dict.fromkeys(source_ids)
            ),

            page_numbers=sorted(
                set(page_numbers)
            ),

            section_title=section_title,

            equipment_type=(
                self.document_metadata.equipment_type
            ),

            equipment_id=(
                self.document_metadata.equipment_id
            ),

            access_groups=list(
                self.document_metadata.access_groups
            ),

            storage_keys=list(
                dict.fromkeys(storage_keys or [])
            ),

            metadata=metadata or {}
        )

    # ==========================================
    # TEXT CHUNKING
    # ==========================================

    def chunk_text_blocks(
        self,
        blocks: list[LayoutBlock]
    ) -> list[PreparedChunk]:

        chunks = []

        current_blocks = []

        current_section = None

        current_page = None

        def flush():

            if not current_blocks:

                return

            prefix = self.build_prefix(
                current_section
            )

            text = "\n\n".join(

                block.text

                for block in current_blocks
            )

            source_ids = [

                block.source_id

                for block in current_blocks
            ]

            pages = [

                block.page_number

                for block in current_blocks
            ]

            segments = self.split_text(
                text,
                prefix
            )

            for segment in segments:

                chunks.append(

                    self.create_chunk(

                        chunk_type=ChunkType.TEXT,

                        content=self.combine(
                            prefix,
                            segment
                        ),

                        source_ids=source_ids,

                        page_numbers=pages,

                        section_title=current_section,

                        metadata={

                            "chunking_method":
                                "structure_aware",

                            "source_types":
                                sorted({

                                    block.source_type

                                    for block in current_blocks
                                })
                        }
                    )
                )

            current_blocks.clear()

        for block in blocks:

            self.validate_source(block)

            if not block.include_in_chunking:

                continue

            if not block.text.strip():

                continue

            # Ne pas melanger les regions OCR
            # des images avec les paragraphes natifs.

            if block.source_type == "ocr_text":

                flush()

                prefix = self.build_prefix(
                    block.section_title
                )

                for segment in self.split_text(
                    block.text,
                    prefix
                ):

                    chunks.append(

                        self.create_chunk(

                            chunk_type=ChunkType.TEXT,

                            content=self.combine(
                                prefix,
                                segment
                            ),

                            source_ids=[
                                block.source_id
                            ],

                            page_numbers=[
                                block.page_number
                            ],

                            section_title=(
                                block.section_title
                            ),

                            metadata={

                                "chunking_method":
                                    "ocr_text_chunking",

                                "source_type":
                                    "ocr_text"
                            }
                        )
                    )

                continue

            section_changed = (
                block.section_title != current_section
            )

            page_changed = (
                block.page_number != current_page
            )

            if section_changed or page_changed:

                flush()

            current_section = block.section_title

            current_page = block.page_number

            prefix = self.build_prefix(
                current_section
            )

            candidate = "\n\n".join(

                [
                    item.text
                    for item in current_blocks
                ]

                + [block.text]
            )

            if current_blocks and not self.fits(
                prefix,
                candidate
            ):

                flush()

            current_blocks.append(block)

        flush()

        return chunks

    # ==========================================
    # TABLE CHUNKING
    # ==========================================

    def chunk_tables(
        self,
        tables: list[PreparedTable]
    ) -> list[PreparedChunk]:

        chunks = []

        for table in tables:

            self.validate_source(table)

            prefix = self.build_prefix(
                table.section_title
            )

            prefix += (
                f"\nTableau : {table.element_id}"
            )

            current_rows = []

            current_texts = []

            def emit(
                text,
                row_indices,
                fragmented=False
            ):

                chunks.append(

                    self.create_chunk(

                        chunk_type=ChunkType.TABLE,

                        content=self.combine(
                            prefix,
                            text
                        ),

                        source_ids=[
                            table.element_id
                        ],

                        page_numbers=[
                            table.page_number
                        ],

                        section_title=table.section_title,

                        storage_keys=[table.storage_key]
                        if table.storage_key else [],

                        metadata={

                            "chunking_method":
                                "row_based",

                            "row_indices":
                                list(row_indices),

                            "headers":
                                table.headers,

                            "fragmented_row":
                                fragmented
                        }
                    )
                )

            def flush():

                if current_texts:

                    emit(

                        "\n".join(current_texts),

                        current_rows
                    )

                    current_rows.clear()

                    current_texts.clear()

            for row in table.rows:

                row_text = (

                    f"Ligne {row.row_index} : "

                    f"{row.semantic_text}"
                )

                candidate = "\n".join(

                    current_texts + [row_text]
                )

                if self.fits(prefix, candidate):

                    current_texts.append(row_text)

                    current_rows.append(
                        row.row_index
                    )

                    continue

                flush()

                if self.fits(prefix, row_text):

                    current_texts.append(row_text)

                    current_rows.append(
                        row.row_index
                    )

                else:

                    segments = self.split_text(

                        row_text,

                        prefix
                    )

                    for segment in segments:

                        emit(

                            segment,

                            [row.row_index],

                            fragmented=True
                        )

            flush()

        return chunks

    # ==========================================
    # IMAGE CONTEXTUAL CHUNKING
    # ==========================================

    def chunk_images(
        self,
        images: list[EnrichedImage]
    ) -> list[PreparedChunk]:

        chunks = []

        for image in images:

            self.validate_source(image)

            prefix = self.build_prefix(
                image.section_title
            )

            parts = []

            if image.figure_id:

                parts.append(
                    f"Figure : {image.figure_id}"
                )

            if image.caption:

                parts.append(
                    f"Legende : {image.caption}"
                )

            if image.ocr_text:

                parts.append(
                    f"Texte OCR : {image.ocr_text}"
                )

            if not parts:

                parts.append(
                    "Illustration sans legende "
                    "ni texte OCR disponible."
                )

            text = "\n".join(parts)

            source_ids = [
                image.element_id
            ]

            if image.caption_source_id:

                source_ids.append(
                    image.caption_source_id
                )

            if image.section_source_id:

                source_ids.append(
                    image.section_source_id
                )

            source_ids.extend(
                image.ocr_source_ids
            )

            segments = self.split_text(
                text,
                prefix
            )

            for segment in segments:

                chunks.append(

                    self.create_chunk(

                        chunk_type=ChunkType.IMAGE,

                        content=self.combine(
                            prefix,
                            segment
                        ),

                        source_ids=source_ids,

                        page_numbers=[
                            image.page_number
                        ],

                        section_title=image.section_title,

                        storage_keys=[image.storage_key]
                        if image.storage_key else [],

                        metadata={

                            "chunking_method":
                                "contextual_image",

                            "image_element_id":
                                image.element_id,

                            "figure_id":
                                image.figure_id,

                            "caption_score":
                                image.caption_score,

                            "ocr_average_confidence":
                                image.ocr_average_confidence
                        }
                    )
                )

        return chunks

    # ==========================================
    # MULTIMODAL CHUNKING
    # ==========================================

    def chunk_document(
        self,
        blocks: list[LayoutBlock],
        tables: list[PreparedTable],
        images: list[EnrichedImage]
    ) -> list[PreparedChunk]:

        self.chunk_index = 0

        # Les regions OCR deja associees aux
        # images sont indexees dans leurs chunks.

        linked_ocr_ids = {

            source_id

            for image in images

            for source_id in image.ocr_source_ids
        }

        filtered_blocks = [

            block

            for block in blocks

            if not (

                block.source_type == "ocr_text"

                and block.source_id in linked_ocr_ids
            )
        ]

        chunks = []

        chunks.extend(
            self.chunk_text_blocks(filtered_blocks)
        )

        chunks.extend(
            self.chunk_tables(tables)
        )

        chunks.extend(
            self.chunk_images(images)
        )

        return chunks