import json
import logging
import os
import re
from contextlib import closing
from pathlib import Path

from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from dotenv import load_dotenv

from core.database import get_connection


ROOT = Path(__file__).resolve().parent.parent
KNOWLEDGE_PATH = ROOT / "data" / "campus_qa_knowledge.json"
DEEPSEEK_URL = "https://api.deepseek.com/chat/completions"
NO_INFORMATION = "The demo knowledge base has no information on that topic. Try asking about courses, enrolment, learning resources, campus services or study advice."
LOGGER = logging.getLogger(__name__)
COURSE_CLARIFICATION = "Which course do you mean? Please enter its course code or name, or ask to see the course catalogue."


def get_api_key():
    load_dotenv(ROOT / ".env")
    return os.getenv("DEEPSEEK_API_KEY", "").strip()


def search_knowledge(question, knowledge):
    query = re.sub(r"\bgcu[\s-]*(\d{3})\b", r"gcu\1", question.casefold())
    course_codes = set(re.findall(r"\bgcu\d{3}\b", query))
    ranked = []
    for entry in knowledge:
        code = entry.get("course_code", "").casefold()
        if code and course_codes and code not in course_codes:
            continue
        score = max(
            (len(keyword) for keyword in entry["keywords"]
             if re.search(r"(?<![a-z0-9])" + re.escape(keyword) + r"(?![a-z0-9])", query)),
            default=0,
        )
        code_match = code in course_codes
        if code_match or score:
            ranked.append(((code_match, score), entry))
    ranked.sort(key=lambda match: match[0], reverse=True)
    return [entry for _, entry in ranked]


def ask_deepseek(api_key, question, history, references):
    context = "\n".join(f"{entry['category']}: {entry['answer']}" for entry in references)
    instructions = (
        "You are the SmartCampus assistant for the GlobalConnect University (GCU) project demo. Always respond in English, even if the question is in another language. Use the conversation history to understand follow-up questions. "
        "Respond naturally to greetings. Base campus facts only on the demonstration materials below. Check prerequisite relationships against the supplied material and correct any conflicting claims in earlier assistant messages. For general learning questions, you may provide practical study advice and explain concepts using general knowledge. Identify this as general study guidance and never present it as GCU policy. Ask a brief follow-up when a study plan or explanation needs more details. "
        "Keep answers concise, usually under 100 words, unless the user requests more detail. "
        "For service instructions, give 3 to 4 short numbered steps focused on the requested task. "
        "Include essential restrictions needed for the task. Leave cancellation and other optional details for follow-up questions unless requested. "
        "Answer a narrow follow-up directly without repeating the full earlier answer. "
        "If the materials are insufficient, say so. Present all campus details as demo information. "
        "For live availability or personal request status, direct the user to the relevant service page. Describe only the actions supported by the reference material. Do not invent dates, links, policies or course details.\n\n" + context
    )
    messages = [{"role": "system", "content": instructions}]
    messages.extend({"role": row["role"], "content": row["content"][:2000]} for row in history[-6:])
    messages.append({"role": "user", "content": question})
    body = {
        "model": "deepseek-flash",
        "messages": messages,
        "thinking": {"type": "disabled"},
        "max_tokens": 1200,
    }
    request = Request(
        DEEPSEEK_URL,
        data=json.dumps(body).encode("utf-8"),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=30) as response:
        choice = json.load(response)["choices"][0]
    answer = choice["message"]["content"]
    if choice["finish_reason"] != "stop" or not isinstance(answer, str) or not answer.strip():
        raise ValueError("No completed DeepSeek answer")
    return answer.strip()


def format_references(entries, include_details):
    if include_details:
        return [
            {"title": entry["source"], "topic": entry["category"], "content": entry["answer"], "page": entry.get("page")}
            for entry in entries
        ]
    return list(dict.fromkeys(entry["source"] for entry in entries))


