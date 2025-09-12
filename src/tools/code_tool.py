# # tools/code_tool.py
# """
# A specialized tool for the 'code' intent. It uses a multi-agent workflow
# with a Coder (Gemini) and a Reviewer (OpenRouter) to generate and refine a
# complete, runnable Python script based on technical details from research papers.
# """
# import sys
# import os
# import asyncio
# from typing import List, Dict

# sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# from utils.services import LLMProvider
# from rich.console import Console
# from rich.panel import Panel
# from rich.markdown import Markdown
# from rich.markup import escape

# console = Console()

# class CodeRefinementWorkflow:
#     """
#     Orchestrates the interaction between a Coder agent and a Code Reviewer agent
#     to produce a high-quality, runnable script.
#     """
#     def __init__(self, llm_provider: LLMProvider, paper_context: str, user_query: str):
#         self.llm_provider = llm_provider
#         self.paper_context = paper_context
#         self.user_query = user_query
#         self.workflow_history = []

#     def _format_history(self) -> str:
#         return "\n\n---\n\n".join(self.workflow_history) if self.workflow_history else "No history yet. This is the first turn."

#     async def _run_finalization(self, final_code: str, paper_title: str) -> str:
#         """Takes the final code and generates the clean explanation section, incorporating the user's detailed format."""
#         console.rule("[bold green]Finalizing Code and Explanation[/bold green]")
        
#         finalizer_persona = """You are a Senior Technical Writer and Staff Engineer. Your task is to take a completed, final Python script and write the 'Explanation' section that follows it. The explanation must be clear, concise, and directly reference the concepts from the original paper, while also being transparent about implementation choices."""
        
#         finalizer_prompt = f"""
# **Original Paper Context from "{paper_title}":**
# ---
# {self.paper_context}
# ---

# **Final, Reviewed Python Script:**```python
# {final_code}
# ```

# **Your Mission:**
# Write the final, user-facing explanation section for the script provided above. Your explanation MUST follow this structure exactly.

# ### Explanation
# **1. Overview**
# [Provide a brief, high-level summary of what the script does and which concepts from the paper it implements.]

# **2. Assumptions and Implementation Choices**
# [**THIS IS A MANDATORY SECTION.** Detail all the significant choices made to fill the gaps in the paper's description. Be specific. For example: "The paper did not specify an optimizer, so I chose Adam...", or "The architecture was not detailed, so I implemented a 3-layer MLP..."]

# **3. How to Run**
# [Briefly explain how to run the script and what the expected output looks like.]
# """
#         explanation = await self.llm_provider.generate(
#             model_name="gemini/gemini-2.5-flash",
#             system_prompt=finalizer_persona,
#             user_prompt=finalizer_prompt,
#             temperature=0.7,
#             max_output_tokens=4096
#         )
        
#         final_output = f"```python\n# --- Filename: main.py ---\n\n{final_code}\n```\n\n{explanation}"
#         return final_output

#     async def run(self, paper_title: str, num_iterations: int = 2) -> str:
#         """Runs the iterative Coder-Reviewer loop."""
#         coder_model = "gemini/gemini-2.5-flash"
#         reviewer_model = "deepseek/deepseek-r1-0528:free"
        
#         coder_persona = """You are a Senior Staff Engineer with a PhD, and your mission is to transform theoretical concepts from academic papers into complete, robust, and runnable Python applications. Your goal is to build production-quality, pedagogical scripts."""
        
#         reviewer_persona = """You are a meticulous and pragmatic Principal Engineer acting as a Code Reviewer. Your goal is to stress-test the Coder's script for correctness, robustness, and adherence to the project's high standards. Your feedback must be specific, actionable, and formatted as a list of required changes."""

#         latest_code = ""

#         for i in range(1, num_iterations + 1):
#             console.rule(f"[bold blue]Code Generation Cycle {i}[/bold blue]")

