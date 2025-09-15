"""
Enhanced Wikipedia integration tool for the research assistant.
Handles query rephrasing, parallel Wikipedia search, content extraction, and knowledge synthesis.
"""
import logging
import asyncio
import re
from typing import List, Dict, Any, Optional
import google.generativeai as genai
from rich.console import Console
from src.url_extractor.wikipedia import WikipediaSearcher, fetch_and_convert_to_markdown

console = Console()

class EnhancedWikipediaIntegrator:
    """
    Enhanced Wikipedia integration that performs parallel search and content extraction,
    then synthesizes information with Gemini's knowledge.
    """
    
    def __init__(self, llm_provider):
        self.llm_provider = llm_provider
        self.wikipedia_searcher = WikipediaSearcher()
        console.print("[green]✅ Enhanced Wikipedia Integrator initialized[/green]")
    
    async def rephrase_to_keywords(self, query: str) -> List[str]:
        """
        Rephrase user query to extract optimal Wikipedia search keywords.
        """
        system_prompt = """You are a keyword extraction expert. Extract the most relevant keywords from the user's query for Wikipedia search.

Rules:
1. Extract 2-5 key terms that would work best for Wikipedia search
2. Focus on nouns, proper names, concepts, and technical terms
3. Remove common words (the, and, or, but, etc.)
4. If the query mentions specific people, places, or concepts, prioritize those
5. Return ONLY the keywords separated by commas, nothing else

Examples:
Query: "Tell me about machine learning algorithms used in healthcare"
Keywords: machine learning, algorithms, healthcare, medical AI

Query: "What is the history of the Roman Empire?"
Keywords: Roman Empire, ancient Rome, Roman history

Query: "How does photosynthesis work in plants?"
Keywords: photosynthesis, plant biology, chloroplast"""

        try:
            response = await self.llm_provider.generate(
                model_name="gemini/gemini-2.5-flash",
                system_prompt=system_prompt,
                user_prompt=f"Query: {query}",
                temperature=0.3,
                max_output_tokens=100
            )
            
            # Parse keywords
            keywords_text = response.strip()
            keywords = [kw.strip() for kw in keywords_text.split(',') if kw.strip()]
            
            console.print(f"[cyan]Original query:[/cyan] {query}")
            console.print(f"[green]Extracted keywords:[/green] {', '.join(keywords)}")
            
            return keywords[:5]  # Limit to 5 keywords max
            
        except Exception as e:
            console.print(f"[red]Failed to extract keywords: {e}[/red]")
            # Fallback: simple keyword extraction
            return self._fallback_keyword_extraction(query)
    
    def _fallback_keyword_extraction(self, query: str) -> List[str]:
        """Fallback keyword extraction using simple rules."""
        # Remove common stop words
        stop_words = {'a', 'an', 'and', 'are', 'as', 'at', 'be', 'by', 'for', 'from',
                     'has', 'he', 'in', 'is', 'it', 'its', 'of', 'on', 'that', 'the',
                     'to', 'was', 'will', 'with', 'how', 'what', 'when', 'where', 'why',
                     'who', 'tell', 'me', 'about', 'explain', 'describe'}
        
        # Extract words, remove punctuation, filter stop words
        words = re.findall(r'\b[a-zA-Z]+\b', query.lower())
        keywords = [word for word in words if word not in stop_words and len(word) > 2]
        
        return keywords[:5]
    
    async def search_wikipedia_parallel(self, keywords: List[str], max_results_per_keyword: int = 3) -> List[str]:
        """
        Search Wikipedia in parallel for multiple keywords.
        """
        console.print(f"[cyan]Searching Wikipedia with {len(keywords)} keywords in parallel...[/cyan]")
        
        search_tasks = []
        for keyword in keywords:
            task = self.wikipedia_searcher.search(keyword, max_results=max_results_per_keyword)
            search_tasks.append(task)
        
        # Execute all searches in parallel
        all_results = await asyncio.gather(*search_tasks, return_exceptions=True)
        
        # Collect all unique URLs
        all_urls = set()
        successful_searches = 0
        
        for i, result in enumerate(all_results):
            if isinstance(result, Exception):
                console.print(f"[yellow]Warning: Search failed for keyword '{keywords[i]}': {result}[/yellow]")
                continue
                
            if isinstance(result, list):
                all_urls.update(result)
                successful_searches += 1
                console.print(f"[green]Found {len(result)} URLs for '{keywords[i]}'[/green]")
        
        final_urls = list(all_urls)
        console.print(f"[bold green]Total unique URLs found: {len(final_urls)} from {successful_searches} successful searches[/bold green]")
        
        return final_urls
    
    async def extract_content_parallel(self, urls: List[str], max_concurrent: int = 5) -> List[Dict[str, Any]]:
        """
        Extract content from Wikipedia URLs in parallel with concurrency control.
        """
        console.print(f"[cyan]Extracting content from {len(urls)} URLs (max {max_concurrent} concurrent)...[/cyan]")
        
        semaphore = asyncio.Semaphore(max_concurrent)
        
        async def extract_single_url(url: str) -> Optional[Dict[str, Any]]:
            async with semaphore:
                try:
                    # Run the synchronous function in a thread pool
                    loop = asyncio.get_running_loop()
                    markdown_content = await loop.run_in_executor(
                        None, fetch_and_convert_to_markdown, url
                    )
                    
                    if markdown_content and not markdown_content.startswith("Error:"):
                        # Extract title from URL or content
                        title = self._extract_title_from_content(markdown_content) or url.split('/')[-1].replace('_', ' ')
                        
                        return {
                            "url": url,
                            "title": title,
                            "content": markdown_content,
                            "word_count": len(markdown_content.split())
                        }
                    else:
                        console.print(f"[yellow]Failed to extract content from: {url}[/yellow]")
                        return None
                        
                except Exception as e:
                    console.print(f"[red]Error extracting from {url}: {e}[/red]")
                    return None
        
        # Execute extractions in parallel
        extraction_tasks = [extract_single_url(url) for url in urls]
        results = await asyncio.gather(*extraction_tasks)
        
        # Filter out None results
        valid_contents = [result for result in results if result is not None]
        
        console.print(f"[bold green]Successfully extracted content from {len(valid_contents)}/{len(urls)} URLs[/bold green]")
        
        # Sort by word count (longer articles first) and limit
        valid_contents.sort(key=lambda x: x["word_count"], reverse=True)
        
        return valid_contents[:8]  # Limit to top 8 articles
    
    def _extract_title_from_content(self, content: str) -> Optional[str]:
        """Extract title from markdown content."""
        lines = content.split('\n')
        for line in lines[:10]:  # Check first 10 lines
            if line.startswith('# '):
                return line[2:].strip()
        return None
    
    def _summarize_wikipedia_content(self, contents: List[Dict[str, Any]]) -> str:
        """Create a structured summary of Wikipedia content."""
        if not contents:
            return "No Wikipedia content was successfully retrieved."
        
        summary_parts = ["=== WIKIPEDIA KNOWLEDGE BASE ===\n"]
        
        for i, content in enumerate(contents, 1):
            title = content["title"]
            text = content["content"]
            url = content["url"]
            
            # Take first 1000 characters of meaningful content
            # Skip the initial metadata and navigation
            lines = text.split('\n')
            meaningful_lines = []
            skip_until_content = True
            
            for line in lines:
                line = line.strip()
                if skip_until_content:
                    # Skip until we find actual content (after navigation, metadata)
                    if (line and not line.startswith('[') and not line.startswith('##') 
                        and len(line) > 50 and not 'coordinate' in line.lower()):
                        skip_until_content = False
                        meaningful_lines.append(line)
                else:
                    if line and not line.startswith('[edit]'):
                        meaningful_lines.append(line)
                
                # Stop at reasonable length
                if len('\n'.join(meaningful_lines)) > 800:
                    break
            
            excerpt = '\n'.join(meaningful_lines)[:800]
            if len(excerpt) > 800:
                excerpt = excerpt[:800] + "..."
            
            summary_parts.append(f"**{i}. {title}**")
            summary_parts.append(f"Source: {url}")
            summary_parts.append(f"{excerpt}\n")
        
        summary_parts.append("=== END WIKIPEDIA KNOWLEDGE BASE ===")
        
        return '\n'.join(summary_parts)
    
    async def synthesize_final_answer(self, original_query: str, wikipedia_content: str, 
                                    conversation_memory: str = "") -> str:
        """
        Synthesize final answer using Wikipedia content and Gemini's knowledge.
        """
        system_prompt = """You are an intelligent research assistant that combines Wikipedia information with your own knowledge to provide comprehensive answers.

Instructions:
1. Use both the Wikipedia content provided AND your own knowledge
2. Create a well-structured, informative response
3. Prioritize accuracy and cite Wikipedia sources when using specific facts from them
4. Fill in gaps with your own knowledge where Wikipedia content is incomplete
5. Make the response natural and conversational
6. If Wikipedia content is limited or irrelevant, rely more on your own knowledge
7. Always aim to fully answer the user's question

Format your response naturally - don't use XML tags or special formatting unless the content calls for it."""

        user_prompt = f"""Please answer this question using both the Wikipedia information below and your own knowledge:

**User Question:** {original_query}

**Wikipedia Research Results:**
{wikipedia_content}

**Conversation Context:** 
{conversation_memory}

Please provide a comprehensive answer that addresses the user's question fully."""
        
        try:
            console.print("[cyan]Synthesizing final answer with Gemini...[/cyan]")
            
            final_response = await self.llm_provider.generate(
                model_name="gemini/gemini-2.5-flash",
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                temperature=0.7,
                max_output_tokens=2000
            )
            
            console.print("[bold green]✅ Final answer synthesized successfully[/bold green]")
            return final_response
            
        except Exception as e:
            console.print(f"[red]Failed to synthesize final answer: {e}[/red]")
            # Fallback: return Wikipedia summary
            return f"I found some information about your query:\n\n{wikipedia_content}\n\nPlease let me know if you'd like me to elaborate on any specific aspect."

