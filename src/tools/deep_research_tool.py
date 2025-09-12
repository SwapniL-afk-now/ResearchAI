# deep_research_tool.py
"""
Tool for coordinating deep research process:
1. Runs research pipeline (test2.py) to search and extract content
2. Runs ingestion pipeline to add extracted content to vector database
3. Generates review paper from extracted content
"""

import asyncio
import os
from typing import Optional
from rich.console import Console
from rich.panel import Panel

# Import the modified functions from other files
from src.review_paper_generator.review_paper_generator import main as research_pipeline, generate_review_paper
from src.intelligent_database.intelligent_ingestion_pipeline import main as ingestion_main

console = Console()

async def run_deep_research(
    query: str, 
    output_dir: str = "research_output", 
    max_results: int = 1,
    extract_content: bool = True,
    generate_review: bool = True
) -> str:
    """
    Run the complete deep research pipeline: search, extract, ingest, and generate review.
    
    Args:
        query: The research query to execute
        output_dir: Directory to store extracted content and results
        max_results: Maximum number of results per search platform
        extract_content: Whether to extract content from URLs
        generate_review: Whether to generate a review paper
    
    Returns:
        Path to the generated review paper or None if not generated
    """
    console.rule("[bold blue]Starting Deep Research Pipeline[/bold blue]", style="blue")
    
    try:
        # Step 1: Run research pipeline with content extraction but without review generation
        console.print(Panel(
            f"Starting research for query: '{query}'\n"
            f"Output directory: {output_dir}\n"
            f"Max results per platform: {max_results}",
            title="🔍 Research Parameters",
            border_style="cyan"
        ))
        
        await research_pipeline(
            extract_content=extract_content,
            generate_review=False,  # We'll generate review separately
            query=query,
            output_dir=output_dir,
            max_results=max_results
        )
        
        # Step 2: Ingest the extracted files into the vector database
        console.print(Panel(
            "Ingesting extracted content into vector database...",
            title="📚 Content Ingestion",
            border_style="green"
        ))
        
        await ingestion_main(directory=output_dir)
        
        # Step 3: Generate the review paper from the extracted content
        review_path = None
        if generate_review:
            console.print(Panel(
                "Generating comprehensive review paper...",
                title="📝 Review Generation",
                border_style="blue"
            ))
            
            review_path = await generate_review_paper(query, output_dir)
        
        console.print(Panel(
            "Deep research pipeline completed successfully!",
            title="✅ Completion",
            border_style="green"
        ))
        
        return review_path
        
    except Exception as e:
        console.print(Panel(
            f"Error in deep research pipeline: {str(e)}",
            title="❌ Error",
            border_style="red"
        ))
        raise

# # For testing the tool directly
# if __name__ == "__main__":
#     # Example usage
#     test_query = "machine learning in healthcare"
    
#     async def test_deep_research():
#         review_path = await run_deep_research(
#             query=test_query,
#             output_dir="test_research_output",
#             max_results=1
#         )
        
#         if review_path:
#             console.print(f"\n[bold green]Review paper generated at: {review_path}[/bold green]")
#         else:
#             console.print("\n[yellow]No review paper was generated.[/yellow]")
    
#     # Run the test
#     asyncio.run(test_deep_research())