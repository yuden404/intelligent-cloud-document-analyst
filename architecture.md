# Architecture Diagram

This document describes the full architecture and data flow of the Intelligent Cloud Document Analyst project.

## End-to-End Architecture

```mermaid
flowchart TD
    subgraph INPUT["1. Input Detection"]
        A["User drops file<br/>incoming_docs/"]
        B["Local File Trigger<br/>detects new file"]
        A --> B
    end

    subgraph ROUTING["2. File Routing"]
        C["Switch file type<br/>txt / pdf / docx"]
    end

    subgraph EXTRACTION["3. Text + Image Extraction"]
        D1["TXT<br/>Execute Command<br/>Python open().read()"]
        D2["PDF<br/>Execute Command<br/>PyMuPDF"]
        D3["DOCX<br/>Execute Command<br/>python-docx"]
        V1["PDF image extraction<br/>PyMuPDF extracts embedded images"]
        V2["Gemini Vision<br/>analyzes extracted image"]
        V3["Parse vision result<br/>vision_result"]
        V4["Merge<br/>text + vision_result"]
        E["Normalize combined output<br/>data + vision_result"]
    end

    subgraph AI["4. Gemini Analysis"]
        F["Gemini HTTP Request<br/>uses extracted text + visual analysis<br/>summary, classification,<br/>sentiment, entities,<br/>action_items,<br/>is_business_document"]
        G["Parse Gemini response<br/>JSON.parse -> gemini_result"]
    end

    subgraph FILTER["5. Business Filter"]
        H{"is_business_document<br/>== true?"}
        X["Stop workflow<br/>non-business file"]
    end

    subgraph ENRICH["6. Metadata Enrichment"]
        I["FastAPI<br/>POST /enrich"]
        J["Add file metadata<br/>filename + file_type"]
    end

    subgraph OUTPUTS["7. Outputs"]
        K["Google Sheets<br/>append row"]
        L{"sensitivity<br/>confidential?"}
        M["Gmail<br/>regular email"]
        N["Gmail<br/>confidential alert"]
        O["Write JSON<br/>output_docs/*.json"]
        Q["Build + write Markdown<br/>output_docs/*.md"]
    end

    B --> C
    C -->|txt| D1
    C -->|pdf| D2
    C -->|pdf| V1
    C -->|docx| D3

    D1 --> E
    D2 --> V4
    V1 --> V2
    V2 --> V3
    V3 --> V4
    V4 --> E
    D3 --> E

    E --> F
    F --> G
    G --> H
    H -->|No| X
    H -->|Yes| I
    I --> J

    J --> K
    J --> L
    L -->|No| M
    L -->|Yes| N
    J --> O
    J --> Q
```

## Flow Summary

```text
incoming_docs
  -> Local File Trigger
  -> Switch by file extension
  -> Python text extraction command
  -> PDF image extraction + Gemini Vision when images exist
  -> Gemini structured JSON using text + visual analysis
  -> IF is_business_document == true
  -> FastAPI /enrich
  -> Google Sheets + Gmail + output_docs
```

## Data Flow

1. A document is dropped into `incoming_docs/`.
2. n8n detects the new file using Local File Trigger.
3. The Switch node routes by file extension:
   - `txt` -> Python plain text extraction
   - `pdf` -> PyMuPDF extraction
   - `docx` -> python-docx extraction
4. For PDFs, PyMuPDF also extracts embedded images.
5. Extracted images are sent to Gemini Vision and parsed into `vision_result`.
6. The PDF text and `vision_result` are merged before the main Gemini analysis.
7. Gemini receives extracted text plus visual analysis and returns structured JSON.
8. Gemini also returns `is_business_document`.
9. The workflow checks `is_business_document == true`.
10. Non-business documents are stopped before enrichment.
11. Business documents are sent to the FastAPI metadata API.
12. The enriched result is written to Google Sheets, Gmail, JSON, and Markdown outputs.

## Main Components

| Component | Responsibility |
| --- | --- |
| n8n | Workflow orchestration |
| Local File Trigger | Detects new documents in `incoming_docs/` |
| Switch node | Routes files by type |
| Execute Command | Runs Python text and image extraction commands |
| Gemini API | Performs text analysis, Vision analysis, classification, sentiment, entity extraction, and business-document filtering |
| FastAPI Metadata API | Adds department, sensitivity, routing tag, UUID, timestamp, confidence score, and keywords |
| Google Sheets | Cloud results database |
| Gmail | Sends regular emails and confidential alerts |
| output_docs | Stores JSON and Markdown reports |

## Image / Vision Handling

The workflow implements embedded image handling for PDFs:

1. PyMuPDF extracts embedded PDF images.
2. The image bytes are converted to base64.
3. Gemini Vision receives the image using `inline_data`.
4. Vision output is parsed into `vision_result`.
5. `vision_result` is merged with extracted text before the main Gemini document analysis.
