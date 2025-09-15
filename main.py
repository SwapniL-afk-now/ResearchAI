# main.py
"""
Enhanced Research Assistant Router with Wikipedia Integration
Contains all core functionality, services, and processing logic with enhanced Wikipedia support
"""
import os
import logging
import asyncio
import hashlib
import time
import re
import shutil
import glob
from typing import List, Union, Optional, Dict, Any, Tuple
from collections import Counter
from pathlib import Path
from dotenv import load_dotenv

# --- UI / Logging ---
from rich.console import Console
from rich.panel import Panel

# --- Import all necessary components ---
from src.utils.services import LLMProvider, KnowledgeBaseRetriever, VectorStoreManager
from src.utils.utils import convert_pdf_bytes_to_markdown, validate_markdown_content
from src.utils.memory_manager import MemoryManager
from src.intelligent_database.intelligent_ingestion_pipeline import (
    AdvancedSectionClassifier, DocumentProcessor, chunk_text
)
from src.router.enhanced_intent_detector import IntentDetector

# --- Import ALL tool FUNCTIONS ---
from src.tools.innovate_tool import run_innovate_tool
from src.tools.summarize_tool import run_summarize_tool
from src.tools.multi_summarize_tool import run_multi_summarize_tool
from src.tools.multi_innovate_tool import run_multi_innovate_tool
from src.tools.compare_tool import run_compare_tool
from src.tools.understand_tool import run_understand_tool
from src.tools.extract_tool import run_extract_tool
from src.tools.code_tool import run_code_tool
from src.tools.prove_tool import run_prove_tool
from src.tools.google_search_tool import run_web_search_tool as run_google_search_tool
from src.tools.deep_research_tool import run_deep_research

# --- Import Enhanced Wikipedia Integration ---
from src.url_extractor.wikipedia import WikipediaSearcher, fetch_and_convert_to_markdown

# --- Configuration & Shared Instances ---
load_dotenv()
console = Console()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    filename='router_app.log',
    filemode='w'
)

# Track deep research tasks (global state)
deep_research_tasks = {}

