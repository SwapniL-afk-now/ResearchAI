# """
# Google Search Tool with Cloudflare bypass mechanisms.
# This version handles anti-bot challenges and uses multiple strategies to get Google results.
# """
# import asyncio
# import os
# import json
# import re
# import random
# from pathlib import Path
# from typing import List, Dict, Any, Tuple
# from urllib.parse import quote, parse_qs, unquote
# from bs4 import BeautifulSoup

# # --- Core Dependencies ---
# import google.generativeai as genai
# from sentence_transformers import SentenceTransformer
# from sklearn.metrics.pairwise import cosine_similarity
# import numpy as np
# from crawl4ai import (
#     AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode,
#     UndetectedAdapter
# )
# from crawl4ai.async_crawler_strategy import AsyncPlaywrightCrawlerStrategy
# from crawl4ai.content_filter_strategy import PruningContentFilter
# from crawl4ai.markdown_generation_strategy import DefaultMarkdownGenerator
# from rich.console import Console
# from dotenv import load_dotenv

# # Optional: Google Custom Search API as fallback
# try:
#     from googleapiclient.discovery import build
#     HAS_GOOGLE_API = True
# except ImportError:
#     HAS_GOOGLE_API = False

# # --- Initial Setup ---
# console = Console()

# # Load environment variables
# try:
#     load_dotenv()
#     api_key = os.getenv("GOOGLE_API_KEY")
#     if not api_key:
#         raise ValueError("GOOGLE_API_KEY not found in environment variables.")
#     genai.configure(api_key=api_key)
#     console.print("[green]✓ Google API key configured successfully.[/green]")
# except Exception as e:
#     console.print(f"[bold red]FATAL: Could not configure Google API: {e}[/bold red]")
#     raise


# # ==============================================================================
# # Cloudflare Challenge Handler
# # ==============================================================================
# async def handle_cloudflare_challenge(page):
#     """
#     Handle Cloudflare challenge if detected.
#     """
#     try:
#         # Wait for page to stabilize
#         await asyncio.sleep(2)
        
#         # Check for Cloudflare challenge
#         cloudflare_detected = False
        
#         # Check for Cloudflare iframe
#         try:
#             iframe = await page.query_selector('iframe[src*="challenges.cloudflare.com"]')
#             if iframe:
#                 cloudflare_detected = True
#                 console.print("[yellow]Cloudflare challenge detected - attempting to solve...[/yellow]")
#         except:
#             pass
        
#         # Check for Cloudflare text
#         if not cloudflare_detected:
#             page_content = await page.content()
#             if 'Checking your browser' in page_content or 'Just a moment' in page_content:
#                 cloudflare_detected = True
#                 console.print("[yellow]Cloudflare check detected - waiting...[/yellow]")
        
#         if cloudflare_detected:
#             # Wait for Cloudflare to process
#             console.print("[dim]Waiting for Cloudflare to complete...[/dim]")
#             await asyncio.sleep(5)
            
#             # Try to click the checkbox if it exists
#             try:
#                 checkbox = await page.query_selector('input[type="checkbox"]')
#                 if checkbox:
#                     await checkbox.click()
#                     console.print("[green]Clicked Cloudflare checkbox[/green]")
#                     await asyncio.sleep(3)
#             except:
#                 pass
            
#             # Wait for redirect
#             await page.wait_for_load_state('networkidle', timeout=10000)
            
#         return True
#     except Exception as e:
#         console.print(f"[yellow]Cloudflare handler error: {e}[/yellow]")
#         return False


# # ==============================================================================
# # CLASS 1: GoogleSearcher with Anti-Bot Bypass
# # ==============================================================================
# class GoogleSearcher:
#     """
#     Google searcher with multiple strategies to bypass anti-bot measures.
#     """
    
#     def __init__(self):
#         # Check for Google Custom Search API credentials
#         self.google_api_key = os.getenv("GOOGLE_CUSTOM_SEARCH_API_KEY") or os.getenv("GOOGLE_API_KEY")
#         self.search_engine_id = os.getenv("GOOGLE_SEARCH_ENGINE_ID")
#         self.use_api = bool(self.google_api_key and self.search_engine_id and HAS_GOOGLE_API)
        
