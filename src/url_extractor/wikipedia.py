import logging
import asyncio
import os
from typing import List
from urllib.parse import urljoin

from selenium import webdriver
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from fake_useragent import UserAgent
from rich.console import Console
import requests
from bs4 import BeautifulSoup
import html2text

# --- Basic Setup ---
console = Console()
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')


class WikipediaSearcher:
    """
    A dedicated agent to search Wikipedia using a robust Selenium script
    that interacts with the search form and scrapes the results page.
    """
    def __init__(self):
        self.user_agent = UserAgent()
        logging.info("WikipediaSearcher initialized with Selenium.")

    def _blocking_scrape_task(self, query: str, max_results: int) -> List[str]:
        """
        The core synchronous method that runs the Selenium browser logic
        to search Wikipedia and extract result URLs.
        """
        urls: List[str] = []
        driver = None
        
        console.print("[cyan]  -> Launching Selenium headless browser for Wikipedia search...[/cyan]")
        
        try:
            options = ChromeOptions()
            options.add_argument("--headless")
            options.add_argument("--disable-gpu")
            options.add_argument("--window-size=1920,1080")
            options.add_argument("--no-sandbox")
            options.add_argument("--disable-dev-shm-usage")
            options.add_argument(f"user-agent={self.user_agent.random}")
            # Suppress noisy logs from Selenium/Chrome
            options.add_experimental_option('excludeSwitches', ['enable-logging'])
            service = ChromeService(log_output=os.devnull)

            driver = webdriver.Chrome(options=options, service=service)
            driver.set_page_load_timeout(45)

            # 1. Go to the Wikipedia homepage
            driver.get("https://www.wikipedia.org/")
            
            # 2. Find the search input box, wait for it to be clickable
            search_input = WebDriverWait(driver, 30).until(
                EC.element_to_be_clickable((By.ID, "searchInput"))
            )
            
            # 3. Type the query and click the search button
            search_input.clear()
            search_input.send_keys(query)
            # The search button is a <button type="submit">
            search_button = driver.find_element(By.CSS_SELECTOR, "button[type='submit']")
            search_button.click()
            
            # 4. Wait for the search results page to load
            # A reliable element to wait for is the container for the search results.
            WebDriverWait(driver, 30).until(
                EC.presence_of_element_located((By.CLASS_NAME, "mw-search-results-container"))
            )
            
            # 5. Find all search result link elements
            # Each result heading is a div with a link inside.
            result_links = driver.find_elements(By.CSS_SELECTOR, "div.mw-search-result-heading > a")

            console.print(f"[cyan]  -> Found {len(result_links)} potential results. Extracting URLs...[/cyan]")
            
            for link_tag in result_links:
                if len(urls) >= max_results:
                    break
                try:
                    article_url = link_tag.get_attribute("href")
                    if article_url:
                        urls.append(article_url)
                except Exception:
                    # If any error occurs with a single link, just skip it
                    continue
                    
        except TimeoutException:
            console.print(f"[bold red]Timeout occurred while waiting for Wikipedia search results for query: '{query}'[/bold red]")
        except Exception as e:
            console.print(f"[bold red]An error occurred during Wikipedia scraping: {e}[/bold red]")
            logging.error(f"Wikipedia scraping task failed: {e}", exc_info=True)
        finally:
            if driver:
                driver.quit()
                console.print("[cyan]  -> Selenium browser closed.[/cyan]")
        
        return urls

    async def search(self, query: str, max_results: int = 10) -> List[str]:
        """
        Performs a search by running the blocking Selenium scrape task in a separate thread.
        """
        console.print(f"\n[bold green]>>> Searching Wikipedia for query:[/bold green] '{query}'")
        
        loop = asyncio.get_running_loop()
        
        # Run the synchronous, blocking function in a thread pool executor
        found_urls = await loop.run_in_executor(
            None,
            self._blocking_scrape_task,
            query,
            max_results
        )
        
        console.print(f"[bold green]<<< Wikipedia search complete. Found {len(found_urls)} URLs.[/bold green]")
        return found_urls

def fetch_and_convert_to_markdown(url: str) -> str:
    """
    Fetches the content of a URL and converts its main body to Markdown.
    
    Args:
        url: The URL of the webpage to fetch.
        
    Returns:
        A string containing the webpage content as Markdown, or an error message.
    """
    try:
        headers = {'User-Agent': UserAgent().random}
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status() # Raise an exception for bad status codes (4xx or 5xx)

        soup = BeautifulSoup(response.text, 'html.parser')
        
        # Find the main content of a Wikipedia page (this is specific to Wikipedia)
        # The main content is usually within a div with id="mw-content-text"
        content_div = soup.find(id='mw-content-text')
        
        if not content_div:
            return "Error: Could not find the main content div ('#mw-content-text') on the page."

        # Convert the HTML of the main content to Markdown
        h = html2text.HTML2Text()
        h.ignore_links = False # Set to True if you don't want hyperlinks in the markdown
        markdown_content = h.handle(str(content_div))
        
        return markdown_content

    except requests.RequestException as e:
        return f"Error fetching URL {url}: {e}"
    except Exception as e:
        return f"An unexpected error occurred during markdown conversion: {e}"

# # This block allows the script to be run directly from the command line
# if __name__ == "__main__":
#     async def main():
#         """Main function to run the search and display results."""
#         # Define your search query here
#         search_query = "BRRI-28 rice crop"
#         num_results = 5

#         searcher = WikipediaSearcher()
#         urls = await searcher.search(search_query, max_results=num_results)

#         if not urls:
#             console.print(f"\n[bold yellow]No URLs found for the query '{search_query}'.[/bold yellow]")
#             return
            
#         console.print(f"\n[bold magenta]--- Found {len(urls)} URLs ---[/bold magenta]")
#         for i, url in enumerate(urls, 1):
#             console.print(f"{i}. [link={url}]{url}[/link]")

#         # --- Example: Fetch and convert the first result to Markdown ---
#         console.print(f"\n[bold magenta]--- Fetching and converting first URL to Markdown ---[/bold magenta]")
#         if urls:
#             first_url = urls[0]
#             console.print(f"Fetching content from: [link={first_url}]{first_url}[/link]...")
#             markdown_content = fetch_and_convert_to_markdown(first_url)
            
#             # Save the markdown to a file
#             filename = "wikipedia_article.md"
#             with open(filename, "w", encoding="utf-8") as f:
#                 f.write(markdown_content)
            
#             console.print(f"[bold green]Successfully saved markdown content to '{filename}'[/bold green]")
#             # Optionally, print a snippet of the markdown
#             console.print("\n[bold cyan]--- Markdown Snippet ---[/bold cyan]")
#             console.print(markdown_content[:800] + "...")


#     # To run the async main function
#     try:
#         asyncio.run(main())
#     except KeyboardInterrupt:
#         console.print("\n[bold red]Program interrupted by user.[/bold red]")

