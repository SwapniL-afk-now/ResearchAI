# intent_router.py
"""
A dedicated module for classifying user intent. Contains the IntentDetector class.
Can be run standalone for testing purposes.

ENHANCED VERSION: Defaults to 'normal' intent and switches to document-based intents 
only when PDFs are present. Web search is controlled by external flags, not intent detection.
"""
import os
import json
import asyncio
from dotenv import load_dotenv
import google.generativeai as genai
from rich.console import Console
from rich.panel import Panel

# --- Configuration ---
load_dotenv()
console = Console()

class IntentDetector:
    """
    An intelligent router that uses the Gemini API to classify a user's query
    into one of several predefined intents. Enhanced version with PDF context awareness.
    
    Web search is NOT handled by intent detection - it's controlled by external flags.
    """
    
    # Document-based intents that require PDF context
    DOCUMENT_BASED_INTENTS = ["summarize", "compare", "understand", "innovate", "debate", "extract", "code", "prove"]
    
    # Default conversational intent (uses Wikipedia + Gemini knowledge)
    DEFAULT_INTENT = "normal"
    
    # All predefined intents (web search removed from intent detection)
    PREDEFINED_INTENTS = DOCUMENT_BASED_INTENTS + [DEFAULT_INTENT]

    def __init__(self):
        try:
            # Check for API key during initialization of this specific service
            if not os.getenv("GOOGLE_API_KEY"):
                raise ValueError("GOOGLE_API_KEY is not set in the environment.")
            genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))
            self.model = genai.GenerativeModel('gemini-1.5-flash-latest')
            console.print("[green]✓ Enhanced IntentDetector initialized successfully (Web search controlled by flags).[/green]")
        except Exception as e:
            console.print(f"[bold red]Fatal Error: Could not configure IntentDetector: {e}[/bold red]")
            raise

    def _build_prompt_with_pdf_context(self, user_query: str) -> str:
        """Build prompt for intent detection when PDF documents are available."""
        prompt = f"""
You are an expert intent router for a research assistant AI. The user has PDF documents available in their knowledge base.

Your task is to analyze the user's query and classify it into ONE of the following predefined intents:

**Document-Based Intents** (require PDF context):
- summarize: User wants key points, overview, or summary of document(s)
- compare: User wants to compare multiple documents, concepts, or approaches  
- understand: User wants detailed explanation or clarification of concepts from documents
- innovate: User wants creative ideas, improvements, solutions, or novel approaches based on documents
- debate: User wants arguments for/against something, pros/cons, or different perspectives
- extract: User wants specific data, facts, numbers, or information extracted from documents
- code: User wants code generation, programming help, or technical implementation
- prove: User wants mathematical proofs, logical reasoning, or step-by-step demonstrations

**General Conversational Intent:**
- normal: General questions, conversations, or requests that don't specifically require document analysis

**Important Notes:**
- Web search is NOT controlled by intent detection - it's handled by external flags
- If the query could work with OR without documents, prefer document-based intents since PDFs are available
- Only choose "normal" if the query is clearly conversational and doesn't benefit from document analysis

**Instructions:**
1. Read the "User Query" carefully
2. Choose the single best intent that matches the user's goal
3. Since PDFs are available, prioritize document-based intents when the query could benefit from document analysis
4. You MUST respond with ONLY a valid JSON object
5. The JSON object must have a single key "intent" with the chosen intent as its string value

**Examples:**
User Query: "Give me the key points of this paper"
{{ "intent": "summarize" }}

User Query: "How does this method differ from the classic approach?"
{{ "intent": "compare" }}

User Query: "Can you explain the algorithm in section 3.2 in simple terms?"
{{ "intent": "understand" }}

User Query: "What are some ways to improve the model's efficiency?"
{{ "intent": "innovate" }}

User Query: "Argue for and against using this approach"
{{ "intent": "debate" }}

User Query: "List all the BLEU scores mentioned in the paper"
{{ "intent": "extract" }}

User Query: "Write a Python function based on this algorithm"
{{ "intent": "code" }}

User Query: "Show me the mathematical proof for this theorem"
{{ "intent": "prove" }}

User Query: "Hello, how are you?"
{{ "intent": "normal" }}

User Query: "What is machine learning?"
{{ "intent": "normal" }}

---
**User Query:**
"{user_query}"
"""
        return prompt

    def _build_prompt_without_pdf_context(self, user_query: str) -> str:
        """Build prompt for intent detection when NO PDF documents are available."""
        prompt = f"""
You are an expert intent router for a research assistant AI. The user does NOT have any PDF documents available.

Your task is to analyze the user's query and classify it into ONE intent:

**Available Intent:**
- normal: All queries default to normal since no documents are available

**Instructions:**
1. Since no PDF documents are available, ALL queries should be classified as "normal"
2. The system will handle the query using Wikipedia research + AI knowledge
3. Web search is controlled by external flags, not by intent detection
4. You MUST respond with ONLY a valid JSON object
5. The JSON object must have a single key "intent" with "normal" as the value

**Examples:**
User Query: "Tell me about machine learning"
{{ "intent": "normal" }}

User Query: "How does photosynthesis work?"
{{ "intent": "normal" }}

User Query: "What's the weather like today?"
{{ "intent": "normal" }}

User Query: "Explain quantum computing to me"
{{ "intent": "normal" }}

User Query: "Hello, how are you?"
{{ "intent": "normal" }}

---
**User Query:**
"{user_query}"
"""
        return prompt

    async def detect_intent(self, user_query: str, has_pdf_context: bool = False) -> dict:
        """
        Detect intent based on PDF availability.
        
        RULE: Document-based intents are ONLY available when PDF is selected/uploaded.
        Without PDF: Always returns "normal" intent.
        With PDF: Can detect document-based intents or "normal".
        
        Args:
            user_query: The user's query
            has_pdf_context: Whether PDF documents are selected/uploaded
            
        Returns:
            dict with detected intent
        """
        if not user_query or not user_query.strip():
            console.print("[yellow]Empty query detected, returning 'normal' intent[/yellow]")
            return {"intent": self.DEFAULT_INTENT}

        console.print(f"[cyan]Analyzing query:[/cyan] '{user_query}'")
        console.print(f"[cyan]PDF Selected/Uploaded:[/cyan] {has_pdf_context}")

        # CRITICAL RULE: No PDF selected = ONLY normal intent available
        if not has_pdf_context:
            console.print("[bold magenta]🚫 No PDF selected - ONLY 'normal' intent available[/bold magenta]")
            console.print("[cyan]→ Using Wikipedia + Gemini knowledge for response[/cyan]")
            return {"intent": self.DEFAULT_INTENT}

        # PDF is selected = Document-based intents become available
        console.print("[bold magenta]📄 PDF selected - Document-based intents available[/bold magenta]")
        console.print(f"[cyan]→ Available intents: {self.DOCUMENT_BASED_INTENTS + [self.DEFAULT_INTENT]}[/cyan]")
        
        prompt = self._build_prompt_with_pdf_context(user_query)

        try:
            response = await self.model.generate_content_async(
                prompt,
                generation_config={"response_mime_type": "application/json"}
            )
            intent_data = json.loads(response.text)
            detected_intent = intent_data.get("intent", self.DEFAULT_INTENT)
            
            # Validate intent
            if detected_intent not in self.PREDEFINED_INTENTS:
                console.print(f"[yellow]Warning: Model returned invalid intent: {detected_intent}. Defaulting to '{self.DEFAULT_INTENT}'.[/yellow]")
                return {"intent": self.DEFAULT_INTENT}
            
            # Double-check: Ensure document-based intents only when PDF is available
            if detected_intent in self.DOCUMENT_BASED_INTENTS and not has_pdf_context:
                console.print(f"[bold red]ERROR: Document intent '{detected_intent}' detected without PDF! Forcing to 'normal'.[/bold red]")
                return {"intent": self.DEFAULT_INTENT}
            
            console.print(f"[bold green]✅ Detected Intent:[/bold green] {detected_intent}")
            if detected_intent in self.DOCUMENT_BASED_INTENTS:
                console.print("[cyan]→ Will use document-based processing[/cyan]")
            else:
                console.print("[cyan]→ Will use Wikipedia + Gemini knowledge[/cyan]")
                
            return {"intent": detected_intent}
            
        except json.JSONDecodeError as e:
            console.print(f"[bold red]JSON decode error in intent detection: {e}. Defaulting to '{self.DEFAULT_INTENT}'.[/bold red]")
            return {"intent": self.DEFAULT_INTENT}
        except Exception as e:
            console.print(f"[bold red]Error during intent detection: {e}. Defaulting to '{self.DEFAULT_INTENT}'.[/bold red]")
            return {"intent": self.DEFAULT_INTENT}

    def get_intent_description(self, intent: str) -> str:
        """Get human-readable description of an intent."""
        descriptions = {
            "normal": "General conversation using Wikipedia research + AI knowledge",
            "summarize": "Summarize or extract key points from documents",
            "compare": "Compare multiple documents or concepts", 
            "understand": "Explain concepts or provide detailed clarification",
            "innovate": "Generate creative ideas and solutions",
            "debate": "Present arguments for and against topics",
            "extract": "Extract specific data or facts from documents",
            "code": "Generate code or provide programming assistance",
            "prove": "Provide mathematical proofs or logical reasoning"
        }
        return descriptions.get(intent, "Unknown intent")

    def is_document_based_intent(self, intent: str) -> bool:
        """Check if an intent requires PDF document context."""
        return intent in self.DOCUMENT_BASED_INTENTS

    def requires_pdf_context(self, intent: str) -> bool:
        """Check if an intent requires PDF document context (alias for is_document_based_intent)."""
        return self.is_document_based_intent(intent)

