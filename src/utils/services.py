# # utils/services.py
# """
# Contains classes that provide core services like LLM generation, database access,
# and intelligent intent routing without streaming.
# """
# import os
# import logging
# import asyncio
# from dotenv import load_dotenv
# from rich.console import Console
# from typing import Optional

# import google.generativeai as genai
# from google.generativeai.types import HarmCategory, HarmBlockThreshold
# from google.api_core import exceptions as google_exceptions
# from openai import OpenAI
# import chromadb
# import re
# from chromadb.utils import embedding_functions

# # --- Configuration ---
# load_dotenv()
# console = Console()
# COLLECTION_NAME = "research_papers"


# class LLMProvider:
#     """Manages connections and generation logic for multiple LLM providers."""
#     def __init__(self):
#         try:
#             api_key = os.getenv("GOOGLE_API_KEY")
#             if not api_key: 
#                 raise ValueError("GOOGLE_API_KEY environment variable not set.")
#             genai.configure(api_key=api_key)
            
#             self.openrouter_client = OpenAI(
#                 base_url="https://openrouter.ai/api/v1",
#                 api_key=os.getenv("OPENROUTER_API_KEY"),
#             )
#             console.print("[green]✓ LLM Providers configured successfully.[/green]")
#         except Exception as e:
#             console.print(f"[bold red]Fatal Error: Could not configure LLM Providers: {e}[/bold red]")
#             raise

#     async def _generate_with_openrouter(
#         self, model_name: str, system_prompt: str, user_prompt: str, 
#         temperature: float, max_output_tokens: Optional[int] = None
#     ) -> str:
#         """Private method to handle generation via OpenRouter."""
#         try:
#             api_args = {
#                 "model": model_name,
#                 "messages": [
#                     {"role": "system", "content": system_prompt}, 
#                     {"role": "user", "content": user_prompt}
#                 ],
#                 "temperature": temperature,
#             }
#             if max_output_tokens is not None:
#                 api_args["max_tokens"] = max_output_tokens

#             response = await asyncio.to_thread(
#                 self.openrouter_client.chat.completions.create, **api_args
#             )
#             return response.choices[0].message.content
#         except Exception as e:
#             logging.error(f"Critical error with OpenRouter model '{model_name}': {e}")
#             return f"Error with OpenRouter model '{model_name}': {e}"

#     async def generate(
#         self, model_name: str, system_prompt: str, user_prompt: str, 
#         temperature: float = 0.7, max_output_tokens: Optional[int] = None
#     ) -> str:
#         """Generates text using the specified model, with fallback for Gemini rate limits."""
#         if model_name.startswith("gemini/"):
#             try:
#                 gemini_model_name = model_name.split('/')[1]
#                 model = genai.GenerativeModel(
#                     gemini_model_name, 
#                     system_instruction=system_prompt
#                 )
#                 safety_settings = [
#                     {"category": c, "threshold": HarmBlockThreshold.BLOCK_NONE}
#                     for c in [
#                         HarmCategory.HARM_CATEGORY_HARASSMENT, 
#                         HarmCategory.HARM_CATEGORY_HATE_SPEECH, 
#                         HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT, 
#                         HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT
#                     ]
#                 ]
#                 tokens_to_use = max_output_tokens if max_output_tokens is not None else 8192
#                 generation_config = genai.types.GenerationConfig(
#                     temperature=temperature, 
#                     max_output_tokens=tokens_to_use
#                 )
                
#                 response = await model.generate_content_async(
#                     user_prompt, 
#                     generation_config=generation_config, 
#                     safety_settings=safety_settings
#                 )
                
