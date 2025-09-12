# tools/multi_summarize_tool.py
"""
A specialized tool for generating summaries for multiple documents concurrently.
This tool is a pure processor; it receives pre-fetched document contexts and summarizes them.
"""
import sys
import os
import asyncio
from typing import List, Dict

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.services import LLMProvider
from rich.console import Console

console = Console()

async def _summarize_single_paper(
    llm_provider: LLMProvider, 
    document: Dict, # Expects a dict with 'pdf_hash' and 'context'
    query: str
) -> Dict:
    """
    An internal helper function to summarize exactly one paper's pre-fetched context.
    """
    pdf_hash = document['pdf_hash']
    paper_context = document['context']
    
    console.print(f"[cyan]Starting summary for document hash:[/cyan] {pdf_hash[:16]}...")
    
    system_prompt = """You are an expert academic analyst. Your task is to distill the core components of a research paper based on its full text and synthesize them into a structured summary that is directly relevant to the user's query. You MUST base your answer exclusively on the provided text."""

    user_prompt = f"""
**User's Overarching Query:** "{query}"

**Full Text of the Research Paper:**
---
{paper_context}
---

**Your Task (Follow these steps):**

1.  **Deconstruct:** First, silently read the full text and identify the following core components:
    *   **Problem Statement:** What is the central question or problem the paper is trying to solve?
    *   **Methodology:** What is the primary method, technique, or experiment used to address the problem?
    *   **Key Results & Findings:** What are the most important quantitative or qualitative results reported?
    *   **Main Conclusion:** What is the paper's final answer to the problem statement?

2.  **Synthesize for Relevance:** Now, using the components you identified, write a structured summary. Your summary MUST be tailored to address my **User's Overarching Query**.

**Output Format (You MUST use these exact Markdown headers):**

### Core Research Question
[Briefly state the main question or goal of the paper]

### Methodology
[Concisely describe the method, model, or approach used]

### Key Findings (Relevant to my Query)
[List or describe the most important results that specifically relate to the user's query]

### Main Conclusion
[State the final takeaway or conclusion of the paper]
"""
    
    summary = await llm_provider.generate(
        model_name="gemini/gemini-2.5-flash",
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        temperature=0.1
    )
    
    console.print(f"[green]✓ Finished summary for document hash:[/green] {pdf_hash[:16]}")
    
    return {"pdf_hash": pdf_hash, "summary": summary}

async def run_multi_summarize_tool(
    llm_provider: LLMProvider, 
    documents: List[Dict], # REFACTORED: Expects a list of {'pdf_hash': str, 'context': str}
    query: str
) -> List[Dict]:
    """
    The importable entry point for the tool. It runs summarization tasks in parallel.
    
    Args:
        llm_provider: An initialized LLMProvider instance.
        documents: A list of dictionaries, each containing the pre-fetched context and hash.
        query: The user's query to guide the summarization.

    Returns:
        A list of dictionaries, where each dictionary contains a pdf_hash and its summary.
    """
    console.rule("[bold blue]Executing Multi-Paper Summarization Tool[/bold blue]")
    try:
        tasks = [
            _summarize_single_paper(llm_provider, doc, query)
            for doc in documents
        ]
        
        results = await asyncio.gather(*tasks)
        
        return results
        
    except Exception as e:
        console.print(f"[bold red]An error occurred in the multi-summarize tool: {e}[/bold red]")
        return [{"pdf_hash": "error", "summary": f"A critical error occurred during processing: {e}"}]