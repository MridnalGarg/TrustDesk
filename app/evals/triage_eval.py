import json
from pathlib import Path
from uuid import uuid4

from pydantic import ValidationError

from app.core.config import settings
from app.schemas.triage import ModelConfidence, TriageModelOutput
from app.services.llm_adapter import LLMAdapter, LLMAdapterError, OpenAICompatibleAdapter
from app.services.triage_policy import (
    apply_triage_policy,
    calculate_evidence_strength,
    derive_decision_confidence,
)
from app.services.triage_prompt import build_triage_prompt


BASE_DIR = Path(__file__).resolve().parent
DATASET_PATH = BASE_DIR / "triage_dataset.json"
REPORT_PATH = BASE_DIR / "triage_evaluation_report.json"
EVALUATED_FIELDS = (
    "category",
    "intent",
    "priority",
    "sentiment",
    "escalation_required",
)


def load_dataset() -> list[dict[str, object]]:
    with DATASET_PATH.open("r", encoding="utf-8") as file:
        return json.load(file)


def evaluate_case(
    adapter: LLMAdapter,
    case: dict[str, object],
) -> dict[str, object]:
    ticket_text = str(case["text"])
    subject = f"Evaluation case: {case['id']}"
    system_prompt, user_prompt = build_triage_prompt(
        ticket_id=uuid4(),
        subject=subject,
        body=ticket_text,
        activities=[],
    )

    try:
        raw_output = adapter.generate_structured(system_prompt, user_prompt)
        model_output = TriageModelOutput.model_validate_json(raw_output)
    except LLMAdapterError as error:
        return {
            "id": case["id"],
            "passed": False,
            "error_code": error.code,
        }
    except (ValidationError, ValueError):
        return {
            "id": case["id"],
            "passed": False,
            "error_code": "model_output_invalid",
        }

    source_text = f"{subject}\n{ticket_text}"
    model_output.evidence = [
        evidence
        for evidence in model_output.evidence
        if evidence.excerpt in source_text
    ]
    evidence_strength = calculate_evidence_strength(
        evidence.field for evidence in model_output.evidence
    )
    model_confidence = ModelConfidence(
        category=model_output.category_confidence,
        intent=model_output.intent_confidence,
        priority=model_output.priority_confidence,
        sentiment=model_output.sentiment_confidence,
        overall=model_output.overall_confidence,
    )
    decision_confidence = derive_decision_confidence(
        model_confidence,
        evidence_strength,
    )
    priority, escalation_required, escalation_reasons = apply_triage_policy(
        source_text,
        model_output,
        evidence_strength=evidence_strength,
    )
    actual = {
        "category": model_output.category,
        "intent": model_output.intent,
        "priority": priority,
        "sentiment": model_output.sentiment,
        "escalation_required": escalation_required,
    }
    expected = {
        field: case[field]
        for field in EVALUATED_FIELDS
    }
    matches = {
        field: actual[field] == expected[field]
        for field in EVALUATED_FIELDS
    }

    return {
        "id": case["id"],
        "expected": expected,
        "actual": actual,
        "matches": matches,
        "model_confidence": model_confidence.model_dump(mode="json"),
        "evidence_strength": evidence_strength.model_dump(mode="json"),
        "decision_confidence": decision_confidence,
        "escalation_reasons": escalation_reasons,
        "passed": all(matches.values()),
    }


def main() -> None:
    cases = load_dataset()
    if not cases:
        raise ValueError("Triage evaluation dataset is empty")

    adapter = OpenAICompatibleAdapter()
    results = [evaluate_case(adapter, case) for case in cases]
    passed_cases = sum(bool(result["passed"]) for result in results)
    field_accuracy = {
        field: (
            sum(
                bool(result.get("matches", {}).get(field, False))
                for result in results
            )
            / len(results)
        )
        for field in EVALUATED_FIELDS
    }
    report = {
        "model_name": settings.LLM_MODEL_NAME,
        "total_cases": len(results),
        "passed_cases": passed_cases,
        "field_accuracy": field_accuracy,
        "cases": results,
    }

    with REPORT_PATH.open("w", encoding="utf-8") as file:
        json.dump(report, file, indent=2)

    print(f"Triage evaluation: {passed_cases}/{len(results)} cases passed")
    for field, accuracy in field_accuracy.items():
        print(f"{field} accuracy: {accuracy:.3f}")
    print(f"Report: {REPORT_PATH}")


if __name__ == "__main__":
    main()
