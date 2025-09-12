# # utils.py
# """
# Contains general-purpose utility functions used by the main application.
# """
# import re
# import logging
# import fitz  # PyMuPDF

# def convert_pdf_bytes_to_markdown(pdf_bytes: bytes, filename: str) -> str:
#     """
#     Converts a PDF from in-memory bytes to a structured Markdown string.
#     Uses font size heuristics to identify potential headers.

#     Args:
#         pdf_bytes: The byte content of the PDF file.
#         filename: The original name of the file, used for logging.

#     Returns:
#         A string containing the converted Markdown text.

#     Raises:
#         ValueError: If text extraction from the PDF fails.
#     """
#     logging.info(f"Converting '{filename}' from PDF bytes to Markdown...")
#     try:
#         doc = fitz.open(stream=pdf_bytes, filetype="pdf")
#         markdown_content = []
#         for page in doc:
#             blocks = page.get_text("dict", flags=fitz.TEXTFLAGS_SEARCH)["blocks"]
#             for block in blocks:
#                 if block['type'] == 0:  # Text block
#                     for line in block["lines"]:
#                         line_text = " ".join(span['text'] for span in line['spans']).strip()
#                         if not line_text:
#                             continue
                        
#                         is_header = False
#                         if len(line['spans']) > 0:
#                             font_size = line['spans'][0]['size']
#                             # Heuristic for identifying headers
#                             if font_size > 14 and len(line_text.split()) < 10 and not line_text.endswith('.'):
#                                 is_header = True
                        
#                         line_text = line_text.replace("*", "").replace("#", "")
#                         if is_header:
#                             markdown_content.append(f"\n## {line_text}\n")
#                         else:
#                             markdown_content.append(line_text)
                            
#         full_text = "\n".join(markdown_content)
#         if not full_text.strip():
#             raise ValueError("Extracted text is empty. The PDF may be image-based or corrupt.")
            
#         return re.sub(r'\n{3,}', '\n\n', full_text)
#     except Exception as e:
#         logging.error(f"Critical error converting '{filename}' to Markdown: {e}", exc_info=True)
#         # Re-raise as a more specific exception for the API to catch
#         raise ValueError(f"Failed to process PDF file '{filename}': {e}")


# utils/utils.py
"""
Utility functions for PDF processing and text extraction.
Enhanced with better PDF to markdown conversion.
"""
import io
import re
import logging
from typing import Optional, List, Tuple
import fitz  # PyMuPDF
from rich.console import Console

console = Console()

def clean_text(text: str) -> str:
    """
    Clean and normalize extracted text from PDF.
    """
    # Fix common PDF extraction issues
    text = re.sub(r'ï¬', 'fi', text)  # Fix ligatures
    text = re.sub(r'ï¬‚', 'fl', text)
    text = re.sub(r'â€™', "'", text)
    text = re.sub(r'â€œ|â€', '"', text)
    text = re.sub(r'â€"', '—', text)
    text = re.sub(r'â€¦', '...', text)
    
    # Remove excessive whitespace while preserving paragraph structure
    text = re.sub(r'\n{4,}', '\n\n\n', text)
    text = re.sub(r'[ \t]+', ' ', text)
    
    # Remove page numbers (common patterns)
    text = re.sub(r'^\s*\d+\s*$', '', text, flags=re.MULTILINE)
    text = re.sub(r'^Page \d+.*$', '', text, flags=re.MULTILINE)
    
    # Remove header/footer artifacts
    text = re.sub(r'^[-_]{3,}\s*$', '', text, flags=re.MULTILINE)
    
    return text.strip()

def detect_document_structure(text: str) -> dict:
    """
    Detect common academic paper structures and sections.
    """
    structure = {
        'has_abstract': False,
        'has_introduction': False,
        'has_methodology': False,
        'has_results': False,
        'has_conclusion': False,
        'has_references': False,
        'sections': []
    }
    
    # Common section patterns in academic papers
    section_patterns = {
        'abstract': r'(?i)^abstract\s*$|^summary\s*$',
        'introduction': r'(?i)^1\.?\s*introduction|^introduction\s*$',
        'methodology': r'(?i)^methodology|^methods|^materials and methods',
        'results': r'(?i)^results|^findings|^experimental results',
        'conclusion': r'(?i)^conclusion|^conclusions|^summary and conclusions',
        'references': r'(?i)^references|^bibliography|^works cited'
    }
    
    lines = text.split('\n')
    for i, line in enumerate(lines):
        line = line.strip()
        for section_name, pattern in section_patterns.items():
            if re.match(pattern, line):
                structure[f'has_{section_name}'] = True
                structure['sections'].append({
                    'name': section_name,
                    'line_number': i,
                    'header': line
                })
    
    return structure

