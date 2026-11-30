from core.campus_qa import RECOMMENDATION_PROMPT, answer_question


def test_recommendation_uses_prerequisites_and_excludes_completed():
    answer, mode, sources, _ = answer_question(
        "I have completed GCU101. Which courses can I take next?", [], "", True
    )
    assert "GCU201 —" in answer
    assert "- GCU101 —" not in answer
    assert "GCU202 requires GCU103" in answer
    assert "self-reported" in answer and sources


def test_recommendation_changes_with_completed_courses():
    answer = answer_question("Completed: GCU103. Recommend courses.", [], "")[0]
    assert "GCU202 —" in answer
    assert "GCU201 requires GCU101" in answer


def test_recommendation_requests_and_accepts_completed_list():
    question = "Which courses can I take next?"
    prompt = answer_question(question, [], "")[0]
    assert prompt == RECOMMENDATION_PROMPT
    history = [{"role":"user","content":question},{"role":"assistant","content":prompt}]
    answer = answer_question("Completed: none", history, "")[0]
    assert "GCU101 —" in answer and "GCU201 requires GCU101" in answer


def test_recommendation_rejects_unknown_or_negative_declarations():
    unknown = answer_question("Completed: GCU999. Recommend courses.", [], "")[0]
    assert "cannot verify" in unknown
    negative = answer_question("I have not completed GCU101. Which courses can I take next?", [], "")[0]
    assert negative == RECOMMENDATION_PROMPT


def test_interest_filters_eligible_options():
    answer, _, references, _ = answer_question(
        "Completed: GCU101. Interested in data analysis. Which courses can I take next?",
        [], "", True,
    )
    assert references[0]["course_options"] == ["GCU201"]
    assert "matches Data analysis" in answer
    assert references[0]["prerequisite_check"]["interest_areas"] == ["Data analysis"]


def test_interest_does_not_override_prerequisite():
    answer, _, references, _ = answer_question(
        "Completed: none. Interest: data analysis. Recommend courses.", [], "", True,
    )
    assert references[0]["course_options"] == ["GCU101"]
    assert "GCU201 requires GCU101" in answer


def test_interest_retained_after_completed_courses_prompt():
    question = "Interested in programming. Which courses can I take next?"
    prompt = answer_question(question, [], "")[0]
    history = [{"role":"user","content":question},{"role":"assistant","content":prompt}]
    answer, _, refs, _ = answer_question("Completed: GCU103", history, "", True)
    assert refs[0]["course_options"] == ["GCU202"]
    assert "matches Programming" in answer


def test_unsupported_interest_requests_supported_direction():
    answer = answer_question("Completed: none. Interest: medicine. Recommend courses.", [], "")[0]
    assert "Please specify an interest" in answer


def test_additional_completed_course_recomputes_options():
    first = "Completed: GCU101. Which courses can I take next?"
    reply = answer_question(first, [], "")[0]
    history = [{"role":"user","content":first},{"role":"assistant","content":reply}]
    answer, mode, refs, _ = answer_question("I have also completed GCU103.", history, "test-only", True)
    assert mode == "fallback"
    assert refs[0]["prerequisite_check"]["completed_courses"] == ["GCU101", "GCU103"]
    assert "GCU201" in refs[0]["course_options"] and "GCU202" in refs[0]["course_options"]
    assert "GCU202 —" in answer


def test_comparison_is_grounded_without_api():
    answer, mode, refs, notice = answer_question("Compare GCU201 and GCU202", [], "test-only", True)
    assert mode == "fallback" and not notice
    rows = refs[0]["course_comparison"]
    assert rows[0]["Prerequisites"] == "GCU101"
    assert rows[1]["Prerequisites"] == "GCU103"
    assert "GCU201" in answer and "GCU202" in answer


def test_comparison_rejects_unknown_and_requests_second_course():
    assert "no information" in answer_question("Compare GCU201 and GCU999", [], "")[0]
    assert "at least two" in answer_question("Compare GCU201", [], "")[0]


def test_corrected_completion_replaces_previous_list():
    history = [{"role": "user", "content": "Completed: GCU101, GCU103. Recommend courses."}]
    correction = "I have not passed GCU103."
    prompt = answer_question(correction, history, "test-only")[0]
    assert prompt == RECOMMENDATION_PROMPT
    history.extend([{"role": "user", "content": correction}, {"role": "assistant", "content": prompt}])
    _, _, refs, _ = answer_question("Completed: GCU101", history, "", True)
    assert refs[0]["prerequisite_check"]["completed_courses"] == ["GCU101"]
    assert "GCU202" not in refs[0]["course_options"]