#         if self.use_api:
#             console.print("[green]Google Custom Search API available as fallback[/green]")
    
#     async def search(self, query: str, max_results: int = 10) -> List[str]:
#         """
#         Search Google with multiple strategies.
#         """
#         console.print(f"\n[bold green]>>> Searching Google for query:[/bold green] '{query}'")
        
#         # Strategy 1: Try web scraping with anti-bot measures
#         urls = await self._search_with_scraping(query, max_results)
        
#         # Strategy 2: If scraping fails and API is available, use Google Custom Search API
#         if not urls and self.use_api:
#             console.print("[yellow]Scraping failed, trying Google Custom Search API...[/yellow]")
#             urls = await self._search_with_api(query, max_results)
        
#         # Strategy 3: If still no results, try alternative Google domain
#         if not urls:
#             console.print("[yellow]Trying alternative Google domain...[/yellow]")
#             urls = await self._search_alternative_domain(query, max_results)
        
#         if not urls:
#             console.print("[red]All search strategies failed. Google may be blocking requests.[/red]")
        
#         return urls
    
#     async def _search_with_scraping(self, query: str, max_results: int) -> List[str]:
#         """
#         Scrape Google search with anti-detection measures.
#         """
#         search_url = f"https://www.google.com/search?q={quote(query)}&hl=en&gl=us&num={max_results * 2}"
        
#         # Create persistent profile to appear more legitimate
#         user_data_dir = os.path.join(Path.home(), ".google_crawler_profile")
#         os.makedirs(user_data_dir, exist_ok=True)
        
#         # Randomize user agent
#         user_agents = [
#             "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
#             "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
#             "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
#         ]
        
#         browser_config = BrowserConfig(
#             headless=False,  # Run with GUI to appear more human
#             use_persistent_context=True,
#             user_data_dir=user_data_dir,
#             enable_stealth=True,
#             viewport={"width": 1920, "height": 1080},
#             user_agent=random.choice(user_agents),
#             headers={
#                 "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
#                 "Accept-Language": "en-US,en;q=0.5",
#                 "Accept-Encoding": "gzip, deflate, br",
#                 "DNT": "1",
#                 "Connection": "keep-alive",
#                 "Upgrade-Insecure-Requests": "1"
#             }
#         )
        
#         # Use undetected adapter
#         crawler_strategy = AsyncPlaywrightCrawlerStrategy(
#             browser_config=browser_config,
#             browser_adapter=UndetectedAdapter()
#         )
        
#         # Add hook for Cloudflare
#         crawler_strategy.on_page_created = handle_cloudflare_challenge
        
#         urls = []
        
#         async with AsyncWebCrawler(crawler_strategy=crawler_strategy, config=browser_config) as crawler:
#             # Add human-like delays
#             await asyncio.sleep(random.uniform(1, 3))
            
#             run_config = CrawlerRunConfig(
#                 cache_mode=CacheMode.BYPASS,
#                 page_timeout=60000,  # Longer timeout for Cloudflare
#                 js_code="""
#                     // Human-like scrolling
#                     async function humanScroll() {
#                         // Random scroll positions
#                         for(let i = 0; i < 3; i++) {
#                             let scrollPos = Math.random() * document.body.scrollHeight;
#                             window.scrollTo({
#                                 top: scrollPos,
#                                 behavior: 'smooth'
#                             });
#                             await new Promise(r => setTimeout(r, 1000 + Math.random() * 1000));
#                         }
#                         // Scroll to bottom
#                         window.scrollTo({
#                             top: document.body.scrollHeight,
#                             behavior: 'smooth'
#                         });
#                         await new Promise(r => setTimeout(r, 2000));
#                     }
#                     await humanScroll();
#                 """
#             )
            
#             try:
#                 result = await crawler.arun(search_url, config=run_config, magic=True)
                
#                 if result.success and result.html:
#                     # Parse HTML
#                     soup = BeautifulSoup(result.html, 'html.parser')
                    
