# # src/content_extractor/knowledge_retriever.py (Enhanced PDF Detection Version)
# import logging
# import asyncio
# import os
# import re
# import time
# from typing import List, Dict, Any, Tuple, Optional
# from urllib.parse import urljoin, urlparse
# from pathlib import Path
# from dotenv import load_dotenv

# from crawl4ai import (
#     AsyncWebCrawler,
#     CrawlerRunConfig,
#     BrowserConfig,
#     CacheMode,
#     UndetectedAdapter
# )
# from crawl4ai.markdown_generation_strategy import DefaultMarkdownGenerator
# from crawl4ai.content_filter_strategy import PruningContentFilter
# from crawl4ai.processors.pdf import PDFCrawlerStrategy, PDFContentScrapingStrategy
# from crawl4ai.async_crawler_strategy import AsyncPlaywrightCrawlerStrategy
# import httpx
# import google.generativeai as genai
# from rich.console import Console
# from playwright.async_api import Page

# load_dotenv()
# console = Console()

# async def solve_cloudflare_challenge(page: Page, **kwargs):
#     """Enhanced Cloudflare challenge solver"""
#     try:
#         console.print("   [HOOK] Checking for Cloudflare challenge...")
        
#         # Wait for page to load
#         await page.wait_for_load_state('networkidle', timeout=10000)
        
#         # Check for various Cloudflare challenge indicators
#         cloudflare_indicators = [
#             'iframe[title*="Cloudflare"]',
#             'iframe[src*="challenges.cloudflare.com"]',
#             'div:has-text("Verifying you are human")',
#             'div:has-text("Checking your browser")',
#             '.cf-challenge-container'
#         ]
        
#         for indicator in cloudflare_indicators:
#             try:
#                 element = await page.query_selector(indicator)
#                 if element:
#                     console.print(f"   [HOOK] Cloudflare challenge detected via {indicator}")
                    
#                     # Try to find and click the verification checkbox
#                     try:
#                         # Try iframe approach
#                         iframe = page.frame_locator('iframe[title*="Cloudflare"]')
#                         checkbox = iframe.locator("input[type=checkbox]")
#                         await checkbox.click(timeout=10000)
#                         console.print("   [HOOK] Clicked Cloudflare checkbox in iframe")
#                     except:
#                         # Try direct checkbox approach
#                         checkbox = await page.query_selector("input[type=checkbox]")
#                         if checkbox:
#                             await checkbox.click()
#                             console.print("   [HOOK] Clicked direct checkbox")
                    
#                     # Wait for challenge to complete
#                     console.print("   [HOOK] Waiting for verification to complete...")
#                     await page.wait_for_load_state('networkidle', timeout=30000)
                    
#                     # Additional wait for content to load
#                     await asyncio.sleep(3)
#                     break
#             except Exception as e:
#                 continue
        
#         # Try to wait for actual content
#         try:
#             await page.wait_for_selector("article, main, .content, .article-body, .paper-content", timeout=10000)
#             console.print("   [HOOK] Content loaded successfully")
#         except:
#             console.print("   [HOOK] Could not find main content selectors, proceeding anyway")
            
#     except Exception as e:
#         console.print(f"   [HOOK] Cloudflare handler exception: {e}")
    
#     return page

# async def click_ieee_cookie_banner(page: Page, **kwargs):
#     try:
#         console.print("   [HOOK] IEEE page detected. Attempting to click cookie banner...")
#         button = page.locator("button.cc-btn.cc-btn-accept-all")
#         await button.click(timeout=15000)
#         console.print("   [HOOK] Clicked the IEEE cookie banner.")
#         console.print("   [HOOK] Waiting for the document view to load post-click...")
#         await page.wait_for_selector("div.document-view", timeout=30000)
#         console.print("   [HOOK] Document view loaded successfully.")
#     except Exception as e:
#         console.print(f"   [HOOK] Could not click IEEE cookie banner: {e}")
#     return page


# class KnowledgeRetriever:
#     def __init__(self, output_dir: str = "output"):
#         self.web_crawler: Optional[AsyncWebCrawler] = None
#         self.output_dir = output_dir
#         self.markdown_dir = os.path.join(self.output_dir, "web_markdown")
#         self.pdf_dir = os.path.join(self.output_dir, "pdf_downloads")
#         self.pdf_markdown_dir = os.path.join(self.output_dir, "pdf_markdowns")
#         self.image_dir = os.path.join(self.output_dir, "images")
#         os.makedirs(self.markdown_dir, exist_ok=True)
#         os.makedirs(self.pdf_dir, exist_ok=True)
#         os.makedirs(self.pdf_markdown_dir, exist_ok=True)
#         os.makedirs(self.image_dir, exist_ok=True)
#         logging.info(f"KnowledgeRetriever initialized. Outputs will be saved to '{self.output_dir}/'")
        
#         # Initialize Gemini with better error handling
#         try:
#             GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
#             if not GOOGLE_API_KEY: 
#                 logging.warning("GOOGLE_API_KEY env var not set. Title extraction will use fallback method.")
#                 self.llm_model = None
#             else:
#                 genai.configure(api_key=GOOGLE_API_KEY)
#                 self.llm_model = genai.GenerativeModel('gemini-1.5-flash')
#                 logging.info("Gemini API configured successfully.")
#         except Exception as e:
#             logging.warning(f"Failed to configure Gemini API: {e}. Using fallback title extraction.")
#             self.llm_model = None

#     async def __aenter__(self):
#         user_data_dir = os.path.join(Path.home(), ".retriever_crawler_profile")
#         os.makedirs(user_data_dir, exist_ok=True)
        
#         browser_config = BrowserConfig(
#             headless=True,  # Set to False for debugging
#             use_persistent_context=True,
#             user_data_dir=user_data_dir,
#             enable_stealth=True,
#             viewport={"width": 1920, "height": 1080},
#             user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
#         )
#         undetected_adapter = UndetectedAdapter()
#         crawler_strategy = AsyncPlaywrightCrawlerStrategy(
#             browser_config=browser_config,
#             browser_adapter=undetected_adapter
#         )
#         self.web_crawler = AsyncWebCrawler(crawler_strategy=crawler_strategy, config=browser_config)
        
#         await self.web_crawler.start()
#         logging.info("Main web crawler started with UNDETECTED adapter.")
#         return self

#     async def __aexit__(self, exc_type, exc_val, exc_tb):
#         if self.web_crawler:
#             await self.web_crawler.close()
#             logging.info("Main web crawler closed.")

