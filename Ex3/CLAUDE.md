# Exercise 3: Structured Data Extraction Pipeline

## Overview
A Python pipeline that extracts structured metadata from research papers using Claude's
`tool_use` feature as a schema-enforcement mechanism (not for calling real tools).

## Language & Runtime
- Language: Python 3.12
- SDK: `pip install anthropic pydantic`
- Run from the `Ex3/` directory

## Running Each Milestone
```
python test_milestone1.py   # Tool schema + null handling
python test_milestone2.py   # Validation-retry loop
python test_milestone3.py   # Few-shot examples before/after
python test_milestone4.py   # Message Batches API
python test_milestone5.py   # Confidence scores + human review routing
```

## Key Patterns
- `tool_choice: {"type": "tool", "name": "..."}` — forces structured output via tool call
- Nullable fields in `required` list — forces explicit `null` vs omission
- Field descriptions are the primary hallucination prevention mechanism
- Pydantic `ValidationError` message → retry prompt → Claude fixes format errors

## Model
`claude-haiku-4-5-20251001` — fast and cost-effective for structured extraction tasks.