#                     # Multiple extraction strategies
#                     # Strategy 1: Look for divs with class 'g' (standard Google results)
#                     for g_div in soup.select('div.g'):
#                         link = g_div.select_one('a[href]')
#                         if link:
#                             href = link.get('href', '')
#                             clean_url = self._clean_google_url(href)
#                             if clean_url and clean_url not in urls:
#                                 urls.append(clean_url)
                    
#                     # Strategy 2: Look for h3 tags with parent links
#                     if len(urls) < max_results:
#                         for h3 in soup.select('h3'):
#                             parent = h3.find_parent('a')
#                             if parent and parent.get('href'):
#                                 clean_url = self._clean_google_url(parent['href'])
#                                 if clean_url and clean_url not in urls:
#                                     urls.append(clean_url)
                    
#                     # Strategy 3: Any link that looks like a result
#                     if len(urls) < max_results:
#                         for link in soup.find_all('a', href=True):
#                             href = link['href']
#                             if self._is_valid_result_url(href):
#                                 clean_url = self._clean_google_url(href)
#                                 if clean_url and clean_url not in urls:
#                                     urls.append(clean_url)
                    
#                     console.print(f"[green]Extracted {len(urls)} URLs from Google[/green]")
#                 else:
#                     console.print("[yellow]Could not retrieve search results - may be blocked[/yellow]")
                    
#             except Exception as e:
#                 console.print(f"[red]Search error: {e}[/red]")
        
#         return urls[:max_results]
    
#     async def _search_with_api(self, query: str, max_results: int) -> List[str]:
#         """
#         Use Google Custom Search API (requires API key and Search Engine ID).
#         """
#         if not self.use_api:
#             return []
        
#         try:
#             service = build("customsearch", "v1", developerKey=self.google_api_key)
#             result = service.cse().list(
#                 q=query,
#                 cx=self.search_engine_id,
#                 num=min(10, max_results)  # API limits to 10 per request
#             ).execute()
            
#             urls = []
#             if 'items' in result:
#                 for item in result['items']:
#                     if 'link' in item:
#                         urls.append(item['link'])
            
#             console.print(f"[green]Found {len(urls)} URLs via Google Custom Search API[/green]")
#             return urls
            
#         except Exception as e:
#             console.print(f"[red]Google API error: {e}[/red]")
#             return []
    
#     async def _search_alternative_domain(self, query: str, max_results: int) -> List[str]:
#         """
#         Try alternative Google domains that might have less strict anti-bot measures.
#         """
#         domains = ['google.co.uk', 'google.ca', 'google.com.au']
        
#         for domain in domains:
#             search_url = f"https://{domain}/search?q={quote(query)}&num={max_results}"
#             console.print(f"[dim]Trying {domain}...[/dim]")
            
#             # Simplified config for alternative domains
#             browser_config = BrowserConfig(
#                 headless=True,
#                 viewport={"width": 1920, "height": 1080}
#             )
            
#             async with AsyncWebCrawler(config=browser_config) as crawler:
#                 run_config = CrawlerRunConfig(
#                     cache_mode=CacheMode.BYPASS,
#                     page_timeout=20000
#                 )
                
#                 try:
#                     result = await crawler.arun(search_url, config=run_config)
#                     if result.success and result.html:
#                         urls = self._extract_urls_from_html(result.html)
#                         if urls:
#                             console.print(f"[green]Found {len(urls)} URLs from {domain}[/green]")
#                             return urls[:max_results]
#                 except:
#                     continue
        
#         return []
    
#     def _extract_urls_from_html(self, html: str) -> List[str]:
#         """Extract URLs from HTML."""
#         urls = []
#         soup = BeautifulSoup(html, 'html.parser')
        
#         for link in soup.find_all('a', href=True):
#             href = link['href']
#             if self._is_valid_result_url(href):
#                 clean_url = self._clean_google_url(href)
#                 if clean_url and clean_url not in urls:
#                     urls.append(clean_url)
        
#         return urls
    