class IntelligentWikipediaIntegrator:
    """
    Enhanced Wikipedia integration with intelligent agricultural content filtering.
    Processes content based on agricultural query relevance before synthesis with Gemini.
    """
    
    # Agricultural and research-focused section priorities
    AGRICULTURAL_SECTION_PRIORITIES = {
        # Highest priority - Agricultural essentials
        'cultivation': 4.0, 'farming': 4.0, 'agriculture': 4.0, 'growing': 4.0,
        'production': 3.8, 'yield': 3.8, 'harvest': 3.8, 'breeding': 3.8,
        'varieties': 3.5, 'cultivars': 3.5, 'strains': 3.5, 'types': 3.5,
        
        # High priority - Research and development
        'research': 3.2, 'development': 3.2, 'improvement': 3.2, 'breeding program': 3.2,
        'characteristics': 3.0, 'properties': 3.0, 'traits': 3.0, 'features': 3.0,
        'genetics': 2.8, 'genetic': 2.8, 'biotechnology': 2.8, 'molecular': 2.8,
        
        # Medium-high priority - Core information
        'description': 2.8, 'overview': 2.8, 'introduction': 2.8, 'definition': 2.8,
        'origin': 2.5, 'history': 2.5, 'background': 2.5, 'development': 2.5,
        
        # Medium priority - Applications and usage
        'uses': 2.3, 'applications': 2.3, 'utilization': 2.3, 'consumption': 2.3,
        'nutrition': 2.2, 'nutritional': 2.2, 'quality': 2.2, 'composition': 2.2,
        'processing': 2.0, 'storage': 2.0, 'preservation': 2.0, 'handling': 2.0,
        
        # Lower priority - Environmental and economic
        'climate': 1.8, 'environment': 1.8, 'sustainability': 1.8, 'adaptation': 1.8,
        'economics': 1.5, 'market': 1.5, 'trade': 1.5, 'commercial': 1.5,
        'impact': 1.3, 'significance': 1.3, 'importance': 1.3,
        
        # Lowest priority - Meta information
        'references': 0.5, 'external links': 0.5, 'see also': 0.5, 'notes': 0.5,
        'further reading': 0.3, 'bibliography': 0.3, 'navigation': 0.2
    }
    
    # Agricultural-focused factual indicators
    AGRICULTURAL_INDICATORS = [
        # Measurements and quantities
        r'\d+(?:\.\d+)?\s*(?:tons?|tonnes?|kg|grams?|lbs?|pounds?)\s*(?:per|/)\s*(?:hectare|acre|ha)',  # Yield
        r'\d+(?:\.\d+)?\s*(?:cm|meters?|m|feet|ft|inches?)\s*(?:tall|high|height|length)',  # Plant dimensions
        r'\d+(?:\.\d+)?\s*(?:days?|weeks?|months?)\s*(?:maturity|harvest|flowering|germination)',  # Growth periods
        r'\d+(?:\.\d+)?\s*(?:°C|°F|degrees?)\s*(?:temperature|temp)',  # Temperature requirements
        r'\d+(?:\.\d+)?\s*(?:mm|cm|inches?)\s*(?:rainfall|precipitation|water)',  # Water requirements
        r'\d+(?:\.\d+)?\s*(?:%|percent)\s*(?:protein|starch|moisture|fiber)',  # Nutritional content
        
        # Agricultural terminology
        r'(?:scientific|common|botanical)\s+name',
        r'genus|species|family|order|cultivar|variety|strain',
        r'originated?|developed|bred|created|introduced|released',
        r'resistant\s+to|tolerance|tolerant|immunity|immune',
        r'disease|pest|insect|pathogen|fungus|virus|bacteria',
        r'soil\s+(?:type|condition|requirement|fertility|pH)',
        r'irrigation|fertilizer|pesticide|herbicide|fungicide',
        
        # Research institutions and programs
        r'(?:IRRI|BRRI|CIMMYT|research\s+institute|agricultural\s+research)',
        r'breeding\s+program|variety\s+development|crop\s+improvement',
        r'field\s+trials?|experimental|study|studies|research',
    ]
    
    # Agricultural stop words (more specific)
    AGRICULTURAL_STOP_WORDS = {
        'a', 'an', 'and', 'are', 'as', 'at', 'be', 'by', 'for', 'from', 'has', 'he', 'in', 
        'is', 'it', 'its', 'of', 'on', 'that', 'the', 'to', 'was', 'were', 'will', 'with',
        'how', 'what', 'when', 'where', 'why', 'who', 'which', 'this', 'these', 'those',
        'tell', 'me', 'about', 'explain', 'describe', 'give', 'show', 'find', 'get', 'can',
        'also', 'other', 'more', 'most', 'many', 'some', 'such', 'very', 'much', 'well',
        'first', 'may', 'used', 'use', 'using', 'made', 'make', 'way', 'ways', 'often'
    }

    def __init__(self, llm_provider):
        self.llm_provider = llm_provider
        self.wikipedia_searcher = WikipediaSearcher()
        console.print("[green]Intelligent Agricultural Wikipedia Integrator initialized[/green]")

    def extract_agricultural_keywords(self, query: str) -> List[Tuple[str, float]]:
        """Extract and score agricultural keywords from query."""
        # Convert to lowercase and split into words
        words = re.findall(r'\b[a-zA-Z]+\b', query.lower())
        
        # Remove stop words and short words
        keywords = [word for word in words 
                   if word not in self.AGRICULTURAL_STOP_WORDS and len(word) > 2]
        
        # Score keywords based on agricultural relevance
        scored_keywords = []
        agricultural_terms = {
            'rice', 'wheat', 'corn', 'maize', 'crop', 'variety', 'cultivar', 'breeding', 
            'yield', 'production', 'agriculture', 'farming', 'cultivation', 'harvest',
            'plant', 'seed', 'grain', 'research', 'development', 'improvement', 'genetics',
            'disease', 'resistance', 'tolerance', 'quality', 'nutrition', 'protein'
        }
        
        for keyword in keywords:
            # Base score
            score = 1.0
            
            # Boost agricultural terms
            if keyword in agricultural_terms:
                score += 2.0
            
            # Boost technical terms (often important in agricultural context)
            if keyword.isupper() or any(char.isdigit() for char in keyword):
                score += 1.5
            
            # Boost longer, more specific terms
            if len(keyword) > 6:
                score += 0.5
            
            scored_keywords.append((keyword, score))
        
        # Sort by score and return top keywords
        scored_keywords.sort(key=lambda x: x[1], reverse=True)
        return scored_keywords[:5]

    def score_sentence_relevance(self, sentence: str, query_keywords: List[Tuple[str, float]]) -> float:
        """Score a sentence based on its relevance to the agricultural query."""
        if not sentence or len(sentence.strip()) < 20:
            return 0.0
        
        sentence_lower = sentence.lower()
        score = 0.0
        
        # Keyword matching score
        for keyword, weight in query_keywords:
            if keyword in sentence_lower:
                # Exact match bonus
                if f' {keyword} ' in f' {sentence_lower} ':
                    score += weight * 2.0
                else:
                    score += weight
        
        # Agricultural factual indicators bonus
        for pattern in self.AGRICULTURAL_INDICATORS:
            if re.search(pattern, sentence_lower):
                score += 1.5
        
        # Position bonus (earlier sentences often more important)
        # This will be applied later when we know sentence position
        
        # Length penalty for very long sentences (often less focused)
        if len(sentence) > 300:
            score *= 0.8
        
        # Scientific/technical language bonus
        technical_terms = ['study', 'research', 'analysis', 'data', 'results', 'findings', 
                          'experiment', 'trial', 'evaluation', 'assessment', 'investigation']
        for term in technical_terms:
            if term in sentence_lower:
                score += 0.3
                break
        
        return score

    def extract_section_content(self, content: str, section_name: str) -> List[str]:
        """Extract sentences from a specific section."""
        content_lower = content.lower()
        section_lower = section_name.lower()
        
        # Find section start
        section_patterns = [
            rf'^#{1,6}\s*{re.escape(section_lower)}',
            rf'^#{1,6}\s*{re.escape(section_lower)}s?',  # Handle plural
            rf'\n#{1,6}\s*{re.escape(section_lower)}',
            rf'\n#{1,6}\s*{re.escape(section_lower)}s?',
        ]
        
        section_start = -1
        for pattern in section_patterns:
            match = re.search(pattern, content_lower, re.MULTILINE | re.IGNORECASE)
            if match:
                section_start = match.start()
                break
        
        if section_start == -1:
            return []
        
        # Find next section (section end)
        next_section_match = re.search(r'\n#{1,6}\s*[^\n]+', content[section_start + 1:], re.MULTILINE)
        section_end = section_start + next_section_match.start() + 1 if next_section_match else len(content)
        
        # Extract section content
        section_content = content[section_start:section_end]
        
        # Split into sentences
        sentences = re.split(r'[.!?]+\s+', section_content)
        return [s.strip() for s in sentences if len(s.strip()) > 20]

    def intelligently_extract_content(self, wikipedia_contents: List[Dict[str, Any]], 
                                    query: str, max_tokens: int = 1200) -> str:
        """Intelligently extract relevant agricultural content from Wikipedia articles."""
        if not wikipedia_contents:
            return "No Wikipedia content was successfully retrieved."
        
        console.print(f"[cyan]Intelligent extraction: Processing {len(wikipedia_contents)} articles[/cyan]")
        
        # Extract query keywords
        query_keywords = self.extract_agricultural_keywords(query)
        console.print(f"[yellow]Query keywords:[/yellow] {[kw[0] for kw in query_keywords]}")
        
        extracted_content = []
        current_tokens = 0
        token_estimate_per_char = 1/4  # Rough estimate: 4 characters per token
        
        for article_idx, content_data in enumerate(wikipedia_contents):
            title = content_data["title"]
            full_text = content_data["content"]
            url = content_data["url"]
            
            console.print(f"[green]Processing article {article_idx + 1}:[/green] {title}")
            
            # Split content into lines for section detection
            lines = full_text.split('\n')
            current_section = "introduction"
            section_content = []
            scored_sentences = []
            
            for line_idx, line in enumerate(lines):
                line = line.strip()
                if not line:
                    continue
                
                # Check if line is a section header
                section_match = re.match(r'^#{1,6}\s*(.+)', line)
                if section_match:
                    # Process previous section
                    if section_content:
                        section_text = ' '.join(section_content)
                        sentences = re.split(r'[.!?]+\s+', section_text)
                        
                        # Score sentences in this section
                        section_priority = self.get_section_priority(current_section)
                        for sent_idx, sentence in enumerate(sentences):
                            if len(sentence.strip()) > 20:
                                base_score = self.score_sentence_relevance(sentence, query_keywords)
                                # Apply section priority
                                section_score = base_score * section_priority
                                # Apply position bonus (earlier = better)
                                position_bonus = max(0, 1.0 - (sent_idx * 0.1))
                                final_score = section_score * (1.0 + position_bonus)
                                
                                scored_sentences.append({
                                    'sentence': sentence.strip(),
                                    'score': final_score,
                                    'section': current_section,
                                    'article_title': title,
                                    'url': url
                                })
                    
                    # Start new section
                    current_section = section_match.group(1).lower().strip()
                    section_content = []
                else:
                    # Add to current section content
                    section_content.append(line)
            
            # Process final section
            if section_content:
                section_text = ' '.join(section_content)
                sentences = re.split(r'[.!?]+\s+', section_text)
                section_priority = self.get_section_priority(current_section)
                
                for sent_idx, sentence in enumerate(sentences):
                    if len(sentence.strip()) > 20:
                        base_score = self.score_sentence_relevance(sentence, query_keywords)
                        section_score = base_score * section_priority
                        position_bonus = max(0, 1.0 - (sent_idx * 0.1))
                        final_score = section_score * (1.0 + position_bonus)
                        
                        scored_sentences.append({
                            'sentence': sentence.strip(),
                            'score': final_score,
                            'section': current_section,
                            'article_title': title,
                            'url': url
                        })
            
            # Sort sentences by relevance score
            scored_sentences.sort(key=lambda x: x['score'], reverse=True)
            
            # Add top sentences within token budget
            article_content = [f"**{title}** (Source: {url})"]
            
            for sent_data in scored_sentences:
                sentence = sent_data['sentence']
                estimated_tokens = len(sentence) * token_estimate_per_char
                
                if current_tokens + estimated_tokens > max_tokens:
                    console.print(f"[yellow]Token limit reached, stopping extraction[/yellow]")
                    break
                
                article_content.append(sentence)
                current_tokens += estimated_tokens
                
                # Limit sentences per article to avoid dominance
                if len(article_content) > 6:  # Title + 5 sentences max per article
                    break
            
            if len(article_content) > 1:  # Has title + at least one sentence
                extracted_content.append('\n'.join(article_content))
            
            # Stop if we've reached token limit
            if current_tokens >= max_tokens:
                break
        
        final_content = '\n\n'.join(extracted_content)
        console.print(f"[bold green]Intelligent extraction complete:[/bold green] {current_tokens:.0f} estimated tokens")
        
        return final_content if final_content.strip() else "No sufficiently relevant agricultural content found."

    def get_section_priority(self, section_name: str) -> float:
        """Get priority score for a section based on agricultural relevance."""
        section_lower = section_name.lower()
        
        # Direct match
        if section_lower in self.AGRICULTURAL_SECTION_PRIORITIES:
            return self.AGRICULTURAL_SECTION_PRIORITIES[section_lower]
        
        # Partial matching for compound section names
        max_priority = 0.5  # Default low priority
        for priority_section, score in self.AGRICULTURAL_SECTION_PRIORITIES.items():
            if priority_section in section_lower or section_lower in priority_section:
                max_priority = max(max_priority, score * 0.8)  # Slightly lower for partial match
        
        return max_priority

    async def rephrase_to_agricultural_keywords(self, query: str) -> List[str]:
        """
        Extract agricultural keywords optimized for Wikipedia search using an LLM.
        """
        console.print("[cyan]Generating agricultural search keywords with Gemini...[/cyan]")
        
        system_prompt = """You are an expert agricultural search query creator. Your task is to convert a user's agricultural question into 2-3 highly specific, multi-word search phrases suitable for a Wikipedia search.

**CRUCIAL RULES:**

1.  **PHRASE LENGTH:** Each search phrase **MUST be 3-4 words long** to capture sufficient context. This is the most important rule.
2.  **NO SINGLE WORDS:** **Absolutely DO NOT** generate single-word keywords. Always combine terms with context from the query. For example, instead of just "BRRI", generate "Bangladesh Rice Research Institute" or "BRRI rice development".
3.  **CONTENT FOCUS:** Phrases must center on the core concepts: specific crop names, scientific processes, research programs, or agricultural techniques mentioned in the query.
4.  **OUTPUT FORMAT:** Return **ONLY** the phrases, separated by commas. No explanations, no labels like "Keywords:", no numbering.
5.  **AGRICULTURAL RELEVANCE:** Ensure phrases are relevant to agricultural science, crop breeding, farming practices, or plant genetics.
---

**EXAMPLES:**

**Query:** "Tell me about BRRI-28 rice crop variety development"
**Search Phrases:** BRRI-28 rice variety, rice crop development, Bangladesh Rice Research Institute

**Query:** "What are the characteristics of high-yielding wheat cultivars?"
**Search Phrases:** high-yielding wheat cultivars, genetic traits of wheat, modern wheat breeding programs

**Query:** "How does drought tolerance work in modern corn breeds?"
**Search Phrases:** drought tolerance in corn, genetic mechanism of maize, modern corn breeding techniques

---

**WHAT TO AVOID (Example for the first query):**

**AVOID:** `rice, development, BRRI, crop` <-- These are single words and are forbidden.
"""

        try:
            response = await self.llm_provider.generate(
                model_name="gemini/gemini-2.5-flash",
                system_prompt=system_prompt,
                user_prompt=f"Query: {query}",
                temperature=0.3, # Lower temperature for more deterministic keywords
                max_output_tokens=10000
            )
            
            keywords_text = response.strip()
            keywords = [kw.strip() for kw in keywords_text.split(',') if kw.strip()]
            
            if not keywords:
                # If LLM returns nothing, fall back to simple extraction
                console.print("[yellow]LLM returned no keywords. Falling back to simple extraction.[/yellow]")
                extracted_keywords = self.extract_agricultural_keywords(query)
                fallback_keywords = [kw for kw, _ in extracted_keywords[:3]]
                return fallback_keywords if fallback_keywords else [query]

            console.print(f"[green]LLM-generated keywords:[/green] {', '.join(keywords)}")
            return keywords[:4] # Limit to 4 keywords
            
        except Exception as e:
            console.print(f"[red]LLM keyword extraction failed: {e}. Falling back to simple extraction.[/red]")
            # Use the local, rule-based method as a fallback in case of API failure.
            extracted_keywords = self.extract_agricultural_keywords(query)
            keywords = [kw for kw, _ in extracted_keywords[:3]]
            console.print(f"[yellow]Fallback keywords:[/yellow] {', '.join(keywords)}")
            return keywords if keywords else [query] # Ensure we always return something

    async def search_wikipedia_parallel(self, keywords: List[str], max_results_per_keyword: int = 2) -> List[str]:
        """Search Wikipedia in parallel for agricultural keywords."""
        console.print(f"[cyan]Agricultural Wikipedia search: {len(keywords)} keywords in parallel...[/cyan]")
        
        search_tasks = []
        for keyword in keywords:
            task = self.wikipedia_searcher.search(keyword, max_results=max_results_per_keyword)
            search_tasks.append(task)
        
        all_results = await asyncio.gather(*search_tasks, return_exceptions=True)
        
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

    async def extract_content_parallel(self, urls: List[str], max_concurrent: int = 4) -> List[Dict[str, Any]]:
        """Extract content from Wikipedia URLs with agricultural focus."""
        console.print(f"[cyan]Extracting agricultural content from {len(urls)} URLs...[/cyan]")
        
        semaphore = asyncio.Semaphore(max_concurrent)
        
        async def extract_single_url(url: str) -> Optional[Dict[str, Any]]:
            async with semaphore:
                try:
                    loop = asyncio.get_running_loop()
                    markdown_content = await loop.run_in_executor(
                        None, fetch_and_convert_to_markdown, url
                    )
                    
                    if markdown_content and not markdown_content.startswith("Error:"):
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
        
        extraction_tasks = [extract_single_url(url) for url in urls]
        results = await asyncio.gather(*extraction_tasks)
        
        valid_contents = [result for result in results if result is not None]
        
        console.print(f"[bold green]Successfully extracted content from {len(valid_contents)}/{len(urls)} URLs[/bold green]")
        
        # Sort by word count (longer articles first, likely more comprehensive)
        valid_contents.sort(key=lambda x: x["word_count"], reverse=True)
        
        return valid_contents[:5]  # Limit to top 5 articles

    def _extract_title_from_content(self, content: str) -> Optional[str]:
        """Extract title from markdown content."""
        lines = content.split('\n')
        for line in lines[:10]:
            if line.startswith('# '):
                return line[2:].strip()
        return None

    async def synthesize_agricultural_answer(self, original_query: str, extracted_content: str, 
                                           conversation_memory: str = "") -> str:
        """Synthesize final answer using extracted agricultural content and Gemini's knowledge."""
        system_prompt = """You are an expert agricultural research assistant with deep knowledge of crops, farming, and agricultural science.

Instructions:
1. Use the provided Wikipedia information AND your agricultural expertise
2. Focus on practical, scientific, and research-based information
3. Highlight key agricultural facts: yields, characteristics, cultivation practices, research findings
4. Mention specific institutions (BRRI, IRRI, etc.) and research programs when relevant
5. Include technical details about crop varieties, breeding, genetics when applicable
6. Make the response informative for agricultural researchers and farmers
7. Cite Wikipedia sources when using specific facts from the provided content
8. Fill knowledge gaps with your agricultural expertise

Format your response to be comprehensive yet accessible to agricultural professionals."""

        user_prompt = f"""Please provide a comprehensive agricultural analysis for this question:

**Question:** {original_query}

**Agricultural Research Content from Wikipedia:**
{extracted_content}

**Conversation Context:** 
{conversation_memory}

Provide a detailed, research-focused response that combines the Wikipedia information with your agricultural expertise."""
        
        try:
            console.print("[cyan]Synthesizing agricultural answer with Gemini...[/cyan]")
            
            final_response = await self.llm_provider.generate(
                model_name="gemini/gemini-2.5-flash",
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                temperature=0.6,
                max_output_tokens=15000
            )
            
            console.print("[bold green]Agricultural synthesis completed[/bold green]")
            return final_response
            
        except Exception as e:
            console.print(f"[red]Failed to synthesize agricultural answer: {e}[/red]")
            return f"I found some agricultural information about your query:\n\n{extracted_content}\n\nPlease let me know if you'd like me to elaborate on any specific agricultural aspect."