RECOMMENDATION_PROMPT = (
    "Which GCU courses have you completed? "
    "Reply with 'Completed: GCU101, GCU103' or 'Completed: none'. "
    "I will check the demo prerequisites using your self-reported list."
)


def recommend_courses(question, knowledge, include_details):
    completed_match = re.search(
        r"\b(?:completed|passed|finished)\s*:?\s*(.+?)(?=[.?!;]|\b(?:which|what|can|recommend)\b|$)",
        question, re.IGNORECASE,
    )
    if not completed_match:
        return RECOMMENDATION_PROMPT, "fallback", [], ""
    declaration = completed_match.group(1).strip()
    completed = {
        "GCU" + code for code in re.findall(r"\bgcu[\s-]*(\d{3})\b", declaration.casefold())
    }
    if not completed and declaration.casefold() not in {"none", "no courses", "nothing"}:
        return RECOMMENDATION_PROMPT, "fallback", [], ""
    if re.search(r"\b(not|except|failed)\b", declaration.casefold()) or re.search(
        r"\b(not|haven't|never)\s+(?:yet\s+)?(?:completed|passed|finished)\b",
        question.casefold(),
    ):
        return RECOMMENDATION_PROMPT, "fallback", [], ""

    courses = [entry for entry in knowledge if entry.get("course_code")]
    unknown = completed - {entry["course_code"] for entry in courses}
    if unknown:
        return (
            "I cannot verify demo prerequisites for " + ", ".join(sorted(unknown))
            + ". Please provide completed courses from the GCU demo catalogue.",
            "fallback", [], "",
        )
    interests = set()
    interest_match = re.search(
        r"\b(?:interested in|interests?\s*:)\s*([^.!?;]+)", question, re.IGNORECASE
    )
    if interest_match:
        declared_interest = interest_match.group(1).casefold()
        aliases = {
            "Data analysis": ("data analysis", "data analytics", "data visualisation", "data visualization"),
            "Programming": ("programming", "coding", "web development"),
            "Databases": ("database", "databases", "sql"),
            "Business": ("business",),
            "Academic communication": ("academic communication", "writing", "communication"),
            "Project management": ("project management",),
        }
        for area, terms in aliases.items():
            if any(re.search(r"\b" + re.escape(term) + r"\b", declared_interest) for term in terms):
                interests.add(area)
        if not interests or re.search(r"\b(not|except)\b", declared_interest):
            return (
                "Please specify an interest from: " + ", ".join(aliases)
                + ". You can include more than one direction.",
                "fallback", [], "",
            )
        courses = [entry for entry in courses if interests.intersection(entry["interest_areas"])]

    eligible = []
    blocked = []
    for entry in courses:
        if entry["course_code"] in completed:
            continue
        missing = set(entry["prerequisites"]) - completed
        if missing:
            blocked.append(entry["course_code"] + " requires " + ", ".join(sorted(missing)))
        else:
            eligible.append(entry)
    lines = [
        "Demo course options based on your self-reported completed courses: "
        + (", ".join(sorted(completed)) if completed else "none") + ".",
        "",
        "Courses meeting the demo prerequisites:",
    ]
    if interests:
        lines.insert(1, "Interest filter: " + ", ".join(sorted(interests)) + ".")
    for entry in sorted(eligible, key=lambda item: (not bool(item["prerequisites"]), item["course_code"])):
        reason = (
            "you reported completing " + ", ".join(entry["prerequisites"])
            if entry["prerequisites"] else "no demo prerequisites"
        )
        if interests:
            reason += "; matches " + ", ".join(sorted(interests.intersection(entry["interest_areas"])))
        lines.append("- " + entry["course_code"] + " — " + entry["category"] + ": " + reason + ".")
    if not eligible:
        lines.append("No additional courses meet the selected interest and demo prerequisites." if interests else "No additional courses meet the supplied demo prerequisites.")
    if blocked:
        lines.extend(["", "Requirements still to complete:", *("- " + text + "." for text in blocked)])
    lines.extend([
        "",
        "Already completed courses are excluded. This checks fictional demo prerequisites only. "
        "Availability, timetable clashes, degree requirements and official enrolment approval are not checked.",
    ])
    references = format_references(courses, include_details)
    if include_details and references:
        prerequisite_checks = []
        for entry in courses:
            if not entry["prerequisites"]:
                continue
            missing = sorted(set(entry["prerequisites"]) - completed)
            if entry["course_code"] in completed:
                result = "Already completed"
            elif missing:
                result = "Missing: " + ", ".join(missing)
            else:
                result = "Prerequisites met"
            prerequisite_checks.append({
                "Course": entry["course_code"] + " — " + entry["category"],
                "Required courses": ", ".join(entry["prerequisites"]),
                "Reported completed": ", ".join(
                    sorted(set(entry["prerequisites"]) & completed)
                ) or "None",
                "Result": result,
            })
        references[0]["prerequisite_check"] = {
            "completed_courses": sorted(completed),
            "interest_areas": sorted(interests),
            "checks": prerequisite_checks,
        }
        references[0]["course_options"] = [
            entry["course_code"] for entry in sorted(
                eligible, key=lambda item: (not bool(item["prerequisites"]), item["course_code"])
            )
        ]
    return "\n".join(lines), "fallback", references, ""


