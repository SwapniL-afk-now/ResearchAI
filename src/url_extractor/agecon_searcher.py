
# # agecon_searcher.py
# import logging
# import asyncio
# from typing import List
# from urllib.parse import urljoin

# from selenium import webdriver
# from selenium.webdriver.chrome.options import Options as ChromeOptions
# from selenium.webdriver.common.by import By
# from selenium.webdriver.support.ui import WebDriverWait
# from selenium.webdriver.support import expected_conditions as EC
# from selenium.common.exceptions import TimeoutException, NoSuchElementException
# from fake_useragent import UserAgent
# from rich.console import Console

# console = Console()

# class AgEconSearcher:
#     """
#     A dedicated agent to search AgEcon Search using a robust Selenium script
#     that interacts with the search form directly, based on proven logic.
#     """
#     def __init__(self):
#         self.user_agent = UserAgent()
#         logging.info("AgEconSearcher initialized with Selenium.")

#     def _blocking_scrape_task(self, query: str, max_results: int) -> List[str]:
#         """
#         The core synchronous method that runs the Selenium browser logic,
#         directly adapted from your proven code.
#         """
#         urls: List[str] = []
#         driver = None
        
#         console.print("[cyan]  -> Launching Selenium headless browser for AgEcon search...[/cyan]")
        
#         try:
#             options = ChromeOptions()
#             options.add_argument("--headless")
#             options.add_argument("--disable-gpu")
#             options.add_argument("--window-size=1920,1080")
#             options.add_argument("--no-sandbox")
#             options.add_argument("--disable-dev-shm-usage")
#             options.add_argument(f"user-agent={self.user_agent.random}")
            
#             driver = webdriver.Chrome(options=options)
#             driver.set_page_load_timeout(30)

#             # 1. Go to the homepage
#             driver.get("https://ageconsearch.umn.edu/?ln=en")
            
#             # 2. Find the input box and wait for it
#             search_input = WebDriverWait(driver, 20).until(
#                 EC.element_to_be_clickable((By.ID, "search-input-p"))
#             )
            
#             # 3. Type the query and click the search button
#             search_input.clear()
#             search_input.send_keys(query)
#             search_button = driver.find_element(By.NAME, "action_search")
#             search_button.click()
            
#             # 4. Wait for the results table to appear on the new page
#             WebDriverWait(driver, 40).until(
#                 EC.presence_of_all_elements_located((By.XPATH, "//table[@id='main-content']/tbody/tr"))
#             )
            
#             # 5. Find all table rows
#             table_rows = driver.find_elements(By.XPATH, "//table[@id='main-content']/tbody/tr")

#             console.print(f"[cyan]  -> Found {len(table_rows)} potential results. Extracting URLs...[/cyan]")
            
#             for row in table_rows:
#                 if len(urls) >= max_results:
#                     break
#                 try:
#                     # Find the link within the row
#                     link_tag = row.find_element(By.CSS_SELECTOR, "a.pdf-preview-target")
#                     article_url = link_tag.get_attribute("href")
#                     if article_url:
#                         urls.append(article_url)
#                 except NoSuchElementException:
#                     # This row was not a valid result, so we skip it.
#                     continue
                    
#         except TimeoutException:
#             console.print(f"[bold red]Timeout occurred while waiting for AgEcon search results for query: '{query}'[/bold red]")
#         except Exception as e:
#             console.print(f"[bold red]An error occurred during AgEcon scraping: {e}[/bold red]")
#             logging.error(f"AgEcon scraping task failed: {e}", exc_info=True)
#         finally:
#             if driver:
#                 driver.quit()
#                 console.print("[cyan]  -> Selenium browser closed.[/cyan]")
        
#         return urls

#     async def search(self, query: str, max_results: int = 10) -> List[str]:
#         """
#         Performs a search by running the blocking Selenium scrape task in a separate thread.
#         """
#         console.print(f"\n[bold green]>>> Searching AgEcon Search for query:[/bold green] '{query}'")
        
#         loop = asyncio.get_running_loop()
        
#         relative_urls = await loop.run_in_executor(
#             None,
#             self._blocking_scrape_task,
#             query,
#             max_results
#         )
        
#         # Post-process the URLs to make them absolute
#         base_url = "https://ageconsearch.umn.edu"
#         found_urls = [urljoin(base_url, rel_url) for rel_url in relative_urls]
        