#     async def _extract_title_with_llm(self, text_chunk: str) -> Optional[str]:
#         """Uses the Gemini LLM to extract the paper title from the start of the text."""
#         if not self.llm_model:
#             return self._extract_title_fallback(text_chunk)
        
#         try:
#             prompt = (
#                 "Analyze the beginning of the following research paper text and return ONLY its full, exact title. "
#                 "Do not add any extra words, quotation marks, or labels like 'Title:'. "
#                 "If you cannot find a clear title, return 'Unknown Title'.\n\n"
#                 f"Text:\n{text_chunk[:2000]}"
#             )
            
#             response = await self.llm_model.generate_content_async(prompt)
            
#             if response and response.parts:
#                 title = response.text.strip().strip('"').strip("'")
#                 if title and title != "Unknown Title":
#                     console.print(f"   [LLM] Extracted Title: [bold yellow]{title}[/bold yellow]")
#                     return title
            
#             return self._extract_title_fallback(text_chunk)
            
#         except Exception as e:
#             console.print(f"   [LLM] Error extracting title: {e}. Using fallback method.")
#             return self._extract_title_fallback(text_chunk)
    
#     def _extract_title_fallback(self, text_chunk: str) -> Optional[str]:
#         """Fallback method to extract title using regex patterns"""
#         try:
#             lines = text_chunk[:1000].split('\n')
#             for line in lines[:20]:
#                 line = line.strip()
#                 if len(line) > 10 and len(line) < 200:
#                     if not line.endswith('.') and not line.endswith(','):
#                         if any(word[0].isupper() for word in line.split() if word):
#                             console.print(f"   [Fallback] Extracted Title: [bold yellow]{line}[/bold yellow]")
#                             return line[:100]
#             return None
#         except:
#             return None

#     def _slice_content(self, full_text: str) -> str:
#         """Slice content from abstract or introduction onwards"""
#         try:
#             lower_text = full_text.lower()
#             for marker in ["abstract", "summary", "1. introduction", "introduction"]:
#                 start_index = lower_text.find(marker)
#                 if start_index != -1:
#                     start_of_line_index = full_text.rfind('\n', 0, start_index) + 1
#                     return full_text[start_of_line_index:].strip()
#             return full_text
#         except Exception:
#             return full_text
            
#     def _sanitize_filename(self, name: str, extension: str = "") -> str:
#         """Sanitizes a string to be a valid filename."""
#         if not name:
#             name = f"document_{int(time.time())}"
        
#         # For URLs, take the path's basename
#         if name.startswith(('http:', 'https:')):
#             path = urlparse(name).path
#             name = os.path.basename(path) or f"document_{int(time.time())}"
        
#         # Remove invalid characters and replace spaces
#         safe_name = re.sub(r'[<>:"/\\|?*]', '', name).replace(' ', '_')
        
#         # Ensure the name isn't too long
#         if len(safe_name) > 100:
#             safe_name = safe_name[:100]
        
#         # Remove existing extension if present
#         if extension:
#             # Remove the extension if it's already there
#             for ext in ['.pdf', '.md', '.txt', '.html']:
#                 if safe_name.lower().endswith(ext):
#                     safe_name = safe_name[:-len(ext)]
#             # Add the desired extension
#             if not safe_name.lower().endswith(extension.lower()):
#                 safe_name += extension
                
#         return safe_name

#     def _extract_markdown_string(self, crawl_result) -> str:
#         """Extract markdown content from crawl result"""
#         md = getattr(crawl_result, "markdown", None)
#         if md is None: return ""
#         if isinstance(md, dict): return md.get("fit_markdown") or md.get("raw_markdown") or ""
#         fit = getattr(md, "fit_markdown", None)
#         if fit: return fit
#         raw = getattr(md, "raw_markdown", None)
#         if raw: return raw
#         if isinstance(md, str): return md
#         return ""

#     def _find_pdf_links(self, crawl_result, base_url: str) -> List[Tuple[str, str]]:
#         """
#         Find PDF links using link text analysis.
#         Returns list of tuples (url, link_text)
#         """
#         pdf_candidates = []
        
#         # Priority keywords in link text that strongly indicate PDFs
#         pdf_text_indicators = [
#             'view pdf', 'download pdf', 'pdf', 'full text pdf',
#             'download article', 'download paper', 'full-text',
#             'fulltext', 'reprint', 'preprint', 'manuscript',
#             'supplementary', 'supplement', 'supporting information'
#         ]
        
#         # Extract links from crawl result
#         if links := getattr(crawl_result, "links", {}):
#             for bucket in ["internal", "external"]:
#                 for link in links.get(bucket, []) or []:
#                     if href := link.get("href"):
#                         abs_url = urljoin(base_url, href)
#                         link_text = (link.get("text", "") or "").lower().strip()
                        
#                         # Score the link based on text indicators
#                         score = 0
                        
#                         # Direct PDF extension gets highest score
#                         if '.pdf' in abs_url.lower():
#                             score = 100
                        
#                         # Check link text for PDF indicators
#                         for indicator in pdf_text_indicators:
#                             if indicator in link_text:
#                                 # Higher score for more specific indicators
#                                 if 'pdf' in indicator:
#                                     score += 50
#                                 else:
#                                     score += 20
                        
#                         # Add if it has any indication of being a PDF
#                         if score > 0:
#                             pdf_candidates.append((abs_url, link_text, score))
        
#         # Sort by score (highest first)
#         pdf_candidates.sort(key=lambda x: x[2], reverse=True)
        
#         # Return URLs and their text (without scores)
#         return [(url, text) for url, text, _ in pdf_candidates]

#     async def _download_and_convert_pdf(self, pdf_url: str, link_text: str = "", referer_url: str = None) -> Tuple[Optional[str], Optional[str]]:
#         """
#         Download PDF and convert to markdown.
#         Returns tuple of (pdf_path, markdown_path)
#         """
#         console.print(f"  -> Processing PDF: [cyan]{pdf_url}[/cyan]")
#         if link_text:
#             console.print(f"     Link text: '{link_text}'")
        
#         pdf_path = None
#         md_path = None
        
#         try:
#             # Strategy 1: Try direct download with httpx first
#             console.print("     Attempting direct download...")
#             async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
#                 headers = {
#                     'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
#                     'Accept': 'application/pdf, text/html, application/xhtml+xml, */*',
#                     'Accept-Language': 'en-US,en;q=0.5',
#                 }
                
#                 if referer_url:
#                     headers['Referer'] = referer_url
                
#                 response = await client.get(pdf_url, headers=headers)
#                 response.raise_for_status()
                