DOCUMENT_CLARIFICATION = "Which document do you need? Choose Academic Transcript, Enrolment Certificate or Degree Certificate below, or describe what you need it for."
DOCUMENT_CHOICES = (
    ("Academic Transcript", "How do I apply for an academic transcript?"),
    ("Enrolment Certificate", "How do I apply for an enrolment certificate?"),
    ("Degree Certificate", "How do I apply for a degree certificate?"),
)


def answer_question(question, history, api_key, include_reference_details=False):
    with KNOWLEDGE_PATH.open(encoding="utf-8") as file:
        knowledge = json.load(file)

    document_types = (
        ("Academic Transcript", r"transcript|academic record|official grades|grades on paper|成绩单"),
        ("Enrolment Certificate", r"enrol(?:l)?ment certificate|certificate of enrol(?:l)?ment|proof of enrol(?:l)?ment|proof that i(?: am|'m) enrolled|在读证明|在学证明"),
        ("Degree Certificate", r"degree certificate|学位证明|毕业证明"),
    )
    selected_documents = [label for label, pattern in document_types if re.search(pattern, question, re.IGNORECASE)]
    document_request = re.search(
        r"\b(?:apply|application|request|need|want|obtain|get)\b.*\b(?:certificate|document|proof)\b|申请.*(?:证明|文件)|需要.*证明",
        question, re.IGNORECASE,
    )
    asks_status = re.search(r"\b(?:status|progress|pending|issued|reference|track)\b|进度|状态", question, re.IGNORECASE)
    if document_request and not selected_documents and not asks_status:
        return DOCUMENT_CLARIFICATION, "fallback", [], ""
    # After a choice, give exact page instructions without relying on a model call.
    following_document_prompt = bool(history and history[-1]["role"] == "assistant" and history[-1]["content"] == DOCUMENT_CLARIFICATION)
    if len(selected_documents) == 1 and not asks_status and (document_request or following_document_prompt or re.search(r"\b(?:apply|request)\b", question, re.IGNORECASE)):
        guide = next(entry for entry in knowledge if entry["source"] == "SmartCampus Document Application Guide")
        answer = (
            "To apply for an **" + selected_documents[0] + "**:\n\n"
            "1. Open **Document Application** using the service link below.\n"
            "2. Select **" + selected_documents[0] + "** under **Select Document Type**.\n"
            "3. Choose **Digital** or **Printed**, then enter your **Applicant Name** and **Contact Email**.\n"
            "4. Select **Submit Application** and keep your **APP reference**.\n"
            "5. Check **My Application Records** for the current status.\n\n"
            "This assistant provides instructions; it does not submit an application or confirm approval."
        )
        return answer, "fallback", format_references([guide], include_reference_details), ""

    # Keep comparison facts deterministic and save the same table with the answer.
    comparison_codes = list(dict.fromkeys(
        "GCU" + code for code in re.findall(r"\bgcu[\s-]*(\d{3})\b", question.casefold())
    ))
    if re.search(r"\b(compare|comparison|versus|vs)\b", question, re.IGNORECASE):
        catalogue = {entry["course_code"]: entry for entry in knowledge if entry.get("course_code")}
        unknown = [code for code in comparison_codes if code not in catalogue]
        if unknown:
            return "The demo catalogue has no information about " + ", ".join(unknown) + ". Please choose courses from the demo catalogue.", "fallback", [], ""
        if len(comparison_codes) < 2:
            return "Which courses would you like to compare? Please enter at least two course codes, for example GCU201 and GCU202.", "fallback", [], ""
        entries = [catalogue[code] for code in comparison_codes]
        rows = []
        for entry in entries:
            overview, _, assessment = entry["answer"].partition("Assessment:")
            rows.append({
                "Course": entry["course_code"] + " — " + entry["category"],
                "Learning focus": overview.split(". ", 1)[-1].split("Prerequisite", 1)[0].split("No prerequisites", 1)[0].strip(),
                "Prerequisites": ", ".join(entry["prerequisites"]) or "None",
                "Assessment": assessment.strip() or "Not provided in the demo materials",
                "Interest areas": ", ".join(entry.get("interest_areas", [])),
            })
        refs = format_references(entries, include_reference_details)
        if include_reference_details:
            refs[0]["course_comparison"] = rows
        # A text table also preserves the comparison for API history and plain clients.
        lines = ["Demo course comparison:", "", "| Course | Prerequisites | Assessment | Interest areas |", "|---|---|---|---|"]
        for row in rows:
            lines.append("| " + " | ".join(row[key] for key in ("Course", "Prerequisites", "Assessment", "Interest areas")) + " |")
        lines.extend(["", "These are fictional GCU demo courses. Check official availability and enrolment requirements on the relevant service page."])
        return "\n".join(lines), "fallback", refs, ""

    if re.search(r"\b(?:not|haven't|have not|never)\s+(?:yet\s+)?(?:completed|passed|finished)\b|\b(?:was wrong|made a mistake|correction|actually failed)\b", question, re.IGNORECASE):
        return RECOMMENDATION_PROMPT, "fallback", [], ""

    additional_completion = re.search(
        r"\balso\s+(?:completed|passed|finished)\b", question, re.IGNORECASE
    )
    if additional_completion:
        declarations = [question]
        for row in reversed(history):
            if row["role"] != "user":
                continue
            if re.search(r"\b(?:completed|passed|finished)\b", row["content"], re.IGNORECASE):
                declarations.append(row["content"])
                if not re.search(r"\balso\s+(?:completed|passed|finished)\b", row["content"], re.IGNORECASE):
                    break
        completed_codes = set()
        for declaration in declarations:
            checked = recommend_courses(declaration, knowledge, True)
            if checked[2] and "prerequisite_check" in checked[2][0]:
                completed_codes.update(checked[2][0]["prerequisite_check"]["completed_courses"])
            else:
                return checked
        combined = "Completed: " + ", ".join(sorted(completed_codes)) + "."
        for declaration in declarations:
            interest = re.search(r"\b(?:interested in|interests?\s*:)\s*([^.!?;]+)", declaration, re.IGNORECASE)
            if interest:
                combined += " Interest: " + interest.group(1)
                break
        return recommend_courses(combined, knowledge, include_reference_details)

    recommendation_request = re.search(
        r"\b(recommend|recommendation|recommendations)\b.*\bcourses?\b"
        r"|\b(?:which|what)\s+courses?\b.*\b(?:take|next|eligible)\b"
        r"|\bnext\s+courses?\b",
        question.casefold(),
    )
    answering_course_prompt = bool(
        history and history[-1]["role"] == "assistant"
        and history[-1]["content"].endswith(RECOMMENDATION_PROMPT)
    )
    if recommendation_request or answering_course_prompt:
        recommendation_question = question
        if answering_course_prompt and not re.search(r"\b(?:interested in|interests?\s*:)", question, re.IGNORECASE):
            prior_question = next((row["content"] for row in reversed(history[:-1]) if row["role"] == "user"), "")
            prior_interest = re.search(r"\b(?:interested in|interests?\s*:)\s*([^.!?;]+)", prior_question, re.IGNORECASE)
            if prior_interest:
                recommendation_question += ". Interest: " + prior_interest.group(1)
        return recommend_courses(recommendation_question, knowledge, include_reference_details)

    requested_codes = {
        "GCU" + digits for digits in re.findall(r"\bgcu[\s-]*(\d{3})\b", question.casefold())
    }
    known_codes = {entry["course_code"] for entry in knowledge if entry.get("course_code")}
    unknown_codes = sorted(requested_codes - known_codes)
    if unknown_codes:
        answer = (
            "The demo knowledge base has no information about " + ", ".join(unknown_codes)
            + ". Available demo courses are " + ", ".join(sorted(known_codes)) + "."
        )
        return answer, "fallback", [], ""

    matches = search_knowledge(question, knowledge)
    current_codes = re.findall(r"\bgcu[\s-]*(\d{3})\b", question.casefold())
    study_guidance = any(entry.get("kind") == "study_guidance" for entry in matches)
    previous_courses = []
    if not study_guidance and not current_codes and not any(entry.get("course_code") for entry in matches):
        for row in reversed(history[-6:]):
            if row["role"] != "user":
                continue
            candidates = search_knowledge(row["content"], knowledge)
            previous_courses = [entry for entry in candidates if entry.get("course_code")]
            explicit_course = re.search(r"\bgcu[\s-]*\d{3}\b", row["content"].casefold())
            if previous_courses or explicit_course:
                break
        if previous_courses and (not matches or matches[0]["category"] == "Course catalogue") and (matches or re.search(r"\b(it|its|there|that course|this course|exam|exams|grading|prerequisite)\b", question.casefold())):
            matches = previous_courses + matches
    course_entries = [entry for entry in matches if entry.get("course_code")]
    asks_course_detail = re.search(
        r"\b(assessment|assessments|exam|exams|prerequisite|prerequisites|grading|graded|grade breakdown|entry requirements|prior study)\b",
        question.casefold(),
    )
    asks_singular_follow_up = re.search(
        r"\b(it|its|that course|this course)\b", question.casefold()
    )
    if not study_guidance and not requested_codes and (
        (asks_course_detail and len(course_entries) != 1)
        or (asks_singular_follow_up and len(previous_courses) > 1)
    ):
        return COURSE_CLARIFICATION, "fallback", [], ""

    notice = ""
    if api_key:
        references = matches or knowledge
        try:
            answer = ask_deepseek(api_key, question, history, references)
            return answer, "ai", format_references(matches, include_reference_details), notice
        except HTTPError as error:
            status = error.code
            reason = {
                401: "API key authentication failed", 402: "account balance is insufficient", 403: "access was denied",
                404: "endpoint or model was not found", 429: "request was rate-limited",
            }.get(status, "request failed")
            notice = f"DeepSeek {reason} (HTTP {status})."
        except TimeoutError:
            notice = "The DeepSeek request timed out."
        except URLError as error:
            LOGGER.warning("DeepSeek connection error: %s", type(error.reason).__name__)
            notice = "The connection to DeepSeek timed out." if isinstance(error.reason, TimeoutError) else "Unable to connect to DeepSeek."
        except OSError as error:
            LOGGER.warning("DeepSeek transport error: %s", type(error).__name__)
            notice = "Unable to connect to DeepSeek."
        except (ValueError, KeyError, IndexError, TypeError):
            notice = "DeepSeek did not return a complete response."

    if matches:
        local_answer = matches[0]["answer"]
        query = question.casefold()
        asks_missing_detail = re.search(
            r"\b(tuition|fees?|cost|exam date|exam time|exam location|exam venue)\b"
            r"|\bwhen\b.*\bexam\b|\bwhere\b.*\bexam\b",
            query,
        )
        if matches[0].get("course_code") and asks_missing_detail:
            local_answer = (
                "The demo course materials do not provide tuition fees or exam dates, times and venues. "
                "The available course information is shown below.\n\n" + local_answer
            )
        return local_answer, "fallback", format_references(matches[:1], include_reference_details), notice

    greeting = question.casefold().strip(" \t\r\n,.!?")
    if greeting in {"hi", "hello", "hey", "who are you", "what can you do"}:
        answer = "Hello! I am the campus assistant. You can ask me about courses, enrolment, learning resources, campus services or study advice."
    else:
        answer = NO_INFORMATION
    return answer, "fallback", [], notice


