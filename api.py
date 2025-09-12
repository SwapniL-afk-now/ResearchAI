# router_api.py
"""
FastAPI Application and API Endpoints for Research Assistant Router
Contains all HTTP endpoints and API logic, calling business functions
"""
import os
import logging
import argparse
import asyncio
import time
import traceback
from typing import List, Union, Optional, Dict, Any

from fastapi import FastAPI, UploadFile, HTTPException, BackgroundTasks, File
from fastapi.responses import JSONResponse, HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn

# Import business logic functions
from main import (
    initialize_services, 
    process_pdf_ingestion,
    process_chat_request,
    run_deep_research_background,
    list_deep_research_files,
    delete_deep_research_task,
    delete_document_from_kb,
    list_all_database_files,
    cleanup_database_files,
    get_comprehensive_database_stats,
    reset_all_system_data,
    check_system_health,
    deep_research_tasks,
    console
)

# --- Pydantic Models ---
class DeleteResponse(BaseModel):
    message: str
    deleted_items: Optional[List[str]] = None
    stats: Optional[Dict[str, Any]] = None

class FileInfo(BaseModel):
    filename: str
    filepath: str
    size_mb: float
    created_at: str
    file_type: str

class DeepResearchFileInfo(BaseModel):
    task_id: str
    status: str
    created_at: str
    files: List[FileInfo]
    total_size_mb: float

class DatabaseStats(BaseModel):
    conversations: Dict[str, Any]
    vector_store: Dict[str, Any]
    deep_research: Dict[str, Any]
    disk_usage: Dict[str, float]

class CreateConversationRequest(BaseModel):
    name: str

class ChatRequest(BaseModel):
    pdf_hash: Optional[Union[str, List[str]]] = None
    query: str
    conversation_id: str
    web_search: bool = False
    deep_research: bool = False

class ChatResponse(BaseModel):
    response: str
    intent: Optional[str] = None
    task_id: Optional[str] = None

class DeepResearchStatus(BaseModel):
    task_id: str
    status: str
    progress: float
    estimated_time_remaining: Optional[int] = None
    result: Optional[str] = None

# --- Initialize Services ---
try:
    services = initialize_services()
    console.print("[bold green]✅ API Services initialized successfully[/bold green]")
except Exception as e:
    console.print(f"[bold red]FATAL: Could not initialize services: {e}[/bold red]")
    exit(1)

# --- Create FastAPI App ---
app = FastAPI(title="Research Assistant API", version="2.0")

# Configure CORS for frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- API ENDPOINTS ---

@app.post("/ingest-pdf/")
async def ingest_pdf_endpoint(file: UploadFile = File(...)):
    """Enhanced PDF ingestion with better validation and error handling."""
    console.rule("[bold magenta]API: New PDF Ingestion Request[/bold magenta]")
    
    try:
        if not file.content_type == "application/pdf":
            raise HTTPException(status_code=400, detail="Invalid file type. Only PDF files are accepted.")
        
        pdf_bytes = await file.read()
        filename = file.filename or "unknown_file.pdf"
        
        # Call business logic function
        result = await process_pdf_ingestion(pdf_bytes, filename, services)
        
        if result["status"] == "duplicate":
            return JSONResponse(status_code=200, content=result)
        elif result["status"] == "success":
            return JSONResponse(status_code=201, content=result)
        else:
            raise HTTPException(status_code=500, detail="Unknown processing result")
        
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logging.error(f"PDF Ingestion Error: {e}", exc_info=True)
        console.print(f"[bold red]Error during ingestion: {e}[/bold red]")
        console.print(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"Internal error during PDF processing: {str(e)}")

@app.get("/list-documents/")
async def list_documents_endpoint():
    """List all documents in the knowledge base."""
    console.rule("[bold magenta]API: List Documents Request[/bold magenta]")
    try:
        documents = services['kb_retriever'].list_documents()
        console.print(f"Found {len(documents)} documents in knowledge base")
        return JSONResponse(content={"documents": documents, "count": len(documents)})
    except Exception as e:
        logging.error(f"List Documents Error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to retrieve document list.")

@app.post("/conversations/")
async def create_new_conversation_endpoint(request: CreateConversationRequest):
    """Create a new conversation."""
    console.rule("[bold magenta]API: Create New Conversation[/bold magenta]")
    try:
        conversation_id = services['memory_manager'].create_conversation(name=request.name)
        console.print(f"Created conversation: {conversation_id}")
        return JSONResponse(
            status_code=201,
            content={"conversation_id": conversation_id, "name": request.name}
        )
    except Exception as e:
        logging.error(f"Create Conversation Error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to create conversation.")

@app.get("/conversations/")
async def get_all_conversations_endpoint():
    """Get all conversations."""
    console.rule("[bold magenta]API: List All Conversations[/bold magenta]")
    try:
        conversations = services['memory_manager'].list_conversations()
        return JSONResponse(content={"conversations": conversations})
    except Exception as e:
        logging.error(f"List Conversations Error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to retrieve conversations.")

