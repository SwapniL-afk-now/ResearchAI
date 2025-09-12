# router_functions.py
"""
Business Logic and Helper Functions for Research Assistant Router
Contains all core functionality, services, and processing logic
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
from src.router.intent_router import IntentDetector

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
        
        console.print("[bold green]✅ All services initialized successfully[/bold green]")
        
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
            max_output_tokens=150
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
        console.print(f"[yellow]⚠️ Document already exists in knowledge base[/yellow]")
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
    
    console.print(f"[bold green]✅ SUCCESS:[/bold green] Ingested '{filename}' ({len(chunks)} chunks)")
    
    return {
        "status": "success",
        "message": f"Successfully ingested document '{filename}'",
        "pdf_hash": pdf_hash,
        "paper_title": paper_title,
        "chunks_created": len(chunks),
        "label_distribution": dict(label_distribution)
    }

async def process_chat_request(chat_data: dict, services: dict) -> dict:
    """Process chat request with intent detection and appropriate routing."""
    console.rule(f"[bold magenta]Processing Chat Request[/bold magenta]")
    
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
    console.print(f"PDF Hash: [cyan]{pdf_hash}[/cyan]")
    
    # Handle deep research
    if deep_research:
        console.print("[bold yellow]Deep research requested[/bold yellow]")
        task_id = f"dr_{conversation_id}_{int(time.time())}"
        # Note: Background task needs to be handled by the API layer
        return {
            "type": "deep_research",
            "task_id": task_id,
            "response": "Deep research initiated. This comprehensive analysis may take several minutes...",
            "intent": "deep_research"
        }
    
    # Detect intent
    intent_result = await intent_detector.detect_intent(query)
    intent = intent_result.get("intent", "unknown")
    console.print(f"Detected Intent: [bold yellow]{intent}[/bold yellow]")
    
    # Get conversation memory
    structured_memory = await memory_manager.get_structured_memory(conversation_id, query)
    long_term_mem = structured_memory.get("long_term")
    short_term_mem = structured_memory.get("short_term")
    
    # Handle normal conversation
    if intent == 'normal':
        console.print("Strategy: [cyan]Normal Conversation[/cyan]")
        
        system_prompt = "You are a helpful AI assistant. Please respond to the user's query in a friendly and informative manner."
        user_prompt = query
        
        response = await llm_provider.generate(
            model_name="gemini/gemini-2.5-flash",
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=0.7
        )
        
        # Save to memory
        await memory_manager.add_message(conversation_id, "user", query)
        await memory_manager.add_message(conversation_id, "ai", response)
        
        return {"response": response, "intent": intent}
    
    # Handle web search
    if intent == 'google_search':
        if not web_search:
            return {
                "response": "Web search is disabled. Please enable it to search the web.",
                "intent": intent
            }
        
        console.print("Strategy: [cyan]Web Search[/cyan]")
        standalone_query = await generate_standalone_search_query(query, long_term_mem, short_term_mem, llm_provider)
        search_result = await run_google_search_tool(query=standalone_query)
        
        summary = search_result.get('summary', 'No summary could be generated.')
        sources = search_result.get('sources', [])
        full_response = summary + ("\n\n**Sources:**\n" + "\n".join([f"- {s}" for s in sources]) if sources else "")
        
        await memory_manager.add_message(conversation_id, "user", query)
        await memory_manager.add_message(conversation_id, "ai", full_response)
        
        return {"response": full_response, "intent": intent}
    
    # For document-based intents
    if not pdf_hash:
        return {
            "response": f"The intent '{intent}' requires a PDF to be selected.",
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
            # Default response
            system_prompt = "You are a helpful research assistant."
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

# --- File Management Functions ---

def list_deep_research_files() -> List[dict]:
    """List all deep research tasks and their associated files."""
    console.rule("[bold magenta]Listing Deep Research Files[/bold magenta]")
    
    research_files = []
    
    # Check both possible directories for deep research files
    directories_to_check = [
        ("deep_research_output", "task_specific"),
        ("deepresearch_review_paper", "review_papers"),
        ("database/deep_research", "archived")
    ]
    
    for directory, category in directories_to_check:
        if os.path.exists(directory):
            if category == "task_specific":
                # List all task directories
                for task_dir in os.listdir(directory):
                    task_path = os.path.join(directory, task_dir)
                    if os.path.isdir(task_path):
                        files = []
                        total_size = 0
                        
                        # Scan files in the task directory recursively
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
                        
                        # Get task status from memory if available
                        task_status = deep_research_tasks.get(task_dir, {}).get("status", "unknown")
                        
                        research_files.append({
                            "task_id": task_dir,
                            "status": task_status,
                            "created_at": time.ctime(os.path.getctime(task_path)),
                            "files": files,
                            "total_size_mb": round(total_size, 2)
                        })
            else:
                # Handle review papers or archived directory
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
    
    # Remove from memory
    if task_id in deep_research_tasks:
        del deep_research_tasks[task_id]
        deleted_items.append(f"Memory entry: {task_id}")
    
    # Delete from various possible locations
    locations_to_check = [
        os.path.join("deep_research_output", task_id),
        os.path.join("database", "deep_research", task_id),
        f"deepresearch_review_paper" if task_id == "review_papers" else None
    ]
    
    for location in locations_to_check:
        if location and os.path.exists(location):
            # Count files before deletion
            file_count = 0
            total_size = 0
            for file_path in glob.glob(os.path.join(location, "**/*"), recursive=True):
                if os.path.isfile(file_path):
                    file_count += 1
                    total_size += os.path.getsize(file_path)
            
            # Delete the directory
            shutil.rmtree(location)
            deleted_items.append(f"Directory: {location} ({file_count} files)")
            total_files_deleted += file_count
            total_size_deleted += total_size
            console.print(f"[green]✅ Deleted directory: {location} with {file_count} files[/green]")
    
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
    
    # Check if document exists
    documents = kb_retriever.list_documents()
    doc_to_delete = next((doc for doc in documents if doc['pdf_hash'] == pdf_hash), None)
    
    if not doc_to_delete:
        raise FileNotFoundError("Document not found in knowledge base.")
    
    # Delete from vector store
    deleted_count = vector_store_manager.delete_by_hash(pdf_hash)
    
    if deleted_count == 0:
        raise FileNotFoundError("No chunks found for this document.")
    
    console.print(f"[green]✅ Deleted {deleted_count} chunks for document {doc_to_delete['paper_title']}[/green]")
    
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
    
    # Define directories to scan based on user's structure
    directories_to_scan = {
        "vector_database": "chroma_db",
        "memory_database": "chroma_db_memory", 
        "sqlite_database": ".",  # For memory.db
        "processed_files_log": ".",  # For processed_files.log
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
            # Special handling for SQLite database files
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
            # Special handling for processed_files.log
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
            # Scan directory recursively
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
    
    # Calculate total statistics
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
    
    # Clean crawler cache
    crawler_profile_dir = str(Path.home() / ".retriever_crawler_profile")
    if os.path.exists(crawler_profile_dir):
        file_count = sum(1 for _, _, files in os.walk(crawler_profile_dir) for _ in files)
        shutil.rmtree(crawler_profile_dir)
        deleted_items.append(f"Crawler cache: {file_count} files")
    
    # Clean output directory (but keep structure)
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
    
    # Clear processed files log
    processed_log = "processed_files.log"
    if os.path.exists(processed_log):
        os.remove(processed_log)
        deleted_items.append("Processed files log")
    
    # Clear memory cache
    tasks_cleared = len(deep_research_tasks)
    deep_research_tasks.clear()
    if tasks_cleared > 0:
        deleted_items.append(f"Deep research memory cache: {tasks_cleared} tasks")
    
    console.print(f"[green]✅ Cleanup completed. Removed {len(deleted_items)} item types[/green]")
    return deleted_items

def get_comprehensive_database_stats(services: dict) -> dict:
    """Get comprehensive statistics about the database and storage."""
    console.rule("[bold magenta]Getting Database Statistics[/bold magenta]")
    
    memory_manager = services['memory_manager']
    vector_store_manager = services['vector_store_manager']
    
    # Get conversation stats
    conversation_stats = memory_manager.get_conversation_stats()
    
    # Get vector store stats
    vector_stats = vector_store_manager.get_collection_stats()
    
    # Get deep research stats
    deep_research_stats = {
        "active_tasks": len([task for task in deep_research_tasks.values() 
                           if task.get("status") == "running"]),
        "completed_tasks": len([task for task in deep_research_tasks.values() 
                              if task.get("status") == "completed"]),
        "failed_tasks": len([task for task in deep_research_tasks.values() 
                           if task.get("status") == "failed"]),
        "total_tasks": len(deep_research_tasks)
    }
    
    # Calculate disk usage for key directories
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
                        continue  # Skip files that can't be read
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
    
    # 1. Clear all conversations and memory
    conversations = memory_manager.list_conversations()
    for conv in conversations:
        memory_manager.delete_conversation(conv['conversation_id'])
    if conversations:
        deleted_items.append(f"Conversations: {len(conversations)}")
    
    # 2. Clear vector database
    vector_count = vector_store_manager.clear_all_documents()
    if vector_count > 0:
        deleted_items.append(f"Vector store documents: {vector_count}")
    
    # 3. Delete ChromaDB directories
    chroma_dirs = ["chroma_db", "chroma_db_memory"]
    for chroma_dir in chroma_dirs:
        if os.path.exists(chroma_dir):
            shutil.rmtree(chroma_dir)
            deleted_items.append(f"ChromaDB directory: {chroma_dir}")
    
    # 4. Delete SQLite database
    if os.path.exists("memory.db"):
        os.remove("memory.db")
        deleted_items.append("SQLite memory database")
    
    # 5. Delete output directory
    if os.path.exists("output"):
        file_count = sum(1 for _, _, files in os.walk("output") for _ in files)
        shutil.rmtree("output")
        # Recreate structure
        os.makedirs("output/web_markdown", exist_ok=True)
        os.makedirs("output/pdf_downloads", exist_ok=True) 
        os.makedirs("output/pdf_markdowns", exist_ok=True)
        os.makedirs("output/images", exist_ok=True)
        deleted_items.append(f"Output directory: {file_count} files")
    
    # 6. Delete deep research files
    research_dirs = ["deep_research_output", "deepresearch_review_paper"]
    for research_dir in research_dirs:
        if os.path.exists(research_dir):
            file_count = sum(1 for _, _, files in os.walk(research_dir) for _ in files)
            shutil.rmtree(research_dir)
            deleted_items.append(f"Deep research {research_dir}: {file_count} files")
    
    # 7. Delete database folder if exists
    if os.path.exists("database"):
        file_count = sum(1 for _, _, files in os.walk("database") for _ in files)
        shutil.rmtree("database")
        deleted_items.append(f"Database folder: {file_count} files")
    
    # 8. Clear memory caches
    deep_research_tasks.clear()
    
    # 9. Remove processed files log
    if os.path.exists("processed_files.log"):
        os.remove("processed_files.log")
        deleted_items.append("Processed files log")
    
    # 10. Clean crawler cache
    crawler_profile_dir = str(Path.home() / ".retriever_crawler_profile")
    if os.path.exists(crawler_profile_dir):
        shutil.rmtree(crawler_profile_dir)
        deleted_items.append("Crawler cache")
    
    console.print("[bold red]⚠️  ALL DATA HAS BEEN RESET![/bold red]")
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
    
    # Check memory manager
    try:
        memory_manager.list_conversations()
        health_status["services"]["memory_manager"] = "healthy"
    except Exception as e:
        health_status["services"]["memory_manager"] = f"unhealthy: {str(e)}"
        health_status["overall_status"] = "degraded"
    
    # Check vector store
    try:
        vector_store_manager.get_collection_stats()
        health_status["services"]["vector_store"] = "healthy"
    except Exception as e:
        health_status["services"]["vector_store"] = f"unhealthy: {str(e)}"
        health_status["overall_status"] = "degraded"
    
    # Check knowledge base retriever
    try:
        kb_retriever.list_documents()
        health_status["services"]["knowledge_base"] = "healthy" if kb_retriever.is_connected() else "disconnected"
    except Exception as e:
        health_status["services"]["knowledge_base"] = f"unhealthy: {str(e)}"
        health_status["overall_status"] = "degraded"
    
    # Check disk space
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