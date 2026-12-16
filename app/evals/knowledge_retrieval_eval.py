import json
from pathlib import Path
from uuid import UUID

from app.db.session import SessionLocal
from app.services.knowledge_search_service import KnowledgeSearchService


BASE_DIR = Path(__file__).resolve().parent
DATASET_PATH = BASE_DIR / "dataset.json"

TOP_K = 5


def load_dataset():
    with open(DATASET_PATH, "r", encoding="utf-8") as file:
        return json.load(file)


def matches_expected_source(result, expected_source):
    if hasattr(result, "tenant_id") and expected_source.get("tenant_id"):
        if str(result.tenant_id) != str(expected_source["tenant_id"]):
            return False

    if hasattr(result, "document_id") and expected_source.get("document_id"):
        if str(result.document_id) != str(expected_source["document_id"]):
            return False

    if result.file_name != expected_source["file_name"]:
        return False

    expected_page = expected_source.get("page_number")
    if (
        expected_page is not None
        and result.page_number != expected_page
    ):
        return False

    expected_section = expected_source.get("section_title")
    if (
        expected_section is not None
        and (result.section_title or "").strip().lower()
        != expected_section.strip().lower()
    ):
        return False

    return True


def evaluate_case(service, test_case):
    response = service.search(
        tenant_id=UUID(test_case["tenant_id"]),
        query=test_case["query"],
        limit=TOP_K,
    )

    retrieved = response.results
    expected_sources = [
        {
            **source,
            "tenant_id": test_case["tenant_id"],
            "document_id": test_case["document_id"],
        }
        for source in test_case["relevant_sources"]
    ]

    # Find the rank of the first relevant result.
    first_relevant_rank = None
    relevant_results = 0
    tenant_leaks = 0

    # Track which expected sources were found.
    matched_expected = set()

    for rank, result in enumerate(retrieved, start=1):
        if str(result.tenant_id) != test_case["tenant_id"]:
            tenant_leaks += 1

        matching_sources = [
            index
            for index, expected in enumerate(expected_sources)
            if matches_expected_source(result, expected)
        ]

        if matching_sources:
            relevant_results += 1

            if first_relevant_rank is None:
                first_relevant_rank = rank

            matched_expected.update(matching_sources)

    precision_at_k = relevant_results / TOP_K

    recall_at_k = (
        len(matched_expected) / len(expected_sources)
        if expected_sources
        else 0.0
    )

    reciprocal_rank = (
        1 / first_relevant_rank
        if first_relevant_rank is not None
        else 0.0
    )

    return {
        "id": test_case["id"],
        "query": test_case["query"],
        "retrieved_count": len(retrieved),
        "precision_at_k": precision_at_k,
        "recall_at_k": recall_at_k,
        "reciprocal_rank": reciprocal_rank,
        "first_relevant_rank": first_relevant_rank,
        "tenant_leaks": tenant_leaks,
        "passed": recall_at_k == 1.0 and tenant_leaks == 0,
        "retrieved_sources": [
            {
                "file_name": result.file_name,
                "tenant_id": str(result.tenant_id),
                "document_id": str(result.document_id),
                "page_number": result.page_number,
                "section_title": result.section_title,
                "relevance_score": result.relevance_score,
            }
            for result in retrieved
        ],
    }


def main():
    dataset = load_dataset()

    if not dataset:
        print("Evaluation dataset is empty.")
        return

    db = SessionLocal()

    try:
        service = KnowledgeSearchService(db)
        case_results = [
            evaluate_case(service, test_case)
            for test_case in dataset
        ]

        total = len(case_results)

        avg_precision = sum(
            result["precision_at_k"]
            for result in case_results
        ) / total

        avg_recall = sum(
            result["recall_at_k"]
            for result in case_results
        ) / total

        mrr = sum(
            result["reciprocal_rank"]
            for result in case_results
        ) / total

        passed = sum(
            1 for result in case_results
            if result["passed"]
        )

        print("\n========== KNOWLEDGE RETRIEVAL EVALUATION ==========")
        print(f"Test cases:       {total}")
        print(f"Passed:           {passed}/{total}")
        print(f"Precision@{TOP_K}:     {avg_precision:.3f}")
        print(f"Recall@{TOP_K}:        {avg_recall:.3f}")
        print(f"MRR:              {mrr:.3f}")
        print("====================================================\n")

        for result in case_results:
            status = "PASS" if result["passed"] else "FAIL"

            print(f"[{status}] {result['id']}")
            print(f"Question: {result['query']}")
            print(
                f"Recall@{TOP_K}: {result['recall_at_k']:.3f} | "
                f"Precision@{TOP_K}: {result['precision_at_k']:.3f} | "
                f"RR: {result['reciprocal_rank']:.3f}"
            )

            if not result["passed"]:
                print("Retrieved sources:")
                for source in result["retrieved_sources"]:
                    print(
                        f"  - {source['file_name']} | "
                        f"Page: {source['page_number']} | "
                        f"Section: {source['section_title']}"
                    )

            print()

        report_path = BASE_DIR / "evaluation_report.json"

        with open(report_path, "w", encoding="utf-8") as file:
            json.dump(
                {
                    "top_k": TOP_K,
                    "total_cases": total,
                    "passed_cases": passed,
                    "precision_at_k": avg_precision,
                    "recall_at_k": avg_recall,
                    "mrr": mrr,
                    "cases": case_results,
                },
                file,
                indent=2,
            )

        print(f"Detailed report saved to: {report_path}")

    finally:
        db.close()


if __name__ == "__main__":
    main()