def extract_title_from_first_page(text: str) -> Optional[str]:
    """
    Try to extract the paper title from the first part of the text.
    """
    # Take first 1000 characters
    first_chunk = text[:1000]
    lines = first_chunk.split('\n')
    
    # Look for title patterns (usually in first few lines, often in caps or title case)
    for line in lines[:10]:
        line = line.strip()
        # Skip empty lines and very short lines
        if len(line) < 10 or len(line) > 200:
            continue
        # Skip lines that look like headers/footers
        if re.match(r'^\d+$', line) or 'page' in line.lower():
            continue
        # Check if line has title-like characteristics
        words = line.split()
        if len(words) >= 3:
            # Count capitalized words
            cap_words = sum(1 for w in words if w and w[0].isupper())
            if cap_words >= len(words) * 0.5:  # At least 50% capitalized
                return line
    
    return None

def convert_pdf_bytes_to_markdown(pdf_bytes: bytes, filename: str = "document.pdf") -> str:
    """
    Enhanced PDF to Markdown conversion with better structure preservation.
    """
    try:
        console.print(f"[cyan]Converting PDF '{filename}' to markdown...[/cyan]")
        
        # Open PDF with PyMuPDF
        pdf_document = fitz.open(stream=pdf_bytes, filetype="pdf")
        
        # Extract text with structure preservation
        full_text = []
        total_pages = len(pdf_document)
        
        console.print(f"Processing {total_pages} pages...")
        
        for page_num, page in enumerate(pdf_document, 1):
            # Extract text from page
            page_text = page.get_text()
            
            # Add page separator for context
            if page_num > 1:
                full_text.append("\n\n---\n\n")  # Markdown separator
            
            # Clean the page text
            cleaned_page = clean_text(page_text)
            
            if cleaned_page:
                # Try to detect if this is the first page with title
                if page_num == 1:
                    title = extract_title_from_first_page(cleaned_page)
                    if title:
                        # Format title as markdown header
                        full_text.append(f"# {title}\n\n")
                        # Remove title from the page text to avoid duplication
                        cleaned_page = cleaned_page.replace(title, '', 1).strip()
                
                full_text.append(cleaned_page)
        
        pdf_document.close()
        
        # Combine all text
        combined_text = ''.join(full_text)
        
        # Detect document structure
        structure = detect_document_structure(combined_text)
        
        # Post-process to add markdown formatting for detected sections
        if structure['sections']:
            console.print(f"[green]Detected {len(structure['sections'])} sections in the document[/green]")
            
            # Add markdown headers for detected sections
            for section in structure['sections']:
                section_header = section['header']
                # Convert to markdown header (## for main sections)
                markdown_header = f"## {section_header}"
                combined_text = combined_text.replace(section_header, markdown_header, 1)
        
        # Final cleaning
        combined_text = clean_text(combined_text)
        
        # Ensure text is not empty
        if not combined_text.strip():
            raise ValueError("No text could be extracted from the PDF")
        
        console.print(f"[green]✓ Successfully converted PDF to markdown ({len(combined_text)} characters)[/green]")
        
        # Add metadata header
        metadata_header = f"""---
source_file: {filename}
pages: {total_pages}
has_abstract: {structure['has_abstract']}
has_references: {structure['has_references']}
sections_detected: {len(structure['sections'])}
---

"""
        
        return metadata_header + combined_text
        
    except Exception as e:
        console.print(f"[red]Error converting PDF to markdown: {e}[/red]")
        logging.error(f"PDF conversion error for {filename}: {e}", exc_info=True)
        
        # Fallback: try basic text extraction
        try:
            console.print("[yellow]Attempting fallback text extraction...[/yellow]")
            pdf_document = fitz.open(stream=pdf_bytes, filetype="pdf")
            fallback_text = ""
            for page in pdf_document:
                fallback_text += page.get_text() + "\n"
            pdf_document.close()
            
            if fallback_text.strip():
                return clean_text(fallback_text)
        except:
            pass
        
        raise ValueError(f"Failed to extract text from PDF: {str(e)}")

def validate_markdown_content(markdown_text: str) -> Tuple[bool, List[str]]:
    """
    Validate the quality of extracted markdown content.
    Returns (is_valid, list_of_issues)
    """
    issues = []
    
    # Check minimum length
    if len(markdown_text) < 500:
        issues.append("Document is too short (less than 500 characters)")
    
    # Check if mostly garbled text
    readable_chars = sum(1 for c in markdown_text if c.isalnum() or c.isspace())
    total_chars = len(markdown_text)
    if total_chars > 0:
        readability_ratio = readable_chars / total_chars
        if readability_ratio < 0.7:
            issues.append(f"Low readability ratio: {readability_ratio:.2%}")
    
    # Check for common PDF extraction failures
    if markdown_text.count('�') > 10:
        issues.append("Contains many unrecognized characters")
    
    # Check if it has reasonable word structure
    words = markdown_text.split()
    if len(words) < 100:
        issues.append("Document contains very few words")
    
    # Check average word length (should be reasonable for English text)
    if words:
        avg_word_length = sum(len(w) for w in words) / len(words)
        if avg_word_length < 3 or avg_word_length > 15:
            issues.append(f"Unusual average word length: {avg_word_length:.1f}")
    
    is_valid = len(issues) == 0
    return is_valid, issues