#     def _clean_google_url(self, url: str) -> str:
#         """Clean Google redirect URLs."""
#         if '/url?' in url:
#             try:
#                 parsed = parse_qs(url.split('?')[1])
#                 if 'q' in parsed:
#                     return unquote(parsed['q'][0])
#                 if 'url' in parsed:
#                     return unquote(parsed['url'][0])
#             except:
#                 pass
        
#         if url.startswith('http') and 'google.' not in url:
#             return url
        
#         return None
    
#     def _is_valid_result_url(self, url: str) -> bool:
#         """Check if URL is a valid search result."""
#         if not url.startswith(('http://', 'https://')):
#             return False
        
#         excluded = ['google.', 'youtube.com/results', 'accounts.', 'support.', 'policies.']
#         return not any(ex in url.lower() for ex in excluded)


# # ==============================================================================
# # Rest of the code remains the same (ContentSummarizer, etc.)
# # ==============================================================================
# class FixedLengthWordChunking:
#     def __init__(self, chunk_size=250):
#         self.chunk_size = chunk_size
    
#     def chunk(self, text: str) -> list[str]:
#         words = text.split()
#         return [' '.join(words[i:i + self.chunk_size]) 
#                 for i in range(0, len(words), self.chunk_size)] if words else []


# class ContentSummarizer:
#     def __init__(self):
#         console.print("\nInitializing models for web summarization...")
#         self.embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
#         self.gemini_model = genai.GenerativeModel('gemini-2.0-flash-exp')
#         console.print("✅ Web summarization models ready.")

#     def _find_relevant_chunks(self, query: str, chunks: list[str]) -> list[int]:
#         if not chunks:
#             return np.array([])
            
#         console.print("   - Performing semantic search on web content...")
#         query_embedding = self.embedding_model.encode(query)
#         chunk_embeddings = self.embedding_model.encode(chunks)
#         similarities = cosine_similarity(query_embedding.reshape(1, -1), chunk_embeddings)[0]
        
#         top_k = min(7, len(chunks))
#         relevant_indices = np.argsort(similarities)[::-1][:top_k]
#         console.print(f"   - Identified top {len(relevant_indices)} relevant chunks.")
#         return relevant_indices

#     async def _summarize_with_gemini(self, context: str, user_request: str) -> str:
#         console.print("   - Synthesizing final summary from web content...")
        
#         prompt = f"""Based on the following web search results, provide a comprehensive answer to the user's request.

# User Request: '{user_request}'

# Web Search Results:
# {context}

# Please provide a clear, informative response that directly addresses the query with specific details when available.

# Response:"""
        
#         try:
#             response = await self.gemini_model.generate_content_async(prompt)
#             if response and response.text:
#                 return response.text
#             else:
#                 raise ValueError("Empty response from Gemini")
#         except Exception as e:
#             console.print(f"[red]Gemini error: {e}[/red]")
#             return f"Summary generation error. Context preview:\n\n{context[:1500]}..."

#     async def _crawl_and_chunk_url(self, url: str, crawler: AsyncWebCrawler) -> list[str]:
#         console.print(f"   - Crawling: {url}")
        
#         try:
#             run_config = CrawlerRunConfig(
#                 cache_mode=CacheMode.BYPASS,
#                 markdown_generator=DefaultMarkdownGenerator(
#                     content_filter=PruningContentFilter(threshold=0.45)
#                 ),
#                 page_timeout=15000
#             )
            
#             result = await crawler.arun(url=url, config=run_config)
            
#             if result.success and result.markdown:
#                 markdown_content = None
#                 if hasattr(result.markdown, 'fit_markdown'):
#                     markdown_content = result.markdown.fit_markdown
#                 elif hasattr(result.markdown, 'raw_markdown'):
#                     markdown_content = result.markdown.raw_markdown
#                 elif isinstance(result.markdown, str):
#                     markdown_content = result.markdown
                
#                 if markdown_content:
#                     console.print(f"   - ✅ Successfully crawled: {url}")
#                     return FixedLengthWordChunking().chunk(markdown_content)
            
#             return []
            
#         except Exception as e:
#             console.print(f"   - ❌ Failed: {e}")
#             return []

