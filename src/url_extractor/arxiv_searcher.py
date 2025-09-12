# arxiv_searcher.py
import logging
import asyncio
from typing import List
import arxiv
from rich.console import Console

console = Console()

class ArxivSearcher:
    """
    A dedicated agent to search for academic papers on arXiv.org.
    It takes a query and returns a list of URLs for the found papers.
    """
    def __init__(self):
        # The arxiv library uses a synchronous client, so we will manage it simply.
        self.client = arxiv.Client()
        logging.info("ArxivSearcher initialized.")

    async def search(self, query: str, max_results: int = 3) -> List[str]:
        """
        Performs a search on arXiv for a given query.

        Args:
            query (str): The search term or keywords.
            max_results (int): The maximum number of URLs to return.

        Returns:
            List[str]: A list of URLs pointing to the arXiv abstract pages of the papers.
        """
        console.print(f"\n[bold green]>>> Searching arXiv for query:[/bold green] '{query}'")
        
        # The original code used a complex query builder. We can simplify for now.
        # A simple query string often works well.
        
        try:
            # According to the arxiv library's documentation, the search itself
            # is a synchronous operation. To avoid blocking our async program,
            # we must run it in a separate thread using asyncio's executor.
            loop = asyncio.get_running_loop()
            
            search = arxiv.Search(
                query=query,
                max_results=max_results,
                sort_by=arxiv.SortCriterion.Relevance
            )
            
            # This is the correct way to run a blocking I/O call in an async function
            results_iterator = await loop.run_in_executor(
                None, # Use the default executor (ThreadPoolExecutor)
                list, # The function to run
                self.client.results(search) # The arguments to the function
            )
            
            # The result object has a 'pdf_url' and an 'entry_id'. The 'entry_id' is the
            # canonical URL for the abstract page (e.g., http://arxiv.org/abs/2307.08621).
            # This is generally more useful than a direct PDF link.
            urls = [result.entry_id for result in results_iterator]
            
            console.print(f"[bold green]<<< ArXiv search complete. Found {len(urls)} URLs.[/bold green]")
            return urls

        except Exception as e:
            console.print(f"[bold red]An error occurred during arXiv search: {e}[/bold red]")
            logging.error(f"ArXiv search failed for query '{query}': {e}", exc_info=True)
            return []