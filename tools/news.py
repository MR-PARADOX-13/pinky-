import feedparser


class NewsTool:

    DEFAULT_FEEDS = {
        "technology":
            "https://feeds.arstechnica.com/arstechnica/index",

        "nasa":
            "https://www.nasa.gov/rss/dyn/breaking_news.rss",

        "bbc":
            "https://feeds.bbci.co.uk/news/world/rss.xml",
    }

    def read(
        self,
        category="technology",
        limit=5,
    ):

        url = (
            self.DEFAULT_FEEDS.get(
                category,
                category,
            )
        )

        try:

            feed = feedparser.parse(
                url
            )

            entries = (
                feed.entries[:limit]
            )

            if not entries:
                return (
                    "No news items found."
                )

            output = []

            for index, entry in enumerate(
                entries,
                1,
            ):

                output.append(
                    f"{index}. "
                    f"{entry.get('title', '')}"
                )

            return "\n".join(
                output
            )

        except Exception as error:

            return (
                f"News error: {error}"
            )