#     async def summarize_from_urls(self, urls: list[str], user_request: str) -> Tuple[str, List[str]]:
#         console.print("\nAnalyzing web sources...")
#         all_chunks_with_sources = []
        
#         browser_config = BrowserConfig(
#             headless=True,
#             viewport={"width": 1920, "height": 1080}
#         )
        
#         async with AsyncWebCrawler(config=browser_config) as crawler:
#             for url in urls[:7]:
#                 chunks = await self._crawl_and_chunk_url(url, crawler)
#                 if chunks:
#                     all_chunks_with_sources.extend([(chunk, url) for chunk in chunks])

#         if not all_chunks_with_sources:
#             return "Could not retrieve content from web sources.", []
        
#         console.print(f"\nProcessing {len(all_chunks_with_sources)} chunks...")
        
#         all_chunk_texts = [item[0] for item in all_chunks_with_sources]
#         relevant_indices = self._find_relevant_chunks(user_request, all_chunk_texts)

#         if not relevant_indices.size:
#             return "Could not find relevant content.", []

#         context = "\n\n---\n\n".join([all_chunk_texts[i] for i in relevant_indices])
#         sources = sorted(list(set([all_chunks_with_sources[i][1] for i in relevant_indices])))
        
#         summary = await self._summarize_with_gemini(context, user_request)
        
#         return summary, sources


# # ==============================================================================
# # MAIN ENTRY POINT
# # ==============================================================================
# async def run_google_search_tool(query: str, max_results: int = 5) -> Dict[str, Any]:
#     """
#     Main entry point for Google Search Tool.
#     """
#     console.print(f"🎯 [bold]Executing Google Search Tool for:[/bold] '{query}'")
    
#     try:
#         # Search Google
#         searcher = GoogleSearcher()
#         urls = await searcher.search(query, max_results)

#         if not urls:
#             # Provide instructions for setting up Google Custom Search API
#             message = """Could not retrieve Google search results due to anti-bot protection.

# To use Google search reliably, you can set up Google Custom Search API:
# 1. Go to https://developers.google.com/custom-search/v1/overview
# 2. Create a project and enable Custom Search API
# 3. Get your API key
# 4. Create a Custom Search Engine at https://cse.google.com/
# 5. Add these to your .env file:
#    GOOGLE_CUSTOM_SEARCH_API_KEY=your_api_key
#    GOOGLE_SEARCH_ENGINE_ID=your_search_engine_id

# Alternatively, the tool will continue trying to scrape Google with anti-detection measures."""
            
#             return {"summary": message, "sources": []}

#         # Summarize content
#         summarizer = ContentSummarizer()
#         summary, sources = await summarizer.summarize_from_urls(urls, query)
        
#         return {"summary": summary, "sources": sources}
        
#     except Exception as e:
#         console.print(f"[red]Error: {e}[/red]")
#         return {"summary": f"Search error: {str(e)}", "sources": []}


# if __name__ == "__main__":
#     test_query = "what is the weather today in dhaka?"
#     result = asyncio.run(run_google_search_tool(test_query, max_results=5))
#     console.print("\n[bold blue]Summary:[/bold blue]")
#     console.print(result["summary"])
#     console.print("\n[bold blue]Sources:[/bold blue]")
#     for src in result["sources"]:
#         console.print(f"- {src}")

"""
Web Search Tool using DuckDuckGo.
This version avoids common blocking issues by using DuckDuckGo's scraper-friendly HTML endpoint.
"""
import asyncio
import os
import random
from pathlib import Path
from typing import List, Dict, Any, Tuple
from urllib.parse import quote, parse_qs, unquote, urlparse
from bs4 import BeautifulSoup

# --- Core Dependencies ---
import google.generativeai as genai
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity
import numpy as np
from crawl4ai import (
    AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode
)
from crawl4ai.content_filter_strategy import PruningContentFilter
from crawl4ai.markdown_generation_strategy import DefaultMarkdownGenerator
from rich.console import Console
from dotenv import load_dotenv

# --- Initial Setup ---
console = Console()

