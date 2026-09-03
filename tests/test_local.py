from ollama import chat

response = chat(
    model="gemma4:latest",
    messages=[
        {
            "role": "user",
            "content": "Hello! Give me a one sentence introduction.",
        }
    ],
)

print("\nGemma 4:")
print(response.message.content)