# Update the run_enhanced_wikipedia_tool function to use the new intelligent extractor
async def run_enhanced_wikipedia_tool(llm_provider, query: str, conversation_memory: str = "") -> str:
    """Main function to run the intelligent agricultural Wikipedia integration."""
    console.rule("[bold magenta]Intelligent Agricultural Wikipedia Research[/bold magenta]")
    
    integrator = IntelligentWikipediaIntegrator(llm_provider)
    
    try:
        # Step 1: Extract agricultural keywords
        keywords = await integrator.rephrase_to_agricultural_keywords(query)
        
        if not keywords:
            console.print("[yellow]No agricultural keywords extracted, using original query[/yellow]")
            keywords = [query]
        
        # Step 2: Search Wikipedia in parallel (reduced number of results)
        wikipedia_urls = await integrator.search_wikipedia_parallel(keywords, max_results_per_keyword=2)
        
        if not wikipedia_urls:
            console.print("[yellow]No Wikipedia URLs found, falling back to Gemini agricultural knowledge[/yellow]")
            system_prompt = "You are an expert agricultural researcher. Provide comprehensive information using your agricultural knowledge."
            response = await llm_provider.generate(
                model_name="gemini/gemini-2.5-flash",
                system_prompt=system_prompt,
                user_prompt=query,
                temperature=0.7
            )
            return response
        
        # Step 3: Extract content in parallel (reduced concurrency)
        wikipedia_contents = await integrator.extract_content_parallel(wikipedia_urls, max_concurrent=3)
        
        # Step 4: INTELLIGENT EXTRACTION - This is the key improvement
        extracted_content = integrator.intelligently_extract_content(wikipedia_contents, query, max_tokens=1200)
        
        # Step 5: Synthesize final agricultural answer
        final_answer = await integrator.synthesize_agricultural_answer(
            original_query=query,
            extracted_content=extracted_content,
            conversation_memory=conversation_memory
        )
        
        return final_answer
        
    except Exception as e:
        console.print(f"[bold red]Intelligent agricultural Wikipedia tool failed: {e}[/bold red]")
        try:
            system_prompt = "You are an expert agricultural researcher. Provide comprehensive agricultural information using your knowledge."
            response = await llm_provider.generate(
                model_name="gemini/gemini-2.5-flash",
                system_prompt=system_prompt,
                user_prompt=query,
                temperature=0.7
            )
            return response
        except Exception as fallback_error:
            console.print(f"[bold red]Even agricultural fallback failed: {fallback_error}[/bold red]")
            return "I apologize, but I'm having technical difficulties processing your agricultural query. Please try again later."
        


