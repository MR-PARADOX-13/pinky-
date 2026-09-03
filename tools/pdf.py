from pathlib import Path

from pypdf import PdfReader


class PDFTool:

    def read(self, path):

        path = Path(
            path
        ).expanduser()

        if not path.exists():
            return (
                "PDF does not exist."
            )

        try:

            reader = PdfReader(
                str(path)
            )

            pages = []

            for page in reader.pages:

                text = (
                    page.extract_text()
                    or ""
                )

                pages.append(text)

            return "\n\n".join(
                pages
            )[:50000]

        except Exception as error:

            return (
                f"Could not read PDF: "
                f"{error}"
            )