async def run_enhanced_wikipedia_tool(llm_provider, query: str, conversation_memory: str = "") -> str:
    """
    Main function to run the enhanced Wikipedia integration tool.
    """
    console.rule("[bold magenta]Enhanced Wikipedia Research[/bold magenta]")
    
    integrator = EnhancedWikipediaIntegrator(llm_provider)
    
    try:
        # Step 1: Extract keywords
        keywords = await integrator.rephrase_to_keywords(query)
        
        if not keywords:
            console.print("[yellow]No keywords extracted, using original query[/yellow]")
            keywords = [query]
        
        # Step 2: Search Wikipedia in parallel
        wikipedia_urls = await integrator.search_wikipedia_parallel(keywords, max_results_per_keyword=3)
        
        if not wikipedia_urls:
            console.print("[yellow]No Wikipedia URLs found, falling back to Gemini knowledge only[/yellow]")
            # Fallback to pure Gemini response
            system_prompt = "You are a helpful AI assistant. Provide a comprehensive answer using your knowledge."
            response = await llm_provider.generate(
                model_name="gemini/gemini-2.5-flash",
                system_prompt=system_prompt,
                user_prompt=query,
                temperature=0.7
            )
            return response
        
        # Step 3: Extract content in parallel
        wikipedia_contents = await integrator.extract_content_parallel(wikipedia_urls, max_concurrent=5)
        
        # Step 4: Summarize Wikipedia content
        wikipedia_summary = integrator._summarize_wikipedia_content(wikipedia_contents)
        
        # Step 5: Synthesize final answer
        final_answer = await integrator.synthesize_final_answer(
            original_query=query,
            wikipedia_content=wikipedia_summary,
            conversation_memory=conversation_memory
        )
        
        return final_answer
        
    except Exception as e:
        console.print(f"[bold red]Enhanced Wikipedia tool failed: {e}[/bold red]")
        # Fallback to basic Gemini response
        try:
            system_prompt = "You are a helpful AI assistant. Provide a comprehensive answer using your knowledge."
            response = await llm_provider.generate(
                model_name="gemini/gemini-2.5-flash",
                system_prompt=system_prompt,
                user_prompt=query,
                temperature=0.7
            )
            return response
        except Exception as fallback_error:
            console.print(f"[bold red]Even fallback failed: {fallback_error}[/bold red]")
            return "I apologize, but I'm having technical difficulties processing your request. Please try again later."