@app.get("/conversations/{conversation_id}/history")
async def get_conversation_history_endpoint(conversation_id: str):
    """Get conversation history."""
    console.rule(f"[bold magenta]API: Get History for {conversation_id}[/bold magenta]")
    try:
        existing_conversations = services['memory_manager'].list_conversations()
        if conversation_id not in [c['conversation_id'] for c in existing_conversations]:
            raise HTTPException(status_code=404, detail="Conversation not found.")
        
        history = services['memory_manager'].get_conversation_history(conversation_id)
        return JSONResponse(content={"history": history})
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Get History Error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to retrieve history.")

@app.delete("/conversations/{conversation_id}")
async def delete_conversation_endpoint(conversation_id: str):
    """Delete a specific conversation and all its history."""
    console.rule(f"[bold red]API: Delete Conversation {conversation_id}[/bold red]")
    
    try:
        # Validate conversation_id format (basic UUID check)
        if len(conversation_id) != 36 or conversation_id.count('-') != 4:
            raise HTTPException(status_code=400, detail="Invalid conversation ID format.")
        
        # Check if conversation exists first
        existing_conversations = services['memory_manager'].list_conversations()
        conversation_exists = any(c['conversation_id'] == conversation_id for c in existing_conversations)
        
        if not conversation_exists:
            raise HTTPException(status_code=404, detail="Conversation not found.")
        
        # Get conversation name before deletion
        conversation_name = next(
            (c['name'] for c in existing_conversations if c['conversation_id'] == conversation_id), 
            "Unknown"
        )
        
        # Delete the conversation
        success = services['memory_manager'].delete_conversation(conversation_id)
        
        if success:
            console.print(f"[green]✅ Deleted conversation: {conversation_name}[/green]")
            return DeleteResponse(
                message=f"Conversation '{conversation_name}' deleted successfully.",
                deleted_items=[f"Conversation: {conversation_id}", f"Name: {conversation_name}"]
            )
        else:
            raise HTTPException(status_code=500, detail="Failed to delete conversation.")
            
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Delete Conversation Error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to delete conversation: {str(e)}")

@app.get("/deep-research/")
async def list_deep_research_files_endpoint():
    """List all deep research tasks and their associated files."""
    console.rule("[bold magenta]API: List Deep Research Files[/bold magenta]")
    
    try:
        research_files = list_deep_research_files()
        return JSONResponse(content={
            "research_tasks": research_files,
            "total_tasks": len(research_files),
            "total_size_mb": round(sum(task.get("total_size_mb", 0) for task in research_files), 2)
        })
        
    except Exception as e:
        logging.error(f"List Deep Research Files Error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to list deep research files: {str(e)}")

@app.get("/deep-research/{task_id}")
async def get_deep_research_status_endpoint(task_id: str):
    """Get deep research task status."""
    if task_id not in deep_research_tasks:
        raise HTTPException(status_code=404, detail="Research task not found.")
    return JSONResponse(content=deep_research_tasks[task_id])

@app.delete("/deep-research/{task_id}")
async def delete_deep_research_task_endpoint(task_id: str):
    """Delete a deep research task and all its associated files."""
    console.rule(f"[bold red]API: Delete Deep Research Task {task_id}[/bold red]")
    
    try:
        result = delete_deep_research_task(task_id)
        
        return DeleteResponse(
            message=f"Deep research task '{task_id}' deleted successfully.",
            deleted_items=result["deleted_items"],
            stats=result["stats"]
        )
        
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Deep research task not found.")
    except Exception as e:
        logging.error(f"Delete Deep Research Task Error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to delete deep research task: {str(e)}")

@app.delete("/documents/{pdf_hash}")
async def delete_document_endpoint(pdf_hash: str):
    """Delete an uploaded document from the knowledge base."""
    console.rule(f"[bold red]API: Delete Document {pdf_hash[:16]}...[/bold red]")
    
    try:
        result = delete_document_from_kb(pdf_hash, services)
        
        return DeleteResponse(
            message=f"Document deleted successfully.",
            deleted_items=result["deleted_items"],
            stats=result["stats"]
        )
        
    except ConnectionError:
        raise HTTPException(status_code=500, detail="Knowledge Base not connected.")
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logging.error(f"Delete Document Error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to delete document: {str(e)}")

@app.get("/files/")
async def list_database_files_endpoint():
    """List all files in the database and related directories."""
    console.rule("[bold magenta]API: List Database Files[/bold magenta]")
    
    try:
        result = list_all_database_files()
        return JSONResponse(content=result)
        
    except Exception as e:
        logging.error(f"List Database Files Error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to list database files: {str(e)}")

@app.delete("/files/cleanup")
async def cleanup_database_files_endpoint():
    """Clean up temporary and cache files from the database directories."""
    console.rule("[bold red]API: Cleanup Database Files[/bold red]")
    
    try:
        deleted_items = cleanup_database_files()
        
        return DeleteResponse(
            message="Database cleanup completed successfully.",
            deleted_items=deleted_items
        )
        
    except Exception as e:
        logging.error(f"Cleanup Database Files Error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to cleanup database files: {str(e)}")

