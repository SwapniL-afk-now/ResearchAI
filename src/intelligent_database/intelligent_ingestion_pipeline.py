# intelligent_ingestion_pipeline.py
import os
import re
import asyncio
import json
import math
from typing import List, Dict, Any, Tuple, Optional
from collections import Counter

# Environment and pretty printing
from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

# Real Vector Database and Embeddings Model
import chromadb
import google.generativeai as genai
# --- MODIFIED: Import the ChromaDB embedding function utility ---
from chromadb.utils import embedding_functions

# --- Configuration ---
load_dotenv()
console = Console()

# Semantic labels for research papers
SEMANTIC_LABELS = [
    "title_and_authors", "abstract", "keywords", "introduction", "background",
    "problem_statement", "literature_review", "theoretical_framework",
    "methodology", "experimental_setup", "results", "discussion", "analysis",
    "limitations", "future_work", "conclusion", "acknowledgements",
    "references", "appendices", "unknown"
]

PROCESSED_FILES_LOG = "processed_files.log"
CONCURRENCY_LIMIT = 5


# --- Pattern Library for classification ---
class PatternLibrary:
    """Comprehensive pattern library for academic paper sections."""

    CONTENT_INDICATORS = {
        'title_and_authors': {
            'keywords': ['university', 'institute', 'department', 'email', '@',
                         'ieee', 'acm', 'senior member', 'member', 'fellow',
                         'affiliation', 'correspondence', 'author'],
            'patterns': [r'\b[A-Z][a-z]+\s+[A-Z][a-z]+\b.*\b(?:University|Institute)\b'],
            'weight': 2.0
        },
        'abstract': {
            'keywords': ['this paper', 'we present', 'we propose', 'this work',
                         'this study', 'in this paper', 'this article', 'we introduce',
                         'novel', 'approach', 'method', 'framework'],
            'patterns': [r'\bthis\s+(?:paper|work|study|article)\s+(?:presents?|proposes?|introduces?)\b'],
            'weight': 3.0
        },
        'keywords': {
            'keywords': ['keywords', 'index terms', 'key words'],
            'patterns': [r'(?:keywords?|index\s+terms?).*?[;,]'],
            'weight': 5.0
        },
        'introduction': {
            'keywords': ['recently', 'in recent years', 'has become', 'increasingly',
                         'motivation', 'contribution', 'organized as follows', 'rest of',
                         'section', 'background', 'problem'],
            'patterns': [r'\b(?:rest\s+of\s+(?:the\s+)?paper|organized\s+as\s+follows)\b'],
            'weight': 2.0
        },
        'literature_review': {
            'keywords': ['et al', 'proposed', 'presented', 'introduced', 'developed',
                         'authors', 'study', 'research', 'work by', 'approach by',
                         'method by', 'investigated', 'examined', 'explored'],
            'patterns': [r'\b\w+\s+et\s+al\.?\s*\[\d+\]', r'\b(?:proposed|presented)\s+(?:by|in)\s*\[\d+\]'],
            'weight': 2.5
        },
        'methodology': {
            'keywords': ['algorithm', 'procedure', 'step', 'phase', 'process',
                         'technique', 'model', 'architecture', 'framework', 'equation',
                         'formula', 'defined as', 'denoted', 'represented', 'computed'],
            'patterns': [r'(?:Algorithm|Procedure)\s+\d+', r'(?:Equation|Eq\.? )\s*\(?[\d]+\)?'],
            'weight': 2.0
        },
        'experimental_setup': {
            'keywords': ['dataset', 'data', 'experiment', 'setup', 'parameters',
                         'hyperparameters', 'configuration', 'settings', 'training',
                         'validation', 'test', 'split', 'epochs', 'batch size',
                         'learning rate', 'optimizer'],
            'patterns': [r'\b(?:training|validation|test)\s+(?:set|data|dataset)\b'],
            'weight': 2.0
        },
        'results': {
            'keywords': ['table', 'figure', 'shows', 'demonstrates', 'indicates',
                         'reveals', 'observed', 'found', 'accuracy', 'precision',
                         'recall', 'f1-score', 'performance', 'improvement', 'achieved',
                         'obtained', 'measured', 'compared'],
            'patterns': [r'(?:Table|Figure|Fig\.? )\s+\d+', r'\b\d+\.?\d*\s*%'],
            'weight': 2.5
        },
        'discussion': {
            'keywords': ['these results', 'this suggests', 'implies', 'indicates that',
                         'interpretation', 'significance', 'furthermore', 'moreover',
                         'however', 'although', 'despite', 'limitation', 'finding'],
            'patterns': [r'\b(?:these|our)\s+(?:results?|findings?)\s+(?:suggest|indicate|show)\b'],
            'weight': 2.0
        },
        'conclusion': {
            'keywords': ['in conclusion', 'to conclude', 'we have presented', 'we have shown',
                         'summary', 'future work', 'future research', 'in this paper',
                         'we presented', 'we proposed', 'main contribution'],
            'patterns': [r'\b(?:in\s+)?conclusions?\b', r'\bfuture\s+(?:work|research|directions?)\b'],
            'weight': 2.5
        },
        'acknowledgements': {
            'keywords': ['thank', 'grateful', 'acknowledge', 'support', 'funding',
                         'grant', 'supported by', 'funded by'],
            'patterns': [r'\b(?:thank|grateful|acknowledge)\b'],
            'weight': 3.0
        },
        'references': {
            'keywords': ['doi', 'isbn', 'pp.', 'vol.', 'no.', 'ieee', 'acm',
                         'proceedings', 'conference', 'journal', 'transactions'],
            'patterns': [r'^\[\d+\]', r'\bdoi:\s*[\d.\/]+', r'\bpp\.\s*\d+[-–]\d+'],
            'weight': 4.0
        }
    }


