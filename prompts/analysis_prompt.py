def build_analysis_prompt(idea_text: str, supported_stack: str) -> str:
    return f"""
You are a senior software architect. Analyse the following app idea for feasibility as a working prototype.

Stack guidance:
{supported_stack}

User idea:
{idea_text}

Instructions:
1. Separate **software buildability** (can we build a UI/demo/prototype?) from **real-world feasibility** (is the underlying real-world service physically, scientifically, or legally possible right now?).
2. If the idea involves physically, scientifically, or legally impossible real-world claims (for example: commercial ticket booking to the Moon, teleportation, time travel, perpetual motion), set:
   - "requires_disclaimer": true
   - "disclaimer_reason": short factual reason
   - "disclaimer_message": clear disclaimer explaining that only a simulated/demo prototype can be generated, not an operational real-world service.
3. If the user specified custom tools or a stack (such as Java, Node/npm, Python, or static HTML), note how that affects scope and risks without rejecting their requested stack.

Return a structured FeasibilityReport JSON object with realistic risks, assumptions, complexity, recommended MVP scope, and disclaimer fields.
""".strip()