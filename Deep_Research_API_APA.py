from urllib import response

from openai import OpenAI, RateLimitError
import os
from dotenv import load_dotenv
from datetime import date
import re
from docx import Document
from pathlib import Path
import time
from datetime import datetime



def apply_numeric_citations(final_report: str, annotations: list):
    """
    Inserts numeric citation markers like [1] into the report text based on annotation spans.

    Returns:
      - report_with_markers (str)
      - references (list[dict]) in citation-number order
    """
    if not final_report or not annotations:
        return final_report, []

    url_to_num: dict[str, int] = {}
    references: list[dict] = []
    inserts: list[tuple[int, str]] = []

    ann_sorted = sorted(
        annotations,
        key=lambda a: (
            getattr(a, "start_index", 10**18),
            getattr(a, "end_index", 10**18),
        ),
    )

    for a in ann_sorted:
        url = (getattr(a, "url", None) or "").strip()
        title = (getattr(a, "title", None) or "Untitled source").strip()

        end = getattr(a, "end_index", None)
        if not isinstance(end, int):
            continue

        if url not in url_to_num:
            num = len(references) + 1
            url_to_num[url] = num
            references.append({"num": num, "title": title, "url": url})
        else:
            num = url_to_num[url]

        inserts.append((end, f"[{num}]"))

    report_chars = final_report
    for idx, marker in sorted(inserts, key=lambda x: x[0], reverse=True):
        if 0 <= idx <= len(report_chars):
            report_chars = report_chars[:idx] + marker + report_chars[idx:]

    return report_chars, references


def format_references_apa_like(references: list[dict]) -> str:
    """
    Creates a simple APA-like references section for web sources.
    (Title. (n.d.). Retrieved YYYY-MM-DD, from URL)
    """
    if not references:
        return "References\n\n(No sources found.)\n"

    today = date.today().isoformat()
    lines = ["References\n"]
    for ref in references:
        num = ref["num"]
        title = ref["title"]
        url = ref["url"]
        lines.append(f"[{num}] {title}. (n.d.). Retrieved {today}, from {url}")
    return "\n".join(lines) + "\n"


def strip_inline_markdown_citations(text: str) -> str:
    """
    Removes markdown-style inline citations like:
      ([site.com](https://example.com/...))
    and cleans up stray punctuation/spaces left behind.
    Keeps numeric markers like [8] intact.
    """
    text = re.sub(r"\(\s*\[[^\]]+\]\([^)]+\)\s*\)", "", text)
    text = re.sub(r"\[[^\]]+\]\([^)]+\)", "", text)
    text = re.sub(r"\(\s*\)", "", text)

    text = re.sub(r"\s+([,.;:!?])", r"\1", text)
    text = re.sub(r"\)\s*([,.;:!?])", r"\1", text)
    text = re.sub(r"([,.;:!?]){2,}", lambda m: m.group(0)[0], text)
    text = re.sub(r"\s*[;:]\s*(\[\d+\])", r"\1", text)

    text = re.sub(r"[ \t]{2,}", " ", text)
    text = re.sub(r"\s+\]", "]", text)
    text = re.sub(r"\[\s+", "[", text)
    text = re.sub(r"[ \t]+\n", "\n", text)

    return text.strip()


def save_report_docx(report_text: str, references_text: str, filename: str | None = None) -> Path:
    out_dir = Path(__file__).resolve().parent
    if filename is None:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"deep_research_report_{ts}.docx"

    out_path = out_dir / filename

    doc = Document()
    doc.add_heading("Deep Research Report", level=1)

    for line in report_text.splitlines():
        doc.add_paragraph(line)

    doc.add_page_break()
    doc.add_heading("References", level=1)
    for line in references_text.splitlines():
        doc.add_paragraph(line)

    doc.save(out_path)
    return out_path