def init_chat_sessions():
    with closing(get_connection()) as connection, connection:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS campus_qa_sessions ("
            "session_id TEXT PRIMARY KEY, username TEXT NOT NULL, title TEXT NOT NULL, "
            "updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
        )


def list_sessions(username):
    with closing(get_connection()) as connection:
        return connection.execute(
            "SELECT session_id, title, updated_at FROM campus_qa_sessions "
            "WHERE username = ? ORDER BY updated_at DESC, rowid DESC", (username,)
        ).fetchall()


def delete_conversation(session_id, username):
    with closing(get_connection()) as connection, connection:
        deleted = connection.execute(
            "DELETE FROM campus_qa_sessions WHERE session_id = ? AND username = ?",
            (session_id, username),
        ).rowcount
        if deleted:
            connection.execute("DELETE FROM chat_messages WHERE session_id = ?", (session_id,))
    return bool(deleted)


def load_messages(session_id, username=None):
    with closing(get_connection()) as connection:
        return connection.execute(
            "SELECT role, content, sources, mode FROM chat_messages WHERE session_id = ? "
            "AND (? IS NULL OR EXISTS (SELECT 1 FROM campus_qa_sessions s "
            "WHERE s.session_id = chat_messages.session_id AND s.username = ?)) ORDER BY id",
            (session_id, username, username),
        ).fetchall()


