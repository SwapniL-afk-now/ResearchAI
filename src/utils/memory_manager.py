# utils/memory_manager.py
"""
A robust, persistent conversation manager for the research assistant.

This manager handles the creation, listing, and resumption of named conversations.
It uses a relational SQLite database for conversation metadata and history, and
a ChromaDB vector store for long-term semantic memory search within conversations.
"""
import os
import time
import asyncio
import sqlite3
import uuid
from typing import Dict, List

import chromadb
import google.generativeai as genai
from rich.console import Console

console = Console()

class MemoryManager:
    def __init__(self, db_path: str = "memory.db", chroma_path: str = "chroma_db_memory", collection_name: str = "conversation_memory"):
        self.db_path = db_path
        self._ensure_db_setup()
        
        try:
            self.chroma_client = chromadb.PersistentClient(path=chroma_path)
            self.memory_collection = self.chroma_client.get_or_create_collection(name=collection_name)
            console.print(f"[green]✓ MemoryManager connected to ChromaDB. Collection '{collection_name}' has {self.memory_collection.count()} entries.[/green]")
        except Exception as e:
            console.print(f"[bold red]Fatal Error: Could not connect MemoryManager to ChromaDB: {e}[/bold red]")
            raise

    # --- NEW: Function to get a connection with foreign keys enabled ---
    def _get_db_connection(self):
        """Creates a database connection with foreign key support enabled."""
        conn = sqlite3.connect(self.db_path)
        conn.execute("PRAGMA foreign_keys = ON;") # CRITICAL: Enforce foreign key constraints
        return conn

    def _ensure_db_setup(self):
        # --- MODIFIED: Use the new connection method ---
        with self._get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS conversations (
                    conversation_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    last_updated_at REAL NOT NULL
                );
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS chat_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    timestamp REAL NOT NULL,
                    FOREIGN KEY (conversation_id) REFERENCES conversations (conversation_id) ON DELETE CASCADE
                );
            """)
            conn.commit()

    def create_conversation(self, name: str) -> str:
        conv_id = str(uuid.uuid4())
        current_time = time.time()
        # --- MODIFIED: Use the new connection method ---
        with self._get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO conversations (conversation_id, name, created_at, last_updated_at) VALUES (?, ?, ?, ?)",
                (conv_id, name, current_time, current_time)
            )
            conn.commit()
        console.print(f"Created new conversation '{name}' with ID: [cyan]{conv_id}[/cyan]")
        return conv_id

    def list_conversations(self) -> List[Dict]:
        # --- MODIFIED: Use the new connection method ---
        with self._get_db_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM conversations ORDER BY last_updated_at DESC")
            rows = cursor.fetchall()
            return [dict(row) for row in rows]

    def get_conversation_history(self, conversation_id: str) -> List[Dict]:
        # --- MODIFIED: Use the new connection method ---
        with self._get_db_connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute(
                "SELECT role, content, timestamp FROM chat_history WHERE conversation_id = ? ORDER BY timestamp ASC",
                (conversation_id,)
            )
            rows = cursor.fetchall()
            return [dict(row) for row in rows]

    async def add_message(self, conversation_id: str, role: str, content: str):
        current_time = time.time()
        
        # --- MODIFIED: Use the new connection method ---
        with self._get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO chat_history (conversation_id, role, content, timestamp) VALUES (?, ?, ?, ?)",
                (conversation_id, role, content, current_time)
            )
            cursor.execute(
                "UPDATE conversations SET last_updated_at = ? WHERE conversation_id = ?",
                (current_time, conversation_id)
            )
            conn.commit()
            
        try:
            embedding_text = f"{role}: {content}"
            result = await genai.embed_content_async(
                model="models/text-embedding-004", content=embedding_text, task_type="RETRIEVAL_DOCUMENT"
            )
            embedding = result['embedding']
            doc_id = f"{conversation_id}_{current_time}"
            self.memory_collection.add(
                ids=[doc_id], embeddings=[embedding], documents=[content],
                metadatas=[{"conversation_id": conversation_id, "role": role, "timestamp": current_time}]
            )
        except Exception as e:
            console.print(f"[bold red]Error adding message to semantic memory: {e}[/bold red]")

    async def get_contextual_memory(self, conversation_id: str, query: str, k: int = 2) -> str:
        if self.memory_collection.count() == 0: return ""
        try:
            query_embedding = genai.embed_content(
                model="models/text-embedding-004", content=query, task_type="RETRIEVAL_QUERY"
            )['embedding']
            results = self.memory_collection.query(
                query_embeddings=[query_embedding], n_results=k, where={"conversation_id": conversation_id}
            )
            if not results['documents'] or not results['documents'][0]: return ""
            retrieved_mems = [f"- {results['metadatas'][0][i].get('role', 'unknown').capitalize()}: {doc}" for i, doc in enumerate(results['documents'][0])]
            return "\n".join(retrieved_mems)
        except Exception as e:
            console.print(f"[yellow]Warning: Could not retrieve from semantic memory: {e}[/yellow]")
            return ""

    def get_recent_history(self, conversation_id: str, n: int = 2) -> str:
        # --- MODIFIED: Use the new connection method ---
        with self._get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT role, content FROM chat_history WHERE conversation_id = ? ORDER BY timestamp DESC LIMIT ?",
                (conversation_id, n)
            )
            rows = cursor.fetchall()
            if not rows: return ""
            history_lines = [f"- {role.capitalize()}: {content}" for role, content in reversed(rows)]
            return "\n".join(history_lines)

    async def get_structured_memory(self, conversation_id: str, query: str) -> Dict[str, str]:
        semantic_task = self.get_contextual_memory(conversation_id, query)
        recent_task = asyncio.to_thread(self.get_recent_history, conversation_id)
        semantic_mem, recent_mem = await asyncio.gather(semantic_task, recent_task)
        return {"long_term": semantic_mem, "short_term": recent_mem}
    

    # Add these methods to your MemoryManager class (memory_manager.py)

    def delete_conversation(self, conversation_id: str) -> bool:
        """
        Delete a conversation and all its messages.
        Returns True if successful, False otherwise.
        Foreign key constraints ensure chat_history records are deleted automatically.
        """
        try:
            with self._get_db_connection() as conn:
                cursor = conn.cursor()
                
                # Check if conversation exists first
                cursor.execute("SELECT COUNT(*) FROM conversations WHERE conversation_id = ?", (conversation_id,))
                if cursor.fetchone()[0] == 0:
                    console.print(f"[yellow]Conversation {conversation_id} not found[/yellow]")
                    return False
                
                # Delete conversation (cascade will handle chat_history)
                cursor.execute("DELETE FROM conversations WHERE conversation_id = ?", (conversation_id,))
                deleted_conversations = cursor.rowcount
                
                # Also delete from ChromaDB memory collection
                try:
                    # Get all memory entries for this conversation
                    memory_results = self.memory_collection.get(where={"conversation_id": conversation_id})
                    if memory_results['ids']:
                        self.memory_collection.delete(where={"conversation_id": conversation_id})
                        console.print(f"[green]Deleted {len(memory_results['ids'])} memory entries from ChromaDB[/green]")
                except Exception as e:
                    console.print(f"[yellow]Warning: Could not delete from memory collection: {e}[/yellow]")
                
                conn.commit()
                
                if deleted_conversations > 0:
                    console.print(f"[green]✅ Successfully deleted conversation {conversation_id}[/green]")
                    return True
                else:
                    return False
                    
        except Exception as e:
            console.print(f"[red]Error deleting conversation {conversation_id}: {e}[/red]")
            return False

    def get_conversation_stats(self) -> dict:
        """Get statistics about conversations and messages."""
        try:
            with self._get_db_connection() as conn:
                cursor = conn.cursor()
                
                # Count conversations
                cursor.execute("SELECT COUNT(*) FROM conversations")
                total_conversations = cursor.fetchone()[0]
                
                # Count total messages
                cursor.execute("SELECT COUNT(*) FROM chat_history")
                total_messages = cursor.fetchone()[0]
                
                # Count messages by role
                cursor.execute("""
                    SELECT role, COUNT(*) 
                    FROM chat_history 
                    GROUP BY role
                """)
                messages_by_role = dict(cursor.fetchall())
                
                # Get recent activity (conversations with messages in last 7 days)
                cursor.execute("""
                    SELECT COUNT(DISTINCT conversation_id) 
                    FROM chat_history 
                    WHERE timestamp > ?
                """, (time.time() - 7 * 24 * 3600,))
                recent_active_conversations = cursor.fetchone()[0]
                
                return {
                    "total_conversations": total_conversations,
                    "total_messages": total_messages,
                    "messages_by_role": messages_by_role,
                    "recent_active_conversations": recent_active_conversations,
                    "memory_collection_count": self.memory_collection.count()
                }
        except Exception as e:
            console.print(f"[red]Error getting conversation stats: {e}[/red]")
            return {"error": str(e)}

