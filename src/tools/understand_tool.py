# tools/understand_tool.py
"""
A specialized tool for explaining concepts from multiple documents concurrently.
It is designed to work with targeted, semantically relevant context, not full papers.
"""
import sys
import os
import asyncio
from typing import List, Dict

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.services import LLMProvider
from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown

console = Console()

async def _explain_single_document_concept(
    llm_provider: LLMProvider,
    document: Dict, # Expects a dict with 'pdf_hash', 'paper_title', and 'context'
    query: str
) -> Dict:
    """
    An internal helper function to generate an explanation from one paper's targeted context.
    """
    pdf_hash = document['pdf_hash']
    paper_title = document.get("paper_title", "Unknown Paper")
    targeted_context = document.get("context", "")
    
    console.print(f"[cyan]Generating explanation from:[/cyan] '{paper_title}'")
    
    system_prompt = """You are an expert educator and research assistant. Your sole purpose is to explain a specific concept from a research paper in a clear, simple, and accurate way. You must base your explanation *exclusively* on the provided sections of the text."""

    user_prompt = f"""
**User's Query:** "{query}"

**Relevant Sections from the Paper "{paper_title}":**
---
{targeted_context}
---

**Your Task:**
Based *only* on the provided text sections, explain the concept or answer the question from the user's query. Use clear, simple language. If the context is insufficient to provide a confident answer, you must state that the provided sections do not contain the necessary information. Structure your answer for maximum clarity.
"""

    explanation = await llm_provider.generate(
        model_name="gemini/gemini-2.5-flash",
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        temperature=0.1 # Low temperature for factual, clear explanations
    )
    
    console.print(f"[green]✓ Finished explanation for:[/green] '{paper_title}'")
    
    return {"pdf_hash": pdf_hash, "paper_title": paper_title, "explanation": explanation}

async def run_understand_tool(
    llm_provider: LLMProvider,
    documents: List[Dict], # Expects a list of {'pdf_hash': str, 'paper_title': str, 'context': str}
    query: str
) -> List[Dict]:
    """
    The importable entry point for the tool. It runs explanation tasks in parallel.
    """
    console.rule("[bold blue]Executing Understanding Tool[/bold blue]")
    try:
        tasks = [
            _explain_single_document_concept(llm_provider, doc, query)
            for doc in documents
        ]
        
        results = await asyncio.gather(*tasks)
        return results
        
    except Exception as e:
        console.print(f"[bold red]An error occurred in the understand tool: {e}[/bold red]")
        return [{"pdf_hash": "error", "paper_title": "Error", "explanation": f"A critical error occurred: {e}"}]