#         console.print(f"[bold green]<<< AgEcon search complete. Found {len(found_urls)} URLs.[/bold green]")
#         return found_urls


# agecon_searcher.py (Cleaned Output Version)
import logging
import asyncio
import os # 
from typing import List
from urllib.parse import urljoin

from selenium import webdriver
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.chrome.service import Service as ChromeService # 
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from fake_useragent import UserAgent
from rich.console import Console

console = Console()

class AgEconSearcher:
    """
    A dedicated agent to search AgEcon Search using a robust Selenium script
    that interacts with the search form directly, based on proven logic.
    """
    def __init__(self):
        self.user_agent = UserAgent()
        logging.info("AgEconSearcher initialized with Selenium.")

    def _blocking_scrape_task(self, query: str, max_results: int) -> List[str]:
        """
        The core synchronous method that runs the Selenium browser logic,
        with suppressed driver logging for cleaner output.
        """
        urls: List[str] = []
        driver = None
        
        console.print("[cyan]  -> Launching Selenium headless browser for AgEcon search...[/cyan]")
        
        try:
            options = ChromeOptions()
            options.add_argument("--headless")
            options.add_argument("--disable-gpu")
            options.add_argument("--window-size=1920,1080")
            options.add_argument("--no-sandbox")
            options.add_argument("--disable-dev-shm-usage")
            options.add_argument(f"user-agent={self.user_agent.random}")

            # 🅱️ STEP 1: Add experimental options to exclude noisy logs
            # This is the key change to suppress DevTools and USB/GCM errors.
            options.add_experimental_option('excludeSwitches', ['enable-logging'])
            
            # 🅰️ STEP 2: Configure the Chrome Service to suppress output
            # This prevents the "DevTools listening on..." message.
            # We point it to a null device to discard the logs.
            service = ChromeService(log_output=os.devnull)

            # 
            driver = webdriver.Chrome(options=options, service=service)
            driver.set_page_load_timeout(30)

            # 1. Go to the homepage
            driver.get("https://ageconsearch.umn.edu/?ln=en")
            
            # 2. Find the input box and wait for it
            search_input = WebDriverWait(driver, 20).until(
                EC.element_to_be_clickable((By.ID, "search-input-p"))
            )
            
            # 3. Type the query and click the search button
            search_input.clear()
            search_input.send_keys(query)
            search_button = driver.find_element(By.NAME, "action_search")
            search_button.click()
            
            # 4. Wait for the results table to appear on the new page
            WebDriverWait(driver, 40).until(
                EC.presence_of_all_elements_located((By.XPATH, "//table[@id='main-content']/tbody/tr"))
            )
            
            # 5. Find all table rows
            table_rows = driver.find_elements(By.XPATH, "//table[@id='main-content']/tbody/tr")

            console.print(f"[cyan]  -> Found {len(table_rows)} potential results. Extracting URLs...[/cyan]")
            
            for row in table_rows:
                if len(urls) >= max_results:
                    break
                try:
                    link_tag = row.find_element(By.CSS_SELECTOR, "a.pdf-preview-target")
                    article_url = link_tag.get_attribute("href")
                    if article_url:
                        urls.append(article_url)
                except NoSuchElementException:
                    continue
                    
        except TimeoutException:
            console.print(f"[bold red]Timeout occurred while waiting for AgEcon search results for query: '{query}'[/bold red]")
        except Exception as e:
            console.print(f"[bold red]An error occurred during AgEcon scraping: {e}[/bold red]")
            logging.error(f"AgEcon scraping task failed: {e}", exc_info=True)
        finally:
            if driver:
                driver.quit()
                console.print("[cyan]  -> Selenium browser closed.[/cyan]")
        
        return urls

    async def search(self, query: str, max_results: int = 10) -> List[str]:
        """
        Performs a search by running the blocking Selenium scrape task in a separate thread.
        """
        console.print(f"\n[bold green]>>> Searching AgEcon Search for query:[/bold green] '{query}'")
        
        loop = asyncio.get_running_loop()
        
        relative_urls = await loop.run_in_executor(
            None,
            self._blocking_scrape_task,
            query,
            max_results
        )
        
        base_url = "https://ageconsearch.umn.edu"
        found_urls = [urljoin(base_url, rel_url) for rel_url in relative_urls]
        
        console.print(f"[bold green]<<< AgEcon search complete. Found {len(found_urls)} URLs.[/bold green]")
        return found_urls