# --- Preprocessing ---
class DocumentProcessor:
    """Preprocess document text (light cleaning only)."""
    def preprocess_text(self, text: str) -> str:
        text = re.sub(r'\n{4,}', '\n\n\n', text)
        text = re.sub(r'[ \t]+', ' ', text)
        text = re.sub(r'^\s*\d+\s*$', '', text, flags=re.MULTILINE)
        text = re.sub(r'^[-_]{3,}\s*$', '', text, flags=re.MULTILINE)
        text = re.sub(r'ﬁ', 'fi', text)
        text = re.sub(r'ﬂ', 'fl', text)
        return text.strip()


# --- Classifier ---
class AdvancedSectionClassifier:
    """Chunk-level semantic classifier."""
    def __init__(self):
        self.pattern_lib = PatternLibrary()

    def classify_single(self, title: str, content: str, hint: Optional[str],
                       position_ratio: float, prev_label: Optional[str]) -> Tuple[str, float]:
        scores = {}
        content_lower = content.lower()
        word_count = len(content.split())

        for label, indicators in self.pattern_lib.CONTENT_INDICATORS.items():
            score = 0.0
            score += sum(1 for kw in indicators['keywords'] if kw in content_lower) * indicators['weight']
            for pattern in indicators['patterns']:
                if re.search(pattern, content[:1000], re.IGNORECASE):
                    score += indicators['weight'] * 2
                if re.search(pattern, title, re.IGNORECASE):
                    score += indicators['weight'] * 3
            if label == 'abstract' and position_ratio < 0.2: score *= 1.5
            elif label == 'introduction' and position_ratio < 0.3: score *= 1.3
            elif label == 'conclusion' and position_ratio > 0.7: score *= 1.5
            elif label == 'references' and position_ratio > 0.8: score *= 2.0
            if label == 'keywords' and word_count > 100: score *= 0.3
            elif label == 'abstract' and (word_count < 50 or word_count > 500): score *= 0.5
            scores[label] = score

        if not scores or max(scores.values()) < 1.0:
            return 'unknown', 0.1

        best_label = max(scores, key=scores.get)
        confidence = min(scores[best_label] / 20.0, 1.0)
        return best_label, confidence


# --- Chunking ---
def chunk_text(text: str, chunk_size: int = 400, overlap: int = 50) -> List[str]:
    words = text.split()
    if not words: return []
    chunks, start = [], 0
    while start < len(words):
        end = min(start + chunk_size, len(words))
        chunks.append(" ".join(words[start:end]))
        if end >= len(words): break
        start = end - overlap
    return chunks


# --- Label smoothing ---
def smooth_labels(labels, confidences, min_conf_edge: float = 0.6, max_conf_mid: float = 0.5):
    if len(labels) < 3: return labels
    smoothed = labels[:]
    for i in range(1, len(labels) - 1):
        left, mid, right = labels[i-1], labels[i], labels[i+1]
        if left == right != mid and max(confidences[i-1], confidences[i+1]) >= min_conf_edge and confidences[i] <= max_conf_mid:
            smoothed[i] = left
    return smoothed


