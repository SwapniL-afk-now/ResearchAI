# mdpi_searcher.py
import logging
import asyncio
import os
from pathlib import Path
from typing import List
from urllib.parse import quote, urljoin
import json

from crawl4ai import (
    AsyncWebCrawler, 
    BrowserConfig, 
    CrawlerRunConfig,
    CacheMode,
    UndetectedAdapter,
    JsonCssExtractionStrategy
)
from crawl4ai.async_crawler_strategy import AsyncPlaywrightCrawlerStrategy
from rich.console import Console

console = Console()

class MDPISearcher:
    """
    A dedicated agent to search MDPI.com using our most robust, headless-capable
    crawl4ai strategy to handle any potential anti-bot measures.
    """
    def __init__(self):
        logging.info("MDPISearcher initialized.")
        
    async def search(self, query: str, max_results: int = 10, browser_config_override: BrowserConfig = None) -> List[str]:
        """
        Performs a search on MDPI for a given query.
        """
        console.print(f"\n[bold green]>>> Searching MDPI for query:[/bold green] '{query}'")
        
        extraction_schema = {
            "name": "MDPILinkExtractor",
            "baseSelector": ".article-item",
            "fields": [
                {
                    "name": "url",
                    "selector": "a.title-link",
                    "type": "attribute",
                    "attribute": "href"
                }
            ]
        }
        extraction_strategy = JsonCssExtractionStrategy(schema=extraction_schema)

        user_data_dir = os.path.join(Path.home(), ".mdpi_crawler_profile")
        os.makedirs(user_data_dir, exist_ok=True)

        browser_config = browser_config_override if browser_config_override else BrowserConfig(
            headless=True,
            use_persistent_context=True,
            user_data_dir=user_data_dir,
            enable_stealth=True,
        )

        undetected_adapter = UndetectedAdapter()
        crawler_strategy = AsyncPlaywrightCrawlerStrategy(
            browser_config=browser_config,
            browser_adapter=undetected_adapter
        )
        
        run_config = CrawlerRunConfig(
            cache_mode=CacheMode.BYPASS, 
            page_timeout=90000,
            extraction_strategy=extraction_strategy
        )
        
        found_urls = []
        async with AsyncWebCrawler(crawler_strategy=crawler_strategy, config=browser_config) as crawler:
            try:
                search_url = f"https://www.mdpi.com/search?q={quote(query)}"
                
                result = await crawler.arun(search_url, config=run_config, magic=True)
                
                if result and result.success and result.extracted_content:
                    extracted_data = json.loads(result.extracted_content)
                    
                    # --- THE FIX ---
                    # Define the base URL and use urljoin to construct the full, absolute URL.
                    base_url = "https://www.mdpi.com"
                    urls = [
                        urljoin(base_url, item['url']) 
                        for item in extracted_data if 'url' in item and item['url']
                    ]
                    found_urls = urls[:max_results]

            except Exception as e:
                console.print(f"[bold red]An error occurred during the MDPI crawl: {e}[/bold red]")

        console.print(f"[bold green]<<< MDPI search complete. Found {len(found_urls)} URLs.[/bold green]")
        return found_urls