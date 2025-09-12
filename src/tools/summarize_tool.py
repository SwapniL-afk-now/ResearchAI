# tools/summarize_tool.py
"""
A specialized tool module for handling the 'summarize' intent.
It is designed to be imported and called by a router application.
This tool uses a single LLM call for efficient summarization.
"""
import sys
import os
import asyncio

# Add the parent directory to the path to allow imports from services.py
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.services import LLMProvider
from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown

# Create a console instance for this tool's own rich output
console = Console()

async def run_summarize_tool(llm_provider: LLMProvider, context: str, query: str) -> str:
    """
    The main function for the summarization tool.

    Args:
        llm_provider: An initialized instance of the LLMProvider service.
        context: The research paper context to summarize from.
        query: The user's specific query guiding the summarization.

    Returns:
        The generated summary as a string.
    """
    console.rule("[bold blue]Executing Summarize Tool[/bold blue]")
    
    try:
        # This prompt is highly specific to the summarization task.
        system_prompt = """You are a highly skilled research assistant specializing in summarization. Your sole purpose is to read the provided context and the user's query, and then generate a concise, accurate summary that directly addresses the user's question.

**Instructions:**
1.  Base your summary *exclusively* on the information given in the **Context**. Do not add any external information.
2.  Keep the summary brief and to the point. Focus on the key information that answers the **User's Query**.
3.  Use clear and straightforward language. Avoid jargon where possible, unless it is essential to the topic.
4.  Structure the output in a readable format, using paragraphs or bullet points if it improves clarity.
"""

        user_prompt = f"""
**Context from Research Paper:**
---
{context}
---

**User's Query:** "{query}"

Based *only* on the context provided, generate a concise summary that addresses my query.
"""
        
        console.print(f"[cyan]Generating summary for query:[/cyan] '{query}'")

        # A single, direct call to the LLM provider.
        # A lower temperature (e.g., 0.2) makes the output more focused and deterministic, which is good for summarization.
        summary = await llm_provider.generate(
            model_name="gemini/gemini-2.5-flash",
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=0.2
        )

        console.print(Panel(Markdown(summary), title="Generated Summary", border_style="green"))
        return summary

    except Exception as e:
        console.print(f"[bold red]An error occurred in the summarize tool: {e}[/bold red]")
        return f"An internal error occurred while trying to generate the summary. Please check the logs. Error: {e}"