# --- Vector Store (MODIFIED) ---
class VectorStoreManager:
    def __init__(self, path: str = "chroma_db", collection_name: str = "research_papers"):
        self.api_key = os.getenv("GOOGLE_API_KEY")
        if not self.api_key:
            raise ValueError("GOOGLE_API_KEY environment variable not set.")
            
        try:
            genai.configure(api_key=self.api_key)
            console.print("[green]✓ Google Gemini API configured[/green]")
        except Exception as e:
            console.print(f"[red]Failed to configure Gemini API: {e}[/red]")
            raise
        
        # --- NEW: Instantiate the embedding function for ChromaDB ---
        # This ensures the collection is permanently associated with the correct model.
        # Task type 'retrieval_document' is used for indexing/ingestion.
        self.embedding_function = embedding_functions.GoogleGenerativeAiEmbeddingFunction(
            api_key=self.api_key,
            model_name="models/text-embedding-004",
            task_type="retrieval_document"
        )
        
        self.client = chromadb.PersistentClient(path=path)
        
        # --- MODIFIED: Pass the embedding function when creating/getting the collection ---
        self.collection = self.client.get_or_create_collection(
            name=collection_name,
            embedding_function=self.embedding_function
        )
        console.print(f"[green]✓ Vector DB initialized with collection '{collection_name}' ({self.collection.count()} docs). Using Google Gemini embeddings.[/green]")
        self._lock = asyncio.Lock()

    async def add(self, content_chunk: str, metadata: Dict[str, Any], chunk_index: int):
        """
        Add chunk to vector store. ChromaDB will now handle embedding generation automatically.
        """
        # --- REMOVED: Manual embedding generation is no longer needed. ---
        
        safe_title = re.sub(r'[^a-zA-Z0-9_-]', '', metadata.get('paper_title', '') or '').replace(' ', '_')
        if not safe_title: safe_title = "unknown_doc"
        doc_id = f"{safe_title[:30]}_{metadata.get('semantic_label','unknown')}_{chunk_index}"

        # Sanitize metadata before adding
        meta_clean = {str(k): v for k, v in metadata.items()}

        async with self._lock:
            try:
                # --- MODIFIED: We now add DOCUMENTS, not embeddings. Chroma handles the rest. ---
                self.collection.add(
                    ids=[doc_id],
                    documents=[content_chunk],
                    metadatas=[meta_clean]
                )
                
                panel_content = (
                    f"[bold cyan]Content Preview:[/bold cyan] {content_chunk[:300]}...\n\n"
                    f"[bold cyan]Metadata:[/bold cyan]\n"
                    f"  - [i]Paper Title:[/i] {meta_clean.get('paper_title', 'N/A')}\n"
                    f"  - [i]Source File:[/i] {meta_clean.get('source_file_path', 'N/A')}\n"
                    f"  - [i]Semantic Label:[/i] [bold magenta]{meta_clean.get('semantic_label', 'unknown')}[/bold magenta]"
                )
                console.print(Panel(panel_content, title=f"VECTOR DB: Ingested Chunk (ID: {doc_id})", border_style="green"))

            except Exception as e:
                console.print(f"[yellow]Warning: Could not add chunk {doc_id}: {e}[/yellow]")


# --- Helpers and Processing (Unchanged) ---
async def analyze_chunks(chunks: List[str], classifier: AdvancedSectionClassifier) -> Tuple[List[str], List[float]]:
    labels, confidences = [], []
    for i, chunk in enumerate(chunks):
        position_ratio = i / max(len(chunks) - 1, 1)
        prev_label = labels[-1] if labels else None
        label, confidence = classifier.classify_single(
            title=f"Chunk {i+1}", content=chunk, hint=None, position_ratio=position_ratio, prev_label=prev_label
        )
        labels.append(label)
        confidences.append(float(confidence))
    return labels, confidences

def format_preview_dict(chunk_index: int, label_before: str, label_after: str, confidence: float, chunk_text: str) -> Dict[str, Any]:
    preview = chunk_text.strip().replace("\n", " ")
    preview_short = (preview[:300] + "...") if len(preview) > 300 else preview
    return {"chunk_index": chunk_index, "label_before": label_before, "label_after": label_after, "confidence": float(confidence), "preview": preview_short}