# Initialize services
def initialize_services():
    """Initialize all required services and return them."""
    try:
        llm_provider = LLMProvider()
        kb_retriever = KnowledgeBaseRetriever()
        vector_store_manager = VectorStoreManager()
        document_processor = DocumentProcessor()
        section_classifier = AdvancedSectionClassifier()
        intent_detector = IntentDetector()
        memory_manager = MemoryManager()
        
        console.print("[bold green]All services initialized successfully[/bold green]")
        
        return {
            'llm_provider': llm_provider,
            'kb_retriever': kb_retriever,
            'vector_store_manager': vector_store_manager,
            'document_processor': document_processor,
            'section_classifier': section_classifier,
            'intent_detector': intent_detector,
            'memory_manager': memory_manager
        }
    except Exception as e:
        console.print(f"[bold red]FATAL: Could not initialize services: {e}[/bold red]")
        raise

# Map intents to tools
TOOL_MAP_SIMPLE_CONTEXT = {
    "innovate": run_innovate_tool,
    "debate": run_innovate_tool,
    "summarize": run_summarize_tool,
    "understand": run_understand_tool,
    "extract": run_extract_tool,
    "code": run_code_tool,
    "prove": run_prove_tool,
}

# --- Helper Functions ---
def smooth_labels(labels: List[str], confidences: List[float], 
                 min_conf_edge: float = 0.6, max_conf_mid: float = 0.5) -> List[str]:
    """Smooth semantic labels to reduce noise in classification."""
    if len(labels) < 3:
        return labels
    
    smoothed = labels[:]
    for i in range(1, len(labels) - 1):
        left, mid, right = labels[i-1], labels[i], labels[i+1]
        if (left == right != mid and 
            max(confidences[i-1], confidences[i+1]) >= min_conf_edge and 
            confidences[i] <= max_conf_mid):
            smoothed[i] = left
    
    return smoothed

async def generate_standalone_search_query(query: str, long_term_mem: str, short_term_mem: str, llm_provider) -> str:
    """Generate a standalone search query from conversational context."""
    if not long_term_mem and not short_term_mem:
        return query
    
    memory_context = ""
    if long_term_mem:
        memory_context += f"Relevant Long-Term Memories:\n{long_term_mem}\n\n"
    if short_term_mem:
        memory_context += f"Recent Conversation History:\n{short_term_mem}\n\n"
    
    system_prompt = """Based on the conversation history, rewrite the query to be standalone.
    If the query is already self-contained, return it as-is.
    If it uses pronouns or references context, include necessary context.
    Return ONLY the rewritten query, nothing else."""
    
    user_prompt = f"""Conversation History:
    {memory_context}
    
    Final Query: "{query}"
    """
    
    try:
        console.print("Generating standalone search query...")
        standalone_query = await llm_provider.generate(
            model_name="gemini/gemini-2.5-flash",
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=0.2,
            max_output_tokens=1500
        )
        final_query = standalone_query.strip().replace('"', '')
        console.print(f"Query: '[yellow]{query}[/yellow]' -> '[cyan]{final_query}[/cyan]'")
        return final_query
    except Exception as e:
        console.print(f"[red]Failed to generate standalone query: {e}[/red]")
        return query

async def get_web_grounding_context(query: str, long_term_mem: str, short_term_mem: str, llm_provider) -> str:
    """Get web search context for grounding document analysis."""
    console.print("Web grounding enabled. Performing live web search...")
    try:
        standalone_query = await generate_standalone_search_query(query, long_term_mem, short_term_mem, llm_provider)
        search_result = await run_google_search_tool(query=standalone_query)
        
        if search_result and search_result.get("summary"):
            summary = search_result["summary"]
            sources = "\n".join([f"- {s}" for s in search_result.get("sources", [])])
            context_str = (
                "[START OF LIVE WEB SEARCH RESULTS]\n"
                "This information is from a real-time web search.\n\n"
                f"**Web Summary:**\n{summary}\n\n"
                f"**Sources Found:**\n{sources}\n"
                "[END OF LIVE WEB SEARCH RESULTS]\n\n---\n\n"
            )
            console.print(Panel(context_str, title="Web Grounding Context", border_style="green"))
            return context_str
    except Exception as e:
        console.print(f"[red]Web grounding search failed: {e}[/red]")
    return ""

