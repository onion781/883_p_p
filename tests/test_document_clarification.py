import pytest
from core.campus_qa import answer_question, DOCUMENT_CLARIFICATION, DOCUMENT_CHOICES


@pytest.mark.parametrize("question", ["I need a certificate", "How do I apply for a document?", "I want proof"])
def test_ambiguous_document_request_clarifies_without_api(question):
    answer, mode, refs, notice = answer_question(question, [], "test-only", True)
    assert answer == DOCUMENT_CLARIFICATION
    assert mode == "fallback" and not refs and not notice


@pytest.mark.parametrize("label,prompt", DOCUMENT_CHOICES)
def test_document_choice_provides_specific_steps_and_service_link(label, prompt):
    history = [{"role": "assistant", "content": DOCUMENT_CLARIFICATION}]
    answer, mode, refs, _ = answer_question(label, history, "test-only", True)
    assert label in answer and "Select Document Type" in answer
    assert "Submit Application" in answer and "My Application Records" in answer
    assert refs[0]["page"] == "pages/05_document_application.py"
    assert mode == "fallback"
    assert answer_question(prompt, [], "test-only", True)[0] == answer


def test_document_clarification_does_not_capture_status_or_topic_change():
    history = [{"role": "assistant", "content": DOCUMENT_CLARIFICATION}]
    assert answer_question("What is my document application status?", history, "")[0] != DOCUMENT_CLARIFICATION
    answer = answer_question("What is the assessment for GCU101?", history, "")[0]
    assert "20%" in answer and "GCU101" in answer
