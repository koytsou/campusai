import json
import pytest

from app.routers.quiz import (
    _extract_json_block,
    _validate_llm_quiz_payload,
    _normalize_topic_slug,
)


def test_extract_json_block_strips_markdown_backticks():
    raw = "```json\n{\"questions\": []}\n```"
    result = _extract_json_block(raw)
    assert result == '{"questions": []}'


def test_extract_json_block_handles_array_payload():
    raw = "Before```[1, 2, 3]```after"
    result = _extract_json_block(raw)
    assert json.loads(result) == [1, 2, 3]


def test_validate_llm_quiz_payload_accepts_valid_question():
    payload = {
        "questions": [
            {
                "question": "What is 2+2?",
                "options": {"A": "3", "B": "4", "C": "5", "D": "6"},
                "answer": "B",
                "explanation": "Simple arithmetic",
                "topic": "Basic Math",
            }
        ]
    }

    normalized = _validate_llm_quiz_payload(payload, expected_n=1, include_explanations=True)
    assert normalized[0]["correct_option"] == "B"
    assert normalized[0]["topic"] == "basic_math"


def test_validate_llm_quiz_payload_rejects_invalid_options():
    payload = {
        "questions": [
            {
                "question": "Choose",
                "options": {"A": "1", "B": "2"},
                "answer": "A",
                "topic": "General",
            }
        ]
    }

    with pytest.raises(ValueError):
        _validate_llm_quiz_payload(payload, expected_n=1, include_explanations=False)


def test_normalize_topic_slug_handles_greek_and_spacing():
    assert _normalize_topic_slug("   Δομές Δεδομένων ") == "δομές_δεδομένων"
    assert _normalize_topic_slug("  ") is None
