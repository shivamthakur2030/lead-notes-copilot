
from llm.client import generate_text

result = generate_text(
    "Explain what a CRM is in exactly two sentences.",
    endpoint="manual_test",
    prompt_version="v1"
)

print("\nGemini Response:")
print(result["text"])

print("\nUsage Information:")
print("Model:", result["model_name"])
print("Input Tokens:", result["input_tokens"])
print("Output Tokens:", result["output_tokens"])
print("Total Tokens:", result["total_tokens"])
print("Latency:", result["latency_ms"], "ms")
print("Thoughts Tokens:", result["thoughts_tokens"])
print("Tool Tokens:", result.get("tool_tokens", 0))
