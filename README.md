# HandOff — AI-Powered Autonomous Job Application Agent

HandOff is an autonomous browser agent that automates the job application process across diverse hiring portals (Greenhouse, Lever, Workday, and custom ATS systems) using a hybrid DOM-inspection and Vision-AI architecture.

Instead of relying on fragile site-specific selectors, HandOff dynamically analyzes web forms at runtime, matches fields against candidate profile data, extracts job descriptions automatically, generates tailored responses to subjective questions using LLMs, and incorporates a human-in-the-loop review gate prior to final submission.

---

## Key Features

- **Platform-Agnostic Form Filling**: Dynamically identifies input fields, selects, textareas, and file upload elements across any job portal without hardcoded selectors.
- **Universal Resume Parser**: Drop your existing resume in **PDF**, **DOCX**, **LaTeX** (`.tex`), or Markdown/Text. No manual JSON editing required.
- **Automated Job Description Scraping**: Automatically extracts role title, hiring company, and job description requirements directly from the page DOM for hyper-targeted AI answers.
- **Hybrid DOM + Vision Fallback**: Scans the accessibility and DOM tree first; falls back to multimodal Vision AI (Gemini Flash) on page screenshots when elements are deeply nested or rendered within canvas/shadow DOM.
- **LangGraph Orchestration**: Stateful graph architecture with cycle recovery, error isolation, and conditional execution branches.
- **Context-Aware Answer Generation**: Synthesizes candidate skills, experience, and job description context to generate concise, professional answers for open-ended application questions.
- **LinkedIn Saved Radar**: Automatically scans your saved LinkedIn posts where recruiters announce hiring, parses direct ATS application links and recruiter emails, and enables 1-click apply or AI cold email generation.
- **Human-in-the-Loop Review Gate**: Displays a clear summary of all filled data and AI responses for user verification before triggering submission.
- **Application History Tracker**: Audits all completed, skipped, and submitted job applications locally with timestamps and field counts.
- **Batch Processing**: Sequentially navigates multiple job URLs with error containment so individual page failures do not interrupt the run.
- **Light Dashboard & CLI**: Includes both an interactive web dashboard and a full-featured terminal CLI.

---

## Architecture Flow

```mermaid
flowchart TD
    Start([User / CLI / Web Dashboard]) --> OpenURL[Open Target Job URL]
    OpenURL --> JDExtract[Extract Job Description & Metadata]
    JDExtract --> ScanDOM[DOM Scanner: Inputs, Selects, Buttons]
    ScanDOM --> CheckFields{Fields Found in DOM?}

    CheckFields -- Yes --> MatchFields[Rule Form Filler: Resume Data Mapping]
    CheckFields -- No --> VisionAI[Multimodal Vision AI Fallback]
    VisionAI --> MergeFields[Deduplicate & Merge Vision Fields]
    MergeFields --> MatchFields

    MatchFields --> CheckUnmapped{Unmapped Subjective Questions?}
    CheckUnmapped -- Yes --> GenAnswers[Gemini LLM: Contextual Answer Generator]
    CheckUnmapped -- No --> ReviewGate
    GenAnswers --> ReviewGate[Human-in-the-Loop Review Gate]

    ReviewGate --> UserChoice{User Decision}
    UserChoice -- Approve --> Submit[Trigger Submit Button]
    UserChoice -- Skip --> CloseBrowser[Close Session & Audit History]
    Submit --> RecordHistory[Record Application History]
    RecordHistory --> Done([Application Complete])
    CloseBrowser --> Done
```

---

## Project Structure

