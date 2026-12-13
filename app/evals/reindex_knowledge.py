from app.db.session import SessionLocal
from app.services.knowledge_service import KnowledgeService


def main():
    db = SessionLocal()
    try:
        count = KnowledgeService(db).reindex_ready_documents()
        print(f"Reindexed {count} knowledge chunks.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
