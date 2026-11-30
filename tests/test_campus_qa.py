from unittest.mock import patch
from urllib.error import HTTPError

import pytest

from core.campus_qa import COURSE_CLARIFICATION, NO_INFORMATION, answer_question


@pytest.mark.parametrize(
    "question, expected_source",
    [
        ("I need a room for group study.", "SmartCampus Room Booking Guide"),
        ("Can I reserve a space for a meeting?", "SmartCampus Room Booking Guide"),
        ("The projector is broken.", "SmartCampus Fault Reporting Guide"),
        ("The air conditioning is not working.", "SmartCampus Fault Reporting Guide"),
        ("I need proof that I am enrolled.", "SmartCampus Document Application Guide"),
        ("Where can I get my grades on paper?", "SmartCampus Document Application Guide"),
        ("I missed the lecture. Can I watch it again?", "GCU Demo Learning Resources Guide"),
        ("Where can I find digital books?", "GCU Demo Learning Resources Guide"),
        ("What do I need to complete before taking GCU201?", "GCU Demo Course Catalogue"),
        ("How do I enrol in a course?", "GCU Demo Enrolment Guide"),
    ],
)
def test_natural_question_retrieves_reference(question, expected_source):
    answer, mode, sources, notice = answer_question(question, [], "")
    assert sources == [expected_source]
    assert answer != NO_INFORMATION
    assert mode == "fallback"
    assert not notice


@pytest.mark.parametrize(
    "question",
    ["Is this working?", "What is the weather?", "Can I book a flight?", "What is my final grade?"],
)
def test_unrelated_question_has_no_local_match(question):
    assert answer_question(question, [], "")[0] == NO_INFORMATION


def test_missing_course_requests_clarification():
    assert answer_question("How is it graded?", [], "")[0] == COURSE_CLARIFICATION


def test_course_switch_and_multiple_followups():
    history = []
    for question, expected in [
        ("GCU101 assessment", "final exam 45%"),
        ("What about the final exam?", "final exam 45%"),
        ("Now tell me about GCU 201", "no final exam"),
        ("How is it graded?", "no final exam"),
        ("What about the exam?", "no final exam"),
    ]:
        answer = answer_question(question, history, "")[0]
        assert expected in answer
        history.extend([
            {"role": "user", "content": question},
            {"role": "assistant", "content": answer},
        ])


def test_unknown_course_does_not_call_model():
    with patch("core.campus_qa.urlopen") as request:
        answer = answer_question("GCU999 assessment", [], "test-only")[0]
        assert "no information about GCU999" in answer
        request.assert_not_called()


@pytest.mark.parametrize("status", [401, 402, 429, 500, 503])
def test_model_error_returns_service_reference(status):
    with patch(
        "core.campus_qa.urlopen",
        side_effect=HTTPError("https://api.deepseek.com", status, "", {}, None),
    ):
        answer, mode, sources, notice = answer_question(
            "I need a room for group study.", [], "test-only", True
        )
    assert mode == "fallback"
    assert sources[0]["title"] == "SmartCampus Room Booking Guide"
    assert "My Bookings" in answer
    assert str(status) in notice