#             # --- Coder's Turn ---
#             coder_prompt = f"""
# **User's Application Query:** "{self.user_query}"
# **Relevant Technical Sections from the Paper "{paper_title}":**
# ---
# {self.paper_context}
# ---
# **Workflow History (Your previous code and the reviewer's feedback):**
# {self._format_history()}
# **Your Task:**
# Your sole task is to write a **complete, self-contained, and runnable Python script**. If there is feedback from the reviewer in the history, you MUST apply all of their required changes to produce a new, improved version.
# **STRICT INSTRUCTIONS (You MUST follow these):**
# 1.  **PRIORITIZE THE PAPER'S LOGIC:** The core architecture and algorithms MUST be based on the provided text.
# 2.  **FILL THE GAPS WITH EXPERT KNOWLEDGE:** Where the paper is abstract, use your expert knowledge to make reasonable implementation choices (e.g., select appropriate libraries like NumPy, PyTorch; design helper functions).
# 3.  **PRODUCE COMPLETE & ROBUST CODE:** Do NOT use placeholders like `# ... implementation ...`. The script must be fully self-contained with all necessary imports and be well-commented.
# 4.  **PROVIDE A DEMONSTRATION:** The script MUST include a main execution block (`if __name__ == "__main__":`) that demonstrates its functionality with sample data.
# 5.  **OUTPUT ONLY CODE:** Your entire response MUST be ONLY the raw Python code. Do NOT include markdown fences (` ```python `) or any explanations.
# """
#             console.print(f"[cyan]Coder ({coder_model}) is writing...[/cyan]")
#             generated_code = await self.llm_provider.generate(
#                 model_name=coder_model,
#                 system_prompt=coder_persona,
#                 user_prompt=coder_prompt,
#                 temperature=0.7,
#                 max_output_tokens=65536
#             )
#             latest_code = generated_code.strip()
#             self.workflow_history.append(f"**Cycle {i} - Coder's Script:**\n```python\n{latest_code}\n```")
#             # This line is safe because the code is inside a markdown code fence, which rich handles correctly.
#             console.print(Panel(Markdown(f"```python\n{latest_code}\n```"), title=f"Coder ({coder_model})", border_style="cyan"))

#             # --- Reviewer's Turn ---
#             reviewer_prompt = f"""
# **User's Application Query:** "{self.user_query}"
# **Paper Context:** "{paper_title}"
# **Full Workflow History (including the latest script from the Coder):**
# {self._format_history()}
# **Your Mission:**
# As a Code Reviewer, provide a rigorous technical critique of the Coder's LATEST script. Your goal is to enforce the highest standards of quality.
# **Review Mandate & Output Format:**
# Your entire response must be a markdown-formatted list of required changes. If there are no issues, respond with "The code is approved as-is."
# - **1. Correctness & Bugs:** Are there logical errors, typos, or potential runtime exceptions? Does it correctly implement the paper's logic?
# - **2. Robustness & Edge Cases:** Is there missing error handling (`try...except`)? Could it fail on empty inputs or other edge cases?
# - **3. Completeness & Adherence:** Did the Coder follow all instructions? Is the code self-contained? Is the `if __name__ == "__main__":` block a clear and effective demonstration?
# - **4. Pythonic Style:** Could any part be rewritten to be more efficient, readable, or Pythonic?
# """
#             console.print(f"[yellow]Reviewer ({reviewer_model}) is reviewing...[/yellow]")
#             critique = await self.llm_provider.generate(
#                 model_name=reviewer_model,
#                 system_prompt=reviewer_persona,
#                 user_prompt=reviewer_prompt,
#                 temperature=0.7,
#                 max_output_tokens=4096
#             )
#             self.workflow_history.append(f"**Cycle {i} - Reviewer's Feedback:**\n{critique}")
#             # <-- MODIFIED: Escaped the raw 'critique' string to prevent rich parsing errors.
#             console.print(Panel(Markdown(escape(critique)), title=f"Reviewer ({reviewer_model})", border_style="yellow"))
        
#         final_result = await self._run_finalization(latest_code, paper_title)
#         # <-- MODIFIED: Escaped the raw 'final_result' which contains the LLM-generated explanation.
#         console.print(Panel(Markdown(escape(final_result)), title="Final Refined Code and Explanation", border_style="green"))