async def process_markdown_file(file_path: str, vector_store: VectorStoreManager, save_preview_json: bool = True):
    console.rule(f"[bold blue]Processing: {os.path.basename(file_path)}[/bold blue]")
    try:
        with open(file_path, 'r', encoding='utf-8') as f: content = f.read()
    except Exception as e:
        console.print(f"[red]Error reading file: {e}[/red]"); raise
    paper_title = os.path.basename(file_path).replace('.md', '').replace('_', ' ')
    processor, classifier = DocumentProcessor(), AdvancedSectionClassifier()
    text = processor.preprocess_text(content)
    if not text.strip():
        console.print("[yellow]Empty document after preprocessing; skipping.[/yellow]"); return
    chunks = chunk_text(text)
    if not chunks:
        console.print("[yellow]No chunks produced (document too small?); skipping.[/yellow]"); return
    console.print(f"[cyan]Chunked document into {len(chunks)} chunks[/cyan]")
    labels_before, confidences = await analyze_chunks(chunks, classifier)
    
    # Optional: Display classification previews (can be commented out for speed)
    table = Table(title="Chunk Classifications (Before Smoothing)")
    table.add_column("#"), table.add_column("Label"), table.add_column("Conf"), table.add_column("Preview")
    for i, (lab, conf, chunk) in enumerate(zip(labels_before, confidences, chunks), 1):
        table.add_row(f"{i}", lab, f"{conf:.2f}", chunk.strip().replace('\n', ' ')[:100] + '...')
    console.print(table)
    
    labels_after = smooth_labels(labels_before[:], confidences)
    
    console.rule("[bold]Ingesting Chunks into Vector DB[/bold]")
    ingestion_tasks = []
    for i, (chunk, lab, conf) in enumerate(zip(chunks, labels_after, confidences)):
        metadata = {"paper_title": paper_title, "source_file_path": file_path, "semantic_label": lab, "confidence": float(conf), "original_header": "N/A", "section_index": i + 1}
        task = vector_store.add(chunk, metadata, i)
        ingestion_tasks.append(task)
    await asyncio.gather(*ingestion_tasks)
    console.print(f"[green]✓ Finished ingesting {len(chunks)} chunks for this file.[/green]")

async def process_file_with_semaphore(semaphore: asyncio.Semaphore, file_path: str, vector_store: VectorStoreManager):
    async with semaphore:
        await process_markdown_file(file_path, vector_store)

def find_markdown_files(directory: str) -> List[str]:
    return [os.path.join(root, file) for root, _, files in os.walk(directory) for file in files if file.endswith('.md')]

def load_processed_files(log_path: str) -> set:
    if not os.path.exists(log_path): return set()
    with open(log_path, 'r') as f: return {line.strip() for line in f}

def log_processed_files(log_path: str, file_paths: List[str]):
    with open(log_path, 'a') as f:
        for path in file_paths: f.write(f"{path}\n")

# --- Main ---
async def main(directory: str = "output"):
    if not os.getenv("GOOGLE_API_KEY"):
        console.print("[red]ERROR: GOOGLE_API_KEY not set[/red]"); return
    vector_store = VectorStoreManager()
    console.rule("[bold]Starting Processing Pipeline[/bold]")
    processed_files = load_processed_files(PROCESSED_FILES_LOG)
    files_to_process = [f for f in find_markdown_files(directory) if f not in processed_files]
    if not files_to_process:
        console.print("[yellow]No new files to process[/yellow]"); return
    console.print(f"[green]Found {len(files_to_process)} file(s) to process. Concurrency limit: {CONCURRENCY_LIMIT}[/green]")
    semaphore = asyncio.Semaphore(CONCURRENCY_LIMIT)
    tasks = [process_file_with_semaphore(semaphore, file, vector_store) for file in files_to_process]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    successfully_processed = [file for file, result in zip(files_to_process, results) if not isinstance(result, Exception)]
    for file, result in zip(files_to_process, results):
        if isinstance(result, Exception): console.print(f"[red]✗ FAILED: {file} - {result}[/red]")
        else: console.print(f"[bold green]✓ SUCCESS: {file}[/bold green]")
    if successfully_processed: log_processed_files(PROCESSED_FILES_LOG, successfully_processed)
    console.rule("[bold green]Pipeline Complete[/bold green]")
    console.print(f"[green]Total documents in vector DB: {vector_store.collection.count()}[/green]")

if __name__ == "__main__":
    console.print("[bold]Important: If you have an existing 'chroma_db' directory from the old version, it is highly recommended to delete it before running this script to avoid dimension conflicts.[/bold]")
    asyncio.run(main())