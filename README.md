# Intelligent Cloud Document Analyst

n8n AI Engineering Project powered by the Google Gemini API.

This project implements an automated document intelligence pipeline for business documents. A user drops a file into `incoming_docs/`, n8n detects it, extracts text from TXT/PDF/DOCX files, extracts embedded PDF images for Gemini Vision analysis, sends the combined text and visual context to Gemini for structured analysis, enriches the result with a custom FastAPI metadata service, and writes the final output to Google Sheets, Gmail, and `output_docs/`.

## Scenario

Selected scenario: **Business Documents**

Supported examples:

- Invoices
- Contracts
- Purchase orders
- Vendor agreements
- Business reports
- Meeting notes

Gemini is also asked to determine whether the input is a real business document using `is_business_document`. Non-business documents can be filtered out before enrichment.

## Architecture

```text
incoming_docs/
    |
    v
n8n Local File Trigger
    |
    v
Switch by file type: TXT / PDF / DOCX
    |
    +--> TXT  -> Execute Command + Python plain text reader
    +--> PDF  -> Execute Command + Python + PyMuPDF
    +--> PDF  -> Extract embedded images + Gemini Vision
    +--> DOCX -> Execute Command + Python + python-docx
    |
    v
Merge extracted text + vision_result
    |
    v
Google Gemini API
    |
    v
Parse Gemini JSON response
    |
    v
IF is_business_document == true
    |
    v
FastAPI Metadata API (/enrich)
    |
    +--> Google Sheets append row
    +--> Gmail notification / confidential alert
    +--> output_docs JSON + Markdown reports
```

Full architecture deliverable: [`architecture.md`](./architecture.md)

```mermaid
flowchart TD
    A["incoming_docs"] --> B["n8n Local File Trigger"]
    B --> C["Switch: TXT / PDF / DOCX"]
    C --> D["Python text extraction<br/>TXT / PyMuPDF / python-docx"]
    C --> V["PDF image extraction<br/>Gemini Vision"]
    D --> M["Merge text + vision_result"]
    V --> M
    M --> E["Gemini API<br/>structured JSON"]
    E --> F{"is_business_document == true?"}
    F -->|Yes| G["FastAPI /enrich"]
    F -->|No| X["Stop"]
    G --> H["Google Sheets"]
    G --> I["Gmail"]
    G --> J["output_docs<br/>JSON + Markdown"]
```

## Project Structure

```text
document_analyst/
├── incoming_docs/                         # Files dropped here are processed by n8n
├── output_docs/                           # Processed JSON and Markdown reports
├── microservice/
│   ├── main.py                            # FastAPI metadata enrichment API
│   └── requirements.txt                   # API dependencies
├── Intelligent Cloud Document Analyst Yehuda Rokac.json # Exported n8n workflow
├── architecture.md                         # Full architecture diagram
├── prompt_log.md                           # Prompt iterations and final prompt
├── screenshots/                            # Workflow and email evidence screenshots
├── sample_*.txt                           # Sample business documents
├── sample_invoice.pdf                     # Sample PDF document
└── README.md
```

## Components

| Component | Purpose |
| --- | --- |
| n8n | Orchestrates file detection, extraction, Gemini calls, enrichment, and outputs |
| Google Gemini API | Summarizes, classifies, extracts entities, sentiment, and action items |
| FastAPI microservice | Adds metadata: department, sensitivity, routing tag, UUID, timestamp, confidence, keywords |
| Google Sheets | Cloud results database |
| Gmail | Sends document processing notifications and confidential alerts |
| output_docs | Stores processed JSON and Markdown reports |

## Python Metadata API

The FastAPI service is located in `microservice/main.py`.

### Endpoints

| Endpoint | Method | Description |
| --- | --- | --- |
| `/health` | GET | Health check, returns `{"status": "ok"}` |
| `/categories` | GET | Returns supported document categories and department mapping |
| `/enrich` | POST | Receives Gemini JSON and returns enriched metadata |
| `/sensitivity` | POST | Standalone sensitivity classification |

### Enrichment Logic

The `/enrich` endpoint adds:

- `document_id`: UUID
- `processed_at`: UTC timestamp
- `department`: mapped from classification
- `sensitivity`: `public`, `internal`, or `confidential`
- `routing_tag`: `auto-approved` or `needs-review`
- `confidence_score`: based on entity completeness
- `keywords`: extracted from classification, department, and entities
- `summary`: truncated to 500 characters
- `action_items`: converted to comma-separated text

Department mapping:

