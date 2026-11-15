# HandOff — AI-Powered Autonomous Job Application Agent

HandOff is an autonomous browser agent that automates the job application process across diverse hiring portals (Greenhouse, Lever, Workday, and custom ATS systems) using a hybrid DOM-inspection and Vision-AI architecture.

Instead of relying on fragile site-specific selectors, HandOff dynamically analyzes web forms at runtime, matches fields against candidate profile data, generates tailored responses to subjective questions using LLMs, and incorporates a human-in-the-loop review gate prior to final submission.

---

## Key Features

- **Platform-Agnostic Form Filling**: Dynamically identifies input fields, selects, textareas, and file upload elements across any job portal without hardcoded selectors.
- **Hybrid DOM + Vision Fallback**: Scans the accessibility and DOM tree first; falls back to multimodal Vision AI (Gemini 2.5 Flash) on page screenshots when elements are deeply nested or rendered within canvas/shadow DOM.
- **LangGraph Orchestration**: Stateful graph architecture with cycle recovery, error isolation, and conditional execution branches.
- **Context-Aware Answer Generation**: Synthesizes candidate skills, experience, and job description context to generate concise, professional answers for open-ended application questions.
- **Human-in-the-Loop Gate**: Displays a clear summary of all filled data and AI responses for user verification (`[A]pprove`, `[E]dit`, `[S]kip`) before triggering submission.
- **Batch Processing**: Sequentially navigates multiple job URLs with error containment so individual page failures do not interrupt the run.

---

## Architecture Overview

```
                        ┌────────────────────────┐
                        │   User Input / CLI     │
                        │ (Job URL + Resume Data)│
                        └───────────┬────────────┘
                                    │
                                    ▼
                        ┌────────────────────────┐
                        │  LangGraph Controller  │
                        └───────────┬────────────┘
                                    │
                                    ▼
                        ┌────────────────────────┐
                        │ Playwright Chromium    │
                        │ (Loads page & assets)  │
                        └───────────┬────────────┘
                                    │
                                    ▼
                        ┌────────────────────────┐
                        │      DOM Scanner       │
                        │ (Inputs, dropdowns, btns)
                        └───────────┬────────────┘
                                    │
                       Fields Found?├──────────────────────────┐
                                    │ No                       │ Yes
                                    ▼                          │
                        ┌────────────────────────┐             │
                        │ Vision AI Fallback     │             │
                        │ (Multimodal Screenshot)│             │
                        └───────────┬────────────┘             │
                                    │                          │
                                    ▼                          │
                        ┌────────────────────────┐             │
                        │  Field Deduplication   │◄────────────┘
                        └───────────┬────────────┘
                                    │
                                    ▼
                        ┌────────────────────────┐
                        │    Rule Form Filler    │
                        │ (Maps personal details)│
                        └───────────┬────────────┘
                                    │
                                    ▼
                        ┌────────────────────────┐
                        │ Gemini Answer Generator│
                        │ (Subjective questions) │
                        └───────────┬────────────┘
                                    │
                                    ▼
                        ┌────────────────────────┐
                        │ Human Review Gate      │
                        │ [Approve / Edit / Skip]│
                        └───────────┬────────────┘
                                    │
                                    ▼ Approved
                        ┌────────────────────────┐
                        │ Click Submit Button    │
                        └────────────────────────┘
```

---

## Project Structure

```
HandOff/
├── main.py                     # CLI entrypoint (Single URL & Batch modes)
├── requirements.txt            # Python dependencies
├── .env.example                # Environment variable configuration template
├── .gitignore                  # Git ignore rules for environments, secrets, and caches
│
├── agents/
│   ├── browser_agent.py        # Playwright browser lifecycle and screenshot management
│   ├── dom_scanner.py          # Dynamic DOM and accessibility tree parser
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
│   └── batch_runner.py         # Multi-URL batch processor with error isolation
│
└── tests/
    ├── test_browser.py         # Browser lifecycle and screenshot unit test
    ├── test_scanner.py         # DOM element and button detection test
    ├── test_resume_loader.py   # Schema validation test
    ├── test_filler.py          # Form mapping and DOM injection test
    ├── test_answer_generator.py# LLM answer formatting and fallback test
    ├── test_vision.py          # Vision deduplication and merge test
    ├── test_review_manager.py  # Review rendering and decision logic test
    ├── test_workflow.py        # LangGraph end-to-end integration test
    └── test_batch_runner.py    # Batch isolation and summary test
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

# Activate (Windows)
.\venv\Scripts\activate

# Activate (macOS / Linux)
source venv/bin/activate
```

### 4. Install Dependencies
```bash
pip install -r requirements.txt
playwright install chromium
```

### 5. Configure Candidate Profile
You do **NOT** need to write JSON manually! You can provide your existing resume file in any format:
- **PDF** (`.pdf`)
- **Word Document** (`.docx`)
- **LaTeX Source** (`.tex`)
- **Markdown / Plain Text** (`.md`, `.txt`)

#### Option A: Automatic One-Click Parse (Recommended)
```bash
python main.py --parse-resume path/to/your_resume.pdf
```
*(This extracts your details, skills, and contact info, and saves it to `config/resume.json` automatically).*

#### Option B: Or pass your file directly when running
```bash
python main.py <JOB_URL> --resume path/to/your_resume.pdf
```

---

## Usage

### Interactive Web Dashboard (Recommended)
Launch the modern Web Dashboard:
```bash
python app.py
```
Open **`http://localhost:8000`** in your browser:
- **Candidate Profile Tab**: Drag & drop your `.pdf`, `.docx`, or `.tex` resume to auto-parse contact info, skills, and experience.
- **Single Apply Tab**: Paste any job posting URL, watch live agent logs, review filled fields, and click `Approve & Submit`.
- **Batch Runner Tab**: Paste a list of URLs and monitor live progress across portals.
- **Sandbox Test Tab**: 1-click execution of the entire test suite.

---

### Command Line Interface (CLI)

#### Single Application Mode
Run the agent on a specific job posting:
```bash
python main.py https://boards.greenhouse.io/embed/job_app?for=example
```

Options:
```bash
# Attach a resume PDF for file upload fields
python main.py <URL> --upload path/to/resume.pdf

# Provide job description context for more targeted answers
python main.py <URL> --jd "Senior Software Engineer role focusing on automation"

# Run in headless mode without opening a visible browser window
python main.py <URL> --headless

# Auto-approve without interactive confirmation prompt
python main.py <URL> --auto-approve
```

### Batch Mode
Apply to multiple jobs listed in a file:
```bash
python main.py --batch config/job_urls.txt
```

---

## Verification & Testing

Every layer of the system includes dedicated test suites:

```bash
# Run all tests
python -m tests.test_browser
python -m tests.test_resume_loader
python -m tests.test_scanner
python -m tests.test_filler
python -m tests.test_answer_generator
python -m tests.test_vision
python -m tests.test_review_manager
python -m tests.test_workflow
python -m tests.test_batch_runner
```

---

## Technical Stack

- **Core Language**: Python 3.11+
- **Browser Automation**: Playwright
- **Agent Orchestration**: LangGraph (StateGraph)
- **AI Models**: Google Gemini 2.5 Flash (Vision & Text Generation)
- **Data Modeling & Validation**: Pydantic v2
- **Environment Management**: python-dotenv