#                 if response.parts: 
#                     return response.text
#                 else:
#                     finish_reason = response.candidates[0].finish_reason.name if response.candidates else "UNKNOWN"
#                     error_message = f"Error: Gemini model '{model_name}' returned an empty response. Finish Reason: {finish_reason}."
#                     logging.warning(error_message)
#                     return error_message
#             except google_exceptions.ResourceExhausted as e:
#                 fallback_model = "deepseek/deepseek-r1-0528:free"
#                 logging.warning(f"Gemini quota exceeded for '{model_name}'. Falling back to {fallback_model}. Error: {e}")
#                 return await self._generate_with_openrouter(
#                     fallback_model, system_prompt, user_prompt, temperature, max_output_tokens
#                 )
#             except Exception as e: 
#                 logging.error(f"Critical error with Gemini model '{model_name}': {e}")
#                 return f"Error with Gemini model '{model_name}': {e}"
#         else:
#             return await self._generate_with_openrouter(
#                 model_name, system_prompt, user_prompt, temperature, max_output_tokens
#             )


# class KnowledgeBaseRetriever:
#     """Handles SEARCHING and RETRIEVING from the knowledge base using the correct embedding model."""
#     def __init__(self, path: str = "chroma_db", collection_name: str = COLLECTION_NAME):
#         try:
#             self.api_key = os.getenv("GOOGLE_API_KEY")
#             if not self.api_key:
#                 raise ValueError("GOOGLE_API_KEY is not set.")

#             self.embedding_function = embedding_functions.GoogleGenerativeAiEmbeddingFunction(
#                 api_key=self.api_key,
#                 model_name="models/text-embedding-004",
#                 task_type="retrieval_query"
#             )
            
#             self.client = chromadb.PersistentClient(path=path)
#             self.collection = self.client.get_collection(
#                 name=collection_name,
#                 embedding_function=self.embedding_function
#             )
#             console.print(f"[green]✓ Knowledge Base Retriever connected with {self.collection.count()} documents.[/green]")
#         except Exception as e:
#             self.collection = None
#             console.print(f"[bold red]Error connecting to Knowledge Base: {e}[/bold red]")
    
#     def is_connected(self) -> bool:
#         return self.collection is not None
    
#     def list_documents(self) -> list[dict]:
#         """Lists all unique documents in the collection by their title and hash."""
#         if not self.is_connected() or self.collection.count() == 0:
#             return []
        
#         metadatas = self.collection.get(include=["metadatas"])['metadatas']
        
#         unique_docs = {}
#         for meta in metadatas:
#             if meta and meta.get('pdf_hash') and meta['pdf_hash'] not in unique_docs:
#                 unique_docs[meta['pdf_hash']] = {
#                     "paper_title": meta.get("paper_title", "Unknown Title"),
#                     "pdf_hash": meta["pdf_hash"],
#                     "source_file": meta.get("source_file_path", "N/A")
#                 }
#         return list(unique_docs.values())

#     def retrieve_document_by_hash(self, pdf_hash: str) -> str | None:
#         """Retrieves all chunks for a specific document hash and reconstructs the text."""
#         if not self.is_connected(): 
#             return None
#         results = self.collection.get(where={"pdf_hash": pdf_hash}, include=["documents", "metadatas"])
#         if not results or not results.get('ids'): 
#             return None
#         docs_with_meta = zip(results['documents'], results['metadatas'])
#         sorted_docs = sorted(docs_with_meta, key=lambda item: item[1].get('chunk_index', 0))
#         full_text = "\n\n".join([doc for doc, meta in sorted_docs])
#         return full_text

#     def search_within_document(self, pdf_hash: str, query: str, top_k: int = 5) -> str | None:
#         """Performs a semantic search for a query, filtered to a specific document."""
#         if not self.is_connected(): 
#             return None

#         try:
#             results = self.collection.query(
#                 query_texts=[query],
#                 n_results=top_k,
#                 where={"pdf_hash": pdf_hash}
#             )

#             if not results['documents'] or not results['documents'][0]:
#                 return "No relevant sections found in the document for that topic."
            
#             return "\n\n---\n\n".join(results['documents'][0])
#         except Exception as e:
#             logging.error(f"KB search within document failed: {e}")
#             return f"Error searching within the document: {e}"


# class VectorStoreManager:
#     """Handles INGESTION into the vector store using the correct embedding model."""
#     def __init__(self, path: str = "chroma_db", collection_name: str = COLLECTION_NAME):
#         self.api_key = os.getenv("GOOGLE_API_KEY")
#         if not self.api_key:
#             raise ValueError("GOOGLE_API_KEY environment variable not set.")
        
