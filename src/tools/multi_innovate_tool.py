# tools/multi_innovate_tool.py
"""
A specialized tool for innovating across multiple documents. It uses a MapReduce
approach to first extract core technical ideas from each paper and then runs the
multi-agent debate on the synthesized context.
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

# We REUSE the powerful MultiAgentResearcher from the single-document tool
from tools.innovate_tool import MultiAgentResearcher

console = Console()

async def _extract_technical_core(
    llm_provider: LLMProvider,
    document: Dict, # Expects a dict with 'pdf_hash', 'context', and 'paper_title'
    query: str
) -> str:
    """
    The "Map" step: Extracts the core technical essence of a single paper using a
    highly structured and detailed prompt.
    """
    paper_context = document['context']
    pdf_hash = document['pdf_hash']
    paper_title = document.get("paper_title", pdf_hash[:16])
    
    console.print(f"[cyan]Extracting technical core from document:[/cyan] '{paper_title}'")
    
    system_prompt = """You are a PhD-level research analyst and technical specialist. Your task is to read the provided text of a research paper and create a dense, factual, and highly structured "Technical Profile" of the paper. Your extraction must be laser-focused on the details relevant to the user's overarching query. You must be objective and avoid conversational language entirely."""

    # --- THE FIX: Define the LaTeX example using a raw string for correctness and clarity ---
    # A raw string (r"...") treats backslashes as literal characters, which is the correct
    # way to handle LaTeX or regular expressions in Python.
    latex_example = r"`$$ L = -\sum_{i=1}^{N} y_i \log(\hat{y}_i) $$`"

    user_prompt = f"""
**User's Overarching Query:** "{query}"

**Full Text of the Research Paper:**
---
{paper_context}
---

**Your Task:**
Create a Technical Profile for this paper by extracting the following information. Be precise and thorough. If a component is not mentioned, state "Not specified."

**Output Format (You MUST use these exact Markdown headers):**

### 1. Core Problem Statement
[What is the precise, specific technical problem or research question this paper is trying to solve?]

### 2. Methodology & Architecture
[Describe the core methodology. If it's a model, detail its architecture (e.g., "Transformer-based encoder-decoder," "CNN with X layers," "GAN with specific discriminator/generator structure"). Name the specific algorithms used.]

### 3. Key Algorithms & Equations
[List any critical algorithms by name (e.g., "Adam Optimizer," "Beam Search Decoder"). If there are central mathematical equations, present them clearly, using LaTeX formatting where possible (e.g., {latex_example}).]

### 4. Datasets & Evaluation Metrics
[List the primary datasets used for training and evaluation (e.g., "ImageNet," "SQuAD 2.0"). List the key metrics used to measure performance (e.g., "Accuracy," "F1-Score," "BLEU," "Perplexity").]

### 5. Key Quantitative Results
[What are the most important numerical results or benchmark scores reported in the paper? Present them in a clear, concise manner (e.g., "Achieved 92.5% accuracy on the ImageNet test set," "Outperformed baseline by 5 BLEU points").]

### 6. Stated Limitations & Weaknesses
[What limitations, weaknesses, or potential negative results did the authors explicitly state in the paper (often found in the Discussion or Conclusion sections)?]

### 7. Relevance to User's Query
[In one or two sentences, explicitly state how the findings of this paper are directly relevant to the user's query about "{query}".]
"""

    extract = await llm_provider.generate(
        model_name="gemini/gemini-2.5-flash",
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        temperature=0.0 # Be highly factual and deterministic
    )
    
    return f"--- Technical Profile of Paper: '{paper_title}' ---\n\n{extract}\n"

async def run_multi_innovate_tool(
    llm_provider: LLMProvider, 
    documents: List[Dict],
    query: str
) -> str:
    """
    The importable entry point for the tool. Orchestrates the MapReduce workflow for innovation.
    """
    console.rule("[bold blue]Executing Multi-Paper Innovation Tool[/bold blue]")
    
    # --- MAP STEP ---
    console.rule("[bold blue]Phase 1: Extracting Technical Profiles from all Papers[/bold blue]")
    tasks = [
        _extract_technical_core(llm_provider, doc, query)
        for doc in documents
    ]
    technical_extracts = await asyncio.gather(*tasks)
    
    # --- REDUCE STEP ---
    console.rule("[bold blue]Phase 2: Synthesizing Profiles and Innovating[/bold blue]")
    combined_context = "\n".join(technical_extracts)
    
    console.print(Panel(combined_context, title="Synthesized Technical Context for Innovation", border_style="yellow", expand=False))
    
    # Reuse the original, powerful multi-agent researcher, but feed it the
    # rich, combined context from all papers.
    researcher = MultiAgentResearcher(
        llm_provider=llm_provider,
        paper_context=combined_context,
        user_goal=query
    )
    
    final_idea = await researcher.run()
    return final_idea