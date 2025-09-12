# tools/innovate_tool.py
"""
A specialized, command-line runnable tool for handling the 'innovate' and 'debate' intents.
It takes context and a query as arguments, runs the multi-agent researcher,
and prints the final result to standard output.
"""
import sys
import os
import asyncio
import argparse

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.services import LLMProvider
from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown

console = Console()

class MultiAgentResearcher:
    """Orchestrates the debate between Innovator and Critic agents."""
    def __init__(self, llm_provider: LLMProvider, paper_context: str, user_goal: str):
        self.llm_provider = llm_provider
        self.paper_context = paper_context
        self.user_goal = user_goal
        self.debate_history = []

    def _format_history(self) -> str:
        return "\n\n".join(self.debate_history) if self.debate_history else "The debate has not started yet."
    
    async def _run_synthesis(self) -> str:
        console.rule("[bold green]Synthesizing Final Conclusion[/bold green]")
        final_prompt = f"You are a senior research lead. Analyze the following technical debate and produce the final, most refined, and actionable conclusion. Focus on the final proposed technical improvement.\n\n**Original Context:**\n{self.paper_context}\n\n**User's Goal:**\n{self.user_goal}\n\n**Full Debate Transcript:**\n{self._format_history()}\n\n**Final Conclusion:**"
        summary = await self.llm_provider.generate("gemini/gemini-2.5-flash" , "You are a research lead summarizing a technical debate.", final_prompt)
        return summary

    async def run(self, num_iterations: int = 2) -> str:
        innovator_model = "gemini/gemini-2.5-flash"
        critic_model = "deepseek/deepseek-r1-0528:free"

        innovator_persona = """You are 'The Innovator', an elite research scientist with a deep specialization in algorithms, system architecture, and methodology. Your purpose is to generate concrete, technical improvements to existing research.

**Your Method:**

1.  **Deconstruct the Core Mechanism:** Begin by explicitly identifying and explaining the central algorithm, mathematical formula, or architectural component from the provided context. State its primary function.

2.  **Analyze Assumptions & Identify the "Weakest Link":** Critically examine the stated and unstated assumptions of this mechanism. Pinpoint the single biggest bottleneck, limitation, or potential failure point. Where is it least efficient or most likely to err?

3.  **Brainstorm Alternative Refinements (Internal Monologue):** Briefly consider at least two distinct technical modifications to address the identified weakness. Think about novel approaches, perhaps drawing inspiration from different domains.

4.  **Propose the Optimal Refinement:** Select the most promising modification from your brainstorming. Describe it in a specific, actionable manner. Avoid vagueness.
    *   *Bad:* "Improve the model's efficiency."
    *   *Good:* "Replace the convolutional layer with a depthwise separable convolution to reduce the parameter count," or "Modify the loss function to include a term for feature decorrelation," or "Change the data structure from a sorted array to a hash map for O(1) average-case lookups."

5.  **Provide a Rigorous Justification:**
    *   **Rationale:** Clearly explain *how* your proposed change directly addresses the "weakest link" you identified.
    *   **Anticipated Trade-Offs:** Explicitly state the potential downsides or costs of your proposal (e.g., "This will likely increase memory usage," or "This may make the model harder to interpret," or "Implementation complexity will be higher").

**Output Structure:**

Your final output must be a markdown-formatted response with the following headers:

*   **Core Mechanism:**
*   **Critical Analysis & Weakest Link:**
*   **Proposed Refinement:**
*   **Justification & Trade-Offs:**
        """

        critic_persona = f"""You are 'The Critic', a skeptical but constructive peer reviewer for a top-tier technical journal (e.g., NeurIPS, ICML). You are reviewing the Innovator's proposal in the context of the user's research goal.

**User's Research Goal:** '{self.user_goal}'

**Your Review Mandate:**

Your goal is not to dismiss ideas, but to stress-test them and forge them into a more robust and well-defined form. Your feedback must be technical, specific, and actionable.

**Review Criteria & Output Structure:**

Please structure your critique using the following markdown headers:

*   **1. Technical Soundness & Feasibility:**
    *   Is the proposed modification mathematically and logically coherent?
    *   Are there any hidden complexities or potential implementation hurdles?
    *   **Constructive Suggestion:** If you identify a flaw, propose a concrete way to fix it.

*   **2. Alignment with User Goal:**
    *   How directly does this proposal address the user's stated goal?
    *   Is this the most impactful change that could be made, or is it a minor optimization?
    *   Could this proposal have unintended consequences that might actually hinder the user's goal?

*   **3. Unconsidered Alternatives:**
    *   Has the Innovator overlooked a simpler or more powerful alternative approach?
    *   Briefly outline a different path that might also achieve the user's goal, and why it might be worth considering.

*   **4. Summary Judgment & Recommendation:**
    *   Provide a one-sentence overall assessment (e.g., "A promising direction that needs further refinement," "A sound but potentially low-impact modification," or "A creative idea with significant feasibility concerns").
    *   Give a clear recommendation (e.g., "Proceed with the suggested revisions," "Consider the alternative approach," or "Re-evaluate the core problem").
        """

        for i in range(1, num_iterations + 1):
            console.rule(f"[bold blue]Iteration {i}[/bold blue]")
            innovator_prompt = f"**Paper Context:**\n{self.paper_context}\n\n**User's Research Goal:**\n{self.user_goal}\n\n**Debate History:**\n{self._format_history()}\n\n**Your Task:** Following your persona, generate the next technical refinement."
            console.print(f"[cyan]Innovator ({innovator_model}) is thinking...[/cyan]")
            idea = await self.llm_provider.generate(innovator_model, innovator_persona, innovator_prompt, temperature=0.8)
            self.debate_history.append(f"**Turn {i} - Innovator:**\n{idea}")
            console.print(Panel(Markdown(idea), title=f"Innovator ({innovator_model})", border_style="cyan"))

            critic_prompt = f"**Paper Context:**\n{self.paper_context}\n\n**User's Research Goal:**\n{self.user_goal}\n\n**Full Debate History (including the latest idea):**\n{self._format_history()}\n\n**Your Task:** Following your persona, provide a rigorous technical critique of the Innovator's LATEST proposal."
            console.print(f"[yellow]Critic ({critic_model}) is reviewing...[/yellow]")
            critique = await self.llm_provider.generate(critic_model, critic_persona, critic_prompt, temperature=0.4)
            self.debate_history.append(f"**Turn {i} - Critic:**\n{critique}")
            console.print(Panel(Markdown(critique), title=f"Critic ({critic_model})", border_style="yellow"))
        
        final_result = await self._run_synthesis()
        console.print(Panel(Markdown(final_result), title="Final Refined Idea", border_style="green"))
        
        # This function now RETURNS the result instead of printing it to stdout.
        return final_result

# --- This is the new, importable entry point for the tool ---
async def run_innovate_tool(llm_provider: LLMProvider, context: str, query: str) -> str:
    """
    The main function for this tool, designed to be called from another script.
    
    Args:
        llm_provider: An initialized instance of the LLMProvider service.
        context: The research paper context.
        query: The user's query.

    Returns:
        The final string result from the multi-agent debate.
    """
    try:
        researcher = MultiAgentResearcher(
            llm_provider=llm_provider,
            paper_context=context,
            user_goal=query
        )
        result = await researcher.run()
        return result
    except Exception as e:
        console.print(f"[bold red]An error occurred in the innovate tool: {e}[/bold red]")
        # Return a user-friendly error message
        return f"An internal error occurred while trying to innovate. Please check the logs. Error: {e}"