#         self.embedding_function = embedding_functions.GoogleGenerativeAiEmbeddingFunction(
#             api_key=self.api_key,
#             model_name="models/text-embedding-004",
#             task_type="retrieval_document"
#         )
        
#         self.client = chromadb.PersistentClient(path=path)
#         self.collection = self.client.get_or_create_collection(
#             name=collection_name,
#             embedding_function=self.embedding_function
#         )
#         self._lock = asyncio.Lock()
#         console.print("[green]✓ Vector Store Ingestion Manager initialized.[/green]")

#     async def add(self, content_chunk: str, metadata: dict, chunk_index: int):
#         """Adds a document chunk to the collection. Embedding is handled automatically."""
#         safe_title = re.sub(r'[^a-zA-Z0-9_-]', '', metadata.get('paper_title', 'doc')).replace(' ', '_')
#         doc_id = f"{safe_title[:50]}_{metadata.get('semantic_label', 'unknown')}_{chunk_index}"
        
#         async with self._lock:
#             self.collection.add(
#                 ids=[doc_id],
#                 documents=[content_chunk],
#                 metadatas=[metadata]
#             )

#     def check_if_hash_exists(self, pdf_hash: str) -> bool:
#         """Checks if any document chunk with the given PDF hash already exists."""
#         results = self.collection.get(where={"pdf_hash": pdf_hash}, limit=1)
#         return True if results and results.get('ids') else False


# utils/services.py
"""
Contains classes that provide core services like LLM generation, database access,
and intelligent intent routing without streaming.
"""
import os
import logging
import asyncio
from dotenv import load_dotenv
from rich.console import Console
from typing import Optional

import google.generativeai as genai
from google.generativeai.types import HarmCategory, HarmBlockThreshold
from google.api_core import exceptions as google_exceptions
from openai import OpenAI
import chromadb
import re
from chromadb.utils import embedding_functions

# --- Configuration ---
load_dotenv()
console = Console()
COLLECTION_NAME = "research_papers"

# CRITICAL FIX: Use consistent task_type for both ingestion and retrieval
EMBEDDING_TASK_TYPE = "retrieval_document"  # Use same task_type for both services