#                 # Check if content is actually a PDF
#                 content_type = response.headers.get('content-type', '').lower()
#                 is_pdf = 'pdf' in content_type or response.content[:4] == b'%PDF'
                
#                 if not is_pdf:
#                     console.print(f"     [yellow]⚠ Not a PDF (Content-Type: {content_type})[/yellow]")
#                     raise Exception("Content is not a PDF")
                
#                 # Generate filename
#                 timestamp = int(time.time())
#                 filename_base = f"pdf_{timestamp}"
                
#                 # Try to extract a better filename from URL or headers
#                 content_disposition = response.headers.get('content-disposition', '')
#                 if content_disposition and 'filename=' in content_disposition:
#                     fname = re.findall('filename=(.+)', content_disposition)
#                     if fname:
#                         filename_base = self._sanitize_filename(fname[0].strip('"'), "")
#                 else:
#                     parsed_url = urlparse(pdf_url)
#                     if parsed_url.path:
#                         filename_base = self._sanitize_filename(os.path.basename(parsed_url.path), "")
                
#                 # Save PDF
#                 pdf_filename = self._sanitize_filename(filename_base, ".pdf")
#                 pdf_path = os.path.join(self.pdf_dir, pdf_filename)
                
#                 # Ensure unique filename
#                 counter = 1
#                 while os.path.exists(pdf_path):
#                     pdf_path = os.path.join(self.pdf_dir, f"{filename_base}_{counter}.pdf")
#                     counter += 1
                
#                 with open(pdf_path, 'wb') as f:
#                     f.write(response.content)
                
#                 console.print(f"     [bold green]✔ PDF downloaded![/bold green] Size: {len(response.content)/1024/1024:.1f}MB")
                
#         except Exception as e:
#             console.print(f"     [yellow]Direct download failed: {e}. Trying crawler strategy...[/yellow]")
            
#             # Strategy 2: Use PDF crawler strategy as fallback
#             try:
#                 pdf_crawler_strategy = PDFCrawlerStrategy()
#                 pdf_scraping_strategy = PDFContentScrapingStrategy()
#                 run_config = CrawlerRunConfig(scraping_strategy=pdf_scraping_strategy)
                
#                 async with AsyncWebCrawler(crawler_strategy=pdf_crawler_strategy) as pdf_crawler:
#                     result = await pdf_crawler.arun(url=pdf_url, config=run_config)
                    
#                     if result.success:
#                         # Check if PDF was saved
#                         if saved_path := result.metadata.get("saved_path"):
#                             if os.path.exists(saved_path):
#                                 # Move to our PDF directory
#                                 timestamp = int(time.time())
#                                 pdf_filename = f"pdf_{timestamp}.pdf"
#                                 pdf_path = os.path.join(self.pdf_dir, pdf_filename)
                                
#                                 import shutil
#                                 shutil.move(saved_path, pdf_path)
#                                 console.print(f"     [bold green]✔ PDF downloaded via crawler![/bold green]")
#             except Exception as e2:
#                 console.print(f"     [bold red]✗ Crawler strategy also failed: {e2}[/bold red]")
        
#         # Now convert PDF to markdown if we have a PDF
#         if pdf_path and os.path.exists(pdf_path):
#             try:
#                 console.print("     Converting PDF to markdown...")
                
#                 # Use PDFContentScrapingStrategy to extract text
#                 pdf_scraping_strategy = PDFContentScrapingStrategy()
#                 run_config = CrawlerRunConfig(scraping_strategy=pdf_scraping_strategy)
                
#                 # Process the local PDF file
#                 file_url = f"file://{os.path.abspath(pdf_path)}"
                
#                 async with AsyncWebCrawler(crawler_strategy=PDFCrawlerStrategy()) as pdf_crawler:
#                     result = await pdf_crawler.arun(url=file_url, config=run_config)
                    
#                     if result.success and (extracted_text := self._extract_markdown_string(result)):
#                         # Extract title
#                         paper_title = await self._extract_title_with_llm(extracted_text)
                        
#                         # Generate markdown filename
#                         if paper_title:
#                             md_filename = self._sanitize_filename(paper_title, ".md")
#                         else:
#                             base_name = os.path.splitext(os.path.basename(pdf_path))[0]
#                             md_filename = f"{base_name}.md"
                        
#                         # Slice content
#                         final_content = self._slice_content(extracted_text)
                        
#                         # Save markdown
#                         md_path = os.path.join(self.pdf_markdown_dir, md_filename)
                        
#                         # Ensure unique markdown filename
#                         counter = 1
#                         base_md_name = os.path.splitext(md_filename)[0]
#                         while os.path.exists(md_path):
#                             md_path = os.path.join(self.pdf_markdown_dir, f"{base_md_name}_{counter}.md")
#                             counter += 1
                        
#                         with open(md_path, 'w', encoding='utf-8') as f:
#                             f.write(final_content)
                        
#                         console.print(f"     [bold green]✔ Markdown extracted![/bold green] {len(final_content)} chars")
#                     else:
#                         console.print(f"     [yellow]⚠ Could not extract text from PDF[/yellow]")
                        
#             except Exception as e:
#                 console.print(f"     [yellow]⚠ PDF to markdown conversion failed: {e}[/yellow]")
        
#         return pdf_path, md_path

#     async def _download_image(self, image_url: str, referer_url: str) -> Optional[str]:
#         """Download an image"""
#         try:
#             console.print(f"  -> Downloading image: [cyan]{image_url}[/cyan]")
#             async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
#                 headers = {
#                     'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
#                     'Referer': referer_url
#                 }
#                 response = await client.get(image_url, headers=headers)
#                 response.raise_for_status()
                
#                 # Generate filename
#                 parsed = urlparse(image_url)
#                 filename = os.path.basename(parsed.path) or f"image_{int(time.time())}.jpg"
#                 filename = self._sanitize_filename(filename, "")
                
#                 filepath = os.path.join(self.image_dir, filename)
                
#                 # Ensure unique filename
#                 counter = 1
#                 base_name, ext = os.path.splitext(filename)
#                 while os.path.exists(filepath):
#                     filepath = os.path.join(self.image_dir, f"{base_name}_{counter}{ext}")
#                     counter += 1
                
#                 with open(filepath, 'wb') as f:
#                     f.write(response.content)
                
#                 console.print(f"     [bold green]✔ Image saved![/bold green]")
#                 return filepath
                
#         except Exception as e:
#             console.print(f"     [bold red]✗ Image download failed: {e}[/bold red]")
#             return None

#     async def save_markdown_and_assets(self, url: str) -> Dict[str, Any]:
#         """
#         Main method to extract content and assets from a URL.
#         """
#         console.print(f"\n[bold green]>>> Processing URL:[/bold green] {url}")
        