# Standalone test function
async def main():
    console.rule("[bold magenta]Enhanced Intent Router Demo (Web Search via Flags)[/bold magenta]")
    detector = IntentDetector()
    
    # Test cases for different scenarios
    test_scenarios = [
        # Conversational queries without PDF context (all should be 'normal')
        {
            "query": "Tell me about artificial intelligence",
            "has_pdf": False,
            "expected": "normal",
            "description": "General AI question without PDFs"
        },
        {
            "query": "How does machine learning work?",
            "has_pdf": False,
            "expected": "normal",
            "description": "Technical question without PDFs"
        },
        {
            "query": "What's the latest news about OpenAI?",
            "has_pdf": False,
            "expected": "normal",
            "description": "Current events question (web search would be handled by flags)"
        },
        {
            "query": "Hello, how are you doing today?",
            "has_pdf": False,
            "expected": "normal",
            "description": "Casual greeting"
        },
        
        # Document-based queries with PDF context
        {
            "query": "Can you summarize this research paper?",
            "has_pdf": True,
            "expected": "summarize",
            "description": "Direct summarization request"
        },
        {
            "query": "Compare the methodologies in these two papers",
            "has_pdf": True,
            "expected": "compare",
            "description": "Comparison request"
        },
        {
            "query": "Explain the algorithm described in section 3",
            "has_pdf": True,
            "expected": "understand",
            "description": "Explanation request"
        },
        {
            "query": "What improvements can be made to this approach?",
            "has_pdf": True,
            "expected": "innovate",
            "description": "Innovation/improvement request"
        },
        {
            "query": "What is machine learning?",
            "has_pdf": True,
            "expected": "normal",
            "description": "General question even with PDFs available"
        },
        
        # Edge cases with PDFs
        {
            "query": "Extract all the performance metrics from the paper",
            "has_pdf": True,
            "expected": "extract",
            "description": "Data extraction request"
        }
    ]
    
    console.print(f"\n[bold yellow]Running {len(test_scenarios)} test scenarios...[/bold yellow]\n")
    
    passed = 0
    failed = 0
    
    for i, scenario in enumerate(test_scenarios, 1):
        query = scenario["query"]
        has_pdf = scenario["has_pdf"]
        expected = scenario["expected"]
        description = scenario["description"]
        
        console.print(f"[bold cyan]Test {i}:[/bold cyan] {description}")
        console.print(f"  Query: '{query}'")
        console.print(f"  PDF Context: {has_pdf}")
        console.print(f"  Expected: {expected}")
        
        intent_result = await detector.detect_intent(query, has_pdf_context=has_pdf)
        detected = intent_result["intent"]
        
        # Check if prediction matches expectation
        if detected == expected:
            status = "✓ PASS"
            color = "green"
            passed += 1
        else:
            status = "✗ FAIL"
            color = "red"
            failed += 1
        
        console.print(f"  Detected: {detected}")
        console.print(f"  Status: [{color}]{status}[/{color}]")
        console.print(f"  Description: {detector.get_intent_description(detected)}")
        console.print()
    
    # Test summary
    total = passed + failed
    pass_rate = (passed / total * 100) if total > 0 else 0
    
    console.print(Panel(
        f"[bold]Test Results Summary[/bold]\n"
        f"Total Tests: {total}\n"
        f"Passed: [green]{passed}[/green]\n"
        f"Failed: [red]{failed}[/red]\n"
        f"Pass Rate: [{'green' if pass_rate >= 80 else 'yellow' if pass_rate >= 60 else 'red'}]{pass_rate:.1f}%[/{'green' if pass_rate >= 80 else 'yellow' if pass_rate >= 60 else 'red'}]",
        title="Test Summary",
        border_style="blue"
    ))
    
    # Interactive testing
    console.rule("[bold magenta]Interactive Testing[/bold magenta]")
    console.print("Enter queries to test intent detection (type 'quit' to exit):")
    console.print("Format: <query> | <has_pdf: true/false>")
    console.print("Example: Tell me about quantum computing | false")
    console.print("Note: Web search is now controlled by external flags, not intent detection")
    console.print()
    
    while True:
        try:
            user_input = input(">>> ").strip()
            if user_input.lower() in ['quit', 'exit', 'q']:
                break
                
            if '|' in user_input:
                query, pdf_context = user_input.split('|', 1)
                query = query.strip()
                has_pdf = pdf_context.strip().lower() in ['true', '1', 'yes', 'y']
            else:
                query = user_input
                has_pdf = False
            
            if query:
                result = await detector.detect_intent(query, has_pdf_context=has_pdf)
                intent = result["intent"]
                description = detector.get_intent_description(intent)
                
                console.print(Panel(
                    f"[bold yellow]Intent:[/bold yellow] {intent}\n"
                    f"[bold yellow]Description:[/bold yellow] {description}\n"
                    f"[bold yellow]Requires PDF:[/bold yellow] {detector.requires_pdf_context(intent)}\n"
                    f"[bold yellow]Note:[/bold yellow] Web search controlled by external flags",
                    title="Intent Detection Result",
                    border_style="green"
                ))
                
        except KeyboardInterrupt:
            break
        except Exception as e:
            console.print(f"[red]Error: {e}[/red]")
    
    console.print("\n[bold green]Testing completed![/bold green]")

if __name__ == "__main__":
    asyncio.run(main())