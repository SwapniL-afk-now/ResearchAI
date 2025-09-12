# tools/extract_tool.py
"""
A specialized tool for extracting structured information from multiple documents.
It works with targeted, semantically relevant context and is prompted to return
clean JSON data, making it ideal for programmatic use.
"""
import sys
import os
import asyncio
import json
from typing import List, Dict, Any

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.services import LLMProvider
from rich.console import Console

console = Console()

# --- THE FIX: A robust function to clean the LLM's JSON output ---
def _clean_json_response(raw_response: str) -> str:
    """
    Cleans the raw string response from an LLM to ensure it's valid JSON.
    This function strips Markdown code fences (```json ... ```) and leading/trailing whitespace.
    """
    # Find the start of the JSON object
    start_brace = raw_response.find('{')
    # Find the end of the JSON object
    end_brace = raw_response.rfind('}')
    
    if start_brace != -1 and end_brace != -1:
        # Slice the string to get only the content between the first '{' and the last '}'
        return raw_response[start_brace : end_brace + 1].strip()
    
    # If no JSON object is found, return the original string to let the parser fail explicitly
    return raw_response.strip()


async def _extract_from_single_document(
    llm_provider: LLMProvider,
    document: Dict, # Expects a dict with 'pdf_hash', 'paper_title', and 'context'
    query: str
) -> Dict:
    """
    An internal helper function to extract structured data from one paper's targeted context.
    """
    pdf_hash = document['pdf_hash']
    paper_title = document.get("paper_title", "Unknown Paper")
    targeted_context = document.get("context", "")
    
    console.print(f"[cyan]Extracting data from:[/cyan] '{paper_title}' based on query.")
    
    system_prompt = """You are a highly precise and structured data extraction engine. Your sole purpose is to read a user's query and the provided text sections from a research paper, and then extract the specific pieces of information requested. You must be factual and only extract information that is explicitly present in the text."""

    user_prompt = f"""
**User's Extraction Query:** "{query}"

**Relevant Sections from the Paper "{paper_title}":**
---
{targeted_context}
---

**Your Task:**
Based *only* on the provided text sections, extract the information that directly answers the user's query.

**Output Format:**
You MUST respond with a single, valid JSON object. Do not add any conversational text, markdown formatting, or explanations. The JSON object must have a single key named "extracted_data". The value of this key should be a list, where each item in the list represents a distinct piece of extracted information. If no relevant information is found, return an empty list.

**Example for a query "extract the performance metrics":**
{{
  "extracted_data": [
    "Achieved 92.5% accuracy on the ImageNet test set",
    "F1-Score of 0.89 on the SQuAD 2.0 dataset"
  ]
}}

**Example for a query "list the datasets used":**
{{
  "extracted_data": [
    "ImageNet",
    "SQuAD 2.0",
    "MS COCO"
  ]
}}
"""

    # We ask the LLM provider to generate a JSON object directly
    raw_response = await llm_provider.generate(
        model_name="gemini/gemini-2.5-flash",
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        temperature=0.0
    )
    
    try:
        # --- THE FIX: Clean the response before parsing ---
        clean_response = _clean_json_response(raw_response)
        data = json.loads(clean_response)
        extracted_data = data.get("extracted_data", ["Error: Model returned valid JSON but without 'extracted_data' key."])
    except json.JSONDecodeError:
        console.print(f"[bold red]Error decoding JSON from model for '{paper_title}'. Cleaned response was:[/bold red]\n{clean_response}")
        extracted_data = ["Error: Failed to decode the JSON response from the language model after cleaning."]

    console.print(f"[green]✓ Finished extraction for:[/green] '{paper_title}'")
    
    return {"pdf_hash": pdf_hash, "paper_title": paper_title, "extraction": extracted_data}

async def run_extract_tool(
    llm_provider: LLMProvider,
    documents: List[Dict], # Expects a list of {'pdf_hash': str, 'paper_title': str, 'context': str}
    query: str
) -> List[Dict]:
    """
    The importable entry point for the tool. It runs extraction tasks in parallel.
    """
    console.rule("[bold blue]Executing Data Extraction Tool[/bold blue]")
    try:
        tasks = [
            _extract_from_single_document(llm_provider, doc, query)
            for doc in documents
        ]
        
        results = await asyncio.gather(*tasks)
        return results
        
    except Exception as e:
        console.print(f"[bold red]An error occurred in the extract tool: {e}[/bold red]")
        return [{"pdf_hash": "error", "paper_title": "Error", "extraction": [f"A critical error occurred: {e}"]}]