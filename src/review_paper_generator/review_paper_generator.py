

# # research_script.py
# """
# Enhanced test harness with vector store integration for intelligent review generation,
# rate limiting, sequential execution for Google Scholar,
# and detailed content extraction reporting.
# """
# import logging
# import asyncio
# import time
# import random
# import tiktoken
# from typing import Coroutine, Dict, Any, List, Optional, Tuple
# from datetime import datetime
# from pathlib import Path
# import json
# import os
# import re

# # --- UI Imports ---
# from rich.console import Console
# from rich.panel import Panel
# from rich.progress import Progress, SpinnerColumn, TextColumn
# from rich.table import Table

# # --- Import all searcher agents ---
# from src.url_extractor.arxiv_searcher import ArxivSearcher
# from src.url_extractor.google_scholar_searcher import GoogleScholarSearcher
# from src.url_extractor.wiley_searcher import WileySearcher
# from src.url_extractor.mdpi_searcher import MDPISearcher
# from src.url_extractor.agecon_searcher import AgEconSearcher

# # --- Import content extractor and its components ---
# from src.content_extractor.knowledge_retriever import KnowledgeRetriever

# # --- Import Gemini for review generation and ChromaDB for retrieval ---
# import google.generativeai as genai
# import chromadb
# # --- MODIFIED: Import the ChromaDB embedding function utility ---
# from chromadb.utils import embedding_functions

# # --- Basic Configuration ---
# logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
# console = Console()


# # --- MODIFIED: Vector Store Manager for Content Retrieval (FIXED) ---
# class VectorStoreManager:
#     """Manages ChromaDB connection for retrieving contextually relevant chunks."""
#     def __init__(self, path: str = "chroma_db", collection_name: str = "research_papers"):
#         self.api_key = os.getenv("GOOGLE_API_KEY")
#         if not self.api_key:
#             raise ValueError("GOOGLE_API_KEY environment variable not set.")
            
#         try:
#             # --- NEW: Instantiate the correct embedding function for querying ---
#             # Task type 'retrieval_query' is used for search operations.
#             self.embedding_function = embedding_functions.GoogleGenerativeAiEmbeddingFunction(
#                 api_key=self.api_key,
#                 model_name="models/text-embedding-004",
#                 task_type="retrieval_query" 
#             )
            
#             self.client = chromadb.PersistentClient(path=path)
            
#             # --- MODIFIED: Pass the embedding function when getting the collection ---
#             # This ensures queries are converted to vectors using the same model as ingestion.
#             self.collection = self.client.get_collection(
#                 name=collection_name,
#                 embedding_function=self.embedding_function
#             )
            
#             doc_count = self.collection.count()
#             if doc_count > 0:
#                 console.print(f"[green]✓ Vector DB connected. Collection '{collection_name}' has {doc_count} documents.[/green]")
#             else:
#                 console.print(f"[yellow]⚠️ Vector DB connected, but collection '{collection_name}' is empty. Review generation will likely fail.[/yellow]")
#         except Exception as e:
#             console.print(f"[red]✗ Failed to connect to Vector DB at '{path}': {e}[/red]")
#             console.print("[red]Please ensure the ingestion pipeline has been run successfully first.[/red]")
#             raise

#     def query(self, query_text: str, n_results: int = 15, where_filter: Optional[Dict] = None) -> Tuple[List[str], List[Dict]]:
#         """Queries the vector store for relevant documents."""
#         try:
#             # The query_texts will now be automatically converted to vectors by the specified embedding_function
#             results = self.collection.query(
#                 query_texts=[query_text],
#                 n_results=n_results,
#                 where=where_filter or {}
#             )
#             documents = results.get('documents', [[]])[0]
#             metadatas = results.get('metadatas', [[]])[0]
#             return documents, metadatas
#         except Exception as e:
#             # This will now show a more informative error if something else goes wrong.
#             console.print(f"[red]Error querying vector store: {e}[/red]")
#             return [], []


# # --- Review Paper Generator (Now correctly uses the fixed VectorStoreManager) ---
# class ReviewPaperGenerator:
#     """
#     Generates a comprehensive review paper by intelligently querying a vector store
#     for semantically relevant chunks and using specialized prompts for each section.
#     """
#     def __init__(self, output_dir: str = "research_output"):
#         self.output_dir = output_dir
#         self.review_dir = os.path.join(output_dir, "review_paper")
#         os.makedirs(self.review_dir, exist_ok=True)
#         # --- This now initializes the FIXED VectorStoreManager ---
#         self.vector_store = VectorStoreManager() 

#         try:
#             GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
#             if not GOOGLE_API_KEY:
#                 raise ValueError("GOOGLE_API_KEY environment variable not set")
#             genai.configure(api_key=GOOGLE_API_KEY)
#             self.model = genai.GenerativeModel('gemini-2.5-flash')
#             console.print("[green]✓ Gemini model initialized successfully for review generation.[/green]")
#         except Exception as e:
#             console.print(f"[red]✗ Failed to initialize Gemini: {e}[/red]")
#             raise

#     def count_tokens(self, text: str) -> int:
#         """Count tokens in text using tiktoken for GPT-4 tokenization"""
#         try:
#             encoding = tiktoken.encoding_for_model("gpt-4")
#             return len(encoding.encode(text))
#         except:
#             return len(text) // 4

#     async def _retrieve_and_format_content(self, query_text: str, semantic_labels: List[str], n_results: int = 20) -> str:
#         """
#         Queries the vector store using semantic labels and formats the results for the LLM.
#         """
#         console.print(f"  - Querying for labels: [cyan]{', '.join(semantic_labels)}[/cyan]")
#         where_filter = {"semantic_label": {"$in": semantic_labels}}
        
#         documents, metadatas = self.vector_store.query(
#             query_text=query_text,
#             n_results=n_results,
#             where_filter=where_filter
#         )

#         if not documents:
#             console.print(f"  [yellow]No content found for labels: {semantic_labels}[/yellow]")
#             return ""

#         formatted_content = ""
#         for doc, meta in zip(documents, metadatas):
#             source = meta.get('source_file_path', 'Unknown Source')
#             label = meta.get('semantic_label', 'unknown')
#             formatted_content += f"--- Context from: {os.path.basename(source)} (Label: {label}) ---\n"
#             formatted_content += f"{doc}\n\n"
        
#         console.print(f"  [green]✓ Retrieved {len(documents)} relevant chunks.[/green]")
#         return formatted_content

