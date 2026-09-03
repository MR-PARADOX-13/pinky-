import requests

from bs4 import BeautifulSoup

from config import (
    WEB_READER_MAX_CHARS,
)


class WebReader:

    def read(self, url):

        try:

            response = requests.get(
                url,
                timeout=20,
                headers={
                    "User-Agent":
                        "Pinky-AI/3.0"
                },
            )

            response.raise_for_status()

            soup = BeautifulSoup(
                response.text,
                "lxml",
            )

            for tag in soup(
                [
                    "script",
                    "style",
                    "noscript",
                    "svg",
                    "nav",
                    "footer",
                ]
            ):
                tag.decompose()

            text = soup.get_text(
                separator=" "
            )

            text = " ".join(
                text.split()
            )

            return text[
                :WEB_READER_MAX_CHARS
            ]

        except Exception as error:

            return (
                "Could not read page: "
                f"{error}"
            )