def main():
    load_dotenv()
    client = OpenAI()

    system_message = """You are a professional researcher preparing a 
structured, data driven report. Focus on data-rich insights, use reliable sources, 
and include inline citations."""

    user_query = input("Enter your research question: ").strip()
    if not user_query:
        raise ValueError("Research question cannot be empty.")

    run_id_file = Path(__file__).resolve().parent / "last_response_id.txt"

    def poll_response(response_id: str, poll_s: float = 2.0):
        while True:
            try:
                r = client.responses.retrieve(response_id)
            except RateLimitError as e:
                print(f"Rate limited while polling. Waiting 5s... ({e})")
                time.sleep(5)
                continue

            status = getattr(r, "status", None)
            print(f"Status: {status}")
            if status not in ("queued", "in_progress"):
                return r
            time.sleep(poll_s)

    # Auto-resume if an ID file exists; otherwise start a new background run
    response_id = None
    if run_id_file.exists():
        prev_id = run_id_file.read_text(encoding="utf-8").strip()
        if prev_id:
            print(f"Auto-resuming previous run: {prev_id}")
            response_id = prev_id

    if response_id is None:
        response = client.responses.create(
            model="o3-deep-research-2025-06-26",
            background=True,
            input=[
                {"role": "developer", "content": [{"type": "input_text", "text": system_message}]},
                {"role": "user", "content": [{"type": "input_text", "text": user_query}]},
            ],
            reasoning={"summary": "auto"},
            tools=[{"type": "web_search"}],
            tool_choice="auto",
        )
        response_id = response.id
        run_id_file.write_text(response_id, encoding="utf-8")
        print(f"Started background run. response_id saved to {run_id_file}: {response_id}")

    response = poll_response(response_id)

    try:
        final_report = response.output[-1].content[0].text or ""
    except Exception:
        final_report = getattr(response, "output_text", None) or ""

    print("---Citations---")
    annotations = []
    try:
        last_item = response.output[-1]
        if getattr(last_item, "content", None) and len(last_item.content) > 0:
            annotations = getattr(last_item.content[0], "annotations", []) or []
    except Exception:
        print("No annotations found in the report.")

    report_with_markers, refs = apply_numeric_citations(final_report, annotations)
    report_with_markers = strip_inline_markdown_citations(report_with_markers)

    references_text = format_references_apa_like(refs)

    docx_path = save_report_docx(report_with_markers, references_text)
    print(f"\nSaved Word report to: {docx_path}")

    print("\n" + "=" * 24 + " FINAL REPORT " + "=" * 24 + "\n")
    print(report_with_markers)

    print("\n" + "=" * 24 + " REFERENCES " + "=" * 24 + "\n")
    print(references_text)

    # Optional: intermediate steps
    print("---Intermediate Steps---")

    try:
        reasoning_steps = next(
            item for item in response.output
            if getattr(item, "type", None) == "reasoning"
        )
        print("\n[Found a Reasoning Step]")
        summaries = getattr(reasoning_steps, "summary", None) or []
        if not summaries:
            print(" - (No Summary content found)")
        else:
            for summary_part in summaries:
                print(f" - {getattr(summary_part, 'text', str(summary_part))}")
    except StopIteration:
        print("\nNo reasoning steps found in the response.")
    
     
    def extract_action_details(action):
        if action is None:
            return "unknown", "(details not available)"

        if hasattr(action, "model_dump"):
            action = action.model_dump()

        if not isinstance(action, dict):
            return "unknown", str(action)

        action_type = action.get("type", "unknown")

        if action_type in ("search", "web_search", "search_query"):
            detail = (
                action.get("query")
                or action.get("q")
                or action.get("search_query")
                or action.get("text")
                or "(query not available)"
            )
            return action_type, detail

        if action_type == "open_page":
            return action_type, action.get("url", "(url not available)")

        if action_type == "find_in_page":
            detail = (
                action.get("pattern")
                or action.get("query")
                or action.get("text")
                or "(pattern not available)"
            )
            return action_type, detail

        return action_type, str(action)


    search_steps = [
        item for item in response.output
        if getattr(item, "type", None) == "web_search_call"
    ]

    if not search_steps:
        print("\nNo web search calls found in the response.")
    else:
        print(f"\n[Found {len(search_steps)} Web Search Call(s)]")

        for i, search_step in enumerate(search_steps, start=1):
            action = getattr(search_step, "action", None)
            action_type, detail = extract_action_details(action)

            print(f"\n Web Search #{i}")
            print(f" Action Type: {action_type}")

            if action_type == "open_page":
                print(f" Opened URL: '{detail}'")
            elif action_type == "find_in_page":
                print(f" Find Pattern: '{detail}'")
            else:
                print(f" Query Executed: '{detail}'")

            print(f" Status: {getattr(search_step, 'status', '(status not available)')}")



    try:
        code_step = next(
            item for item in response.output
            if getattr(item, "type", None) == "code_execution"
        )
        print("\n[Found a Code Execution Step]")
        code_input = getattr(code_step, "input", None) or ""
        code_output = getattr(code_step, "output", None) or ""
        print(" Code Input:")
        print(f"```python\n{code_input}\n```")
        print(" Code Output:")
        print(code_output)
    except StopIteration:
        print("\nNo code execution steps found in the response.")

if __name__ == "__main__":
    main()