@app.get("/database/stats")
async def get_database_statistics_endpoint():
    """Get comprehensive statistics about the database and storage."""
    console.rule("[bold magenta]API: Get Database Statistics[/bold magenta]")
    
    try:
        stats = get_comprehensive_database_stats(services)
        return JSONResponse(content=stats)
        
    except Exception as e:
        logging.error(f"Get Database Statistics Error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to get database statistics: {str(e)}")

@app.delete("/files/reset-all")
async def reset_all_data_endpoint():
    """DANGER: Reset all data including vector database, conversations, and files."""
    console.rule("[bold red]API: RESET ALL DATA - DANGER ZONE[/bold red]")
    
    try:
        deleted_items = reset_all_system_data(services)
        
        return DeleteResponse(
            message="ALL DATA RESET COMPLETED - Everything has been deleted and reset to initial state.",
            deleted_items=deleted_items,
            stats={
                "reset_timestamp": time.time(),
                "categories_reset": len(deleted_items)
            }
        )
        
    except Exception as e:
        logging.error(f"Reset All Data Error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to reset all data: {str(e)}")

@app.delete("/conversations/batch")
async def delete_multiple_conversations_endpoint(conversation_ids: List[str]):
    """Delete multiple conversations in batch."""
    console.rule("[bold red]API: Batch Delete Conversations[/bold red]")
    
    try:
        if len(conversation_ids) > 50:
            raise HTTPException(status_code=400, detail="Cannot delete more than 50 conversations at once.")
        
        deleted_items = []
        failed_items = []
        
        for conv_id in conversation_ids:
            try:
                success = services['memory_manager'].delete_conversation(conv_id)
                if success:
                    deleted_items.append(conv_id)
                else:
                    failed_items.append(f"{conv_id}: Not found")
            except Exception as e:
                failed_items.append(f"{conv_id}: {str(e)}")
        
        return DeleteResponse(
            message=f"Batch deletion completed. {len(deleted_items)} deleted, {len(failed_items)} failed.",
            deleted_items=deleted_items,
            stats={
                "successful_deletions": len(deleted_items),
                "failed_deletions": len(failed_items),
                "failed_items": failed_items
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Batch Delete Conversations Error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to batch delete conversations: {str(e)}")

@app.get("/system/health")
async def system_health_check_endpoint():
    """Check the health of all system components."""
    try:
        health_status = check_system_health(services)
        
        if health_status["overall_status"] == "unhealthy":
            return JSONResponse(status_code=500, content=health_status)
        else:
            return JSONResponse(content=health_status)
        
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"overall_status": "unhealthy", "error": str(e)}
        )

@app.post("/chat/")
async def chat_with_document_endpoint(request: ChatRequest, background_tasks: BackgroundTasks):
    """Non-streaming chat endpoint."""
    console.rule(f"[bold magenta]API: New Chat Request[/bold magenta]")
    
    try:
        # Convert request to dict for processing
        chat_data = {
            'query': request.query,
            'pdf_hash': request.pdf_hash,
            'conversation_id': request.conversation_id,
            'web_search': request.web_search,
            'deep_research': request.deep_research
        }
        
        # Call business logic function
        result = await process_chat_request(chat_data, services)
        
        # Handle deep research case (needs background task)
        if result.get("type") == "deep_research":
            task_id = result["task_id"]
            # Add background task
            background_tasks.add_task(
                run_deep_research_background, 
                task_id, 
                request.query, 
                request.conversation_id,
                services['memory_manager']
            )
            return ChatResponse(
                response=result["response"],
                intent=result["intent"],
                task_id=task_id
            )
        
        # Handle regular responses
        return ChatResponse(
            response=result["response"],
            intent=result.get("intent")
        )
            
    except HTTPException:
        raise
    except ConnectionError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logging.error(f"Chat Error: {e}", exc_info=True)
        console.print(f"[red]Error in chat: {e}[/red]")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/", response_class=HTMLResponse)
async def serve_frontend():
    """Serve the frontend HTML."""
    try:
        with open("frontend.html", "r", encoding="utf-8") as f:
            html_content = f.read()
        return HTMLResponse(content=html_content)
    except FileNotFoundError:
        return HTMLResponse(
            content="<h1>Research Assistant API</h1><p>Frontend HTML file not found. Please access the API documentation at <a href='/docs'>/docs</a></p>",
            status_code=404
        )

# --- Application Startup ---
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the Integrated Research Assistant")
    parser.add_argument("--host", default="0.0.0.0", help="Host to bind to")
    parser.add_argument("--port", type=int, default=8000, help="Port to bind to")
    parser.add_argument("--reload", action="store_true", help="Enable auto-reload on code changes")
    args = parser.parse_args()
    
    console.print(f"[bold green]Starting Integrated Research Assistant API[/bold green]")
    console.print(f"[bold cyan]Access the application at: http://localhost:{args.port}[/bold cyan]")
    console.print(f"[bold cyan]API documentation at: http://localhost:{args.port}/docs[/bold cyan]")
    if args.reload:
        console.print(f"[bold yellow]Auto-reload is enabled - watching for file changes[/bold yellow]")
    
    uvicorn.run(
        "router_api:app" if args.reload else app,
        host=args.host,
        port=args.port,
        reload=args.reload
    )