async def run_deep_research_background(task_id: str, query: str, conversation_id: str, memory_manager):
    """Run deep research in the background."""
    try:
        deep_research_tasks[task_id] = {
            "task_id": task_id,
            "status": "running",
            "progress": 0.1,
            "estimated_time_remaining": 300,
            "result": None
        }
        
        output_dir = f"deep_research_output/{task_id}"
        os.makedirs(output_dir, exist_ok=True)
        
        review_path = await run_deep_research(
            query=query,
            output_dir=output_dir,
            max_results=1
        )
        
        deep_research_tasks[task_id].update({
            "status": "completed",
            "progress": 1.0,
            "estimated_time_remaining": 0
        })
        
        if review_path and os.path.exists(review_path):
            with open(review_path, 'r', encoding='utf-8') as f:
                review_content = f.read()
            deep_research_tasks[task_id]["result"] = review_content
            await memory_manager.add_message(conversation_id, "user", f"Deep research: {query}")
            await memory_manager.add_message(conversation_id, "ai", review_content)
        else:
            result_message = "Deep research completed but no review paper was generated."
            deep_research_tasks[task_id]["result"] = result_message
            
    except Exception as e:
        error_msg = f"Deep research failed: {str(e)}"
        console.print(f"[red]{error_msg}[/red]")
        deep_research_tasks[task_id].update({
            "status": "failed",
            "progress": 1.0,
            "estimated_time_remaining": 0,
            "result": error_msg
        })

# --- Core Business Logic Functions ---

async def process_pdf_ingestion(pdf_bytes: bytes, filename: str, services: dict) -> dict:
    """Process PDF ingestion with full pipeline."""
    console.rule("[bold magenta]Processing PDF Ingestion[/bold magenta]")
    
    vector_store_manager = services['vector_store_manager']
    document_processor = services['document_processor']
    section_classifier = services['section_classifier']
    
    console.print(f"Processing file: [cyan]{filename}[/cyan] ({len(pdf_bytes) / 1024:.1f} KB)")
    
    pdf_hash = hashlib.sha256(pdf_bytes).hexdigest()
    console.print(f"Document hash: [cyan]{pdf_hash[:16]}...[/cyan]")
    
    if vector_store_manager.check_if_hash_exists(pdf_hash):
        console.print(f"[yellow]Document already exists in knowledge base[/yellow]")
        return {
            "status": "duplicate",
            "message": "This document is already in the knowledge base.",
            "pdf_hash": pdf_hash
        }
    
    console.print("Converting PDF to markdown...")
    markdown_content = convert_pdf_bytes_to_markdown(pdf_bytes, filename)
    
    if not markdown_content or len(markdown_content.strip()) < 100:
        raise ValueError("Failed to extract meaningful text from PDF.")
    
    is_valid, issues = validate_markdown_content(markdown_content)
    if not is_valid and len(issues) > 2:
        raise ValueError(f"PDF content quality issues: {'; '.join(issues[:3])}")
    
    paper_title = os.path.splitext(filename)[0].replace('_', ' ').replace('-', ' ')
    title_match = re.search(r'^#\s+(.+)$', markdown_content, re.MULTILINE)
    if title_match:
        paper_title = title_match.group(1).strip()
        console.print(f"Extracted title: [green]{paper_title}[/green]")
    
    console.print("Preprocessing and chunking document text...")
    processed_text = document_processor.preprocess_text(markdown_content)
    chunks = chunk_text(processed_text, chunk_size=400, overlap=50)
    
    if not chunks:
        raise ValueError("Document is too small or contains no processable text.")
    
    console.print(f"[green]Created {len(chunks)} chunks. Classifying semantically...[/green]")
    labels, confidences = [], []
    
    for i, chunk in enumerate(chunks):
        position_ratio = i / max(len(chunks) - 1, 1)
        prev_label = labels[-1] if labels else None
        label, confidence = section_classifier.classify_single(
            title=f"Chunk {i+1}", content=chunk, hint=None, position_ratio=position_ratio, prev_label=prev_label
        )
        labels.append(label)
        confidences.append(float(confidence))
    
    smoothed_labels = smooth_labels(labels, confidences)
    label_distribution = Counter(smoothed_labels)
    console.print(f"Label distribution: {dict(label_distribution)}")
    
    console.print("Ingesting chunks into vector database...")
    ingestion_tasks = []
    for i, (chunk, label, conf) in enumerate(zip(chunks, smoothed_labels, confidences)):
        metadata = {
            "paper_title": paper_title, "source_file_path": filename, "semantic_label": label,
            "original_header": "Chunk-based", "pdf_hash": pdf_hash, "confidence": float(conf),
            "chunk_index": i, "total_chunks": len(chunks)
        }
        task = vector_store_manager.add(content_chunk=chunk, metadata=metadata, chunk_index=i)
        ingestion_tasks.append(task)
    
    await asyncio.gather(*ingestion_tasks)
    
    console.print(f"[bold green]SUCCESS:[/bold green] Ingested '{filename}' ({len(chunks)} chunks)")
    
    return {
        "status": "success",
        "message": f"Successfully ingested document '{filename}'",
        "pdf_hash": pdf_hash,
        "paper_title": paper_title,
        "chunks_created": len(chunks),
        "label_distribution": dict(label_distribution)
    }

