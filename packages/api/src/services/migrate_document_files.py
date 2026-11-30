"""Copy uploaded S4 files into PostgreSQL before retiring S4."""

import asyncio
import hashlib

from db import Document
from db.database import SessionLocal
from db.models import DocumentFile
from sqlalchemy import select

from ..core.config import settings
from .document import DATABASE_KEY_PREFIX
from .storage import init_storage_service


async def migrate() -> None:
    storage = init_storage_service(settings)
    async with SessionLocal() as session:
        targets = (
            (
                await session.execute(
                    select(Document.id)
                    .where(
                        Document.file_path.is_not(None),
                        ~Document.file_path.startswith(DATABASE_KEY_PREFIX),
                        ~Document.file_path.startswith("/demo/docs/"),
                    )
                    .order_by(Document.id)
                )
            )
            .scalars()
            .all()
        )

    for document_id in targets:
        async with SessionLocal.begin() as session:
            document = await session.get(Document, document_id, with_for_update=True)
            if (
                document is None
                or not document.file_path
                or document.file_path.startswith(DATABASE_KEY_PREFIX)
            ):
                continue
            original = await storage.download_file(document.file_path)
            session.add(DocumentFile(document_id=document_id, data=original))
            document.file_path = f"{DATABASE_KEY_PREFIX}{document.file_path}"
            await session.flush()
            stored = await session.scalar(
                select(DocumentFile.data).where(DocumentFile.document_id == document_id)
            )
            if (
                stored is None
                or hashlib.sha256(stored).digest() != hashlib.sha256(original).digest()
            ):
                raise RuntimeError(f"Document {document_id} failed integrity verification.")
        print(f"Copied and verified document {document_id}.")
    print(f"Checked {len(targets)} S4 uploads. Original objects were retained.")


if __name__ == "__main__":
    asyncio.run(migrate())
