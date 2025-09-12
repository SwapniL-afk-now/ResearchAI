# google_scholar_searcher.py (Enhanced Anti-Bot Version)
import logging
import asyncio
import os
import random
from pathlib import Path
from typing import List
from urllib.parse import quote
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
from playwright.async_api import Page, TimeoutError as PlaywrightTimeoutError

console = Console()


# 🅱️ STEP 2: Create a powerful pre-crawl hook for human-like interaction.
async def human_like_interaction_hook(page: Page, **kwargs):
    """
    This hook runs after a page is created but before navigation.
    It simulates human behavior to avoid bot detection.
    """
    console.print("   [HOOK] Running human-like interaction hook...")
    
    # Simulate a user pausing for a moment.
    await asyncio.sleep(random.uniform(1.5, 3.0))

    try:
        # 🅲️ STEP 3: Explicitly handle the cookie consent banner.
        # This selector targets the "Accept all" button on Google's consent form.
        accept_button_selector = 'button[aria-label="Accept all"]'
        await page.wait_for_selector(accept_button_selector, timeout=5000)
        await page.click(accept_button_selector)
        console.print("   [HOOK] Clicked the 'Accept all' cookie button.")
        # Wait for the consent form to disappear.
        await page.wait_for_load_state('domcontentloaded', timeout=5000)
    except PlaywrightTimeoutError:
        console.print("   [HOOK] No cookie banner found or it disappeared, continuing...")
    except Exception as e:
        console.print(f"   [HOOK] Error clicking cookie button: {e}")

    # Simulate random mouse movements to appear more human.
    try:
        viewport_size = page.viewport_size
        if viewport_size:
            for _ in range(5):
                await page.mouse.move(
                    random.uniform(0, viewport_size['width']),
                    random.uniform(0, viewport_size['height']),
                    steps=random.randint(5, 10) # Move in a less direct path
                )
                await asyncio.sleep(random.uniform(0.1, 0.3))
            console.print("   [HOOK] Simulated random mouse movements.")
    except Exception as e:
        console.print(f"   [HOOK] Could not simulate mouse movements: {e}")
        
    return page


class GoogleScholarSearcher:
    """
    A dedicated agent to search Google Scholar using a robust, human-like
    crawling strategy to bypass advanced anti-bot measures.
    """
    def __init__(self):
        logging.info("GoogleScholarSearcher initialized.")
        
    async def search(self, query: str, max_results: int = 10, browser_config_override: BrowserConfig = None) -> List[str]:
        """
        Performs a search on Google Scholar for a given query.
        """
        console.print(f"\n[bold green]>>> Searching Google Scholar for query:[/bold green] '{query}'")
        
        # 🅰️ STEP 1: Refine the extraction selector for better stability.
        # This targets a specific data attribute on each result block.
        extraction_schema = {
            "name": "GoogleScholarLinkExtractor",
            "baseSelector": "div[data-cid]", # A more stable selector for each result item
            "fields": [
                {
                    "name": "url",
                    "selector": ".gs_rt a",
                    "type": "attribute",
                    "attribute": "href"
                }
            ]
        }
        extraction_strategy = JsonCssExtractionStrategy(schema=extraction_schema)

        user_data_dir = os.path.join(Path.home(), ".google_scholar_crawler_profile")
        os.makedirs(user_data_dir, exist_ok=True)

        # Keep these robust settings
        browser_config =BrowserConfig(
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
        
        # 🅱️ STEP 2 (continued): Assign the hook to the crawler strategy.
        # This hook will now run automatically for every page created.
        crawler_strategy.on_page_context_created = human_like_interaction_hook
        
        # 🅳️ STEP 4: Add a post-navigation delay before extraction.
        run_config = CrawlerRunConfig(
            cache_mode=CacheMode.BYPASS, 
            page_timeout=90000,
            extraction_strategy=extraction_strategy,
            delay_before_return_html=random.uniform(2.0, 4.0) # Wait 2-4 seconds after page load
        )
        
        found_urls = []
        async with AsyncWebCrawler(crawler_strategy=crawler_strategy, config=browser_config) as crawler:
            try:
                search_url = f"https://scholar.google.com/scholar?q={quote(query)}&hl=en"
                
                # The 'magic' flag is still useful as a fallback for other popups.
                result = await crawler.arun(search_url, config=run_config, magic=True)
                
                if result and result.success and result.extracted_content:
                    extracted_data = json.loads(result.extracted_content)
                    urls = [item['url'] for item in extracted_data if 'url' in item and item['url']]
                    found_urls = urls[:max_results]
                elif not result.success:
                     console.print(f"[bold red]Crawl failed.[/bold red] Reason: {result.error_message or 'No specific error message'}")

            except Exception as e:
                console.print(f"[bold red]An error occurred during the Google Scholar crawl: {e}[/bold red]")

        console.print(f"[bold green]<<< Google Scholar search complete. Found {len(found_urls)} URLs.[/bold green]")
        return found_urls