async def process_chat_request(chat_data: dict, services: dict) -> dict:
    """
    Enhanced chat request processing with Wikipedia integration for normal conversations.
    FIXED: Ensures web search flag controls behavior, not intent detection.
    """
    console.rule(f"[bold magenta]Enhanced Chat Processing[/bold magenta]")
    
    llm_provider = services['llm_provider']
    kb_retriever = services['kb_retriever']
    intent_detector = services['intent_detector']
    memory_manager = services['memory_manager']
    
    query = chat_data['query']
    pdf_hash = chat_data.get('pdf_hash')
    conversation_id = chat_data['conversation_id']
    web_search = chat_data.get('web_search', False)
    deep_research = chat_data.get('deep_research', False)
    
    console.print(f"Query: [cyan]{query}[/cyan]")
    console.print(f"PDF Selected: [cyan]{bool(pdf_hash)}[/cyan]")
    console.print(f"Web Search Flag: [cyan]{web_search}[/cyan]")
    console.print(f"Deep Research Flag: [cyan]{deep_research}[/cyan]")
    
    # Handle deep research (highest priority)
    if deep_research:
        console.print("[bold yellow]Deep research requested[/bold yellow]")
        task_id = f"dr_{conversation_id}_{int(time.time())}"
        return {
            "type": "deep_research",
            "task_id": task_id,
            "response": "Deep research initiated. This comprehensive analysis may take several minutes...",
            "intent": "deep_research"
        }
    
    # Enhanced intent detection with PDF context awareness
    has_pdf_context = bool(pdf_hash)
    intent_result = await intent_detector.detect_intent(query, has_pdf_context=has_pdf_context)
    intent = intent_result.get("intent", "normal")
    console.print(f"Detected Intent: [bold yellow]{intent}[/bold yellow] (PDF Context: {has_pdf_context})")
    
    # Get conversation memory
    structured_memory = await memory_manager.get_structured_memory(conversation_id, query)
    long_term_mem = structured_memory.get("long_term", "")
    short_term_mem = structured_memory.get("short_term", "")
    
    # Build conversation context
    conversation_context = ""
    if long_term_mem or short_term_mem:
        context_parts = []
        if long_term_mem:
            context_parts.append(f"Long-term context: {long_term_mem}")
        if short_term_mem:
            context_parts.append(f"Recent conversation: {short_term_mem}")
        conversation_context = "\n".join(context_parts)
    
    # FIXED: Handle NORMAL conversations based on flags, not intent
    if intent == 'normal':
        if web_search:
            # Web search takes precedence when flag is enabled
            console.print("Strategy: [cyan]Live Web Search (Flag Enabled)[/cyan]")
            standalone_query = await generate_standalone_search_query(query, long_term_mem, short_term_mem, llm_provider)
            search_result = await run_google_search_tool(query=standalone_query)
            
            summary = search_result.get('summary', 'No summary could be generated.')
            sources = search_result.get('sources', [])
            full_response = summary + ("\n\n**Sources:**\n" + "\n".join([f"- {s}" for s in sources]) if sources else "")
            
            await memory_manager.add_message(conversation_id, "user", query)
            await memory_manager.add_message(conversation_id, "ai", full_response)
            
            return {"response": full_response, "intent": "normal"}
        else:
            # Default: Enhanced Wikipedia + Gemini Knowledge (NO web search message)
            console.print("Strategy: [cyan]Enhanced Wikipedia + Gemini Knowledge[/cyan]")
            
            try:
                response = await run_enhanced_wikipedia_tool(
                    llm_provider=llm_provider,
                    query=query,
                    conversation_memory=conversation_context
                )
                
                await memory_manager.add_message(conversation_id, "user", query)
                await memory_manager.add_message(conversation_id, "ai", response)
                
                return {"response": response, "intent": "normal"}
                
            except Exception as e:
                console.print(f"[red]Enhanced Wikipedia integration failed: {e}[/red]")
                
                # Fallback to basic Gemini response
                system_prompt = "You are a helpful AI assistant. Please respond to the user's query in a friendly and informative manner."
                user_prompt = f"{conversation_context}\n\nUser Query: {query}" if conversation_context else query
                
                response = await llm_provider.generate(
                    model_name="gemini/gemini-2.5-flash",
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    temperature=0.7
                )
                
                await memory_manager.add_message(conversation_id, "user", query)
                await memory_manager.add_message(conversation_id, "ai", response)
                
                return {"response": response, "intent": "normal"}
    
    # For document-based intents, require PDF context
    if not pdf_hash:
        return {
            "response": f"The intent '{intent}' requires a PDF document to be uploaded and selected. Please upload a PDF first, then ask your question.",
            "intent": intent
        }
    
    if not kb_retriever.is_connected():
        raise ConnectionError("Knowledge Base not connected.")
    
    # Get web grounding if enabled
    web_grounding_context = ""
    if web_search:
        web_grounding_context = await get_web_grounding_context(query, long_term_mem, short_term_mem, llm_provider)
    
    # Build augmented query
    memory_prompt_parts = []
    if long_term_mem or short_term_mem:
        memory_prompt_parts.append("[START OF CONVERSATIONAL MEMORY]")
        if long_term_mem:
            memory_prompt_parts.append(f"**Long-Term Memory:**\n{long_term_mem}")
        if short_term_mem:
            memory_prompt_parts.append(f"**Recent History:**\n{short_term_mem}")
        memory_prompt_parts.append("[END OF CONVERSATIONAL MEMORY]\n")
    augmented_query = "\n".join(memory_prompt_parts) + f"\n**Current Query:** {query}"
    
    # Single document workflow
    if isinstance(pdf_hash, str):
        console.print(f"Request type: [cyan]Single-Document[/cyan]")
        
        retrieval_strategy = "Full Document" if intent in ["summarize"] else "Semantic Search"
        console.print(f"Strategy: [cyan]{retrieval_strategy}[/cyan]")
        
        paper_context = (
            kb_retriever.retrieve_document_by_hash(pdf_hash)
            if retrieval_strategy == "Full Document"
            else kb_retriever.search_within_document(pdf_hash, query)
        )
        
        if not paper_context:
            raise ValueError("Document context could not be retrieved.")
        
        final_context = f"{web_grounding_context}{paper_context}"
        
        # Execute tool based on intent
        if intent in TOOL_MAP_SIMPLE_CONTEXT:
            tool_function = TOOL_MAP_SIMPLE_CONTEXT[intent]
            final_response = await tool_function(
                llm_provider=llm_provider,
                context=final_context,
                query=augmented_query
            )
        else:
            # Default response for other document-based intents
            system_prompt = "You are a helpful research assistant analyzing documents."
            user_prompt = f"**Context:**\n{final_context}\n\n**Query:**\n{augmented_query}"
            
            final_response = await llm_provider.generate(
                model_name="gemini/gemini-2.5-flash",
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                temperature=0.7
            )
        
        await memory_manager.add_message(conversation_id, "user", query)
        await memory_manager.add_message(conversation_id, "ai", final_response)
        
        return {"response": final_response, "intent": intent}
    
    # Multi-document workflow
    elif isinstance(pdf_hash, list):
        console.print(f"Request type: [cyan]Multi-Document[/cyan] ({len(pdf_hash)} docs)")
        
        documents_to_process = []
        doc_info_map = {doc['pdf_hash']: doc for doc in kb_retriever.list_documents()}
        retrieval_strategy = "Full Document" if intent in ["summarize", "innovate", "debate"] else "Semantic Search"
        
        for hash_val in pdf_hash:
            context = (
                kb_retriever.retrieve_document_by_hash(hash_val)
                if retrieval_strategy == "Full Document"
                else kb_retriever.search_within_document(hash_val, query)
            )
            if context:
                documents_to_process.append({
                    "pdf_hash": hash_val,
                    "context": context,
                    "paper_title": doc_info_map.get(hash_val, {}).get("paper_title", "Unknown")
                })
        
        if not documents_to_process:
            raise ValueError("Could not retrieve any document contexts.")
        
        if web_grounding_context:
            documents_to_process[0]['context'] = f"{web_grounding_context}{documents_to_process[0]['context']}"
        
        # Execute multi-document tool
        tool_map_multi = {
            "compare": run_compare_tool,
            "innovate": run_multi_innovate_tool,
            "debate": run_multi_innovate_tool
        }
        
        if intent in tool_map_multi:
            tool_func = tool_map_multi[intent]
            final_result = await tool_func(
                llm_provider=llm_provider,
                documents=documents_to_process,
                query=augmented_query
            )
            
            result_text = str(final_result)
            await memory_manager.add_message(conversation_id, "user", query)
            await memory_manager.add_message(conversation_id, "ai", result_text)
            
            return {"response": result_text, "intent": intent}
        else:
            return {
                "response": f'Intent "{intent}" not supported for multi-document requests.',
                "intent": intent
            }
    
    else:
        raise ValueError("Invalid format for pdf_hash.")

# --- File Management Functions (unchanged) ---

