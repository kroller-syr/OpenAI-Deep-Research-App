# OpenAI Deep Research CLI (APA-Style Citations + DOCX Export)

A terminal-based Deep Research app built on the OpenAI **Responses API**.  
It prompts for a research question, runs a Deep Research request with web search, then produces a polished report with **numeric in-text citations** and an **APA-style References** section. The final output is printed to the terminal and saved as a **Word (.docx)** document.

> **Note:** This project is for research and educational use. Always verify sources.

---

## Features

- **Terminal prompt** for a research question
- Uses OpenAI **Deep Research** with web search
- Produces:
  - **In-text numeric citations** like `[1]`
  - **APA-style References** section at the end
- **Removes inline URL markdown** from the body (keeps URLs only in References)
- **Traceability / debugging**:
  - prints intermediate steps (reasoning, web search calls, code execution) if present
- **Long-job reliability**:
  - supports **Background mode + resume/polling** using a saved `response_id`
  - avoids re-running the entire request after token-per-minute limits or interruptions
- Exports report as **DOCX** to the project directory/output folder

---

## Requirements

- Python **3.12** recommended
- An OpenAI API key (`OPENAI_API_KEY`)
- Internet access (web search + source retrieval)

---

## Setup

### 1) Create and activate a virtual environment (Windows / PowerShell)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip setuptools wheel

#Dependencies
python -m pip install -U openai python-dotenv python-docx

#REQUIRES OPENAI_API_KEY to be set in .env
OPENAI_API_KEY=sk-...

#To run use the following for APA formatting
python Deep_Research_API_APA.py

#NOTE: MUST be verified via OpenAI to generate reasoning summaries, if not verified will throw errors and app will not run

##!!!!NOTE!!!!---To perfrom subsequent runs using the .py file ENSURE that the generated "responses_id.txt" file is deleted ##otherwise errors will occur in search and docx file will not be generated or exported correctly!!!