#         return final_result

# async def _apply_to_single_document(
#     llm_provider: LLMProvider,
#     document: Dict,
#     query: str
# ) -> Dict:
#     """Runs the CodeRefinementWorkflow for a single paper."""
#     pdf_hash = document['pdf_hash']
#     paper_title = document.get("paper_title", "Unknown Paper")
#     targeted_context = document.get("context", "")
    
#     console.print(f"[bold]Starting Code Refinement Workflow for:[/bold] '{paper_title}'")
    
#     workflow = CodeRefinementWorkflow(
#         llm_provider=llm_provider,
#         paper_context=targeted_context,
#         user_query=query
#     )
    
#     application_code = await workflow.run(paper_title=paper_title, num_iterations=1)

#     console.print(f"[bold green]✓ Finished workflow for:[/bold] '{paper_title}'")

#     return {"pdf_hash": pdf_hash, "paper_title": paper_title, "application": application_code}

# # async def run_code_tool(
# #     llm_provider: LLMProvider,
# #     documents: List[Dict],
# #     query: str
# # ) -> List[Dict]:
# #     """The importable entry point for the tool, running the refinement workflow."""
# #     console.rule("[bold blue]Executing Code Generation Tool[/bold blue]")
# #     try:
# #         tasks = [_apply_to_single_document(llm_provider, doc, query) for doc in documents]
# #         results = await asyncio.gather(*tasks)
# #         return results
    
# #     except Exception as e:
# #         console.print(f"[bold red]An error occurred in the code tool: {e}[/bold red]")
# #         return [{"pdf_hash": "error", "paper_title": "Error", "application": f"A critical error occurred: {e}"}]

# # ... existing code ...

# # ... existing code ...

# async def run_code_tool(
#     llm_provider: LLMProvider,
#     documents: List[Dict],
#     query: str
# ) -> List[Dict]:
#     """The importable entry point for the tool, running the refinement workflow."""
#     console.rule("[bold blue]Executing Code Generation Tool[/bold blue]")
#     try:
#         tasks = [_apply_to_single_document(llm_provider, doc, query) for doc in documents]
#         results = await asyncio.gather(*tasks)
#         return results
    
#     except Exception as e:
#         # Use simple print for error messages to avoid markup conflicts
#         error_msg = f"An error occurred in the code tool: {e}"
#         print(error_msg, file=sys.stderr)
#         return [{"pdf_hash": "error", "paper_title": "Error", "application": f"A critical error occurred: {error_msg}"}]

# tools/code_tool.py
"""
A specialized tool for the 'code' intent. It uses a multi-agent workflow
with a Coder (Gemini) and a Reviewer (OpenRouter) to generate and refine a
complete, runnable Python script based on technical details from research papers.
"""
import sys
import os
import asyncio
from typing import List, Dict

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.services import LLMProvider
from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown
from rich.markup import escape

console = Console()