#     async def generate_section(self, section_name: str, content: str, overall_context: str) -> str:
#         """
#         Generates a specific section of the review paper using a specialized prompt.
#         """
#         prompt = f"""
#         You are an expert academic writer compiling a literature review on: '{overall_context}'.
#         Your current task is to write the '{section_name}' section.

#         You have been provided with a set of relevant text snippets extracted from multiple research papers. These snippets have been retrieved from a database and are specifically tagged as relevant to '{section_name}'.

#         Your goal is to synthesize these disparate snippets into a single, coherent, and well-structured academic narrative for the '{section_name}' section. Do not simply list the snippets. Instead, identify key themes, compare and contrast findings, discuss methodologies, and build a comprehensive overview of the topic based on the provided evidence.

#         Here are the contextually relevant snippets:
#         ---
#         {content}
#         ---

#         Please write a clear, concise, and insightful '{section_name}' section. Ensure a logical flow and use formal academic language.
#         """
#         try:
#             response = await self.model.generate_content_async(prompt)
#             return response.text
#         except Exception as e:
#             console.print(f"[red]Error generating '{section_name}' section: {e}[/red]")
#             return f"## {section_name}\n\nThis section could not be generated due to an error: {str(e)}"

#     async def refine_and_integrate(self, sections: Dict[str, str], overall_context: str) -> str:
#         """
#         Refines and integrates all generated sections into a cohesive review paper.
#         """
#         full_draft = "\n\n".join([f"## {name}\n\n{content}" for name, content in sections.items()])
#         prompt = f"""
#         You are an editor finalizing a comprehensive literature review on: '{overall_context}'.
#         Below is a draft of the review, with each section generated from highly relevant, pre-filtered source material.

#         Your task is to refine this draft into a polished, final paper. Specifically:
#         1. Add a compelling overall Introduction and a strong Conclusion to tie everything together.
#         2. Ensure smooth transitions between sections.
#         3. Eliminate any minor redundancies that may have occurred during synthesis.
#         4. Check for consistent academic tone and style throughout.
#         5. Structure the final output as a complete paper.

#         Draft content:
#         {full_draft}

#         Return the final, integrated, and polished literature review.
#         """
#         try:
#             response = await self.model.generate_content_async(prompt)
#             return response.text
#         except Exception as e:
#             console.print(f"[red]Error in final refinement: {e}[/red]")
#             return full_draft

#     def extract_citations_from_content(self, content: str) -> Dict[str, str]:
#         """Extracts citations and their context from content."""
#         citation_patterns = [
#             r'\([A-Za-z\s]+et\s*al\.?,?\s*\d{4}\)',  # (Author et al., YYYY) or (Author et al. YYYY)
#             r'[A-Za-z\s]+et\s*al\.?\s*\(\d{4}\)',    # Author et al. (YYYY)
#             r'\[\d+\]',                             # [1], [2], etc.
#             r'\([A-Za-z\s]+,\s*\d{4}\)',            # (Author, YYYY)
#             r'[A-Za-z\s]+\s\(\d{4}\)',              # Author (YYYY)
#         ]
#         citations = {}
#         for pattern in citation_patterns:
#             for match in re.finditer(pattern, content):
#                 start, end = match.span()
#                 context_start = max(0, start - 100)
#                 context_end = min(len(content), end + 100)
#                 context = content[context_start:context_end].replace('\n', ' ')
#                 if match.group(0) not in citations:
#                     citations[match.group(0)] = context
#         return citations
        
#     def generate_references_section(self, citations: Dict[str, str]) -> str:
#         """Generates a proper references section from extracted citations."""
#         if not citations:
#             return "## References\n\nNo formal references were extracted from the content."
        
#         references_content = "## References\n\n"
#         for i, (citation, context) in enumerate(citations.items(), 1):
#             references_content += f"{i}. {citation}  -  *Context: \"...{context}...\"*\n\n"
#         return references_content

#     async def generate_review(self, topic: str) -> str:
#         """
#         Main method to generate a comprehensive review paper by querying the vector store.
#         """
#         console.rule("\n[bold blue]Generating Review Paper from Vector Store[/bold blue]", style="blue")
#         section_to_labels_map = {
#             "Introduction": ["introduction", "abstract", "problem_statement", "title_and_authors"],
#             "Literature Review & Background": ["literature_review", "background", "theoretical_framework"],
#             "Methodology": ["methodology", "materials_and_methods", "experimental_setup"],
#             "Results and Findings": ["results", "analysis"],
#             "Discussion": ["discussion", "limitations"],
#             "Conclusion and Future Work": ["conclusion", "future_work"]
#         }
#         generated_sections, all_citations = {}, {}
#         with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console, transient=True) as progress:
#             task = progress.add_task("[cyan]Generating review sections...", total=len(section_to_labels_map))
#             for section_name, semantic_labels in section_to_labels_map.items():
#                 progress.update(task, description=f"[cyan]Processing: {section_name}")
#                 context_content = await self._retrieve_and_format_content(topic, semantic_labels)
#                 if not context_content:
#                     progress.update(task, advance=1); continue
#                 section_citations = self.extract_citations_from_content(context_content)
#                 all_citations.update(section_citations)
#                 section_text = await self.generate_section(section_name, context_content, topic)
#                 generated_sections[section_name] = section_text
#                 progress.update(task, advance=1)
#         if not generated_sections:
#             console.print("[red]Could not generate any sections.[/red]"); return ""
#         console.print("[cyan]Finalizing and integrating review sections...[/cyan]")
#         final_review = await self.refine_and_integrate(generated_sections, topic)
#         title = f"A Literature Review on {topic.title()}"
#         metadata = f"# {title}\n\n*AI-Generated Review compiled on {datetime.now().strftime('%Y-%m-%d')}*\n\n---\n\n"
#         references_section = self.generate_references_section(all_citations)
#         final_review_with_meta = metadata + final_review + "\n\n" + references_section
#         review_filename = f"literature_review_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
#         review_path = os.path.join(self.review_dir, review_filename)
#         with open(review_path, 'w', encoding='utf-8') as f:
#             f.write(final_review_with_meta)
#         console.print(f"[green]✓ Review paper saved to: {review_path}[/green]")
#         return final_review_with_meta

