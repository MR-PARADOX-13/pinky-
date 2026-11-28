from ddgs import DDGS

query = "best UX UI design GitHub repositories"

print(f"🔎 Searching: {query}\n")

with DDGS() as ddgs:
    results = ddgs.text(
        query,
        max_results=5
    )

    for i, result in enumerate(results, 1):
        print(f"{i}. {result['title']}")
        print(f"   {result['href']}")
        print(f"   {result['body']}\n")