class LLMProvider:
    """Manages connections and generation logic for multiple LLM providers."""
    def __init__(self):
        try:
            api_key = os.getenv("GOOGLE_API_KEY")
            if not api_key: 
                raise ValueError("GOOGLE_API_KEY environment variable not set.")
            genai.configure(api_key=api_key)
            
            self.openrouter_client = OpenAI(
                base_url="https://openrouter.ai/api/v1",
                api_key=os.getenv("OPENROUTER_API_KEY"),
            )
            console.print("[green]✅ LLM Providers configured successfully.[/green]")
        except Exception as e:
            console.print(f"[bold red]Fatal Error: Could not configure LLM Providers: {e}[/bold red]")
            raise

    async def _generate_with_openrouter(
        self, model_name: str, system_prompt: str, user_prompt: str, 
        temperature: float, max_output_tokens: Optional[int] = None
    ) -> str:
        """Private method to handle generation via OpenRouter."""
        try:
            api_args = {
                "model": model_name,
                "messages": [
                    {"role": "system", "content": system_prompt}, 
                    {"role": "user", "content": user_prompt}
                ],
                "temperature": temperature,
            }
            if max_output_tokens is not None:
                api_args["max_tokens"] = max_output_tokens

            response = await asyncio.to_thread(
                self.openrouter_client.chat.completions.create, **api_args
            )
            return response.choices[0].message.content
        except Exception as e:
            logging.error(f"Critical error with OpenRouter model '{model_name}': {e}")
            return f"Error with OpenRouter model '{model_name}': {e}"

    async def generate(
        self, model_name: str, system_prompt: str, user_prompt: str, 
        temperature: float = 0.7, max_output_tokens: Optional[int] = None
    ) -> str:
        """Generates text using the specified model, with fallback for Gemini rate limits."""
        if model_name.startswith("gemini/"):
            try:
                gemini_model_name = model_name.split('/')[1]
                model = genai.GenerativeModel(
                    gemini_model_name, 
                    system_instruction=system_prompt
                )
                safety_settings = [
                    {"category": c, "threshold": HarmBlockThreshold.BLOCK_NONE}
                    for c in [
                        HarmCategory.HARM_CATEGORY_HARASSMENT, 
                        HarmCategory.HARM_CATEGORY_HATE_SPEECH, 
                        HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT, 
                        HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT
                    ]
                ]
                tokens_to_use = max_output_tokens if max_output_tokens is not None else 8192
                generation_config = genai.types.GenerationConfig(
                    temperature=temperature, 
                    max_output_tokens=tokens_to_use
                )
                
                response = await model.generate_content_async(
                    user_prompt, 
                    generation_config=generation_config, 
                    safety_settings=safety_settings
                )
                
                if response.parts: 
                    return response.text
                else:
                    finish_reason = response.candidates[0].finish_reason.name if response.candidates else "UNKNOWN"
                    error_message = f"Error: Gemini model '{model_name}' returned an empty response. Finish Reason: {finish_reason}."
                    logging.warning(error_message)
                    return error_message
            except google_exceptions.ResourceExhausted as e:
                fallback_model = "deepseek/deepseek-r1-0528:free"
                logging.warning(f"Gemini quota exceeded for '{model_name}'. Falling back to {fallback_model}. Error: {e}")
                return await self._generate_with_openrouter(
                    fallback_model, system_prompt, user_prompt, temperature, max_output_tokens
                )
            except Exception as e: 
                logging.error(f"Critical error with Gemini model '{model_name}': {e}")
                return f"Error with Gemini model '{model_name}': {e}"
        else:
            return await self._generate_with_openrouter(
                model_name, system_prompt, user_prompt, temperature, max_output_tokens
            )


