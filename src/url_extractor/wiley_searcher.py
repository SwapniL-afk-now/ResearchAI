# wiley_searcher.py
import logging
import asyncio
import os
from pathlib import Path
from typing import List
from urllib.parse import quote, urljoin

from crawl4ai import (
    AsyncWebCrawler, 
    BrowserConfig, 
    CrawlerRunConfig,
    CacheMode,
    UndetectedAdapter,
    JsonCssExtractionStrategy # We'll use this for clean URL extraction
)
from crawl4ai.async_crawler_strategy import AsyncPlaywrightCrawlerStrategy
from rich.console import Console
import json

console = Console()

class WileySearcher:
    """
    A dedicated agent to search Wiley using the most robust, headless-capable
    crawl4ai strategy to bypass advanced anti-bot measures.
    """
    def __init__(self):
        # We will create the crawler inside the async search method.
        logging.info("WileySearcher initialized.")
        
    async def search(self, query: str, max_results: int = 10, browser_config_override: BrowserConfig = None) -> List[str]:
        """
        Performs a search on Wiley for a given query using a heavy-duty,
        stateful, undetectable crawler configuration.
        """
        console.print(f"\n[bold green]>>> Searching Wiley for query:[/bold green] '{query}'")
        
        # --- 1. Define the URL Extraction Strategy ---
        # This schema will precisely target the links we want and nothing else.
        extraction_schema = {
            "name": "WileyLinkExtractor",
            "baseSelector": "li.search__item", # The container for each search result
            "fields": [
                {
                    "name": "url",
                    "selector": "a.publication_title", # The link element
                    "type": "attribute",
                    "attribute": "href" # We only want the href attribute
                }
            ]
        }
        extraction_strategy = JsonCssExtractionStrategy(schema=extraction_schema)

        # --- 2. Create a Persistent User Profile Directory ---
        user_data_dir = os.path.join(Path.home(), ".wiley_crawler_profile")
        os.makedirs(user_data_dir, exist_ok=True)

        # --- 3. Configure the Browser to be as Human-Like as Possible ---
        browser_config = browser_config_override if browser_config_override else BrowserConfig(
                headless=True,
                use_persistent_context=True,
                user_data_dir=user_data_dir,
                enable_stealth=True,
            )

        # --- 4. Build the Custom Crawler Strategy with the UndetectedAdapter ---
        undetected_adapter = UndetectedAdapter()
        crawler_strategy = AsyncPlaywrightCrawlerStrategy(
            browser_config=browser_config,
            browser_adapter=undetected_adapter
        )
        
        # --- 5. Configure the Specific Crawl Job ---
        run_config = CrawlerRunConfig(
            cache_mode=CacheMode.BYPASS, 
            page_timeout=90000, # 90 seconds
            extraction_strategy=extraction_strategy
        )
        
        found_urls = []
        # --- 6. Initialize and Run the Crawler ---
        async with AsyncWebCrawler(crawler_strategy=crawler_strategy, config=browser_config) as crawler:
            try:
                search_url = f"https://onlinelibrary.wiley.com/action/doSearch?AllField={quote(query)}"
                
                # The 'magic' flag is useful for automatically handling cookie banners
                result = await crawler.arun(search_url, config=run_config, magic=True)
                
                if result and result.success and result.extracted_content:
                    # The result is a JSON string of a list of objects, e.g., '[{"url": "..."}, ...]'
                    extracted_data = json.loads(result.extracted_content)
                    # We need to handle relative URLs, just in case
                    base_url = "https://onlinelibrary.wiley.com"
                    urls = [urljoin(base_url, item['url']) for item in extracted_data if 'url' in item]
                    found_urls = urls[:max_results]

            except Exception as e:
                console.print(f"[bold red]An error occurred during the Wiley crawl: {e}[/bold red]")

        console.print(f"[bold green]<<< Wiley search complete. Found {len(found_urls)} URLs.[/bold green]")
        return found_urls