def list_deep_research_files() -> List[dict]:
    """List all deep research tasks and their associated files."""
    console.rule("[bold magenta]Listing Deep Research Files[/bold magenta]")
    
    research_files = []
    
    directories_to_check = [
        ("deep_research_output", "task_specific"),
        ("deepresearch_review_paper", "review_papers"),
        ("database/deep_research", "archived")
    ]
    
    for directory, category in directories_to_check:
        if os.path.exists(directory):
            if category == "task_specific":
                for task_dir in os.listdir(directory):
                    task_path = os.path.join(directory, task_dir)
                    if os.path.isdir(task_path):
                        files = []
                        total_size = 0
                        
                        for file_path in glob.glob(os.path.join(task_path, "**/*"), recursive=True):
                            if os.path.isfile(file_path):
                                stat = os.stat(file_path)
                                size_mb = stat.st_size / (1024 * 1024)
                                total_size += size_mb
                                
                                files.append({
                                    "filename": os.path.basename(file_path),
                                    "filepath": file_path,
                                    "size_mb": round(size_mb, 2),
                                    "created_at": time.ctime(stat.st_ctime),
                                    "file_type": os.path.splitext(file_path)[1] or "unknown"
                                })
                        
                        task_status = deep_research_tasks.get(task_dir, {}).get("status", "unknown")
                        
                        research_files.append({
                            "task_id": task_dir,
                            "status": task_status,
                            "created_at": time.ctime(os.path.getctime(task_path)),
                            "files": files,
                            "total_size_mb": round(total_size, 2)
                        })
            else:
                files = []
                total_size = 0
                
                for file_path in glob.glob(os.path.join(directory, "**/*"), recursive=True):
                    if os.path.isfile(file_path):
                        stat = os.stat(file_path)
                        size_mb = stat.st_size / (1024 * 1024)
                        total_size += size_mb
                        
                        files.append({
                            "filename": os.path.basename(file_path),
                            "filepath": file_path,
                            "size_mb": round(size_mb, 2),
                            "created_at": time.ctime(stat.st_ctime),
                            "file_type": os.path.splitext(file_path)[1] or "unknown"
                        })
                
                if files:
                    research_files.append({
                        "task_id": category,
                        "status": "archived",
                        "created_at": time.ctime(os.path.getctime(directory)),
                        "files": files,
                        "total_size_mb": round(total_size, 2)
                    })
    
    console.print(f"Found {len(research_files)} deep research task(s)")
    return research_files

def delete_deep_research_task(task_id: str) -> dict:
    """Delete a deep research task and all its associated files."""
    console.rule(f"[bold red]Deleting Deep Research Task {task_id}[/bold red]")
    
    deleted_items = []
    total_files_deleted = 0
    total_size_deleted = 0
    
    if task_id in deep_research_tasks:
        del deep_research_tasks[task_id]
        deleted_items.append(f"Memory entry: {task_id}")
    
    locations_to_check = [
        os.path.join("deep_research_output", task_id),
        os.path.join("database", "deep_research", task_id),
        f"deepresearch_review_paper" if task_id == "review_papers" else None
    ]
    
    for location in locations_to_check:
        if location and os.path.exists(location):
            file_count = 0
            total_size = 0
            for file_path in glob.glob(os.path.join(location, "**/*"), recursive=True):
                if os.path.isfile(file_path):
                    file_count += 1
                    total_size += os.path.getsize(file_path)
            
            shutil.rmtree(location)
            deleted_items.append(f"Directory: {location} ({file_count} files)")
            total_files_deleted += file_count
            total_size_deleted += total_size
            console.print(f"[green]Deleted directory: {location} with {file_count} files[/green]")
    
    if not deleted_items:
        raise FileNotFoundError("Deep research task not found.")
    
    return {
        "deleted_items": deleted_items,
        "stats": {
            "files_deleted": total_files_deleted,
            "size_deleted_mb": round(total_size_deleted / (1024 * 1024), 2)
        }
    }

def delete_document_from_kb(pdf_hash: str, services: dict) -> dict:
    """Delete an uploaded document from the knowledge base."""
    console.rule(f"[bold red]Deleting Document {pdf_hash[:16]}...[/bold red]")
    
    kb_retriever = services['kb_retriever']
    vector_store_manager = services['vector_store_manager']
    
    if not kb_retriever.is_connected():
        raise ConnectionError("Knowledge Base not connected.")
    
    documents = kb_retriever.list_documents()
    doc_to_delete = next((doc for doc in documents if doc['pdf_hash'] == pdf_hash), None)
    
    if not doc_to_delete:
        raise FileNotFoundError("Document not found in knowledge base.")
    
    deleted_count = vector_store_manager.delete_by_hash(pdf_hash)
    
    if deleted_count == 0:
        raise FileNotFoundError("No chunks found for this document.")
    
    console.print(f"[green]Deleted {deleted_count} chunks for document {doc_to_delete['paper_title']}[/green]")
    
    return {
        "deleted_items": [f"PDF Hash: {pdf_hash}", f"Paper Title: {doc_to_delete['paper_title']}"],
        "stats": {
            "chunks_deleted": deleted_count,
            "document_hash": pdf_hash
        }
    }

def list_all_database_files() -> dict:
    """List all files in the database and related directories."""
    console.rule("[bold magenta]Listing All Database Files[/bold magenta]")
    
    file_categories = {}
    
    directories_to_scan = {
        "vector_database": "chroma_db",
        "memory_database": "chroma_db_memory", 
        "sqlite_database": ".",
        "processed_files_log": ".",
        "output_files": "output",
        "deep_research": "deep_research_output",
        "review_papers": "deepresearch_review_paper",
        "database_folder": "database",
        "crawler_cache": str(Path.home() / ".retriever_crawler_profile")
    }
    
    for category, directory in directories_to_scan.items():
        files = []
        
        if not os.path.exists(directory):
            file_categories[category] = []
            continue
            
        if category == "sqlite_database":
            for db_file in ["memory.db", "memory.db-journal", "memory.db-wal"]:
                file_path = os.path.join(directory, db_file)
                if os.path.exists(file_path):
                    stat = os.stat(file_path)
                    files.append({
                        "filename": db_file,
                        "filepath": file_path,
                        "size_mb": round(stat.st_size / (1024 * 1024), 2),
                        "created_at": time.ctime(stat.st_ctime),
                        "file_type": ".db" if db_file.endswith(".db") else ".journal"
                    })
        
        elif category == "processed_files_log":
            log_file = os.path.join(directory, "processed_files.log")
            if os.path.exists(log_file):
                stat = os.stat(log_file)
                files.append({
                    "filename": "processed_files.log",
                    "filepath": log_file,
                    "size_mb": round(stat.st_size / (1024 * 1024), 2),
                    "created_at": time.ctime(stat.st_ctime),
                    "file_type": ".log"
                })
        else:
            for file_path in glob.glob(os.path.join(directory, "**/*"), recursive=True):
                if os.path.isfile(file_path):
                    stat = os.stat(file_path)
                    files.append({
                        "filename": os.path.basename(file_path),
                        "filepath": file_path,
                        "size_mb": round(stat.st_size / (1024 * 1024), 2),
                        "created_at": time.ctime(stat.st_ctime),
                        "file_type": os.path.splitext(file_path)[1] or "unknown"
                    })
        
        file_categories[category] = files
    
    total_files = sum(len(files) for files in file_categories.values())
    total_size_mb = sum(
        sum(f["size_mb"] for f in files) 
        for files in file_categories.values()
    )
    
    return {
        "file_categories": file_categories,
        "summary": {
            "total_files": total_files,
            "total_size_mb": round(total_size_mb, 2),
            "categories": len(file_categories)
        }
    }