class KnowledgeBaseRetriever:
    """Handles SEARCHING and RETRIEVING from the knowledge base using the correct embedding model."""
    def __init__(self, path: str = "chroma_db", collection_name: str = COLLECTION_NAME):
        try:
            self.api_key = os.getenv("GOOGLE_API_KEY")
            if not self.api_key:
                raise ValueError("GOOGLE_API_KEY is not set.")

            # FIXED: Use same task_type as VectorStoreManager
            self.embedding_function = embedding_functions.GoogleGenerativeAiEmbeddingFunction(
                api_key=self.api_key,
                model_name="models/text-embedding-004",
                task_type=EMBEDDING_TASK_TYPE  # Changed from "retrieval_query"
            )
            
            self.client = chromadb.PersistentClient(path=path)
            self.collection_name = collection_name
            
            # IMPROVED: Handle case where collection might not exist yet
            try:
                self.collection = self.client.get_collection(
                    name=collection_name,
                    embedding_function=self.embedding_function
                )
                console.print(f"[green]✅ Knowledge Base Retriever connected with {self.collection.count()} documents.[/green]")
            except Exception as get_error:
                # If collection doesn't exist, create it
                console.print(f"[yellow]Collection '{collection_name}' not found, creating it...[/yellow]")
                self.collection = self.client.get_or_create_collection(
                    name=collection_name,
                    embedding_function=self.embedding_function
                )
                console.print(f"[green]✅ Knowledge Base Retriever created collection with {self.collection.count()} documents.[/green]")
                
        except Exception as e:
            self.collection = None
            console.print(f"[bold red]Error connecting to Knowledge Base: {e}[/bold red]")
    
    def is_connected(self) -> bool:
        return self.collection is not None
    
    def list_documents(self) -> list[dict]:
        """Lists all unique documents in the collection by their title and hash."""
        if not self.is_connected():
            console.print("[yellow]KB Retriever not connected[/yellow]")
            return []
            
        try:
            count = self.collection.count()
            console.print(f"[cyan]Collection has {count} total chunks[/cyan]")
            
            if count == 0:
                return []
            
            metadatas = self.collection.get(include=["metadatas"])['metadatas']
            console.print(f"[cyan]Retrieved {len(metadatas)} metadata records[/cyan]")
            
            unique_docs = {}
            for meta in metadatas:
                if meta and meta.get('pdf_hash') and meta['pdf_hash'] not in unique_docs:
                    unique_docs[meta['pdf_hash']] = {
                        "paper_title": meta.get("paper_title", "Unknown Title"),
                        "pdf_hash": meta["pdf_hash"],
                        "source_file": meta.get("source_file_path", "N/A")
                    }
            
            console.print(f"[cyan]Found {len(unique_docs)} unique documents[/cyan]")
            return list(unique_docs.values())
            
        except Exception as e:
            console.print(f"[red]Error in list_documents: {e}[/red]")
            return []

    def retrieve_document_by_hash(self, pdf_hash: str) -> str | None:
        """Retrieves all chunks for a specific document hash and reconstructs the text."""
        if not self.is_connected(): 
            return None
            
        try:
            results = self.collection.get(where={"pdf_hash": pdf_hash}, include=["documents", "metadatas"])
            if not results or not results.get('ids'): 
                return None
            docs_with_meta = zip(results['documents'], results['metadatas'])
            sorted_docs = sorted(docs_with_meta, key=lambda item: item[1].get('chunk_index', 0))
            full_text = "\n\n".join([doc for doc, meta in sorted_docs])
            return full_text
        except Exception as e:
            console.print(f"[red]Error retrieving document by hash: {e}[/red]")
            return None

    def search_within_document(self, pdf_hash: str, query: str, top_k: int = 5) -> str | None:
        """Performs a semantic search for a query, filtered to a specific document."""
        if not self.is_connected(): 
            return None

        try:
            results = self.collection.query(
                query_texts=[query],
                n_results=top_k,
                where={"pdf_hash": pdf_hash}
            )

            if not results['documents'] or not results['documents'][0]:
                return "No relevant sections found in the document for that topic."
            
            return "\n\n---\n\n".join(results['documents'][0])
        except Exception as e:
            logging.error(f"KB search within document failed: {e}")
            console.print(f"[red]Search within document failed: {e}[/red]")
            return f"Error searching within the document: {e}"