# # --- Main Test Harness (Unchanged from original) ---
# async def generate_review_paper(topic: str, output_dir: str = "research_output"):
#     console.rule("\n[bold blue]Phase 4: Generating Review Paper[/bold blue]", style="blue")
#     try:
#         review_generator = ReviewPaperGenerator(output_dir=output_dir)
#         review = await review_generator.generate_review(topic)
#         if review:
#             console.print(Panel("Review paper generated successfully!", title="✅ Completion", border_style="green"))
#             token_count = review_generator.count_tokens(review)
#             console.print(f"Review paper length: ~{token_count} tokens")
#             # Create a predictable filename for other scripts to find
#             review_filename = "literature_review.md"
#             review_path = os.path.join(review_generator.review_dir, review_filename)
#             with open(review_path, 'w', encoding='utf-8') as f:
#                 f.write(review)
#             console.print(f"Review saved to: [cyan]{review_path}[/cyan]")
#             return review_path
#         else:
#             console.print("[yellow]No review was generated.[/yellow]"); return None
#     except Exception as e:
#         console.print(f"[red]Error generating review paper: {e}[/red]"); return None

# class GlobalRateLimiter:
#     def __init__(self):
#         self.last_google_scholar_time, self.last_request_time = 0, 0
#         self.google_scholar_active = False
#         self.lock = asyncio.Lock()
#     async def acquire_google_scholar_lock(self):
#         async with self.lock:
#             while self.last_request_time > 0 and (time.time() - self.last_request_time) < 5: await asyncio.sleep(1)
#             self.google_scholar_active = True; console.print("[yellow]🔒 Google Scholar has exclusive access[/yellow]")
#     async def release_google_scholar_lock(self):
#         async with self.lock:
#             self.google_scholar_active, self.last_google_scholar_time = False, time.time()
#             console.print("[green]🔓 Google Scholar complete[/green]")
#     async def wait_for_google_scholar(self):
#         while self.google_scholar_active: await asyncio.sleep(0.5)
#         time_since_gs = time.time() - self.last_google_scholar_time
#         if time_since_gs < 10:
#             wait_time = 10 - time_since_gs
#             console.print(f"[dim]Waiting {wait_time:.1f}s after Google Scholar...[/dim]"); await asyncio.sleep(wait_time)
#     async def apply_general_rate_limit(self):
#         async with self.lock:
#             time_since_last = time.time() - self.last_request_time
#             if time_since_last < 2: await asyncio.sleep(2 - time_since_last)
#             self.last_request_time = time.time()
# rate_limiter = GlobalRateLimiter()

# class ContentExtractionManager:
#     def __init__(self, output_dir: str = "research_output"):
#         self.output_dir = output_dir
#         self.extraction_stats = {"total_urls": 0, "successful_extractions": 0, "failed_extractions": 0, "pdfs_downloaded": 0, "web_pages_extracted": 0, "images_downloaded": 0, "total_markdown_files": 0}
#         self.detailed_results = []
#     async def extract_content_batch(self, urls: List[str]) -> Dict[str, Any]:
#         console.rule("\n[bold blue]Phase 3: Enhanced Content Extraction[/bold blue]", style="blue")
#         self.extraction_stats["total_urls"] = len(urls)
#         async with KnowledgeRetriever(output_dir=self.output_dir) as retriever:
#             with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console, transient=True) as progress:
#                 task = progress.add_task(f"[cyan]Extracting content from {len(urls)} URLs...", total=len(urls))
#                 for idx, url in enumerate(urls, 1):
#                     try:
#                         console.print(f"\n[bold][{idx}/{len(urls)}][/bold] Processing: [cyan]{url}[/cyan]")
#                         result = await retriever.save_markdown_and_assets(url)
#                         extraction_summary = self._process_extraction_result(url, result)
#                         self._display_extraction_details(extraction_summary)
#                         self.detailed_results.append(extraction_summary)
#                         self.extraction_stats["successful_extractions"] += 1
#                     except Exception as e:
#                         console.print(f"  [red]✗ Extraction failed: {e}[/red]")
#                         self.extraction_stats["failed_extractions"] += 1
#                         self.detailed_results.append({"url": url, "success": False, "error": str(e)})
#                     progress.update(task, advance=1)
#                     await asyncio.sleep(2)
#         return self._generate_final_report()
#     def _process_extraction_result(self, url: str, result: Dict[str, Any]) -> Dict[str, Any]:
#         summary = {"url": url, "success": True, "web_markdown": None, "pdfs": [], "pdf_markdowns": [], "images": [], "extraction_type": []}
#         if result.get("web_markdown_filepath"):
#             summary["web_markdown"] = result["web_markdown_filepath"]
#             summary["extraction_type"].append("Web Page")
#             self.extraction_stats["web_pages_extracted"] += 1
#             self.extraction_stats["total_markdown_files"] += 1
#         if result.get("downloaded_pdfs"):
#             summary["pdfs"] = result["downloaded_pdfs"]
#             summary["extraction_type"].append(f"{len(result['downloaded_pdfs'])} PDF(s)")
#             self.extraction_stats["pdfs_downloaded"] += len(result["downloaded_pdfs"])
#         if result.get("pdf_markdown_filepaths"):
#             summary["pdf_markdowns"] = result["pdf_markdown_filepaths"]
#             self.extraction_stats["total_markdown_files"] += len(result["pdf_markdown_filepaths"])
#         if result.get("downloaded_images"):
#             summary["images"] = result["downloaded_images"]
#             summary["extraction_type"].append(f"{len(result['downloaded_images'])} Image(s)")
#             self.extraction_stats["images_downloaded"] += len(result["downloaded_images"])
#         summary["extraction_type_str"] = ", ".join(summary["extraction_type"]) or "No content extracted"
#         return summary
#     def _display_extraction_details(self, summary: Dict[str, Any]):
#         status_symbol = "✅" if summary["success"] else "❌"
#         details = []
#         if summary.get("web_markdown"): details.append(f"📄 Web: {Path(summary['web_markdown']).name}")
#         if summary.get("pdfs"):
#             for pdf in summary["pdfs"]: details.append(f"📑 PDF: {Path(pdf).name}")
#         if summary.get("images"): details.append(f"🖼️ {len(summary['images'])} images")
#         if details: console.print(f"  {status_symbol} Extracted: {', '.join(details)}")
#         else: console.print(f"  {status_symbol} {summary.get('error', 'No content extracted')}")
#     def _generate_final_report(self) -> Dict[str, Any]:
#         summary_content = f"📊 [bold]Extraction Stats:[/bold] {self.extraction_stats['successful_extractions']}/{self.extraction_stats['total_urls']} success. 📁 [bold]Content:[/bold] {self.extraction_stats['web_pages_extracted']} Web, {self.extraction_stats['pdfs_downloaded']} PDFs, {self.extraction_stats['images_downloaded']} Images."
#         console.print(Panel(summary_content, title="📊 Content Extraction Summary", border_style="cyan"))
#         report_path = Path(self.output_dir) / "extraction_report.json"
#         with open(report_path, 'w', encoding='utf-8') as f:
#             json.dump({"statistics": self.extraction_stats, "detailed_results": self.detailed_results, "timestamp": datetime.now().isoformat()}, f, indent=2)
#         console.print(f"📋 Detailed report saved to: [cyan]{report_path}[/cyan]")
#         return {"stats": self.extraction_stats, "results": self.detailed_results}

