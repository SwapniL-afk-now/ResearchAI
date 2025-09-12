# intent_router.py
"""
A dedicated module for classifying user intent. Contains the IntentDetector class.
Can be run standalone for testing purposes.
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
    into one of several predefined intents.
    """
    # --- MODIFIED: Added the new 'google_search' intent ---
    PREDEFINED_INTENTS = ["summarize", "compare", "understand", "innovate", "debate", "normal", "extract", "code", "prove", "google_search"]

    def __init__(self):
        try:
            # Check for API key during initialization of this specific service
            if not os.getenv("GOOGLE_API_KEY"):
                raise ValueError("GOOGLE_API_KEY is not set in the environment.")
            genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))
            self.model = genai.GenerativeModel('gemini-1.5-flash-latest')
            console.print("[green]✓ IntentDetector initialized successfully.[/green]")
        except Exception as e:
            console.print(f"[bold red]Fatal Error: Could not configure IntentDetector: {e}[/bold red]")
            raise

    def _build_prompt(self, user_query: str) -> str:
        prompt = f"""
You are an expert intent router for a research assistant AI. Your single task is to analyze the user's query and classify it into ONE of the following predefined intents.

**Predefined Intents:**
{', '.join(self.PREDEFINED_INTENTS)}

**Instructions:**
1. Read the "User Query" at the end.
2. Choose the single best intent from the list that matches the user's goal.
3. You MUST respond with ONLY a valid JSON object. Do not add any conversational text, explanations, or markdown formatting.
4. The JSON object must have a single key, "intent", with the chosen intent as its string value.
5. If the query requires searching the live, public internet for recent information, news, or general knowledge outside of the provided documents, classify it as "google_search".
6. If the query is ambiguous or a simple greeting, classify it as "normal".

**Examples:**
User Query: "Give me the key points of this paper."
{{ "intent": "summarize" }}
User Query: "How does this method differ from the classic approach?"
{{ "intent": "compare" }}
User Query: "Can you explain the algorithm in section 3.2 in simple terms?"
{{ "intent": "understand" }}
User Query: "What are some ways to improve the model's efficiency?"
{{ "intent": "innovate" }}
User Query: "Argue for and against using a transformer architecture for this problem."
{{ "intent": "debate" }}
User Query: "What's the weather like tomorrow?"
{{ "intent": "normal" }}
User Query: "List the final BLEU and ROUGE scores and all datasets used for training, validation, and testing."
{{ "intent": "extract" }}
User Query: "Write a function to calculate the factorial of a number."
{{ "intent": "code" }}
User Query: "Show me the mathematical proof for why this works."
{{ "intent": "prove" }}
User Query: "What's the latest news on OpenAI's new model?"
{{ "intent": "google_search" }}
---
**User Query:**
"{user_query}"
"""

        return prompt

    async def detect_intent(self, user_query: str) -> dict:
        if not user_query or not user_query.strip():
            return {"intent": "unknown"}

        prompt = self._build_prompt(user_query)
        try:
            response = await self.model.generate_content_async(
                prompt,
                generation_config={"response_mime_type": "application/json"}
            )
            intent_data = json.loads(response.text)
            if intent_data.get("intent") in self.PREDEFINED_INTENTS:
                return intent_data
            else:
                console.print(f"[yellow]Warning: Model returned an invalid intent: {intent_data}. Defaulting to 'unknown'.[/yellow]")
                return {"intent": "unknown"}
        except Exception as e:
            console.print(f"[bold red]Error during intent detection: {e}[/bold red]")
            return {"intent": "unknown"}

# Standalone test function
async def main():
    console.rule("[bold magenta]Intelligent Intent Router Demo[/bold magenta]")
    detector = IntentDetector()
    # --- MODIFIED: Added a test case for the new intent ---
    test_queries = [
        "Can you give me a quick rundown of this document?",
        "Debate the ethical implications found in these papers.",
        "Can you derive the main equation from the paper provided?",
        "What is the current price of gold today?",
    ]
    for query in test_queries:
        console.print(f"\n[cyan]Query:[/cyan] '{query}'")
        intent_result = await detector.detect_intent(query)
        console.print(f"[green]Detected Intent:[/green] {json.dumps(intent_result)}")

if __name__ == "__main__":
    asyncio.run(main())