class VectorStoreManager:
    """Handles INGESTION into the vector store using the correct embedding model."""
    def __init__(self, path: str = "chroma_db", collection_name: str = COLLECTION_NAME):
        self.api_key = os.getenv("GOOGLE_API_KEY")
        if not self.api_key:
            raise ValueError("GOOGLE_API_KEY environment variable not set.")
        
        # CONSISTENT: Use same task_type as KnowledgeBaseRetriever
        self.embedding_function = embedding_functions.GoogleGenerativeAiEmbeddingFunction(
            api_key=self.api_key,
            model_name="models/text-embedding-004",
            task_type=EMBEDDING_TASK_TYPE  # Same as retriever
        )
        
        self.client = chromadb.PersistentClient(path=path)
        self.collection_name = collection_name
        self.collection = self.client.get_or_create_collection(
            name=collection_name,
            embedding_function=self.embedding_function
        )
        self._lock = asyncio.Lock()
        console.print(f"[green]✅ Vector Store Ingestion Manager initialized for collection '{collection_name}'.[/green]")

    async def add(self, content_chunk: str, metadata: dict, chunk_index: int):
        """Adds a document chunk to the collection. Embedding is handled automatically."""
        safe_title = re.sub(r'[^a-zA-Z0-9_-]', '', metadata.get('paper_title', 'doc')).replace(' ', '_')
        doc_id = f"{safe_title[:50]}_{metadata.get('semantic_label', 'unknown')}_{chunk_index}"
        
        try:
            async with self._lock:
                self.collection.add(
                    ids=[doc_id],
                    documents=[content_chunk],
                    metadatas=[metadata]
                )
        except Exception as e:
            console.print(f"[red]Error adding chunk {chunk_index}: {e}[/red]")
            raise

    def check_if_hash_exists(self, pdf_hash: str) -> bool:
        """Checks if any document chunk with the given PDF hash already exists."""
        try:
            results = self.collection.get(where={"pdf_hash": pdf_hash}, limit=1)
            exists = bool(results and results.get('ids'))
            console.print(f"[cyan]Hash {pdf_hash[:8]}... exists: {exists}[/cyan]")
            return exists
        except Exception as e:
            console.print(f"[red]Error checking hash existence: {e}[/red]")
            return False
    
    def get_collection_info(self) -> dict:
        """Get collection information for debugging."""
        try:
            count = self.collection.count()
            return {
                "collection_name": self.collection_name,
                "document_count": count,
                "embedding_function": str(self.embedding_function),
                "task_type": EMBEDDING_TASK_TYPE
            }
        except Exception as e:
            return {"error": str(e)}


    # Add these methods to your VectorStoreManager class (services.py)

    def delete_by_hash(self, pdf_hash: str) -> int:
        """
        Delete all chunks associated with a specific PDF hash.
        Returns the number of chunks deleted.
        """
        try:
            # First get the documents to count them
            results = self.collection.get(
                where={"pdf_hash": pdf_hash},
                include=["metadatas"]
            )
            
            if not results['ids']:
                console.print(f"[yellow]No documents found with hash {pdf_hash[:16]}...[/yellow]")
                return 0
            
            # Delete all chunks for this document
            self.collection.delete(where={"pdf_hash": pdf_hash})
            
            deleted_count = len(results['ids'])
            console.print(f"[green]✅ Deleted {deleted_count} chunks for PDF hash: {pdf_hash[:16]}...[/green]")
            return deleted_count
            
        except Exception as e:
            console.print(f"[red]Error deleting chunks for PDF hash {pdf_hash}: {e}[/red]")
            return 0

    def get_collection_stats(self) -> dict:
        """
        Get comprehensive statistics about the vector store collection.
        """
        try:
            total_count = self.collection.count()
            
            if total_count == 0:
                return {
                    "total_chunks": 0,
                    "unique_documents": 0,
                    "semantic_distribution": {},
                    "avg_chunks_per_document": 0
                }
            
            # Get all metadata to analyze
            all_metadata = self.collection.get(include=["metadatas"])
            
            pdf_hashes = set()
            semantic_labels = {}
            papers_info = {}
            
            for metadata in all_metadata['metadatas']:
                if 'pdf_hash' in metadata:
                    pdf_hash = metadata['pdf_hash']
                    pdf_hashes.add(pdf_hash)
                    
                    # Track paper info
                    if pdf_hash not in papers_info:
                        papers_info[pdf_hash] = {
                            'title': metadata.get('paper_title', 'Unknown'),
                            'chunks': 0
                        }
                    papers_info[pdf_hash]['chunks'] += 1
                
                if 'semantic_label' in metadata:
                    label = metadata['semantic_label']
                    semantic_labels[label] = semantic_labels.get(label, 0) + 1
            
            return {
                "total_chunks": total_count,
                "unique_documents": len(pdf_hashes),
                "semantic_distribution": semantic_labels,
                "avg_chunks_per_document": round(total_count / len(pdf_hashes), 1) if pdf_hashes else 0,
                "papers_info": papers_info
            }
        except Exception as e:
            console.print(f"[red]Error getting collection stats: {e}[/red]")
            return {"error": str(e)}

    def clear_all_documents(self) -> int:
        """
        Clear all documents from the vector store.
        Returns the number of documents deleted.
        """
        try:
            count_before = self.collection.count()
            if count_before == 0:
                return 0
            
            # Get all IDs and delete them
            all_data = self.collection.get()
            if all_data['ids']:
                self.collection.delete(ids=all_data['ids'])
            
            console.print(f"[green]✅ Cleared {count_before} documents from vector store[/green]")
            return count_before
        except Exception as e:
            console.print(f"[red]Error clearing vector store: {e}[/red]")
            return 0