| Classification | Department |
| --- | --- |
| `invoice` | Finance |
| `contract` | Legal |
| `report` | Management |
| `other` | General |

Confidence score is calculated from entity completeness:

```text
people + organizations + dates + amounts
```

Each populated entity group adds `0.25`, for a maximum score of `1.0`.

## Setup

### 1. Python API

```bash
cd "microservice"
python3 -m pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

Test:

```bash
curl http://localhost:8000/health
```

Expected response:

```json
{"status":"ok"}
```

### 2. Python Extraction Dependencies

n8n uses Execute Command nodes for file extraction. Install the extraction libraries on the same machine that runs n8n:

```bash
python3 -m pip install pymupdf python-docx
```

Extraction methods:

- TXT: native Python file reading
- PDF: `PyMuPDF` (`fitz`)
- DOCX: `python-docx`

### 3. n8n

Run n8n locally:

```bash
NODES_EXCLUDE='[]' \
N8N_RESTRICT_FILE_ACCESS_TO="/Users/yehudarokach/Desktop/ai course/document_analyst" \
npx n8n
```

Notes:

- `NODES_EXCLUDE='[]'` enables security-sensitive nodes such as Local File Trigger and Execute Command.
- `N8N_RESTRICT_FILE_ACCESS_TO` allows n8n to read and write files only inside this project folder.

Open n8n:

```text
http://localhost:5678
```

## n8n Workflow

The workflow is exported as:

```text
Intelligent Cloud Document Analyst Yehuda Rokac.json
```

Main flow:

1. Local File Trigger watches `incoming_docs/`
2. Switch routes by file type:
   - Output 0: TXT
   - Output 1: PDF
   - Output 2: DOCX
3. Execute Command extracts text with Python
4. For PDFs, Execute Command also extracts embedded images using PyMuPDF
5. Gemini Vision analyzes the extracted image and returns `vision_result`
6. Merge combines extracted text with `vision_result`
7. HTTP Request calls Gemini document analysis using both text and visual analysis
8. Edit Fields parses Gemini JSON into `gemini_result`
9. IF checks `gemini_result.is_business_document == true`
10. HTTP Request calls `POST /enrich`
11. Edit Fields adds `filename` and `file_type`
12. Google Sheets appends a result row
13. Gmail sends regular or confidential notification
14. output_docs receives JSON and Markdown reports

## File Extraction Commands

### TXT

```bash
python3 -c 'import sys; print(open(sys.argv[1], encoding="utf-8").read().strip())' "{{ $json.path }}"
```

### PDF

```bash
python3 -c 'import sys, fitz; doc=fitz.open(sys.argv[1]); print("\n".join(page.get_text() for page in doc).strip())' "{{ $json.path }}"
```

### DOCX

```bash
python3 -c 'import sys; from docx import Document; doc=Document(sys.argv[1]); print("\n".join(p.text for p in doc.paragraphs if p.text.strip()))' "{{ $json.path }}"
```

After each Execute Command node, an Edit Fields node maps:

```text
data = {{ $json.stdout }}
```

### PDF Embedded Images

For PDFs, a second Execute Command branch extracts embedded images with PyMuPDF. The extracted image bytes are base64 encoded and sent to Gemini Vision using `inline_data`.

Gemini Vision returns:

- `visual_summary`
- `visual_type`
- `visual_entities`
- `visual_action_items`
- `contains_chart_or_table`
- `contains_signature_or_stamp`
- `contains_sensitive_visual_info`
- `business_relevance`
- `should_affect_metadata`

The Vision result is merged with the extracted text before the main Gemini document analysis. This allows the final business-document decision to use both text and visual context.

## Gemini API

Gemini is called through an n8n HTTP Request node.

Recommended model used:

```text
gemini-2.5-flash
```

The assignment references `gemini-3-flash`; `gemini-2.5-flash` was used because it was the available Gemini Flash model for this account during implementation.

Authentication:

```text
Header Auth
Name: x-goog-api-key
Value: <Google AI Studio API key>
```

Gemini prompt requests structured JSON using both extracted text and visual analysis:

```json
{
  "summary": "2-3 sentence summary of the document",
  "classification": "one of: [invoice, contract, report, other]",
  "sentiment": "one of: [positive, neutral, negative]",
  "entities": {
    "people": [],
    "organizations": [],
    "dates": [],
    "amounts": []
  },
  "action_items": [],
  "is_business_document": true
}
```

The prompt also instructs Gemini to set `is_business_document` to `false` for assignment instructions, course projects, workflow diagrams, technical architecture diagrams, tutorials, personal notes, academic papers, or meta-documents describing this project. Visual analysis is treated as supporting evidence only and must not override clearly non-business text content.

Full prompt engineering deliverable: [`prompt_log.md`](./prompt_log.md)

The Gemini HTTP Request node is configured with **3 retries** for temporary Gemini overload/service-unavailable errors. No fallback model is currently used.

## Google Sheets

Google Sheets is used as the cloud results database.

Results spreadsheet:

https://docs.google.com/spreadsheets/d/1q08Lpx_khxVVYpHtpb63xwKcXdkJYP1EQrwERJC0PhI/edit?usp=sharing

Recommended columns:

- `document_id`
- `processed_at`
- `filename`
- `file_type`
- `department`
- `sensitivity`
- `routing_tag`
- `classification`
- `sentiment`
- `confidence_score`
- `summary`
- `action_items`
- `keywords`
- `entities`

The n8n Google Sheets node uses OAuth2 and appends one row per processed document.

## Gmail Notifications

The workflow sends email notifications using the Gmail node.

Two notification paths are supported:

- Regular processed document email
- Confidential document alert when `sensitivity == confidential`

The confidential alert is the bonus challenge implementation for sensitivity alerting.

## Evidence Screenshots

Workflow and email evidence screenshots are stored in [`screenshots/`](./screenshots/):

- [Final n8n workflow with Vision branch](./screenshots/workflow-final-full-vision.png)
- [Successful contract processing run](./screenshots/workflow-final-success-contract.png)
- [Business filter stopping a non-business document](./screenshots/workflow-business-filter-stop.png)
- [DOCX extraction output](./screenshots/workflow-docx-extraction.png)
- [Google Sheets results table](./screenshots/google-sheets-results.png)
- [output_docs JSON and Markdown files](./screenshots/output-docs-json-md.png)
- [Example JSON output](./screenshots/json-output-example.png)
- [Example Markdown report](./screenshots/markdown-report-example.png)
- [Gmail inbox with processed document emails](./screenshots/gmail-inbox-results.png)
- [Regular DOCX notification email](./screenshots/gmail-regular-docx.png)
- [Confidential alert email](./screenshots/gmail-confidential-alert.png)

## Output Reports

For each processed document, the workflow writes:

```text
output_docs/<document_id>.json
output_docs/<document_id>.md
```

The JSON file contains structured machine-readable output. The Markdown file contains a human-readable report with classification, department, sensitivity, routing tag, confidence score, summary, action items, and keywords.

## Sample Documents

The project includes sample business documents for testing:

- `sample_invoice.txt`
- `sample_invoice.pdf`
- `sample_contract.txt`
- `sample_purchase_order.txt`
- `sample_nda.txt`
- `sample_report.txt`
- `sample_vendor_agreement.docx`

Recommended final validation:

1. Drop one TXT file into `incoming_docs/`
2. Drop one PDF file into `incoming_docs/`
3. Drop one DOCX file into `incoming_docs/`
4. Confirm Google Sheets receives rows
5. Confirm Gmail sends notifications
6. Confirm JSON and Markdown files appear in `output_docs/`

## Bonus Implemented

### Sensitivity Alerting

If a document is classified as `confidential`, the workflow sends a high-priority confidential alert email instead of the regular notification path. This implements the Sensitivity Alerting bonus challenge.

### Retry Logic

The Gemini HTTP Request node is configured with 3 retries to handle temporary service overload errors. No fallback model is currently used.

## Gemini Vision / Image Handling

The workflow implements the Gemini Vision requirement:

1. PyMuPDF extracts embedded images from PDF files.
2. Images are converted to base64.
3. Gemini Vision receives the image through `inline_data`.
4. The Vision response is parsed into `vision_result`.
5. `vision_result` is merged with extracted text before the main Gemini document analysis.

## Submission Checklist

- [x] n8n workflow JSON export
- [x] Python FastAPI microservice
- [x] Google Sheets evidence
- [x] Gmail notification evidence
- [x] Sample input documents
- [x] Processed JSON output files
- [x] Markdown output reports
- [x] Business scenario prompt
- [x] Sensitivity alerting bonus
- [x] Gemini retry configuration (3 retries)
- [x] Architecture diagram
- [x] Prompt log
- [x] Workflow and email screenshots
- [x] Gemini Vision / embedded image handling

## Security Notes

- Do not commit Gemini API keys.
- Do not commit Google OAuth credentials.
- Keep `.env`, secrets, and local n8n credential storage out of Git.
- Use n8n credentials for API keys and OAuth accounts.