# async def simulate_human_pause(min_seconds: float = 2, max_seconds: float = 5):
#     pause_time = random.uniform(min_seconds, max_seconds)
#     console.print(f"[dim]Human-like pause: {pause_time:.1f} seconds...[/dim]")
#     await asyncio.sleep(pause_time)

# async def run_google_scholar_with_protection(searcher: GoogleScholarSearcher, query: str, max_results: int = 5):
#     console.print("\n[bold cyan]🎯 Starting Protected Google Scholar Search[/bold cyan]")
#     await rate_limiter.acquire_google_scholar_lock()
#     try:
#         await simulate_human_pause(3, 7)
#         with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console, transient=True) as progress:
#             task = progress.add_task("[cyan]Google Scholar searching...", total=None)
#             results = await searcher.search(query, max_results=max_results)
#             progress.update(task, completed=True)
#         await simulate_human_pause(2, 4)
#         return results
#     finally:
#         await rate_limiter.release_google_scholar_lock()

# async def run_parallel_search_with_rate_limit(search_coro: Coroutine, platform_name: str):
#     await rate_limiter.wait_for_google_scholar()
#     if platform_name not in ["ArXiv", "AgEcon Search"]:
#         await rate_limiter.apply_general_rate_limit()
#     return await search_coro

# async def display_search_results(results: list, platform_name: str, query: str, elapsed_time: float = None):
#     if results:
#         links_str = "\n".join(f"  [{i+1}] {link}" for i, link in enumerate(results))
#         panel_title = f"✅ Found {len(results)} URL(s) from {platform_name}"
#         border_color = "green"
#     else:
#         links_str = f"  No results returned."
#         panel_title = f"⚠️ No Results from {platform_name}"
#         border_color = "yellow"
#     if elapsed_time: panel_title += f" ({elapsed_time:.1f}s)"
#     console.print(Panel(links_str, title=panel_title, border_style=border_color, subtitle=f"Query: '{query}'"))

# async def run_searcher_with_timing(searcher_func, platform_name: str, query: str):
#     start_time = time.time()
#     try:
#         if platform_name == "Google Scholar": results = await searcher_func
#         else: results = await run_parallel_search_with_rate_limit(searcher_func, platform_name)
#         elapsed = time.time() - start_time
#         await display_search_results(results, platform_name, query, elapsed)
#         return results
#     except Exception as e:
#         elapsed = time.time() - start_time
#         console.print(Panel(f"Error after {elapsed:.1f}s:\n{str(e)}", title=f"❌ ERROR testing {platform_name}", border_style="red"))
#         return []

# async def main(extract_content: bool = True, generate_review: bool = True, query: str = None, output_dir: str = None, max_results: int = 2):
#     MASTER_QUERY = query or "soil moisture prediction"
#     MAX_RESULTS = max_results
#     OUTPUT_DIR = output_dir or "research_output"
    
#     console.rule("[bold magenta]Enhanced Research Paper Extraction Pipeline[/bold magenta]")
#     console.print(f"🔍 Query: [bold cyan]'{MASTER_QUERY}'[/bold cyan] | 📊 Max results: [bold]{MAX_RESULTS}[/bold] | 📁 Output: [bold]{OUTPUT_DIR}[/bold]")
    
#     # searchers = {"Google Scholar": GoogleScholarSearcher(), "ArXiv": ArxivSearcher(), "Wiley": WileySearcher(), "MDPI": MDPISearcher(), "AgEcon Search": AgEconSearcher()}
#     searchers = { "ArXiv": ArxivSearcher(), "Wiley": WileySearcher(), "MDPI": MDPISearcher(), "AgEcon Search": AgEconSearcher()}
#     all_results = {}
    
#     # console.rule("[bold blue]Phase 1: Google Scholar (Exclusive Access)[/bold blue]", style="blue")
#     # gs_searcher = searchers["Google Scholar"]
#     # all_results["Google Scholar"] = await run_searcher_with_timing(run_google_scholar_with_protection(gs_searcher, MASTER_QUERY, MAX_RESULTS), "Google Scholar", MASTER_QUERY)
    
#     # await simulate_human_pause(5, 10)
    
#     console.rule("[bold blue]Phase 2: Other Searchers (Parallel)[/bold blue]", style="blue")
#     parallel_tasks = [run_searcher_with_timing(searcher.search(MASTER_QUERY, max_results=MAX_RESULTS), name, MASTER_QUERY) for name, searcher in searchers.items() if name != "Google Scholar"]
#     if parallel_tasks:
#         results = await asyncio.gather(*parallel_tasks, return_exceptions=True)
#         for name, result in zip([name for name in searchers if name != "Google Scholar"], results):
#             all_results[name] = result if not isinstance(result, Exception) else []

#     if extract_content:
#         all_urls = list(set(url for urls in all_results.values() for url in urls))
#         if all_urls:
#             extraction_manager = ContentExtractionManager(output_dir=OUTPUT_DIR)
#             await extraction_manager.extract_content_batch(all_urls)
    
#     if generate_review and extract_content:
#         await generate_review_paper(MASTER_QUERY, OUTPUT_DIR)
    
#     console.rule("[bold green]Pipeline Execution Summary[/bold green]", style="green")
#     total_urls = sum(len(urls) for urls in all_results.values())
#     summary_table = Table(title="Search Results Summary")
#     summary_table.add_column("Platform", style="cyan"); summary_table.add_column("URLs Found", justify="center")
#     for platform, urls in all_results.items():
#         summary_table.add_row(platform, str(len(urls) if urls else 0))
#     summary_table.add_row("[bold]TOTAL", f"[bold]{total_urls}", style="bold")
#     console.print(summary_table)