def cleanup_database_files() -> List[str]:
    """Clean up temporary and cache files from the database directories."""
    console.rule("[bold red]Cleaning Up Database Files[/bold red]")
    
    deleted_items = []
    
    crawler_profile_dir = str(Path.home() / ".retriever_crawler_profile")
    if os.path.exists(crawler_profile_dir):
        file_count = sum(1 for _, _, files in os.walk(crawler_profile_dir) for _ in files)
        shutil.rmtree(crawler_profile_dir)
        deleted_items.append(f"Crawler cache: {file_count} files")
    
    output_dir = "output"
    if os.path.exists(output_dir):
        subdirs = ["web_markdown", "pdf_downloads", "pdf_markdowns", "images"]
        for subdir in subdirs:
            subdir_path = os.path.join(output_dir, subdir)
            if os.path.exists(subdir_path):
                files = [f for f in os.listdir(subdir_path) 
                        if os.path.isfile(os.path.join(subdir_path, f))]
                if files:
                    for file in files:
                        os.remove(os.path.join(subdir_path, file))
                    deleted_items.append(f"Output {subdir}: {len(files)} files")
    
    processed_log = "processed_files.log"
    if os.path.exists(processed_log):
        os.remove(processed_log)
        deleted_items.append("Processed files log")
    
    tasks_cleared = len(deep_research_tasks)
    deep_research_tasks.clear()
    if tasks_cleared > 0:
        deleted_items.append(f"Deep research memory cache: {tasks_cleared} tasks")
    
    console.print(f"[green]Cleanup completed. Removed {len(deleted_items)} item types[/green]")
    return deleted_items

def get_comprehensive_database_stats(services: dict) -> dict:
    """Get comprehensive statistics about the database and storage."""
    console.rule("[bold magenta]Getting Database Statistics[/bold magenta]")
    
    memory_manager = services['memory_manager']
    vector_store_manager = services['vector_store_manager']
    
    conversation_stats = memory_manager.get_conversation_stats()
    vector_stats = vector_store_manager.get_collection_stats()
    
    deep_research_stats = {
        "active_tasks": len([task for task in deep_research_tasks.values() 
                           if task.get("status") == "running"]),
        "completed_tasks": len([task for task in deep_research_tasks.values() 
                              if task.get("status") == "completed"]),
        "failed_tasks": len([task for task in deep_research_tasks.values() 
                           if task.get("status") == "failed"]),
        "total_tasks": len(deep_research_tasks)
    }
    
    directories = {
        "chroma_db": "chroma_db",
        "chroma_db_memory": "chroma_db_memory",
        "output": "output", 
        "deep_research_output": "deep_research_output",
        "deepresearch_review_paper": "deepresearch_review_paper",
        "database": "database"
    }
    
    disk_usage = {}
    total_disk_usage = 0
    
    for name, directory in directories.items():
        if os.path.exists(directory):
            size = 0
            for dirpath, dirnames, filenames in os.walk(directory):
                for filename in filenames:
                    filepath = os.path.join(dirpath, filename)
                    try:
                        size += os.path.getsize(filepath)
                    except (OSError, IOError):
                        continue
            size_mb = size / (1024 * 1024)
            disk_usage[name] = round(size_mb, 2)
            total_disk_usage += size_mb
        else:
            disk_usage[name] = 0
    
    return {
        "conversations": conversation_stats,
        "vector_store": vector_stats,
        "deep_research": deep_research_stats,
        "disk_usage": disk_usage,
        "total_disk_usage_mb": round(total_disk_usage, 2),
        "timestamp": time.time(),
        "formatted_time": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
    }

def reset_all_system_data(services: dict) -> List[str]:
    """DANGER: Reset all data including vector database, conversations, and files."""
    console.rule("[bold red]RESETTING ALL SYSTEM DATA - DANGER ZONE[/bold red]")
    
    memory_manager = services['memory_manager']
    vector_store_manager = services['vector_store_manager']
    
    deleted_items = []
    
    conversations = memory_manager.list_conversations()
    for conv in conversations:
        memory_manager.delete_conversation(conv['conversation_id'])
    if conversations:
        deleted_items.append(f"Conversations: {len(conversations)}")
    
    vector_count = vector_store_manager.clear_all_documents()
    if vector_count > 0:
        deleted_items.append(f"Vector store documents: {vector_count}")
    
    chroma_dirs = ["chroma_db", "chroma_db_memory"]
    for chroma_dir in chroma_dirs:
        if os.path.exists(chroma_dir):
            shutil.rmtree(chroma_dir)
            deleted_items.append(f"ChromaDB directory: {chroma_dir}")
    
    if os.path.exists("memory.db"):
        os.remove("memory.db")
        deleted_items.append("SQLite memory database")
    
    if os.path.exists("output"):
        file_count = sum(1 for _, _, files in os.walk("output") for _ in files)
        shutil.rmtree("output")
        os.makedirs("output/web_markdown", exist_ok=True)
        os.makedirs("output/pdf_downloads", exist_ok=True) 
        os.makedirs("output/pdf_markdowns", exist_ok=True)
        os.makedirs("output/images", exist_ok=True)
        deleted_items.append(f"Output directory: {file_count} files")
    
    research_dirs = ["deep_research_output", "deepresearch_review_paper"]
    for research_dir in research_dirs:
        if os.path.exists(research_dir):
            file_count = sum(1 for _, _, files in os.walk(research_dir) for _ in files)
            shutil.rmtree(research_dir)
            deleted_items.append(f"Deep research {research_dir}: {file_count} files")
    
    if os.path.exists("database"):
        file_count = sum(1 for _, _, files in os.walk("database") for _ in files)
        shutil.rmtree("database")
        deleted_items.append(f"Database folder: {file_count} files")
    
    deep_research_tasks.clear()
    
    if os.path.exists("processed_files.log"):
        os.remove("processed_files.log")
        deleted_items.append("Processed files log")
    
    crawler_profile_dir = str(Path.home() / ".retriever_crawler_profile")
    if os.path.exists(crawler_profile_dir):
        shutil.rmtree(crawler_profile_dir)
        deleted_items.append("Crawler cache")
    
    console.print("[bold red]ALL DATA HAS BEEN RESET![/bold red]")
    return deleted_items

def check_system_health(services: dict) -> dict:
    """Check the health of all system components."""
    health_status = {
        "timestamp": time.time(),
        "services": {},
        "overall_status": "healthy"
    }
    
    memory_manager = services['memory_manager']
    vector_store_manager = services['vector_store_manager']
    kb_retriever = services['kb_retriever']
    
    try:
        memory_manager.list_conversations()
        health_status["services"]["memory_manager"] = "healthy"
    except Exception as e:
        health_status["services"]["memory_manager"] = f"unhealthy: {str(e)}"
        health_status["overall_status"] = "degraded"
    
    try:
        vector_store_manager.get_collection_stats()
        health_status["services"]["vector_store"] = "healthy"
    except Exception as e:
        health_status["services"]["vector_store"] = f"unhealthy: {str(e)}"
        health_status["overall_status"] = "degraded"
    
    try:
        kb_retriever.list_documents()
        health_status["services"]["knowledge_base"] = "healthy" if kb_retriever.is_connected() else "disconnected"
    except Exception as e:
        health_status["services"]["knowledge_base"] = f"unhealthy: {str(e)}"
        health_status["overall_status"] = "degraded"
    
    try:
        import psutil
        disk_usage = psutil.disk_usage('.')
        free_space_gb = disk_usage.free / (1024**3)
        if free_space_gb < 1.0:
            health_status["services"]["disk_space"] = f"low: {free_space_gb:.1f}GB free"
            health_status["overall_status"] = "warning"
        else:
            health_status["services"]["disk_space"] = f"healthy: {free_space_gb:.1f}GB free"
    except ImportError:
        health_status["services"]["disk_space"] = "unavailable: psutil not installed"
    
    return health_status