# Load environment variables for the Gemini API
try:
    load_dotenv()
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise ValueError("GOOGLE_API_KEY not found in environment variables.")
    genai.configure(api_key=api_key)
    console.print("[green]✓ Google API key configured successfully.[/green]")
except Exception as e:
    console.print(f"[bold red]FATAL: Could not configure Google API: {e}[/bold red]")
    raise

# ==============================================================================
# CLASS 1: DuckDuckGoSearcher
# ==============================================================================
class DuckDuckGoSearcher:
    """
    Searches DuckDuckGo using its simplified, non-JS HTML endpoint.
    This is generally more reliable and less prone to blocking than scraping Google.
    """

    async def search(self, query: str, max_results: int = 10) -> List[str]:
        """
        Search DuckDuckGo's HTML version and extract result URLs.
        """
        console.print(f"\n[bold cyan]>>> Searching DuckDuckGo for query:[/bold cyan] '{query}'")

        # Using the non-JS HTML version of DuckDuckGo is faster and more stable
        search_url = f"https://html.duckduckgo.com/html/?q={quote(query)}"

        # We don't need complex browser configs for this endpoint
        browser_config = BrowserConfig(headless=True)
        urls = []

        async with AsyncWebCrawler(config=browser_config) as crawler:
            try:
                result = await crawler.arun(search_url, config=CrawlerRunConfig(page_timeout=20000))

                if result.success and result.html:
                    soup = BeautifulSoup(result.html, 'html.parser')

                    # This selector targets the result links in DuckDuckGo's HTML version
                    links = soup.select('a.result__a')

                    for link in links:
                        href = link.get('href')
                        if href:
                            clean_url = self._clean_ddg_url(href)
                            if clean_url and clean_url not in urls:
                                urls.append(clean_url)

                        if len(urls) >= max_results:
                            break

                    console.print(f"[green]Extracted {len(urls)} URLs from DuckDuckGo[/green]")
                else:
                    console.print("[yellow]Could not retrieve search results from DuckDuckGo.[/yellow]")

            except Exception as e:
                console.print(f"[red]DuckDuckGo search error: {e}[/red]")

        return urls

    def _clean_ddg_url(self, url: str) -> str:
        """Clean DuckDuckGo redirect URLs to get the actual destination link."""
        try:
            # The actual URL is stored in the 'uddg' parameter of the redirect link
            parsed_url = urlparse(url)
            query_params = parse_qs(parsed_url.query)
            if 'uddg' in query_params:
                return unquote(query_params['uddg'][0])
        except Exception:
            # Return None if parsing fails for any reason
            return None
        return None


# ==============================================================================
# CLASS 2: FixedLengthWordChunking (Unchanged)
# ==============================================================================
class FixedLengthWordChunking:
    def __init__(self, chunk_size=250):
        self.chunk_size = chunk_size

    def chunk(self, text: str) -> list[str]:
        words = text.split()
        return [' '.join(words[i:i + self.chunk_size])
                for i in range(0, len(words), self.chunk_size)] if words else []

