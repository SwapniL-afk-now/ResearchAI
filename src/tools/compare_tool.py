# tools/compare_tool.py
"""
A specialized tool for comparing specific aspects across multiple documents.
This tool is a pure processor; it receives pre-fetched, targeted contexts
and synthesizes them into a final comparison report.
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

async def _extract_comparison_points(
    llm_provider: LLMProvider, 
    document: Dict, # Expects a dict with 'paper_title' and 'context'
    query: str
) -> str:
    """
    The "Map" step: Extracts the key points relevant to the comparison query
    from a pre-fetched, targeted context block.
    """
    paper_title = document.get("paper_title", "Unknown Paper")
    targeted_context = document.get("context", "")
    
    console.print(f"[cyan]Extracting comparison points from:[/cyan] '{paper_title}'")
    
    system_prompt = """You are a meticulous research analyst. Your task is to read the provided, highly relevant sections from a single research paper and extract the key points that directly address the user's comparison query. Be concise and factual."""

    user_prompt = f"""
**User's Comparison Query:** "{query}"

**Relevant Sections from the Paper "{paper_title}":**
---
{targeted_context}
---

**Your Task:**
Based ONLY on the provided sections, list the key points, findings, or characteristics of this paper that are essential for answering the user's comparison query. Use a bulleted list.
"""

    extract = await llm_provider.generate(
        model_name="gemini/gemini-2.5-flash",
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        temperature=0.0
    )
    
    return f"--- Key Points from Paper: '{paper_title}' ---\n\n{extract}\n"

async def run_compare_tool(
    llm_provider: LLMProvider, 
    documents: List[Dict], # Now expects a list of {'pdf_hash': str, 'paper_title': str, 'context': str}
    query: str
) -> str:
    """
    The importable entry point for the tool. Orchestrates the MapReduce workflow for comparison.
    """
    console.rule("[bold blue]Executing Multi-Paper Comparison Tool[/bold blue]")
    
    # --- MAP STEP ---
    console.rule("[bold blue]Phase 1: Extracting Key Comparison Points from each Paper[/bold blue]")
    tasks = [
        _extract_comparison_points(llm_provider, doc, query)
        for doc in documents
    ]
    extracted_points = await asyncio.gather(*tasks)
    
    # --- REDUCE STEP ---
    console.rule("[bold blue]Phase 2: Synthesizing the Final Comparison Report[/bold blue]")
    combined_extracts = "\n".join(extracted_points)
    
    console.print(Panel(combined_extracts, title="Synthesized Points for Final Comparison", border_style="yellow", expand=False))

    synthesis_prompt = f"""You are a senior research analyst writing a comparative report. You have been provided with key points extracted from several different research papers that are all relevant to a user's query. Your task is to synthesize these points into a single, structured comparison.

**User's Comparison Query:** "{query}"

**Extracted Key Points from each Paper:**
---
{combined_extracts}
---

**Your Task:**
Generate a comparative analysis. Structure your report using the following Markdown headers. Be objective and base your analysis strictly on the provided points.

### Overall Summary
[Provide a brief, one-paragraph summary of the main similarities or differences.]

### Similarities
[Use a bulleted list to detail the common approaches, findings, or characteristics across the papers.]

### Differences
[Use a bulleted list to detail the contrasting approaches, findings, or characteristics. Clearly state which paper is associated with which point.]

### Conclusion
[Provide a concluding thought on the significance of these differences and similarities.]
"""

    final_report = await llm_provider.generate(
        model_name="gemini/gemini-2.5-flash",
        system_prompt="You are a senior research analyst specializing in comparative analysis.",
        user_prompt=synthesis_prompt,
        temperature=0.4
    )

    console.print(Panel(Markdown(final_report), title="Final Comparative Report", border_style="green"))
    return final_report