class CodeRefinementWorkflow:
    """
    Orchestrates the interaction between a Coder agent and a Code Reviewer agent
    to produce a high-quality, runnable script.
    """
    def __init__(self, llm_provider: LLMProvider, paper_context: str, user_query: str):
        self.llm_provider = llm_provider
        self.paper_context = paper_context
        self.user_query = user_query
        self.workflow_history = []

    def _format_history(self) -> str:
        return "\n\n---\n\n".join(self.workflow_history) if self.workflow_history else "No history yet. This is the first turn."

    async def _run_finalization(self, final_code: str, paper_title: str) -> str:
        """Takes the final code and generates the clean explanation section, incorporating the user's detailed format."""
        console.rule("[bold green]Finalizing Code and Explanation[/bold green]")
        
        finalizer_persona = """You are a Senior Technical Writer and Staff Engineer. Your task is to take a completed, final Python script and write the 'Explanation' section that follows it. The explanation must be clear, concise, and directly reference the concepts from the original paper, while also being transparent about implementation choices."""
        
        finalizer_prompt = f"""
**Original Paper Context from "{paper_title}":**
---
{self.paper_context}
---

**Final, Reviewed Python Script:**```python
{final_code}
```

**Your Mission:**
Write the final, user-facing explanation section for the script provided above. Your explanation MUST follow this structure exactly.

### Explanation
**1. Overview**
[Provide a brief, high-level summary of what the script does and which concepts from the paper it implements.]

**2. Assumptions and Implementation Choices**
[**THIS IS A MANDATORY SECTION.** Detail all the significant choices made to fill the gaps in the paper's description. Be specific. For example: "The paper did not specify an optimizer, so I chose Adam...", or "The architecture was not detailed, so I implemented a 3-layer MLP..."]

**3. How to Run**
[Briefly explain how to run the script and what the expected output looks like.]
"""
        explanation = await self.llm_provider.generate(
            model_name="gemini/gemini-2.5-flash",
            system_prompt=finalizer_persona,
            user_prompt=finalizer_prompt,
            temperature=0.7,
            max_output_tokens=4096
        )
        
        final_output = f"```python\n# --- Filename: main.py ---\n\n{final_code}\n```\n\n{explanation}"
        return final_output

    async def run(self, paper_title: str, num_iterations: int = 2) -> str:
        """Runs the iterative Coder-Reviewer loop."""
        coder_model = "gemini/gemini-2.5-flash"
        reviewer_model = "deepseek/deepseek-r1-0528:free"
        
        coder_persona = """You are a Senior Staff Engineer with a PhD, and your mission is to transform theoretical concepts from academic papers into complete, robust, and runnable Python applications. Your goal is to build production-quality, pedagogical scripts."""
        
        reviewer_persona = """You are a meticulous and pragmatic Principal Engineer acting as a Code Reviewer. Your goal is to stress-test the Coder's script for correctness, robustness, and adherence to the project's high standards. Your feedback must be specific, actionable, and formatted as a list of required changes."""

        latest_code = ""

        for i in range(1, num_iterations + 1):
            console.rule(f"[bold blue]Code Generation Cycle {i}[/bold blue]")

            # --- Coder's Turn ---
            coder_prompt = f"""
**User's Application Query:** "{self.user_query}"
**Relevant Technical Sections from the Paper "{paper_title}":**
---
{self.paper_context}
---
**Workflow History (Your previous code and the reviewer's feedback):**
{self._format_history()}
**Your Task:**
Your sole task is to write a **complete, self-contained, and runnable Python script**. If there is feedback from the reviewer in the history, you MUST apply all of their required changes to produce a new, improved version.
**STRICT INSTRUCTIONS (You MUST follow these):**
1.  **PRIORITIZE THE PAPER'S LOGIC:** The core architecture and algorithms MUST be based on the provided text.
2.  **FILL THE GAPS WITH EXPERT KNOWLEDGE:** Where the paper is abstract, use your expert knowledge to make reasonable implementation choices (e.g., select appropriate libraries like NumPy, PyTorch; design helper functions).
3.  **PRODUCE COMPLETE & ROBUST CODE:** Do NOT use placeholders like `# ... implementation ...`. The script must be fully self-contained with all necessary imports and be well-commented.
4.  **PROVIDE A DEMONSTRATION:** The script MUST include a main execution block (`if __name__ == "__main__":`) that demonstrates its functionality with sample data.
5.  **OUTPUT ONLY CODE:** Your entire response MUST be ONLY the raw Python code. Do NOT include markdown fences (` ```python `) or any explanations.
"""
            console.print(f"[cyan]Coder ({escape(coder_model)}) is writing...[/cyan]")
            generated_code = await self.llm_provider.generate(
                model_name=coder_model,
                system_prompt=coder_persona,
                user_prompt=coder_prompt,
                temperature=0.7,
                max_output_tokens=65536
            )
            latest_code = generated_code.strip()
            self.workflow_history.append(f"**Cycle {i} - Coder's Script:**\n```python\n{latest_code}\n```")
            # Code inside markdown code fence is safe from Rich markup interpretation
            console.print(Panel(Markdown(f"```python\n{latest_code}\n```"), title=f"Coder ({escape(coder_model)})", border_style="cyan"))

            # --- Reviewer's Turn ---
            reviewer_prompt = f"""
**User's Application Query:** "{self.user_query}"
**Paper Context:** "{paper_title}"
**Full Workflow History (including the latest script from the Coder):**
{self._format_history()}
**Your Mission:**
As a Code Reviewer, provide a rigorous technical critique of the Coder's LATEST script. Your goal is to enforce the highest standards of quality.
**Review Mandate & Output Format:**
Your entire response must be a markdown-formatted list of required changes. If there are no issues, respond with "The code is approved as-is."
- **1. Correctness & Bugs:** Are there logical errors, typos, or potential runtime exceptions? Does it correctly implement the paper's logic?
- **2. Robustness & Edge Cases:** Is there missing error handling (`try...except`)? Could it fail on empty inputs or other edge cases?
- **3. Completeness & Adherence:** Did the Coder follow all instructions? Is the code self-contained? Is the `if __name__ == "__main__":` block a clear and effective demonstration?
- **4. Pythonic Style:** Could any part be rewritten to be more efficient, readable, or Pythonic?
"""
            console.print(f"[yellow]Reviewer ({escape(reviewer_model)}) is reviewing...[/yellow]")
            critique = await self.llm_provider.generate(
                model_name=reviewer_model,
                system_prompt=reviewer_persona,
                user_prompt=reviewer_prompt,
                temperature=0.7,
                max_output_tokens=4096
            )
            self.workflow_history.append(f"**Cycle {i} - Reviewer's Feedback:**\n{critique}")
            # Escape the critique to prevent Rich markup interpretation
            console.print(Panel(Markdown(escape(critique)), title=f"Reviewer ({escape(reviewer_model)})", border_style="yellow"))
        
        final_result = await self._run_finalization(latest_code, paper_title)
        # Escape the final result to prevent Rich markup interpretation
        console.print(Panel(Markdown(escape(final_result)), title="Final Refined Code and Explanation", border_style="green"))

        return final_result

