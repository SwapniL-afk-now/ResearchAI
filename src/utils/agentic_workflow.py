# utils/agentic_workflow.py
"""
A reusable, generalized module for orchestrating a multi-agent,
iterative refinement workflow.
"""
from typing import List, Dict
from .services import LLMProvider  # Assuming services.py is in utils
from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown

console = Console()

class AgenticWorkflow:
    """
    Orchestrates a collaborative workflow between a Generator agent and a Refiner agent.
    """
    def __init__(self, llm_provider: LLMProvider):
        self.llm_provider = llm_provider

    async def run(
        self,
        initial_context: str,
        user_goal: str,
        generator_persona: str,
        refiner_persona: str,
        synthesis_persona: str,
        generator_model: str = "gemini/gemini-2.5-flash",
        refiner_model: str = "gemini/gemini-2.5-flash",
        synthesis_model: str = "gemini/gemini-2.5-flash",
        num_iterations: int = 4,
        temperature_generator: float = 0.7,
        temperature_refiner: float = 0.4,
    ) -> str:
        """
        Runs the iterative generation and refinement process.
        """
        history = []

        def _format_history() -> str:
            return "\n\n---\n\n".join(history) if history else "No history yet."

        for i in range(1, num_iterations + 1):
            console.rule(f"[bold blue]Iteration {i}[/bold blue]")

            # --- Generator Turn ---
            generator_prompt = f"""
**Initial Context:**
{initial_context}

**User's Goal:**
{user_goal}

**Full Workflow History:**
{_format_history()}

**Your Task:**
Adhering strictly to your persona, generate the next version of the artifact. If this is the first turn, create the initial artifact. If there is history, use the Refiner's feedback to create an improved version.
"""
            console.print(f"[cyan]Generator ({generator_model}) is working...[/cyan]")
            generated_artifact = await self.llm_provider.generate(
                model_name=generator_model,
                system_prompt=generator_persona,
                user_prompt=generator_prompt,
                temperature=temperature_generator,
                max_output_tokens=65536
            )
            history.append(f"**Turn {i} - Generator's Artifact:**\n{generated_artifact}")
            console.print(Panel(Markdown(generated_artifact), title=f"Generator ({generator_model})", border_style="cyan"))

            # --- Refiner Turn ---
            refiner_prompt = f"""
**Initial Context:**
{initial_context}

**User's Goal:**
{user_goal}

**Full Workflow History (including the latest artifact from the Generator):**
{_format_history()}

**Your Task:**
Adhering strictly to your persona, provide a rigorous, specific, and actionable critique of the Generator's LATEST artifact.
"""
            console.print(f"[yellow]Refiner ({refiner_model}) is reviewing...[/yellow]")
            critique = await self.llm_provider.generate(
                model_name=refiner_model,
                system_prompt=refiner_persona,
                user_prompt=refiner_prompt,
                temperature=temperature_refiner,
                max_output_tokens=16000
            )
            history.append(f"**Turn {i} - Refiner's Feedback:**\n{critique}")
            console.print(Panel(Markdown(critique), title=f"Refiner ({refiner_model})", border_style="yellow"))

        # --- Final Synthesis ---
        console.rule("[bold green]Synthesizing Final Result[/bold green]")
        synthesis_prompt = f"""
**Initial Context:**
{initial_context}

**User's Goal:**
{user_goal}

**Full Workflow Transcript:**
{_format_history()}

**Your Task:**
Adhering to your persona, analyze the entire workflow and produce the final, complete, and polished artifact. This is the definitive final output.
"""
        final_result = await self.llm_provider.generate(
            model_name=synthesis_model,
            system_prompt=synthesis_persona,
            user_prompt=synthesis_prompt,
            temperature=0.7,
            max_output_tokens=65536
        )
        console.print(Panel(Markdown(final_result), title="Final Synthesized Result", border_style="green"))

        return final_result