# if __name__ == "__main__":
#     start = time.time()
#     asyncio.run(main(extract_content=True, generate_review=True, max_results=2))
#     console.print(f"\n[bold green]✨ Pipeline completed in {time.time()-start:.1f} seconds[/bold green]")



# research_script.py
"""
Enhanced research script with improved citation handling to avoid irrelevant references.
"""
import logging
import asyncio
import time
import random
import tiktoken
from typing import Coroutine, Dict, Any, List, Optional, Tuple
from datetime import datetime
from pathlib import Path
import json
import os
import re

# --- UI Imports ---
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

# --- Import all searcher agents ---
from src.url_extractor.arxiv_searcher import ArxivSearcher
from src.url_extractor.google_scholar_searcher import GoogleScholarSearcher
from src.url_extractor.wiley_searcher import WileySearcher
from src.url_extractor.mdpi_searcher import MDPISearcher
from src.url_extractor.agecon_searcher import AgEconSearcher

# --- Import content extractor ---
from src.content_extractor.knowledge_retriever import KnowledgeRetriever

# --- Import Gemini and ChromaDB ---
import google.generativeai as genai
import chromadb
from chromadb.utils import embedding_functions

# --- Basic Configuration ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
console = Console()


class VectorStoreManager:
    """Manages ChromaDB connection for retrieving contextually relevant chunks."""
    def __init__(self, path: str = "chroma_db", collection_name: str = "research_papers"):
        self.api_key = os.getenv("GOOGLE_API_KEY")
        if not self.api_key:
            raise ValueError("GOOGLE_API_KEY environment variable not set.")
            
        try:
            self.embedding_function = embedding_functions.GoogleGenerativeAiEmbeddingFunction(
                api_key=self.api_key,
                model_name="models/text-embedding-004",
                task_type="retrieval_query" 
            )
            
            self.client = chromadb.PersistentClient(path=path)
            self.collection = self.client.get_collection(
                name=collection_name,
                embedding_function=self.embedding_function
            )
            
            doc_count = self.collection.count()
            if doc_count > 0:
                console.print(f"[green]✓ Vector DB connected. Collection '{collection_name}' has {doc_count} documents.[/green]")
            else:
                console.print(f"[yellow]⚠ Vector DB connected, but collection '{collection_name}' is empty.[/yellow]")
        except Exception as e:
            console.print(f"[red]✗ Failed to connect to Vector DB at '{path}': {e}[/red]")
            raise

    def query(self, query_text: str, n_results: int = 15, where_filter: Optional[Dict] = None) -> Tuple[List[str], List[Dict]]:
        """Queries the vector store for relevant documents."""
        try:
            results = self.collection.query(
                query_texts=[query_text],
                n_results=n_results,
                where=where_filter or {}
            )
            documents = results.get('documents', [[]])[0]
            metadatas = results.get('metadatas', [[]])[0]
            return documents, metadatas
        except Exception as e:
            console.print(f"[red]Error querying vector store: {e}[/red]")
            return [], []