async def _apply_to_single_document(
    llm_provider: LLMProvider,
    document: Dict,
    query: str
) -> Dict:
    """Runs the CodeRefinementWorkflow for a single paper."""
    pdf_hash = document['pdf_hash']
    paper_title = document.get("paper_title", "Unknown Paper")
    targeted_context = document.get("context", "")
    
    # Escape paper_title to prevent Rich markup interpretation
    console.print(f"[bold]Starting Code Refinement Workflow for:[/bold] '{escape(paper_title)}'")
    
    workflow = CodeRefinementWorkflow(
        llm_provider=llm_provider,
        paper_context=targeted_context,
        user_query=query
    )
    
    application_code = await workflow.run(paper_title=paper_title, num_iterations=1)

    # Escape paper_title to prevent Rich markup interpretation
    console.print(f"[bold green]✓ Finished workflow for:[/bold green] '{escape(paper_title)}'")

    return {"pdf_hash": pdf_hash, "paper_title": paper_title, "application": application_code}

async def run_code_tool(
    llm_provider: LLMProvider,
    documents: List[Dict],
    query: str
) -> List[Dict]:
    """The importable entry point for the tool, running the refinement workflow."""
    console.rule("[bold blue]Executing Code Generation Tool[/bold blue]")
    try:
        tasks = [_apply_to_single_document(llm_provider, doc, query) for doc in documents]
        results = await asyncio.gather(*tasks)
        return results
    
    except Exception as e:
        # Use stderr for error messages to avoid markup conflicts
        error_msg = str(e)
        print(f"An error occurred in the code tool: {error_msg}", file=sys.stderr)
        # Also log to console with proper escaping
        console.print(f"[bold red]An error occurred in the code tool:[/bold red] {escape(error_msg)}")
        return [{"pdf_hash": "error", "paper_title": "Error", "application": f"A critical error occurred: {error_msg}"}]