#         results: Dict[str, Any] = {
#             "web_markdown_filepath": None,
#             "downloaded_pdfs": [],
#             "pdf_markdown_filepaths": [],
#             "downloaded_images": []
#         }
        
#         # Check if the URL itself is a direct PDF link
#         if url.lower().endswith('.pdf') or '.pdf?' in url.lower():
#             console.print("[cyan]Direct PDF URL detected. Downloading...[/cyan]")
#             pdf_path, md_path = await self._download_and_convert_pdf(url, referer_url=url)
#             if pdf_path:
#                 results["downloaded_pdfs"].append(pdf_path)
#             if md_path:
#                 results["pdf_markdown_filepaths"].append(md_path)
#             return results

#         # Setup content filters
#         pruning_filter = PruningContentFilter(threshold=0.45, threshold_type="dynamic")
#         markdown_generator = DefaultMarkdownGenerator(
#             content_filter=pruning_filter,
#             options={"ignore_links": False}  # Keep links so we can analyze them
#         )

#         # Apply site-specific hooks
#         if any(domain in url for domain in ["academic.oup.com", "onlinelibrary.wiley.com"]):
#             console.print("[yellow]Cloudflare-protected site detected.[/yellow]")
#             self.web_crawler.crawler_strategy.on_page_context_created = solve_cloudflare_challenge
#             config = CrawlerRunConfig(
#                 cache_mode=CacheMode.BYPASS,
#                 page_timeout=120000,
#                 markdown_generator=markdown_generator,
#                 wait_for="networkidle"
#             )
#         elif "ieeexplore.ieee.org" in url:
#             console.print("[yellow]IEEE site detected.[/yellow]")
#             self.web_crawler.crawler_strategy.on_page_context_created = click_ieee_cookie_banner
#             config = CrawlerRunConfig(
#                 cache_mode=CacheMode.BYPASS,
#                 page_timeout=90000,
#                 markdown_generator=markdown_generator
#             )
#         else:
#             self.web_crawler.crawler_strategy.on_page_context_created = None
#             config = CrawlerRunConfig(
#                 cache_mode=CacheMode.BYPASS,
#                 page_timeout=60000,
#                 markdown_generator=markdown_generator
#             )

#         try:
#             # Add delay for rate limiting
#             await asyncio.sleep(2)
            
#             # Crawl the page
#             crawl_result = await self.web_crawler.arun(url=url, config=config)
            
#             if not crawl_result.success:
#                 raise Exception(f"Crawl failed: {crawl_result.error_message}")

#             # 1. Extract and save web content as markdown
#             if filtered_markdown := self._extract_markdown_string(crawl_result):
#                 paper_title = await self._extract_title_with_llm(filtered_markdown)
                
#                 if paper_title:
#                     filename = self._sanitize_filename(paper_title, ".md")
#                 else:
#                     filename = self._sanitize_filename(f"webpage_{int(time.time())}", ".md")
                
#                 final_content = self._slice_content(filtered_markdown)
#                 results["web_markdown_filepath"] = os.path.join(self.markdown_dir, filename)
                
#                 with open(results["web_markdown_filepath"], 'w', encoding='utf-8') as f:
#                     f.write(final_content)
                
#                 console.print(f"[green]✔ Web content saved to markdown[/green]")

#             # 2. Find and download PDFs using link text analysis
#             pdf_links = self._find_pdf_links(crawl_result, url)
            
#             if pdf_links:
#                 console.print(f"[green]Found {len(pdf_links)} potential PDF link(s)[/green]")
                
#                 # Try to download the most promising PDFs (limit to top 3)
#                 pdf_success_count = 0
#                 max_pdfs = 3
                
#                 for pdf_url, link_text in pdf_links[:5]:  # Try up to 5, stop after 3 successes
#                     if pdf_success_count >= max_pdfs:
#                         console.print(f"[cyan]Reached maximum of {max_pdfs} PDFs, stopping.[/cyan]")
#                         break
                    
#                     console.print(f"\n[cyan]Attempting PDF {pdf_success_count + 1}/{max_pdfs}:[/cyan]")
                    
#                     # Small delay between attempts
#                     if pdf_success_count > 0:
#                         await asyncio.sleep(1)
                    
#                     pdf_path, md_path = await self._download_and_convert_pdf(
#                         pdf_url, link_text, referer_url=url
#                     )
                    
#                     if pdf_path:
#                         results["downloaded_pdfs"].append(pdf_path)
#                         pdf_success_count += 1
                        
#                         if md_path:
#                             results["pdf_markdown_filepaths"].append(md_path)
                    
#                 if pdf_success_count == 0:
#                     console.print("[yellow]⚠ No PDFs could be downloaded[/yellow]")
#                 else:
#                     console.print(f"[bold green]Successfully processed {pdf_success_count} PDF(s)[/bold green]")

#             # 3. Extract and download key images (figures, schemes)
#             if media := getattr(crawl_result, "media", {}):
#                 if images := media.get("images", []):
#                     # Filter for figures and schemes
#                     figure_images = []
#                     for img in images:
#                         if src := img.get('src'):
#                             alt_text = (img.get('alt', '') or '').lower()
#                             # Look for figures, schemes, diagrams, charts
#                             if any(keyword in alt_text for keyword in ['figure', 'scheme', 'diagram', 'chart', 'graph']):
#                                 figure_images.append(urljoin(url, src))
                    
#                     if figure_images:
#                         console.print(f"[green]Found {len(figure_images)} figure/scheme image(s)[/green]")
                        
#                         # Download up to 5 images
#                         for img_url in figure_images[:5]:
#                             img_path = await self._download_image(img_url, url)
#                             if img_path:
#                                 results["downloaded_images"].append(img_path)
            
#         except Exception as e:
#             console.print(f"[bold red]✗ Error processing {url}: {e}[/bold red]")
        
#         # Summary
#         console.print(f"\n[bold cyan]Summary for {url}:[/bold cyan]")
#         console.print(f"  • Web markdown: {'✔' if results['web_markdown_filepath'] else '✗'}")
#         console.print(f"  • PDFs downloaded: {len(results['downloaded_pdfs'])}")
#         console.print(f"  • PDF markdowns: {len(results['pdf_markdown_filepaths'])}")
#         console.print(f"  • Images downloaded: {len(results['downloaded_images'])}")
        
#         return results

# src/content_extractor/knowledge_retriever.py (Enhanced Anti-Bot Version)
import logging
import asyncio
import os
import re
import time
import random
import json
from typing import List, Dict, Any, Tuple, Optional
from urllib.parse import urljoin, urlparse, quote
from pathlib import Path
from dotenv import load_dotenv