def save_turn(session_id, question, answer, sources, mode, username=None):
    stored_sources = ""
    if sources and isinstance(sources[0], dict):
        stored_sources = json.dumps({"version": 1, "references": sources}, ensure_ascii=False)
    else:
        stored_sources = ", ".join(sources)
    with closing(get_connection()) as connection, connection:
        if username is not None:
            owner = connection.execute(
                "SELECT username FROM campus_qa_sessions WHERE session_id = ?", (session_id,)
            ).fetchone()
            if owner is not None and owner["username"] != username:
                raise PermissionError("This conversation belongs to another account.")
            if owner is None:
                if connection.execute(
                    "SELECT 1 FROM chat_messages WHERE session_id = ? LIMIT 1", (session_id,)
                ).fetchone():
                    raise PermissionError("This conversation has no verified owner.")
                connection.execute(
                    "INSERT INTO campus_qa_sessions (session_id, username, title) VALUES (?, ?, ?)",
                    (session_id, username, question[:70]),
                )
            connection.execute(
                "UPDATE campus_qa_sessions SET updated_at = CURRENT_TIMESTAMP WHERE session_id = ?",
                (session_id,),
            )
        connection.executemany(
            "INSERT INTO chat_messages (session_id, role, content, sources, mode) VALUES (?, ?, ?, ?, ?)",
            [
                (session_id, "user", question, "", mode),
                (session_id, "assistant", answer, stored_sources, mode),
            ],
        )
