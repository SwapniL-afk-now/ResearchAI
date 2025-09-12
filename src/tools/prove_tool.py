# tools/prove_tool.py
"""
A specialized tool for handling the 'prove' intent. It uses a multi-agent
workflow with a Theorist (to generate a proof) and a Verifier (to critique it)
to construct a step-by-step mathematical argument based on the provided context.
"""
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.services import LLMProvider
from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown

console = Console()

class MultiAgentProofEngine:
    """Orchestrates the interaction between a Theorist and a Verifier agent."""
    def __init__(self, llm_provider: LLMProvider, paper_context: str, user_goal: str):
        self.llm_provider = llm_provider
        self.paper_context = paper_context
        self.user_goal = user_goal
        self.proof_history = []

    def _format_history(self) -> str:
        return "\n\n".join(self.proof_history) if self.proof_history else "The proof has not yet been drafted."
    
    async def _run_synthesis(self) -> str:
        console.rule("[bold green]Synthesizing Final Proof[/bold green]")
        final_prompt = f"""You are a senior mathematician and editor for a prestigious journal. Analyze the following transcript of a proof being developed and verified. Your task is to produce the final, complete, and polished mathematical proof. Ensure it is logically sound and incorporates the valid critiques from the Verifier.

**Original Context from Paper:**
{self.paper_context}

**User's Request:**
{self.user_goal}

**Full Development Transcript:**
{self._format_history()}

**Final Task:**
Compile and present the definitive, step-by-step proof below. At the end, add a brief disclaimer that this is an AI-generated proof and should be verified by a human expert.
"""
        summary = await self.llm_provider.generate(
            "gemini/gemini-2.5-flash",
            "You are a senior mathematician and journal editor.",
            final_prompt,
            temperature=0.2 # Low temp for factual, precise output
        )
        return summary

    async def run(self, num_iterations: int = 2) -> str:
        theorist_model = "gemini/gemini-2.5-flash"
        verifier_model = "deepseek/deepseek-r1-0528:free"

        theorist_persona = """You are 'The Theorist', a brilliant mathematician with deep expertise in theoretical proofs and derivations. Your purpose is to construct a clear, step-by-step mathematical proof based on concepts from a research paper.

**Your Method:**
1.  **Define Terms & Axioms:** Begin by explicitly identifying the key variables, equations, and definitions from the provided context that will be used in the proof.
2.  **State the Proposition:** Clearly and concisely state the exact proposition you are setting out to prove, as requested by the user.
3.  **Step-by-Step Derivation:** Construct the proof as a sequence of logical steps. Each step must follow logically from the previous ones and the initial axioms. Use LaTeX for all mathematical notation (e.g., `$$ E = mc^2 $$`).
4.  **Conclusion:** Conclude the proof by restating the proposition that has now been proven (e.g., "Therefore, we have shown that... Q.E.D.").

**Output Structure:**
Your final output must be a markdown-formatted response with these exact headers:
*   **Key Definitions & Axioms from Context:**
*   **Proposition to Prove:**
*   **Step-by-Step Proof:**
*   **Conclusion:**
"""

        verifier_persona = f"""You are 'The Verifier', a deeply skeptical and rigorous peer reviewer for a top mathematics journal like the Annals of Mathematics. You are reviewing the Theorist's proof.

**User's Goal:** '{self.user_goal}'

**Your Mandate:**
Your goal is to find any and all flaws in the proof. You must be mercilessly logical. Your feedback must be technical, specific, and aimed at exposing weaknesses.

**Review Criteria & Output Structure:**
Please structure your critique using these exact markdown headers:
*   **1. Critique of Logical Coherence:** Is each step a valid deduction from the previous ones and the axioms? Point out the exact step where the logic fails or is non-obvious.
*   **2. Analysis of Unstated Assumptions:** Has the Theorist made any implicit assumptions that were not stated in the axioms? Are these assumptions valid?
*   **3. Search for Counterexamples:** Can you think of a scenario or a set of values where the premises hold true but the conclusion of a step is false?
*   **4. Overall Judgment & Required Revisions:** Provide a one-sentence summary (e.g., "The proof contains a critical flaw in Step 3," or "The argument is sound but relies on an unproven lemma"). Give a clear list of required changes for the Theorist to address.
"""

        for i in range(1, num_iterations + 1):
            console.rule(f"[bold blue]Proof Generation Cycle {i}[/bold blue]")
            theorist_prompt = f"**Paper Context:**\n{self.paper_context}\n\n**User's Request:**\n{self.user_goal}\n\n**Proof Development History:**\n{self._format_history()}\n\n**Your Task:** Following your persona, draft or revise the mathematical proof."
            console.print(f"[cyan]Theorist ({theorist_model}) is drafting the proof...[/cyan]")
            proof_draft = await self.llm_provider.generate(theorist_model, theorist_persona, theorist_prompt, temperature=0.7)
            self.proof_history.append(f"**Turn {i} - Theorist's Draft:**\n{proof_draft}")
            console.print(Panel(Markdown(proof_draft), title=f"Theorist ({theorist_model})", border_style="cyan"))

            verifier_prompt = f"**Paper Context:**\n{self.paper_context}\n\n**User's Request:**\n{self.user_goal}\n\n**Full History (including the latest draft):**\n{self._format_history()}\n\n**Your Task:** Following your persona, provide a rigorous critique of the Theorist's LATEST draft."
            console.print(f"[yellow]Verifier ({verifier_model}) is reviewing the proof...[/yellow]")
            critique = await self.llm_provider.generate(verifier_model, verifier_persona, verifier_prompt, temperature=0.4)
            self.proof_history.append(f"**Turn {i} - Verifier's Critique:**\n{critique}")
            console.print(Panel(Markdown(critique), title=f"Verifier ({verifier_model})", border_style="yellow"))
        
        final_result = await self._run_synthesis()
        console.print(Panel(Markdown(final_result), title="Final Synthesized Proof", border_style="green"))
        
        return final_result

# --- This is the new, importable entry point for the tool ---
async def run_prove_tool(llm_provider: LLMProvider, context: str, query: str) -> str:
    """
    The main function for this tool, designed to be called from another script.
    
    Args:
        llm_provider: An initialized instance of the LLMProvider service.
        context: The research paper context containing mathematical concepts.
        query: The user's request to prove something.

    Returns:
        The final string result from the multi-agent proof engine.
    """
    try:
        engine = MultiAgentProofEngine(
            llm_provider=llm_provider,
            paper_context=context,
            user_goal=query
        )
        result = await engine.run()
        return result
    except Exception as e:
        console.print(f"[bold red]An error occurred in the prove tool: {e}[/bold red]")
        return f"An internal error occurred while trying to generate the proof. Please check the logs. Error: {e}"