class ReviewPaperGenerator:
    """
    Generates a comprehensive review paper with improved citation handling.
    Citations are only extracted from the FINAL generated content, not from raw chunks.
    """
    def __init__(self, output_dir: str = "research_output"):
        self.output_dir = output_dir
        self.review_dir = os.path.join(output_dir, "review_paper")
        os.makedirs(self.review_dir, exist_ok=True)
        self.vector_store = VectorStoreManager()

        try:
            GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
            if not GOOGLE_API_KEY:
                raise ValueError("GOOGLE_API_KEY environment variable not set")
            genai.configure(api_key=GOOGLE_API_KEY)
            self.model = genai.GenerativeModel('gemini-2.5-flash')
            console.print("[green]✓ Gemini model initialized successfully for review generation.[/green]")
        except Exception as e:
            console.print(f"[red]✗ Failed to initialize Gemini: {e}[/red]")
            raise

    def count_tokens(self, text: str) -> int:
        """Count tokens in text"""
        try:
            encoding = tiktoken.encoding_for_model("gpt-4")
            return len(encoding.encode(text))
        except:
            return len(text) // 4

    async def _retrieve_and_format_content(self, query_text: str, semantic_labels: List[str], n_results: int = 20) -> str:
        """
        Queries the vector store using semantic labels and formats the results.
        """
        console.print(f"  - Querying for labels: [cyan]{', '.join(semantic_labels)}[/cyan]")
        where_filter = {"semantic_label": {"$in": semantic_labels}}
        
        documents, metadatas = self.vector_store.query(
            query_text=query_text,
            n_results=n_results,
            where_filter=where_filter
        )

        if not documents:
            console.print(f"  [yellow]No content found for labels: {semantic_labels}[/yellow]")
            return ""

        # Group content by source paper for better context
        papers = {}
        for doc, meta in zip(documents, metadatas):
            paper_title = meta.get('paper_title', 'Unknown Paper')
            if paper_title not in papers:
                papers[paper_title] = []
            papers[paper_title].append({
                'content': doc,
                'label': meta.get('semantic_label', 'unknown'),
                'chunk_index': meta.get('chunk_index', 0)
            })
        
        # Format with paper grouping
        formatted_content = ""
        for paper_title, chunks in papers.items():
            formatted_content += f"\n=== Paper: {paper_title} ===\n"
            # Sort chunks by index for better continuity
            chunks.sort(key=lambda x: x['chunk_index'])
            for chunk in chunks:
                formatted_content += f"\n[{chunk['label']}]: {chunk['content']}\n"
        
        console.print(f"  [green]✓ Retrieved {len(documents)} chunks from {len(papers)} papers.[/green]")
        return formatted_content

    async def generate_section(self, section_name: str, content: str, overall_context: str) -> str:
        """
        Generates a specific section with inline citations.
        """
        prompt = f"""
        You are an expert academic writer compiling a literature review on: '{overall_context}'.
        Your current task is to write the '{section_name}' section.

        IMPORTANT CITATION INSTRUCTIONS:
        1. When you make claims based on the provided content, include inline citations
        2. Use the format: (Author et al., Year) or [Number] based on what you find in the text
        3. Only cite information that is actually present in the provided content
        4. Do NOT invent citations or references
        5. If author/year information is not available, use descriptive citations like (Paper on [topic])

        Here are the research paper excerpts organized by source:
        ---
        {content}
        ---

        Write a well-structured, academic '{section_name}' section that:
        - Synthesizes key findings with proper inline citations
        - Identifies trends and patterns across papers
        - Uses formal academic language
        - Only cites what is actually in the provided content
        """
        try:
            response = await self.model.generate_content_async(prompt)
            return response.text
        except Exception as e:
            console.print(f"[red]Error generating '{section_name}' section: {e}[/red]")
            return f"## {section_name}\n\nThis section could not be generated due to an error: {str(e)}"

    def extract_citations_from_final_content(self, final_review: str) -> Dict[str, List[str]]:
        """
        Extract citations ONLY from the final generated review content.
        This ensures we only get citations that are actually used.
        """
        citation_patterns = [
            (r'\(([A-Za-z\s]+et\s*al\.?,?\s*\d{4})\)', 'parenthetical'),
            (r'\(([A-Za-z\s]+,\s*\d{4})\)', 'parenthetical'),
            (r'([A-Za-z\s]+et\s*al\.?\s*\(\d{4}\))', 'narrative'),
            (r'\[(\d+)\]', 'numbered'),
            (r'\(Paper on ([^)]+)\)', 'descriptive')
        ]
        
        citations = {
            'parenthetical': [],
            'narrative': [],
            'numbered': [],
            'descriptive': []
        }
        
        # Extract citations with their context
        for pattern, citation_type in citation_patterns:
            for match in re.finditer(pattern, final_review):
                citation_text = match.group(1)
                # Get context around citation (50 chars before and after)
                start = max(0, match.start() - 50)
                end = min(len(final_review), match.end() + 50)
                context = final_review[start:end].replace('\n', ' ').strip()
                
                citations[citation_type].append({
                    'text': citation_text,
                    'context': context,
                    'position': match.start()
                })
        
        # Remove duplicates while preserving order
        for citation_type in citations:
            seen = set()
            unique_citations = []
            for cite in citations[citation_type]:
                if cite['text'] not in seen:
                    seen.add(cite['text'])
                    unique_citations.append(cite)
            citations[citation_type] = unique_citations
        
        return citations

    def generate_references_section(self, citations: Dict[str, List[Dict]]) -> str:
        """
        Generate a references section from extracted citations.
        Only includes citations that were actually used in the final text.
        """
        all_citations = []
        for citation_type, cite_list in citations.items():
            all_citations.extend(cite_list)
        
        if not all_citations:
            return "## References\n\n*No formal citations were found in the generated review.*"
        
        # Sort citations alphabetically (or by number for numbered citations)
        all_citations.sort(key=lambda x: x['text'])
        
        references_content = "## References\n\n"
        references_content += "*Note: The following citations were extracted from the generated review. Full bibliographic details may need to be added manually.*\n\n"
        
        for i, cite in enumerate(all_citations, 1):
            references_content += f"{i}. {cite['text']}\n"
            # Add context as a comment to help identify the source
            references_content += f"   *Context: \"...{cite['context'][:100]}...\"*\n\n"
        
        return references_content

    async def refine_and_integrate(self, sections: Dict[str, str], overall_context: str) -> str:
        """
        Refine and integrate all sections, ensuring citation consistency.
        """
        full_draft = "\n\n".join([f"## {name}\n\n{content}" for name, content in sections.items()])
        
        prompt = f"""
        You are finalizing a comprehensive literature review on: '{overall_context}'.
        
        CRITICAL INSTRUCTIONS FOR CITATIONS:
        1. Preserve all existing citations exactly as they appear
        2. Ensure citation format consistency throughout
        3. Do NOT add new citations that weren't in the original sections
        4. Check that all citations are properly formatted

        Your refinement tasks:
        1. Add smooth transitions between sections
        2. Eliminate redundancy while preserving citations
        3. Ensure consistent academic tone
        4. Add a compelling introduction and strong conclusion
        5. Maintain all original citations

        Draft content:
        {full_draft}

        Return the refined, integrated review with all citations preserved.
        """
        try:
            response = await self.model.generate_content_async(prompt)
            return response.text
        except Exception as e:
            console.print(f"[red]Error in final refinement: {e}[/red]")
            return full_draft

    async def generate_review(self, topic: str) -> str:
        """
        Main method to generate a review paper with improved citation handling.
        """
        console.rule("\n[bold blue]Generating Review Paper from Vector Store[/bold blue]", style="blue")
        
        section_to_labels_map = {
            "Introduction": ["introduction", "abstract", "problem_statement", "title_and_authors"],
            "Literature Review & Background": ["literature_review", "background", "theoretical_framework"],
            "Methodology": ["methodology", "materials_and_methods", "experimental_setup"],
            "Results and Findings": ["results", "analysis"],
            "Discussion": ["discussion", "limitations"],
            "Conclusion and Future Work": ["conclusion", "future_work"]
        }
        
        generated_sections = {}
        
        with Progress(
            SpinnerColumn(), TextColumn("[progress.description]{task.description}"),
            console=console, transient=True
        ) as progress:
            task = progress.add_task("[cyan]Generating review sections...", total=len(section_to_labels_map))
            
            for section_name, semantic_labels in section_to_labels_map.items():
                progress.update(task, description=f"[cyan]Processing: {section_name}")
                
                # Retrieve relevant content
                context_content = await self._retrieve_and_format_content(topic, semantic_labels)
                
                if not context_content:
                    progress.update(task, advance=1)
                    continue
                
                # Generate section with inline citations
                section_text = await self.generate_section(section_name, context_content, topic)
                generated_sections[section_name] = section_text
                progress.update(task, advance=1)
        
        if not generated_sections:
            console.print("[red]Could not generate any sections.[/red]")
            return ""
        
        # Refine and integrate
        console.print("[cyan]Finalizing and integrating review sections...[/cyan]")
        final_review = await self.refine_and_integrate(generated_sections, topic)
        
        # Extract citations from the FINAL review only
        console.print("[cyan]Extracting citations from final review...[/cyan]")
        citations = self.extract_citations_from_final_content(final_review)
        
        # Count total citations
        total_citations = sum(len(cite_list) for cite_list in citations.values())
        console.print(f"[green]Found {total_citations} unique citations in the final review[/green]")
        
        # Generate references section
        references_section = self.generate_references_section(citations)
        
        # Create final document
        title = f"Literature Review: {topic.title()}"
        metadata = f"""# {title}

*Generated on {datetime.now().strftime('%Y-%m-%d')} using AI-assisted synthesis*

---

"""
        
        final_review_with_meta = metadata + final_review + "\n\n" + references_section
        
        # Save the review
        review_filename = f"literature_review_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
        review_path = os.path.join(self.review_dir, review_filename)
        
        with open(review_path, 'w', encoding='utf-8') as f:
            f.write(final_review_with_meta)
        
        # Also save with predictable filename
        stable_path = os.path.join(self.review_dir, "literature_review.md")
        with open(stable_path, 'w', encoding='utf-8') as f:
            f.write(final_review_with_meta)
        
        console.print(f"[green]✓ Review paper saved to: {review_path}[/green]")
        
        return final_review_with_meta


