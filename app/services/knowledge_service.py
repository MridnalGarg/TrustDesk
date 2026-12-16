import hashlib
import io
import uuid
import zipfile
from pathlib import Path
from uuid import UUID
import re
import fitz
from dataclasses import dataclass

import tiktoken

from docx import Document
from pypdf import PdfReader
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.knowledge_document import KnowledgeDocument
from app.models.knowledge_chunk import KnowledgeChunk
from app.services.embedding_adapter import SentenceTransformerEmbeddingAdapter


MAX_FILE_SIZE = 10 * 1024 * 1024

TARGET_CHUNK_TOKENS = 500
MAX_CHUNK_TOKENS = 700
OVERLAP_TOKENS = 75

# A general-purpose approximation of the number of tokens in a string.
TOKENIZER = tiktoken.get_encoding("cl100k_base")


@dataclass
class TextBlock:
    text: str
    page_number: int | None = None
    section_title: str | None = None

def is_section_heading(text: str) -> bool:
    text = text.strip()

    if not text or len(text) > 100:
        return False

    canonical = re.sub(r"[^A-Za-z0-9 ]", "", text).strip()
    return canonical.isupper() and any(character.isalpha() for character in canonical)


def normalize_heading(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9 ]", "", text).strip()

def extract_pdf_blocks(data: bytes) -> list[TextBlock]:
    """Extract PDF text using layout and font metadata."""

    blocks = []

    document = fitz.open(stream=data, filetype="pdf")

    if document.is_encrypted:
        raise ValueError("Password-protected PDFs are not supported")

    current_section = None

    for page_number, page in enumerate(document, start=1):
        page_dict = page.get_text("dict")

        spans = []

        for block in page_dict["blocks"]:
            if "lines" not in block:
                continue

            for line in block["lines"]:
                line_text = "".join(
                    span["text"] for span in line["spans"]
                ).strip()

                if not line_text:
                    continue

                max_font_size = max(
                    span["size"] for span in line["spans"]
                )

                is_bold = any(
                    span["flags"] & 16
                    for span in line["spans"]
                )

                spans.append({
                    "text": line_text,
                    "font_size": max_font_size,
                    "is_bold": is_bold,
                })

        if not spans:
            native_text = ""
        else:
            native_text = "\n".join(item["text"] for item in spans)

        alphabetic_count = sum(character.isalpha() for character in native_text)

        if len(native_text.strip()) < 40 or alphabetic_count < 20:
            try:
                text_page = page.get_textpage_ocr(
                    language=settings.OCR_LANGUAGE,
                    full=True,
                )
                ocr_text = page.get_text("text", textpage=text_page)
            except RuntimeError:
                ocr_text = ""

            spans = [
                {
                    "text": line.strip(),
                    "font_size": 10,
                    "is_bold": False,
                }
                for line in ocr_text.splitlines()
                if line.strip()
            ]

        if not spans:
            continue

        body_font_size = sorted(
            item["font_size"] for item in spans
        )[len(spans) // 2]

        for item in spans:
            text = item["text"]

            # Conservative heading detection.
            is_heading = (
                len(text) <= 100
                and (
                    item["font_size"] > body_font_size * 1.15
                    or (
                        item["is_bold"]
                        and text.isupper()
                        and any(char.isalpha() for char in text)
                    )
                    or is_section_heading(text)
                )
            )

            if is_heading:
                current_section = normalize_heading(text)
                continue

            blocks.append(
                TextBlock(
                    text=text,
                    page_number=page_number,
                    section_title=current_section,
                )
            )

    document.close()

    return blocks


def validate_and_extract(data: bytes, file_type: str) -> list[TextBlock]:
    """Extract text while preserving available source structure."""

    blocks = []

    if file_type == "pdf":
        if not data.startswith(b"%PDF-"):
            raise ValueError("Invalid PDF file")

        blocks = extract_pdf_blocks(data)

    elif file_type == "docx":
        if not data.startswith(b"PK"):
            raise ValueError("Invalid DOCX file")

        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                names = archive.namelist()

                if (
                    "word/document.xml" not in names
                    or len(names) > 1000
                    or sum(item.file_size for item in archive.infolist())
                    > 50 * 1024 * 1024
                ):
                    raise ValueError("Invalid or oversized DOCX file")

        except zipfile.BadZipFile as error:
            raise ValueError("Invalid DOCX file") from error

        document = Document(io.BytesIO(data))
        current_section = None

        for paragraph in document.paragraphs:
            text = paragraph.text.strip()

            if not text:
                continue

            if paragraph.style and paragraph.style.name.startswith("Heading"):
                current_section = text
                continue

            blocks.append(
                TextBlock(
                    text=text,
                    section_title=current_section,
                )
            )

    elif file_type == "txt":
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise ValueError("TXT files must use UTF-8 encoding") from error

        for paragraph in re.split(r"\n\s*\n", text):
            paragraph = paragraph.strip()

            if paragraph:
                blocks.append(TextBlock(text=paragraph))

    else:
        raise ValueError("Unsupported file type")

    if not blocks:
        raise ValueError(
            "No extractable text found. Scanned PDFs are not supported yet."
        )

    return blocks



def create_chunks(blocks: list[TextBlock]) -> list[dict]:
    """Create token-limited chunks without crossing section boundaries."""

    units = []

    for block in blocks:
        sentences = re.split(r"(?<=[.!?])\s+", block.text.strip())

        for sentence in sentences:
            sentence = sentence.strip()

            if not sentence:
                continue

            tokens = TOKENIZER.encode(sentence)

            while len(tokens) > MAX_CHUNK_TOKENS:
                units.append({
                    "tokens": tokens[:MAX_CHUNK_TOKENS],
                    "page_number": block.page_number,
                    "section_title": block.section_title,
                })
                tokens = tokens[MAX_CHUNK_TOKENS:]

            if tokens:
                units.append({
                    "tokens": tokens,
                    "page_number": block.page_number,
                    "section_title": block.section_title,
                })

    chunks = []
    current_tokens = []
    current_page = None
    current_section = None

    def save_chunk():
        nonlocal current_tokens

        if not current_tokens:
            return

        chunks.append({
            "content": TOKENIZER.decode(current_tokens),
            "page_number": current_page,
            "section_title": current_section,
        })

        current_tokens = []

    for unit in units:
        unit_tokens = unit["tokens"]

        # Never combine content from different pages or sections.
        boundary_changed = (
            current_tokens
            and (
                unit["page_number"] != current_page
                or unit["section_title"] != current_section
            )
        )

        if boundary_changed:
            save_chunk()

        if not current_tokens:
            current_page = unit["page_number"]
            current_section = unit["section_title"]

        if (
            len(current_tokens) + len(unit_tokens) > TARGET_CHUNK_TOKENS
            and current_tokens
        ):
            save_chunk()

        # Preserve overlap within the same section.
        if not current_tokens:
            current_page = unit["page_number"]
            current_section = unit["section_title"]

        if chunks and not current_tokens:
            previous = chunks[-1]

            same_section = (
                previous["page_number"] == current_page
                and previous["section_title"] == current_section
            )

            if same_section:
                overlap = TOKENIZER.encode(previous["content"])[
                    -OVERLAP_TOKENS:
                ]
                current_tokens.extend(overlap)

        while unit_tokens:
            available = MAX_CHUNK_TOKENS - len(current_tokens)

            if available <= 0:
                save_chunk()
                current_page = unit["page_number"]
                current_section = unit["section_title"]
                continue

            piece = unit_tokens[:available]
            current_tokens.extend(piece)
            unit_tokens = unit_tokens[available:]

            if unit_tokens:
                save_chunk()
                current_page = unit["page_number"]
                current_section = unit["section_title"]

    save_chunk()

    return chunks


def validate_extraction_quality(
    blocks: list[TextBlock],
    chunks: list[dict],
) -> list[dict]:
    combined = "\n".join(block.text for block in blocks)

    if len(combined.strip()) < 40:
        raise ValueError("Extracted text is too short")

    alphabetic_count = sum(
        character.isalpha()
        for character in combined
    )

    if alphabetic_count < 20:
        raise ValueError("Extracted text contains too few alphabetic characters")

    alphabetic_ratio = alphabetic_count / max(len(combined), 1)
    if alphabetic_ratio < 0.35:
        raise ValueError("Extracted text appears corrupted or unreadable")

    replacement_count = combined.count("\ufffd")
    if replacement_count > 10:
        raise ValueError("Extracted text contains excessive replacement characters")

    usable_chunks = []

    for chunk in chunks:
        content = chunk["content"].strip()
        alphabetic_count = sum(character.isalpha() for character in content)
        if len(content) >= 20 and alphabetic_count >= 10:
            usable_chunks.append(chunk)

    if not usable_chunks:
        raise ValueError("No usable text chunks were generated")

    return usable_chunks

class KnowledgeService:

    def __init__(self, db: Session):
        self.db = db

    def reindex_ready_documents(self) -> int:
        documents = (
            self.db.query(KnowledgeDocument)
            .filter(
                KnowledgeDocument.status == "ready",
            )
            .all()
        )
        adapter = SentenceTransformerEmbeddingAdapter()
        reindexed = 0

        for document in documents:
            chunks = (
                self.db.query(KnowledgeChunk)
                .filter(
                    KnowledgeChunk.document_id == document.id,
                    KnowledgeChunk.tenant_id == document.tenant_id,
                )
                .order_by(KnowledgeChunk.chunk_index)
                .all()
            )
            if not chunks:
                continue

            embeddings = adapter.embed_documents([
                chunk.content
                for chunk in chunks
            ])

            if len(embeddings) != len(chunks):
                raise RuntimeError(
                    f"Embedding count mismatch for document {document.id}"
                )

            for chunk, embedding in zip(chunks, embeddings):
                chunk.embedding = embedding

            self.db.commit()
            reindexed += len(chunks)

        return reindexed

    def upload_document(
        self,
        tenant_id: UUID,
        file_name: str,
        data: bytes,
    ) -> KnowledgeDocument:

        extension = Path(file_name).suffix.lower().lstrip(".")

        if extension not in {"pdf", "docx", "txt"}:
            raise ValueError("Only PDF, DOCX, and TXT files are allowed")

        if not data:
            raise ValueError("Uploaded file is empty")

        if len(data) > MAX_FILE_SIZE:
            raise ValueError("File size exceeds the 10 MB limit")

        file_hash = hashlib.sha256(data).hexdigest()
        document_id = uuid.uuid4()

        storage_dir = Path(settings.KNOWLEDGE_STORAGE_DIR) / str(tenant_id)
        storage_dir.mkdir(parents=True, exist_ok=True)

        # Never use the original filename as the storage filename.
        storage_path = storage_dir / f"{document_id}.{extension}"

        document = None

        try:
            # Save the original binary file unchanged.
            storage_path.write_bytes(data)

            document = KnowledgeDocument(
                id=document_id,
                tenant_id=tenant_id,
                file_name=Path(file_name).name[:255],
                storage_location=str(storage_path),
                file_type=extension,
                file_size=len(data),
                file_hash=file_hash,
                status="uploaded",
            )

            self.db.add(document)
            self.db.commit()
            self.db.refresh(document)

        except Exception:
            self.db.rollback()
            storage_path.unlink(missing_ok=True)
            raise

        try:
            document.status = "processing"
            self.db.commit()

            text_blocks = validate_and_extract(data, extension)
            chunks = create_chunks(text_blocks)

            if not chunks:
                raise ValueError("No usable text chunks were generated")

            chunks = validate_extraction_quality(text_blocks, chunks)

            embedding_adapter = SentenceTransformerEmbeddingAdapter()
            embeddings = embedding_adapter.embed_documents([
                chunk["content"]
                for chunk in chunks
            ])

            if len(embeddings) != len(chunks):
                raise RuntimeError("Embedding generation returned an invalid chunk count")

            self.db.add_all([
                KnowledgeChunk(
                    tenant_id=tenant_id,
                    document_id=document.id,
                    chunk_index=index,
                    content=chunk["content"],
                    page_number=chunk["page_number"],
                    section_title=chunk["section_title"],
                    embedding=embeddings[index],
                )
                for index, chunk in enumerate(chunks)
            ])

            document.status = "ready"
            document.error_message = None
            self.db.commit()
            self.db.refresh(document)

            return document

        except Exception as error:
            self.db.rollback()

            # Keep the original file for diagnosis or reprocessing.
            document = self.db.get(KnowledgeDocument, document_id)

            if document is not None:
                document.status = "failed"
                document.error_message = str(error)[:2000]
                self.db.commit()
                self.db.refresh(document)

            return document