```
HandOff/
├── app.py                      # FastAPI web application server
├── main.py                     # CLI entrypoint (Single URL & Batch modes)
├── run_all_tests.py            # Unified 23-suite test verification runner
├── requirements.txt            # Python dependencies
├── .env.example                # Environment variable configuration template
├── .gitignore                  # Git ignore rules for environments, secrets, and caches
│
├── agents/
│   ├── browser_agent.py        # Playwright browser lifecycle and screenshot management
│   ├── dom_scanner.py          # Dynamic DOM and accessibility tree parser
│   ├── jd_extractor.py         # Automated job description and metadata extractor
│   ├── vision_agent.py         # Gemini Vision multimodal inspector and deduplicator
│   ├── form_filler.py          # Rule-based resume matcher and field injector
│   ├── answer_generator.py     # LLM contextual question answering engine
│   └── review_manager.py       # Terminal review screen and user approval handler
│
├── graph/
│   └── workflow.py             # LangGraph StateGraph definitions and routing logic
│
├── config/
│   ├── resume.example.json     # Sample candidate profile schema
│   └── job_urls.example.txt    # Sample target application URL list
│
├── utils/
│   ├── resume_loader.py        # Pydantic schema validator for candidate profile
│   ├── resume_parser.py        # Universal parser for PDF, DOCX, LaTeX, TXT
│   ├── history_manager.py      # Local JSON application tracking and audit log
│   └── batch_runner.py         # Multi-URL batch processor with error isolation
│
├── web/
│   ├── templates/
│   │   └── index.html          # Clean dashboard interface (Apply, Profile, Batch, History, Tests)
│   └── static/
│       ├── css/styles.css      # Modern light design system
│       └── js/app.js           # Client-side reactivity and API connectors
│
└── tests/
    ├── test_browser.py         # Browser lifecycle and screenshot unit test
    ├── test_scanner.py         # DOM element and button detection test
    ├── test_resume_loader.py   # Schema validation test
    ├── test_resume_parser.py   # Universal resume parser test
    ├── test_filler.py          # Form mapping and DOM injection test
    ├── test_answer_generator.py# LLM answer formatting and fallback test
    ├── test_vision.py          # Vision deduplication and merge test
    ├── test_review_manager.py  # Review rendering and decision logic test
    ├── test_workflow.py        # LangGraph end-to-end integration test
    ├── test_batch_runner.py    # Batch isolation and summary test
    ├── test_history.py         # History manager test
    ├── test_jd_extractor.py    # Job description extraction test
    └── test_api.py             # FastAPI dashboard endpoints test
```

---

## Setup & Installation

### 1. Prerequisites
- Python 3.11 or higher
- Git

### 2. Clone Repository
```bash
git clone https://github.com/FARINATTAR/HandOff-AI-Powered-Job-Application-Agent.git
cd HandOff-AI-Powered-Job-Application-Agent
```

### 3. Virtual Environment Setup
```bash
# Create virtual environment
python -m venv venv

# Activate (PowerShell)
.\venv\Scripts\activate

# Activate (Git Bash on Windows)
source venv/Scripts/activate

# Activate (macOS / Linux)
source venv/bin/activate
```

### 4. Install Dependencies
```bash
pip install -r requirements.txt
playwright install chromium
```

### 5. Configure Candidate Profile
You do **not** need to edit JSON manually. HandOff parses your existing resume:
- **PDF** (`.pdf`)
- **Word Document** (`.docx`)
- **LaTeX Source** (`.tex`)
- **Markdown / Plain Text** (`.md`, `.txt`)

#### Option A: CLI Parse
```bash
python main.py --parse-resume path/to/your_resume.pdf
```

#### Option B: Web Dashboard
Drag and drop your resume file directly in the **Profile** tab of the dashboard.

---

## Usage

### Interactive Web Dashboard (Recommended)
Launch the dashboard:
```bash
python app.py
```
Open **`http://localhost:8000`** in your browser:
- **Apply Tab**: Enter a job URL, watch live agent progress, review filled fields, and approve.
- **Profile Tab**: Drop your resume file to parse and view detected skills.
- **Batch Tab**: Paste a list of URLs to run multi-job applications with fault isolation.
- **History Tab**: Audit past applications, statuses, timestamps, and field counts.
- **Tests Tab**: Run the full test suite with one click.

---

### Command Line Interface (CLI)

#### Single Application Mode
```bash
python main.py https://boards.greenhouse.io/example/jobs/12345
```

Options:
```bash
# Provide custom resume file
python main.py <URL> --resume path/to/resume.pdf

# Run in headless mode (no visible browser window)
python main.py <URL> --headless

# Auto-approve without interactive prompt
python main.py <URL> --auto-approve
```

#### Batch Mode
Apply to multiple jobs sequentially:
```bash
python main.py --batch config/job_urls.txt
```

---

## Verification & Testing

HandOff includes 19 automated tests covering all modules:

```bash
# Run the complete test suite
python run_all_tests.py
```

Or run individual tests:
```bash
python -m tests.test_browser
python -m tests.test_scanner
python -m tests.test_filler
python -m tests.test_answer_generator
python -m tests.test_vision
python -m tests.test_workflow
python -m tests.test_batch_runner
python -m tests.test_history
python -m tests.test_jd_extractor
python -m tests.test_api
```

---

## Technical Stack

- **Browser Automation**: Playwright
- **Agent Orchestration**: LangGraph (StateGraph)
- **AI Models**: Google Gemini (Vision & Text Generation)
- **Web Server**: FastAPI, Uvicorn
- **Data Validation**: Pydantic v2
- **Document Parsers**: pypdf, python-docx