# ... Rest of the code (GlobalRateLimiter, ContentExtractionManager, etc.) remains the same ...

async def generate_review_paper(topic: str, output_dir: str = "research_output"):
    """Generate a review paper with improved citation handling"""
    console.rule("\n[bold blue]Phase 4: Generating Review Paper[/bold blue]", style="blue")
    try:
        review_generator = ReviewPaperGenerator(output_dir=output_dir)
        review = await review_generator.generate_review(topic)
        if review:
            console.print(Panel("Review paper generated successfully!", title="✅ Completion", border_style="green"))
            token_count = review_generator.count_tokens(review)
            console.print(f"Review paper length: ~{token_count} tokens")
            review_path = os.path.join(review_generator.review_dir, "literature_review.md")
            return review_path
        else:
            console.print("[yellow]No review was generated.[/yellow]")
            return None
    except Exception as e:
        console.print(f"[red]Error generating review paper: {e}[/red]")
        return None


class GlobalRateLimiter:
    def __init__(self):
        self.last_google_scholar_time, self.last_request_time = 0, 0
        self.google_scholar_active = False
        self.lock = asyncio.Lock()
    
    async def acquire_google_scholar_lock(self):
        async with self.lock:
            while self.last_request_time > 0 and (time.time() - self.last_request_time) < 5: 
                await asyncio.sleep(1)
            self.google_scholar_active = True
            console.print("[yellow]🔒 Google Scholar has exclusive access[/yellow]")
    
    async def release_google_scholar_lock(self):
        async with self.lock:
            self.google_scholar_active, self.last_google_scholar_time = False, time.time()
            console.print("[green]🔓 Google Scholar complete[/green]")
    
    async def wait_for_google_scholar(self):
        while self.google_scholar_active: 
            await asyncio.sleep(0.5)
        time_since_gs = time.time() - self.last_google_scholar_time
        if time_since_gs < 10:
            wait_time = 10 - time_since_gs
            console.print(f"[dim]Waiting {wait_time:.1f}s after Google Scholar...[/dim]")
            await asyncio.sleep(wait_time)
    
    async def apply_general_rate_limit(self):
        async with self.lock:
            time_since_last = time.time() - self.last_request_time
            if time_since_last < 2: 
                await asyncio.sleep(2 - time_since_last)
            self.last_request_time = time.time()


rate_limiter = GlobalRateLimiter()


class ContentExtractionManager:
    def __init__(self, output_dir: str = "research_output"):
        self.output_dir = output_dir
        self.extraction_stats = {
            "total_urls": 0, "successful_extractions": 0, "failed_extractions": 0,
            "pdfs_downloaded": 0, "web_pages_extracted": 0, "images_downloaded": 0,
            "total_markdown_files": 0
        }
        self.detailed_results = []
    
    async def extract_content_batch(self, urls: List[str]) -> Dict[str, Any]:
        console.rule("\n[bold blue]Phase 3: Enhanced Content Extraction[/bold blue]", style="blue")
        self.extraction_stats["total_urls"] = len(urls)
        
        async with KnowledgeRetriever(output_dir=self.output_dir) as retriever:
            with Progress(
                SpinnerColumn(), TextColumn("[progress.description]{task.description}"),
                console=console, transient=True
            ) as progress:
                task = progress.add_task(f"[cyan]Extracting content from {len(urls)} URLs...", total=len(urls))
                
                for idx, url in enumerate(urls, 1):
                    try:
                        console.print(f"\n[bold][{idx}/{len(urls)}][/bold] Processing: [cyan]{url}[/cyan]")
                        result = await retriever.save_markdown_and_assets(url)
                        extraction_summary = self._process_extraction_result(url, result)
                        self._display_extraction_details(extraction_summary)
                        self.detailed_results.append(extraction_summary)
                        self.extraction_stats["successful_extractions"] += 1
                    except Exception as e:
                        console.print(f"  [red]✗ Extraction failed: {e}[/red]")
                        self.extraction_stats["failed_extractions"] += 1
                        self.detailed_results.append({"url": url, "success": False, "error": str(e)})
                    
                    progress.update(task, advance=1)
                    await asyncio.sleep(2)
        
        return self._generate_final_report()
    
    def _process_extraction_result(self, url: str, result: Dict[str, Any]) -> Dict[str, Any]:
        summary = {
            "url": url, "success": True, "web_markdown": None,
            "pdfs": [], "pdf_markdowns": [], "images": [], "extraction_type": []
        }
        
        if result.get("web_markdown_filepath"):
            summary["web_markdown"] = result["web_markdown_filepath"]
            summary["extraction_type"].append("Web Page")
            self.extraction_stats["web_pages_extracted"] += 1
            self.extraction_stats["total_markdown_files"] += 1
        
        if result.get("downloaded_pdfs"):
            summary["pdfs"] = result["downloaded_pdfs"]
            summary["extraction_type"].append(f"{len(result['downloaded_pdfs'])} PDF(s)")
            self.extraction_stats["pdfs_downloaded"] += len(result["downloaded_pdfs"])
        
        if result.get("pdf_markdown_filepaths"):
            summary["pdf_markdowns"] = result["pdf_markdown_filepaths"]
            self.extraction_stats["total_markdown_files"] += len(result["pdf_markdown_filepaths"])
        
        if result.get("downloaded_images"):
            summary["images"] = result["downloaded_images"]
            summary["extraction_type"].append(f"{len(result['downloaded_images'])} Image(s)")
            self.extraction_stats["images_downloaded"] += len(result["downloaded_images"])
        
        summary["extraction_type_str"] = ", ".join(summary["extraction_type"]) or "No content extracted"
        return summary
    
    def _display_extraction_details(self, summary: Dict[str, Any]):
        status_symbol = "✅" if summary["success"] else "❌"
        details = []
        
        if summary.get("web_markdown"): 
            details.append(f"📄 Web: {Path(summary['web_markdown']).name}")
        if summary.get("pdfs"):
            for pdf in summary["pdfs"]: 
                details.append(f"📑 PDF: {Path(pdf).name}")
        if summary.get("images"): 
            details.append(f"🖼️ {len(summary['images'])} images")
        
        if details: 
            console.print(f"  {status_symbol} Extracted: {', '.join(details)}")
        else: 
            console.print(f"  {status_symbol} {summary.get('error', 'No content extracted')}")
    
    def _generate_final_report(self) -> Dict[str, Any]:
        summary_content = f"""📊 [bold]Extraction Stats:[/bold] {self.extraction_stats['successful_extractions']}/{self.extraction_stats['total_urls']} success.
📄 [bold]Content:[/bold] {self.extraction_stats['web_pages_extracted']} Web, {self.extraction_stats['pdfs_downloaded']} PDFs, {self.extraction_stats['images_downloaded']} Images."""
        
        console.print(Panel(summary_content, title="📊 Content Extraction Summary", border_style="cyan"))
        
        report_path = Path(self.output_dir) / "extraction_report.json"
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump({
                "statistics": self.extraction_stats,
                "detailed_results": self.detailed_results,
                "timestamp": datetime.now().isoformat()
            }, f, indent=2)
        
        console.print(f"📋 Detailed report saved to: [cyan]{report_path}[/cyan]")
        return {"stats": self.extraction_stats, "results": self.detailed_results}


