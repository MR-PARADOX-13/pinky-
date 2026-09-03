from ddgs import DDGS
from config import WEB_SEARCH_RESULTS


class WebSearch:

    def __init__(self, max_results=None):
        self.max_results = max_results or WEB_SEARCH_RESULTS

    def search(self, query):

        if not query or not query.strip():
            return []

        query = query.strip()

        try:

            with DDGS() as ddgs:

                results = ddgs.text(
                    query,
                    max_results=self.max_results
                )

                output = []

                for result in results:

                    output.append({
                        "title": result.get("title", ""),
                        "url": result.get("href", ""),
                        "snippet": result.get("body", ""),
                    })

                return output

        except Exception as error:

            print(f"⚠️ Web search failed: {error}")

            return []

    @staticmethod
    def format_results(results):

        if not results:
            return "No web search results were found."

        formatted = []

        for index, result in enumerate(results, 1):

            formatted.append(
                f"""SOURCE {index}
Title: {result.get('title', '')}
URL: {result.get('url', '')}
Content: {result.get('snippet', '')}"""
            )

        return "\n\n".join(formatted)