# ==============================================================================
# CLASS 3: ContentSummarizer (Unchanged)
# ==============================================================================
class ContentSummarizer:
    def __init__(self):
        console.print("\nInitializing models for web summarization...")
        self.embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
        # Note: 'gemini-2.0-flash-exp' might be an experimental model name.
        # Use a stable model like 'gemini-1.5-flash' if you encounter issues.
        self.gemini_model = genai.GenerativeModel('gemini-1.5-flash')
        console.print("✅ Web summarization models ready.")

    def _find_relevant_chunks(self, query: str, chunks: list[str]) -> list[int]:
        if not chunks:
            return np.array([])

        console.print("   - Performing semantic search on web content...")
        query_embedding = self.embedding_model.encode(query)
        chunk_embeddings = self.embedding_model.encode(chunks)
        similarities = cosine_similarity(query_embedding.reshape(1, -1), chunk_embeddings)[0]

        top_k = min(7, len(chunks))
        relevant_indices = np.argsort(similarities)[::-1][:top_k]
        console.print(f"   - Identified top {len(relevant_indices)} relevant chunks.")
        return relevant_indices

    async def _summarize_with_gemini(self, context: str, user_request: str) -> str:
        console.print("   - Synthesizing final summary from web content...")

        prompt = f"""Based on the following web search results, provide a comprehensive answer to the user's request.

User Request: '{user_request}'

Web Search Results:
{context}

Please provide a clear, informative response that directly addresses the query with specific details when available.

Response:"""

        try:
            response = await self.gemini_model.generate_content_async(prompt)
            return response.text
        except Exception as e:
            console.print(f"[red]Gemini error: {e}[/red]")
            return f"Summary generation error. Context preview:\n\n{context[:1500]}..."

    async def _crawl_and_chunk_url(self, url: str, crawler: AsyncWebCrawler) -> list[str]:
        console.print(f"   - Crawling: {url}")

        try:
            run_config = CrawlerRunConfig(
                cache_mode=CacheMode.BYPASS,
                markdown_generator=DefaultMarkdownGenerator(
                    content_filter=PruningContentFilter(threshold=0.45)
                ),
                page_timeout=15000
            )
            result = await crawler.arun(url=url, config=run_config)

            if result.success and result.markdown:
                console.print(f"   - ✅ Successfully crawled: {url}")
                return FixedLengthWordChunking().chunk(result.markdown)

            return []

        except Exception as e:
            console.print(f"   - ❌ Failed to crawl {url}: {e}")
            return []

    async def summarize_from_urls(self, urls: list[str], user_request: str) -> Tuple[str, List[str]]:
        console.print("\nAnalyzing web sources...")
        all_chunks_with_sources = []

        browser_config = BrowserConfig(headless=True)
        async with AsyncWebCrawler(config=browser_config) as crawler:
            tasks = [self._crawl_and_chunk_url(url, crawler) for url in urls[:7]]
            results = await asyncio.gather(*tasks)
            for i, chunks in enumerate(results):
                if chunks:
                    all_chunks_with_sources.extend([(chunk, urls[i]) for chunk in chunks])

        if not all_chunks_with_sources:
            return "Could not retrieve content from any of the web sources.", []

        console.print(f"\nProcessing {len(all_chunks_with_sources)} text chunks...")

        all_chunk_texts = [item[0] for item in all_chunks_with_sources]
        relevant_indices = self._find_relevant_chunks(user_request, all_chunk_texts)

        if not relevant_indices.size:
            return "Could not find relevant content in the web pages.", []

        context = "\n\n---\n\n".join([all_chunk_texts[i] for i in relevant_indices])
        sources = sorted(list(set([all_chunks_with_sources[i][1] for i in relevant_indices])))

        summary = await self._summarize_with_gemini(context, user_request)
        return summary, sources

# ==============================================================================
# MAIN ENTRY POINT
# ==============================================================================
async def run_web_search_tool(query: str, max_results: int = 5) -> Dict[str, Any]:
    """
    Main entry point for the Web Search Tool.
    """
    console.print(f"🎯 [bold]Executing Web Search Tool for:[/bold] '{query}'")

    try:
        # Search DuckDuckGo
        searcher = DuckDuckGoSearcher()
        urls = await searcher.search(query, max_results)

        if not urls:
            return {"summary": "Could not retrieve any search results from DuckDuckGo.", "sources": []}

        # Summarize content
        summarizer = ContentSummarizer()
        summary, sources = await summarizer.summarize_from_urls(urls, query)

        return {"summary": summary, "sources": sources}

    except Exception as e:
        console.print(f"[red]An unexpected error occurred in the search tool: {e}[/red]")
        return {"summary": f"An unexpected error occurred: {str(e)}", "sources": []}


if __name__ == "__main__":
    # The user's summary indicates they are in Dhaka, so the default query is relevant.
    test_query = "what are the trending research papers LLM of today?"
    result = asyncio.run(run_web_search_tool(test_query, max_results=5))

    console.print("\n[bold blue]Summary:[/bold blue]")
    console.print(result["summary"])
    console.print("\n[bold blue]Sources:[/bold blue]")
    for src in result["sources"]:
        console.print(f"- {src}")