# Helper functions
async def simulate_human_pause(min_seconds: float = 2, max_seconds: float = 5):
    pause_time = random.uniform(min_seconds, max_seconds)
    console.print(f"[dim]Human-like pause: {pause_time:.1f} seconds...[/dim]")
    await asyncio.sleep(pause_time)


async def run_google_scholar_with_protection(searcher: GoogleScholarSearcher, query: str, max_results: int = 5):
    console.print("\n[bold cyan]🎯 Starting Protected Google Scholar Search[/bold cyan]")
    await rate_limiter.acquire_google_scholar_lock()
    try:
        await simulate_human_pause(3, 7)
        with Progress(
            SpinnerColumn(), TextColumn("[progress.description]{task.description}"),
            console=console, transient=True
        ) as progress:
            task = progress.add_task("[cyan]Google Scholar searching...", total=None)
            results = await searcher.search(query, max_results=max_results)
            progress.update(task, completed=True)
        await simulate_human_pause(2, 4)
        return results
    finally:
        await rate_limiter.release_google_scholar_lock()


async def run_parallel_search_with_rate_limit(search_coro: Coroutine, platform_name: str):
    await rate_limiter.wait_for_google_scholar()
    if platform_name not in ["ArXiv", "AgEcon Search"]:
        await rate_limiter.apply_general_rate_limit()
    return await search_coro


async def display_search_results(results: list, platform_name: str, query: str, elapsed_time: float = None):
    if results:
        links_str = "\n".join(f"  [{i+1}] {link}" for i, link in enumerate(results))
        panel_title = f"✅ Found {len(results)} URL(s) from {platform_name}"
        border_color = "green"
    else:
        links_str = f"  No results returned."
        panel_title = f"⚠️ No Results from {platform_name}"
        border_color = "yellow"
    
    if elapsed_time: 
        panel_title += f" ({elapsed_time:.1f}s)"
    
    console.print(Panel(links_str, title=panel_title, border_style=border_color, subtitle=f"Query: '{query}'"))


async def run_searcher_with_timing(searcher_func, platform_name: str, query: str):
    start_time = time.time()
    try:
        if platform_name == "Google Scholar": 
            results = await searcher_func
        else: 
            results = await run_parallel_search_with_rate_limit(searcher_func, platform_name)
        elapsed = time.time() - start_time
        await display_search_results(results, platform_name, query, elapsed)
        return results
    except Exception as e:
        elapsed = time.time() - start_time
        console.print(Panel(f"Error after {elapsed:.1f}s:\n{str(e)}", title=f"❌ ERROR testing {platform_name}", border_style="red"))
        return []


async def main(extract_content: bool = True, generate_review: bool = True, query: str = None, 
               output_dir: str = None, max_results: int = 2):
    """Main orchestrator with improved citation handling"""
    MASTER_QUERY = query or "soil moisture prediction"
    MAX_RESULTS = max_results
    OUTPUT_DIR = output_dir or "research_output"
    
    console.rule("[bold magenta]Enhanced Research Paper Extraction Pipeline[/bold magenta]")
    console.print(f"🔍 Query: [bold cyan]'{MASTER_QUERY}'[/bold cyan] | 📊 Max results: [bold]{MAX_RESULTS}[/bold] | 📁 Output: [bold]{OUTPUT_DIR}[/bold]")
    
    searchers = {
        "ArXiv": ArxivSearcher(),
        "Wiley": WileySearcher(),
        "MDPI": MDPISearcher(),
        "AgEcon Search": AgEconSearcher()
    }
    
    all_results = {}
    
    console.rule("[bold blue]Phase 2: Searchers (Parallel)[/bold blue]", style="blue")
    
    parallel_tasks = [
        run_searcher_with_timing(
            searcher.search(MASTER_QUERY, max_results=MAX_RESULTS),
            name, MASTER_QUERY
        ) for name, searcher in searchers.items()
    ]
    
    if parallel_tasks:
        results = await asyncio.gather(*parallel_tasks, return_exceptions=True)
        for name, result in zip(searchers.keys(), results):
            all_results[name] = result if not isinstance(result, Exception) else []
    
    if extract_content:
        all_urls = list(set(url for urls in all_results.values() for url in urls))
        if all_urls:
            extraction_manager = ContentExtractionManager(output_dir=OUTPUT_DIR)
            await extraction_manager.extract_content_batch(all_urls)
    
    if generate_review and extract_content:
        await generate_review_paper(MASTER_QUERY, OUTPUT_DIR)
    
    console.rule("[bold green]Pipeline Execution Summary[/bold green]", style="green")
    
    total_urls = sum(len(urls) for urls in all_results.values())
    summary_table = Table(title="Search Results Summary")
    summary_table.add_column("Platform", style="cyan")
    summary_table.add_column("URLs Found", justify="center")
    
    for platform, urls in all_results.items():
        summary_table.add_row(platform, str(len(urls) if urls else 0))
    
    summary_table.add_row("[bold]TOTAL", f"[bold]{total_urls}", style="bold")
    console.print(summary_table)


if __name__ == "__main__":
    start = time.time()
    asyncio.run(main(extract_content=True, generate_review=True, max_results=2))
    console.print(f"\n[bold green]✨ Pipeline completed in {time.time()-start:.1f} seconds[/bold green]")