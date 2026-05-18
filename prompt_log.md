# Prompt Log

This file documents the Gemini prompt iterations used during development and explains why the final prompt was selected.

## Goal

Gemini must analyze business documents and return valid structured JSON only, so n8n can parse the response and send it to the FastAPI enrichment service.

Required output fields:

- `summary`
- `classification`
- `sentiment`
- `entities`
- `action_items`
- `is_business_document`

## Iteration 1 - Basic Structured Prompt

```text
You are a document intelligence assistant. Analyze the following business document and return ONLY a valid JSON object with these exact fields:
{
  "summary": "2-3 sentence summary of the document",
  "classification": "one of: [invoice, contract, report, other]",
  "sentiment": "one of: [positive, neutral, negative]",
  "entities": {
    "people": ["list of person names"],
    "organizations": ["list of org names"],
    "dates": ["list of dates mentioned"],
    "amounts": ["list of monetary amounts"]
  },
  "action_items": ["list of recommended actions"]
}

Document text:
{{ document_text }}
```

### Result

This produced useful document analysis, but it did not distinguish between real business documents and unrelated files such as the assignment PDF itself.

## Iteration 2 - Removed Gemini Confidence Score

The initial prompt asked Gemini for `confidence_score`, but the project instructions require confidence adjustment based on entity completeness. The confidence score was moved to the FastAPI service instead.

### Reason

The API calculates confidence deterministically:

```text
people + organizations + dates + amounts
```

Each populated entity group adds `0.25`.

## Iteration 3 - Added Business Document Filter

```text
Set "is_business_document" to true ONLY if the document is a real business document
(invoice, contract, purchase order, financial report, vendor agreement, business letter).
Set it to false for academic papers, assignment instructions, personal notes, or non-business content.
```

### Result

This allows the workflow to stop non-business documents before sending them to the metadata API, Google Sheets, Gmail, and output reports.

## Iteration 4 - Added Gemini Vision

PDFs may contain embedded images, scanned pages, diagrams, charts, signatures, or stamps. A Vision branch was added for PDF documents:

1. PyMuPDF extracts embedded images from the PDF.
2. The image is encoded as base64.
3. Gemini Vision analyzes the image using `inline_data`.
4. The Vision output is parsed into `vision_result`.
5. `vision_result` is merged with extracted text before the main Gemini document analysis.

Vision prompt:

```text
You are a business document vision analyst.

Analyze the embedded image extracted from a business document. Focus only on visual information that may not appear in the extracted text.

Return ONLY a valid JSON object with these exact fields:
{
  "visual_summary": "1-2 sentence description of the image",
  "visual_type": "one of: [signature, stamp, logo, chart, table, scanned_text, diagram, photo, other]",
  "visual_entities": {
    "people": [],
    "organizations": [],
    "dates": [],
    "amounts": []
  },
  "visual_action_items": [],
  "contains_chart_or_table": false,
  "contains_signature_or_stamp": false,
  "contains_sensitive_visual_info": false,
  "business_relevance": "one of: [high, medium, low, none]",
  "should_affect_metadata": false
}

Rules:
- If the image contains a signature, stamp, company logo, chart, table, invoice scan, contract page, or financial information, set business_relevance to high or medium.
- If the image is decorative or irrelevant, set business_relevance to low or none.
- If visual information suggests confidentiality, payments, financial data, personal signatures, or legal approval, set contains_sensitive_visual_info to true.
- Do not invent values. Use empty arrays when unsure.
```

## Iteration 5 - Combined Text + Vision With Stricter Business Filter

After adding Vision, a project architecture diagram inside the assignment PDF could be misclassified as a business document because it was visually a flowchart. The final prompt was strengthened so technical diagrams, homework instructions, and meta-documents about this project are not considered business documents.

## Final Prompt

The final prompt is embedded in the n8n Gemini HTTP Request node:

```json
{
  "contents": [{
    "parts": [{
      "text": {{ JSON.stringify("You are a document intelligence assistant. Analyze the following document using BOTH the extracted text and the visual analysis extracted from embedded PDF images.\n\nReturn ONLY a valid JSON object with these exact fields:\n{\"summary\": \"2-3 sentence summary of the document, including relevant visual findings if present\", \"classification\": \"one of: [invoice, contract, report, other]\", \"sentiment\": \"one of: [positive, neutral, negative]\", \"entities\": {\"people\": [], \"organizations\": [], \"dates\": [], \"amounts\": []}, \"action_items\": [], \"is_business_document\": true}\n\nSet \"is_business_document\" to true ONLY if the document itself is a real business transaction or business communication, such as an invoice, contract, purchase order, financial report, vendor agreement, business letter, signed agreement, payment document, or operational business report.\n\nSet it to false for assignment instructions, course projects, homework specifications, technical architecture diagrams, workflow diagrams, documentation about how to build a system, tutorials, personal notes, academic papers, or meta-documents describing this project.\n\nImportant:\n- A diagram or flowchart is NOT enough to make a document business-related.\n- If the document describes the Document Analyst project, n8n workflow, Gemini API setup, or system architecture, set is_business_document to false.\n- Use visual analysis only as supporting evidence. Do not override non-business text content just because the image contains a flowchart.\n\nRules:\n- Use the extracted text as the primary source.\n- Use the visual analysis to enrich the summary, entities, classification, and action items when it provides additional business information.\n- If visual analysis mentions signatures, stamps, tables, charts, logos, amounts, dates, organizations, or sensitive visual information, include that information when relevant.\n- Do not invent missing values. Use empty arrays when unsure.\n\nExtracted text:\n" + $json.data + "\n\nVisual analysis:\n" + JSON.stringify($json.vision_result)) }}
    }]
  }],
  "generationConfig": {
    "temperature": 0.2,
    "responseMimeType": "application/json"
  }
}
```

## Final JSON Schema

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

## Prompt Engineering Notes

- `responseMimeType` is set to `application/json` to improve parse reliability.
- `temperature` is set to `0.2` for consistent structured extraction.
- The prompt says "ONLY a valid JSON object" to reduce extra natural-language text.
- The workflow parses Gemini output with `JSON.parse(...)`.
- The FastAPI service owns confidence score calculation, sensitivity, routing, department mapping, and keyword tags.
- The Gemini HTTP Request node is configured with 3 retries for transient service overload errors.
- No fallback model is currently used.
- The final prompt uses both extracted text and `vision_result`.
- The final business filter explicitly rejects assignment instructions, workflow diagrams, architecture diagrams, and meta-documents about this project.