from crawl4ai import (
    AsyncWebCrawler,
    CrawlerRunConfig,
    BrowserConfig,
    CacheMode,
    UndetectedAdapter,
    JsonCssExtractionStrategy
)
from crawl4ai.markdown_generation_strategy import DefaultMarkdownGenerator
from crawl4ai.content_filter_strategy import PruningContentFilter
from crawl4ai.processors.pdf import PDFCrawlerStrategy, PDFContentScrapingStrategy
from crawl4ai.async_crawler_strategy import AsyncPlaywrightCrawlerStrategy
import httpx
import google.generativeai as genai
from rich.console import Console
from playwright.async_api import Page, TimeoutError as PlaywrightTimeoutError

load_dotenv()
console = Console()

# Enhanced human-like interaction hook with reduced delays
async def human_like_interaction_hook(page: Page, **kwargs):
    """
    This hook runs after a page is created but before navigation.
    It simulates human behavior to avoid bot detection with minimal delays.
    """
    console.print("   [HOOK] Running human-like interaction hook...")
    
    # Reduced initial delay
    await asyncio.sleep(random.uniform(0.5, 1.5))

    try:
        # Try multiple selectors for cookie consent
        cookie_selectors = [
            'button[aria-label="Accept all"]',
            'button:has-text("Accept all")',
            'button:has-text("Accept All")',
            'button:has-text("I agree")',
            'button:has-text("I AGREE")',
            'button:has-text("Agree")',
            '.cc-btn.cc-btn-accept-all',
            '.accept-all',
            '#acceptAll'
        ]
        
        for selector in cookie_selectors:
            try:
                await page.wait_for_selector(selector, timeout=2000)
                await page.click(selector)
                console.print(f"   [HOOK] Clicked cookie button with selector: {selector}")
                break
            except:
                continue
    except PlaywrightTimeoutError:
        console.print("   [HOOK] No cookie banner found, continuing...")
    except Exception as e:
        console.print(f"   [HOOK] Error clicking cookie button: {e}")

    # Simulate random mouse movements to appear more human
    try:
        viewport_size = page.viewport_size
        if viewport_size:
            for _ in range(3):  # Reduced from 5 to 3 movements
                await page.mouse.move(
                    random.uniform(0, viewport_size['width']),
                    random.uniform(0, viewport_size['height']),
                    steps=random.randint(3, 5)  # Reduced steps
                )
                await asyncio.sleep(random.uniform(0.05, 0.1))  # Reduced delay
            console.print("   [HOOK] Simulated random mouse movements.")
    except Exception as e:
        console.print(f"   [HOOK] Could not simulate mouse movements: {e}")
        
    return page

async def solve_cloudflare_challenge(page: Page, **kwargs):
    """Enhanced Cloudflare challenge solver with reduced delays"""
    try:
        console.print("   [HOOK] Checking for Cloudflare challenge...")
        
        # Wait for page to load with reduced timeout
        await page.wait_for_load_state('networkidle', timeout=7000)
        
        # Check for various Cloudflare challenge indicators
        cloudflare_indicators = [
            'iframe[title*="Cloudflare"]',
            'iframe[src*="challenges.cloudflare.com"]',
            'div:has-text("Verifying you are human")',
            'div:has-text("Checking your browser")',
            '.cf-challenge-container'
        ]
        
        for indicator in cloudflare_indicators:
            try:
                element = await page.query_selector(indicator)
                if element:
                    console.print(f"   [HOOK] Cloudflare challenge detected via {indicator}")
                    
                    # Try to find and click the verification checkbox
                    try:
                        # Try iframe approach
                        iframe = page.frame_locator('iframe[title*="Cloudflare"]')
                        checkbox = iframe.locator("input[type=checkbox]")
                        await checkbox.click(timeout=5000)
                        console.print("   [HOOK] Clicked Cloudflare checkbox in iframe")
                    except:
                        # Try direct checkbox approach
                        checkbox = await page.query_selector("input[type=checkbox]")
                        if checkbox:
                            await checkbox.click()
                            console.print("   [HOOK] Clicked direct checkbox")
                    
                    # Wait for challenge to complete with reduced timeout
                    console.print("   [HOOK] Waiting for verification to complete...")
                    await page.wait_for_load_state('networkidle', timeout=15000)
                    
                    # Reduced additional wait
                    await asyncio.sleep(1.5)
                    break
            except Exception as e:
                continue
        
        # Try to wait for actual content with reduced timeout
        try:
            await page.wait_for_selector("article, main, .content, .article-body, .paper-content", timeout=5000)
            console.print("   [HOOK] Content loaded successfully")
        except:
            console.print("   [HOOK] Could not find main content selectors, proceeding anyway")
            
    except Exception as e:
        console.print(f"   [HOOK] Cloudflare handler exception: {e}")
    
    return page

async def master_hook(page: Page, **kwargs):
    """Master hook that combines human-like interaction with Cloudflare handling"""
    # First run the human-like interaction
    page = await human_like_interaction_hook(page, **kwargs)
    
    # Then check for Cloudflare challenges
    page = await solve_cloudflare_challenge(page, **kwargs)
    
    return page

