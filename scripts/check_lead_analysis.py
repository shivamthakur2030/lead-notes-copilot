
from pprint import pprint

from llm.client import analyze_lead_note

sample_note = """
Rahul from ABC Technologies is interested in
our premium package.

He likes the features but thinks the pricing
is slightly expensive.

He requested a follow-up next Monday.
"""

result = analyze_lead_note(sample_note)

print("\nLEAD ANALYSIS:")
pprint(result["analysis"])

print("\nUSAGE INFORMATION:")
print("Model:", result["model_name"])
print("Input tokens:", result["input_tokens"])
print("Output tokens:", result["output_tokens"])
print("Thinking tokens:", result["thoughts_tokens"])
print("Total tokens:", result["total_tokens"])
print("Latency:", result["latency_ms"], "ms")
