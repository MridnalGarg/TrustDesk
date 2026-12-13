from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_current_membership
from app.schemas.knowledge import KnowledgeDocumentResponse
from app.schemas.knowledge import KnowledgeSearchRequest
from app.services.knowledge_search_service import KnowledgeSearchService
from app.services.knowledge_service import (
    KnowledgeService,
    MAX_FILE_SIZE,
)

router = APIRouter()


@router.post(
    "/documents",
    response_model=KnowledgeDocumentResponse,
    status_code=201,
)
async def upload_knowledge_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    membership=Depends(get_current_membership),
):
    try:
        # Read at most 1 byte beyond the limit.
        data = await file.read(MAX_FILE_SIZE + 1)

        if len(data) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="File size exceeds the 10 MB limit",
            )

        if not file.filename:
            raise HTTPException(
                status_code=400,
                detail="Filename is required",
            )

        return KnowledgeService(db).upload_document(
            tenant_id=membership.tenant_id,
            file_name=file.filename,
            data=data,
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error

    finally:
        await file.close()

@router.post("/search")
def search_knowledge(
    payload: KnowledgeSearchRequest,
    db: Session = Depends(get_db),
    membership=Depends(get_current_membership),
):
    return KnowledgeSearchService(db).search(
        tenant_id=membership.tenant_id,
        query=payload.query,
        limit=payload.limit,
    )