class KnowledgeRetriever:
    def __init__(self, output_dir: str = "output"):
        self.web_crawler: Optional[AsyncWebCrawler] = None
        self.output_dir = output_dir
        self.markdown_dir = os.path.join(self.output_dir, "web_markdown")
        self.pdf_dir = os.path.join(self.output_dir, "pdf_downloads")
        self.pdf_markdown_dir = os.path.join(self.output_dir, "pdf_markdowns")
        self.image_dir = os.path.join(self.output_dir, "images")
        os.makedirs(self.markdown_dir, exist_ok=True)
        os.makedirs(self.pdf_dir, exist_ok=True)
        os.makedirs(self.pdf_markdown_dir, exist_ok=True)
        os.makedirs(self.image_dir, exist_ok=True)
        logging.info(f"KnowledgeRetriever initialized. Outputs will be saved to '{self.output_dir}/'")
        
        # Initialize Gemini with better error handling
        try:
            GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
            if not GOOGLE_API_KEY: 
                logging.warning("GOOGLE_API_KEY env var not set. Title extraction will use fallback method.")
                self.llm_model = None
            else:
                genai.configure(api_key=GOOGLE_API_KEY)
                self.llm_model = genai.GenerativeModel('gemini-1.5-flash')
                logging.info("Gemini API configured successfully.")
        except Exception as e:
            logging.warning(f"Failed to configure Gemini API: {e}. Using fallback title extraction.")
            self.llm_model = None

    async def __aenter__(self):
        user_data_dir = os.path.join(Path.home(), ".retriever_crawler_profile")
        os.makedirs(user_data_dir, exist_ok=True)
        
        browser_config = BrowserConfig(
            headless=True,
            use_persistent_context=True,
            user_data_dir=user_data_dir,
            enable_stealth=True,
            viewport={"width": 1920, "height": 1080},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        undetected_adapter = UndetectedAdapter()
        crawler_strategy = AsyncPlaywrightCrawlerStrategy(
            browser_config=browser_config,
            browser_adapter=undetected_adapter
        )
        
        # Set the master hook for all pages
        crawler_strategy.on_page_context_created = master_hook
        
        self.web_crawler = AsyncWebCrawler(crawler_strategy=crawler_strategy, config=browser_config)
        
        await self.web_crawler.start()
        logging.info("Main web crawler started with UNDETECTED adapter and anti-bot measures.")
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.web_crawler:
            await self.web_crawler.close()
            logging.info("Main web crawler closed.")

    async def _extract_title_with_llm(self, text_chunk: str) -> Optional[str]:
        """Uses the Gemini LLM to extract the paper title from the start of the text."""
        if not self.llm_model:
            return self._extract_title_fallback(text_chunk)
        
        try:
            prompt = (
                "Analyze the beginning of the following research paper text and return ONLY its full, exact title. "
                "Do not add any extra words, quotation marks, or labels like 'Title:'. "
                "If you cannot find a clear title, return 'Unknown Title'.\n\n"
                f"Text:\n{text_chunk[:2000]}"
            )
            
            response = await self.llm_model.generate_content_async(prompt)
            
            if response and response.parts:
                title = response.text.strip().strip('"').strip("'")
                if title and title != "Unknown Title":
                    console.print(f"   [LLM] Extracted Title: [bold yellow]{title}[/bold yellow]")
                    return title
            
            return self._extract_title_fallback(text_chunk)
            
        except Exception as e:
            console.print(f"   [LLM] Error extracting title: {e}. Using fallback method.")
            return self._extract_title_fallback(text_chunk)
    
    def _extract_title_fallback(self, text_chunk: str) -> Optional[str]:
        """Fallback method to extract title using regex patterns"""
        try:
            lines = text_chunk[:1000].split('\n')
            for line in lines[:20]:
                line = line.strip()
                if len(line) > 10 and len(line) < 200:
                    if not line.endswith('.') and not line.endswith(','):
                        if any(word[0].isupper() for word in line.split() if word):
                            console.print(f"   [Fallback] Extracted Title: [bold yellow]{line}[/bold yellow]")
                            return line[:100]
            return None
        except:
            return None

    def _slice_content(self, full_text: str) -> str:
        """Slice content from abstract or introduction onwards"""
        try:
            lower_text = full_text.lower()
            for marker in ["abstract", "summary", "1. introduction", "introduction"]:
                start_index = lower_text.find(marker)
                if start_index != -1:
                    start_of_line_index = full_text.rfind('\n', 0, start_index) + 1
                    return full_text[start_of_line_index:].strip()
            return full_text
        except Exception:
            return full_text
            
    def _sanitize_filename(self, name: str, extension: str = "") -> str:
        """Sanitizes a string to be a valid filename."""
        if not name:
            name = f"document_{int(time.time())}"
        
        # For URLs, take the path's basename
        if name.startswith(('http:', 'https:')):
            path = urlparse(name).path
            name = os.path.basename(path) or f"document_{int(time.time())}"
        
        # Remove invalid characters and replace spaces
        safe_name = re.sub(r'[<>:"/\\|?*]', '', name).replace(' ', '_')
        
        # Ensure the name isn't too long
        if len(safe_name) > 100:
            safe_name = safe_name[:100]
        
        # Remove existing extension if present
        if extension:
            # Remove the extension if it's already there
            for ext in ['.pdf', '.md', '.txt', '.html']:
                if safe_name.lower().endswith(ext):
                    safe_name = safe_name[:-len(ext)]
            # Add the desired extension
            if not safe_name.lower().endswith(extension.lower()):
                safe_name += extension
                
        return safe_name

    def _extract_markdown_string(self, crawl_result) -> str:
        """Extract markdown content from crawl result"""
        md = getattr(crawl_result, "markdown", None)
        if md is None: return ""
        if isinstance(md, dict): return md.get("fit_markdown") or md.get("raw_markdown") or ""
        fit = getattr(md, "fit_markdown", None)
        if fit: return fit
        raw = getattr(md, "raw_markdown", None)
        if raw: return raw
        if isinstance(md, str): return md
        return ""

    def _find_pdf_links(self, crawl_result, base_url: str) -> List[Tuple[str, str]]:
        """
        Find PDF links using link text analysis.
        Returns list of tuples (url, link_text)
        """
        pdf_candidates = []
        
        # Priority keywords in link text that strongly indicate PDFs
        pdf_text_indicators = [
            'view pdf', 'download pdf', 'pdf', 'full text pdf',
            'download article', 'download paper', 'full-text',
            'fulltext', 'reprint', 'preprint', 'manuscript',
            'supplementary', 'supplement', 'supporting information'
        ]
        
        # Extract links from crawl result
        if links := getattr(crawl_result, "links", {}):
            for bucket in ["internal", "external"]:
                for link in links.get(bucket, []) or []:
                    if href := link.get("href"):
                        abs_url = urljoin(base_url, href)
                        link_text = (link.get("text", "") or "").lower().strip()
                        
                        # Score the link based on text indicators
                        score = 0
                        
                        # Direct PDF extension gets highest score
                        if '.pdf' in abs_url.lower():
                            score = 100
                        
                        # Check link text for PDF indicators
                        for indicator in pdf_text_indicators:
                            if indicator in link_text:
                                # Higher score for more specific indicators
                                if 'pdf' in indicator:
                                    score += 50
                                else:
                                    score += 20
                        
                        # Add if it has any indication of being a PDF
                        if score > 0:
                            pdf_candidates.append((abs_url, link_text, score))
        
        # Sort by score (highest first)
        pdf_candidates.sort(key=lambda x: x[2], reverse=True)
        
        # Return URLs and their text (without scores)
        return [(url, text) for url, text, _ in pdf_candidates]

    async def _download_and_convert_pdf(self, pdf_url: str, link_text: str = "", referer_url: str = None) -> Tuple[Optional[str], Optional[str]]:
        """
        Download PDF and convert to markdown.
        Returns tuple of (pdf_path, markdown_path)
        """
        console.print(f"  -> Processing PDF: [cyan]{pdf_url}[/cyan]")
        if link_text:
            console.print(f"     Link text: '{link_text}'")
        
        pdf_path = None
        md_path = None
        
        try:
            # Strategy 1: Try direct download with httpx first
            console.print("     Attempting direct download...")
            async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:  # Reduced timeout
                headers = {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                    'Accept': 'application/pdf, text/html, application/xhtml+xml, */*',
                    'Accept-Language': 'en-US,en;q=0.5',
                }
                
                if referer_url:
                    headers['Referer'] = referer_url
                
                response = await client.get(pdf_url, headers=headers)
                response.raise_for_status()
                
                # Check if content is actually a PDF
                content_type = response.headers.get('content-type', '').lower()
                is_pdf = 'pdf' in content_type or response.content[:4] == b'%PDF'
                
                if not is_pdf:
                    console.print(f"     [yellow]⚠ Not a PDF (Content-Type: {content_type})[/yellow]")
                    raise Exception("Content is not a PDF")
                
                # Generate filename
                timestamp = int(time.time())
                filename_base = f"pdf_{timestamp}"
                
                # Try to extract a better filename from URL or headers
                content_disposition = response.headers.get('content-disposition', '')
                if content_disposition and 'filename=' in content_disposition:
                    fname = re.findall('filename=(.+)', content_disposition)
                    if fname:
                        filename_base = self._sanitize_filename(fname[0].strip('"'), "")
                else:
                    parsed_url = urlparse(pdf_url)
                    if parsed_url.path:
                        filename_base = self._sanitize_filename(os.path.basename(parsed_url.path), "")
                
                # Save PDF
                pdf_filename = self._sanitize_filename(filename_base, ".pdf")
                pdf_path = os.path.join(self.pdf_dir, pdf_filename)
                
                # Ensure unique filename
                counter = 1
                while os.path.exists(pdf_path):
                    pdf_path = os.path.join(self.pdf_dir, f"{filename_base}_{counter}.pdf")
                    counter += 1
                
                with open(pdf_path, 'wb') as f:
                    f.write(response.content)
                
                console.print(f"     [bold green]✔ PDF downloaded![/bold green] Size: {len(response.content)/1024/1024:.1f}MB")
                
        except Exception as e:
            console.print(f"     [yellow]Direct download failed: {e}. Trying crawler strategy...[/yellow]")
            
            # Strategy 2: Use PDF crawler strategy as fallback
            try:
                pdf_crawler_strategy = PDFCrawlerStrategy()
                pdf_scraping_strategy = PDFContentScrapingStrategy()
                run_config = CrawlerRunConfig(scraping_strategy=pdf_scraping_strategy)
                
                async with AsyncWebCrawler(crawler_strategy=pdf_crawler_strategy) as pdf_crawler:
                    result = await pdf_crawler.arun(url=pdf_url, config=run_config)
                    
                    if result.success:
                        # Check if PDF was saved
                        if saved_path := result.metadata.get("saved_path"):
                            if os.path.exists(saved_path):
                                # Move to our PDF directory
                                timestamp = int(time.time())
                                pdf_filename = f"pdf_{timestamp}.pdf"
                                pdf_path = os.path.join(self.pdf_dir, pdf_filename)
                                
                                import shutil
                                shutil.move(saved_path, pdf_path)
                                console.print(f"     [bold green]✔ PDF downloaded via crawler![/bold green]")
            except Exception as e2:
                console.print(f"     [bold red]✗ Crawler strategy also failed: {e2}[/bold red]")
        
        # Now convert PDF to markdown if we have a PDF
        if pdf_path and os.path.exists(pdf_path):
            try:
                console.print("     Converting PDF to markdown...")
                
                # Use PDFContentScrapingStrategy to extract text
                pdf_scraping_strategy = PDFContentScrapingStrategy()
                run_config = CrawlerRunConfig(scraping_strategy=pdf_scraping_strategy)
                
                # Process the local PDF file
                file_url = f"file://{os.path.abspath(pdf_path)}"
                
                async with AsyncWebCrawler(crawler_strategy=PDFCrawlerStrategy()) as pdf_crawler:
                    result = await pdf_crawler.arun(url=file_url, config=run_config)
                    
                    if result.success and (extracted_text := self._extract_markdown_string(result)):
                        # Extract title
                        paper_title = await self._extract_title_with_llm(extracted_text)
                        
                        # Generate markdown filename
                        if paper_title:
                            md_filename = self._sanitize_filename(paper_title, ".md")
                        else:
                            base_name = os.path.splitext(os.path.basename(pdf_path))[0]
                            md_filename = f"{base_name}.md"
                        
                        # Slice content
                        final_content = self._slice_content(extracted_text)
                        
                        # Save markdown
                        md_path = os.path.join(self.pdf_markdown_dir, md_filename)
                        
                        # Ensure unique markdown filename
                        counter = 1
                        base_md_name = os.path.splitext(md_filename)[0]
                        while os.path.exists(md_path):
                            md_path = os.path.join(self.pdf_markdown_dir, f"{base_md_name}_{counter}.md")
                            counter += 1
                        
                        with open(md_path, 'w', encoding='utf-8') as f:
                            f.write(final_content)
                        
                        console.print(f"     [bold green]✔ Markdown extracted![/bold green] {len(final_content)} chars")
                    else:
                        console.print(f"     [yellow]⚠ Could not extract text from PDF[/yellow]")
                        
            except Exception as e:
                console.print(f"     [yellow]⚠ PDF to markdown conversion failed: {e}[/yellow]")
        
        return pdf_path, md_path

    async def _download_image(self, image_url: str, referer_url: str) -> Optional[str]:
        """Download an image"""
        try:
            console.print(f"  -> Downloading image: [cyan]{image_url}[/cyan]")
            async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:  # Reduced timeout
                headers = {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                    'Referer': referer_url
                }
                response = await client.get(image_url, headers=headers)
                response.raise_for_status()
                
                # Generate filename
                parsed = urlparse(image_url)
                filename = os.path.basename(parsed.path) or f"image_{int(time.time())}.jpg"
                filename = self._sanitize_filename(filename, "")
                
                filepath = os.path.join(self.image_dir, filename)
                
                # Ensure unique filename
                counter = 1
                base_name, ext = os.path.splitext(filename)
                while os.path.exists(filepath):
                    filepath = os.path.join(self.image_dir, f"{base_name}_{counter}{ext}")
                    counter += 1
                
                with open(filepath, 'wb') as f:
                    f.write(response.content)
                
                console.print(f"     [bold green]✔ Image saved![/bold green]")
                return filepath
                
        except Exception as e:
            console.print(f"     [bold red]✗ Image download failed: {e}[/bold red]")
            return None

    async def save_markdown_and_assets(self, url: str) -> Dict[str, Any]:
        """
        Main method to extract content and assets from a URL.
        """
        console.print(f"\n[bold green]>>> Processing URL:[/bold green] {url}")
        
        results: Dict[str, Any] = {
            "web_markdown_filepath": None,
            "downloaded_pdfs": [],
            "pdf_markdown_filepaths": [],
            "downloaded_images": []
        }
        
        # Check if the URL itself is a direct PDF link
        if url.lower().endswith('.pdf') or '.pdf?' in url.lower():
            console.print("[cyan]Direct PDF URL detected. Downloading...[/cyan]")
            pdf_path, md_path = await self._download_and_convert_pdf(url, referer_url=url)
            if pdf_path:
                results["downloaded_pdfs"].append(pdf_path)
            if md_path:
                results["pdf_markdown_filepaths"].append(md_path)
            return results

        # Setup content filters
        pruning_filter = PruningContentFilter(threshold=0.45, threshold_type="dynamic")
        markdown_generator = DefaultMarkdownGenerator(
            content_filter=pruning_filter,
            options={"ignore_links": False}  # Keep links so we can analyze them
        )

        # Apply site-specific configurations (timeouts, etc.)
        if any(domain in url for domain in ["academic.oup.com", "onlinelibrary.wiley.com"]):
            console.print("[yellow]Cloudflare-protected site detected.[/yellow]")
            config = CrawlerRunConfig(
                cache_mode=CacheMode.BYPASS,
                page_timeout=60000,  # Reduced from 120000
                markdown_generator=markdown_generator,
                wait_for="networkidle",
                delay_before_return_html=random.uniform(1.0, 2.0)  # Reduced delay
            )
        elif "ieeexplore.ieee.org" in url:
            console.print("[yellow]IEEE site detected.[/yellow]")
            config = CrawlerRunConfig(
                cache_mode=CacheMode.BYPASS,
                page_timeout=45000,  # Reduced from 90000
                markdown_generator=markdown_generator,
                delay_before_return_html=random.uniform(1.0, 2.0)  # Reduced delay
            )
        else:
            config = CrawlerRunConfig(
                cache_mode=CacheMode.BYPASS,
                page_timeout=30000,  # Reduced from 60000
                markdown_generator=markdown_generator,
                delay_before_return_html=random.uniform(1.0, 2.0)  # Reduced delay
            )

        try:
            # Add delay for rate limiting (reduced)
            await asyncio.sleep(random.uniform(0.5, 1.5))
            
            # Crawl the page
            crawl_result = await self.web_crawler.arun(url=url, config=config)
            
            if not crawl_result.success:
                raise Exception(f"Crawl failed: {crawl_result.error_message}")

            # 1. Extract and save web content as markdown
            if filtered_markdown := self._extract_markdown_string(crawl_result):
                paper_title = await self._extract_title_with_llm(filtered_markdown)
                
                if paper_title:
                    filename = self._sanitize_filename(paper_title, ".md")
                else:
                    filename = self._sanitize_filename(f"webpage_{int(time.time())}", ".md")
                
                final_content = self._slice_content(filtered_markdown)
                results["web_markdown_filepath"] = os.path.join(self.markdown_dir, filename)
                
                with open(results["web_markdown_filepath"], 'w', encoding='utf-8') as f:
                    f.write(final_content)
                
                console.print(f"[green]✔ Web content saved to markdown[/green]")

            # 2. Find and download PDFs using link text analysis
            pdf_links = self._find_pdf_links(crawl_result, url)
            
            if pdf_links:
                console.print(f"[green]Found {len(pdf_links)} potential PDF link(s)[/green]")
                
                # Try to download the most promising PDFs (limit to top 3)
                pdf_success_count = 0
                max_pdfs = 3
                
                for pdf_url, link_text in pdf_links[:5]:  # Try up to 5, stop after 3 successes
                    if pdf_success_count >= max_pdfs:
                        console.print(f"[cyan]Reached maximum of {max_pdfs} PDFs, stopping.[/cyan]")
                        break
                    
                    console.print(f"\n[cyan]Attempting PDF {pdf_success_count + 1}/{max_pdfs}:[/cyan]")
                    
                    # Small delay between attempts (reduced)
                    if pdf_success_count > 0:
                        await asyncio.sleep(0.5)
                    
                    pdf_path, md_path = await self._download_and_convert_pdf(
                        pdf_url, link_text, referer_url=url
                    )
                    
                    if pdf_path:
                        results["downloaded_pdfs"].append(pdf_path)
                        pdf_success_count += 1
                        
                        if md_path:
                            results["pdf_markdown_filepaths"].append(md_path)
                    
                if pdf_success_count == 0:
                    console.print("[yellow]⚠ No PDFs could be downloaded[/yellow]")
                else:
                    console.print(f"[bold green]Successfully processed {pdf_success_count} PDF(s)[/bold green]")

            # 3. Extract and download key images (figures, schemes)
            if media := getattr(crawl_result, "media", {}):
                if images := media.get("images", []):
                    # Filter for figures and schemes
                    figure_images = []
                    for img in images:
                        if src := img.get('src'):
                            alt_text = (img.get('alt', '') or '').lower()
                            # Look for figures, schemes, diagrams, charts
                            if any(keyword in alt_text for keyword in ['figure', 'scheme', 'diagram', 'chart', 'graph']):
                                figure_images.append(urljoin(url, src))
                    
                    if figure_images:
                        console.print(f"[green]Found {len(figure_images)} figure/scheme image(s)[/green]")
                        
                        # Download up to 5 images
                        for img_url in figure_images[:5]:
                            img_path = await self._download_image(img_url, url)
                            if img_path:
                                results["downloaded_images"].append(img_path)
            
        except Exception as e:
            console.print(f"[bold red]✗ Error processing {url}: {e}[/bold red]")
        
        # Summary
        console.print(f"\n[bold cyan]Summary for {url}:[/bold cyan]")
        console.print(f"  • Web markdown: {'✔' if results['web_markdown_filepath'] else '✗'}")
        console.print(f"  • PDFs downloaded: {len(results['downloaded_pdfs'])}")
        console.print(f"  • PDF markdowns: {len(results['pdf_markdown_filepaths'])}")
        console.print(f"  • Images downloaded: {len(results['downloaded_images'])}")
        
        return results