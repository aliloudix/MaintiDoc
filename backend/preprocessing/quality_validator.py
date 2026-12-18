from backend.config import CHUNK_SIZE

from backend.schemas.ingestion import DocumentMetadata

from backend.schemas.preprocessing import EnrichedChunk

from backend.preprocessing.tokenizer import BGEM3Tokenizer


class PreparationQualityValidator:

    def __init__(
        self,
        document_metadata: DocumentMetadata,
        source_sha256: str,
        total_pages: int,
        tokenizer: BGEM3Tokenizer
    ):

        self.document_metadata = document_metadata
        self.source_sha256 = source_sha256
        self.total_pages = total_pages
        self.tokenizer = tokenizer

    def validate(
        self,
        chunks: list[EnrichedChunk]
    ) -> dict:

        errors = []
        warnings = []

        seen_ids = set()
        seen_indexes = set()

        if not chunks:

            errors.append("Aucun chunk disponible.")

        for chunk in chunks:

            prefix = chunk.chunk_id

            if chunk.chunk_id in seen_ids:

                errors.append(
                    f"{prefix}: identifiant duplique."
                )

            seen_ids.add(chunk.chunk_id)

            if chunk.chunk_index in seen_indexes:

                errors.append(
                    f"{prefix}: index duplique."
                )

            seen_indexes.add(chunk.chunk_index)

            if not chunk.content.strip():

                errors.append(
                    f"{prefix}: contenu vide."
                )

            if (
                chunk.document_id
                != self.document_metadata.document_id
            ):

                errors.append(
                    f"{prefix}: document invalide."
                )

            if (
                chunk.revision
                != self.document_metadata.revision
            ):

                errors.append(
                    f"{prefix}: revision invalide."
                )

            if chunk.source_sha256 != self.source_sha256:

                errors.append(
                    f"{prefix}: SHA256 invalide."
                )

            if set(chunk.access_groups) != set(
                self.document_metadata.access_groups
            ):

                errors.append(
                    f"{prefix}: droits invalides."
                )

            actual_tokens = self.tokenizer.count_tokens(
                chunk.content
            )

            if actual_tokens != chunk.token_count:

                errors.append(
                    f"{prefix}: comptage des tokens incorrect."
                )

            if not 1 <= actual_tokens <= CHUNK_SIZE:

                errors.append(
                    f"{prefix}: taille invalide "
                    f"({actual_tokens} tokens)."
                )

            if not chunk.source_references:

                errors.append(
                    f"{prefix}: references absentes."
                )

            reference_ids = {

                reference.source_id

                for reference in chunk.source_references
            }

            if reference_ids != set(chunk.source_ids):

                errors.append(
                    f"{prefix}: references incoherentes."
                )

            for page in (
                chunk.page_numbers
                + chunk.reference_pages
            ):

                if not 1 <= page <= self.total_pages:

                    errors.append(
                        f"{prefix}: page invalide {page}."
                    )

            if actual_tokens < 20:

                warnings.append(
                    f"{prefix}: chunk tres court."
                )

        return {

            "is_valid": not errors,

            "status": (
                "failed"
                if errors
                else "passed_with_warnings"
                if warnings
                else "passed"
            ),

            "total_chunks": len(chunks),

            "total_errors": len(errors),

            "total_warnings": len(warnings),

            "errors": errors,

            "warnings": warnings
        }