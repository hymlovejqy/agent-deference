"""Download the same NLTK sentence splitter as the original run. No model calls."""

from hashlib import sha256
import io
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

URL = "https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/packages/tokenizers/punkt_tab.zip"
DIGEST = "e57f64187974277726a3417ca6f181ec5403676c717672eef6a748a7b20e0106"
TARGET = Path(__file__).resolve().parents[1] / "build/ifeval/nltk_data/tokenizers"


def install(raw):
    if sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Unexpected NLTK resource hash")
    with ZipFile(io.BytesIO(raw)) as z:
        for name in (
            "abbrev_types.txt",
            "collocations.tab",
            "ortho_context.tab",
            "sent_starters.txt",
        ):
            rel = "punkt_tab/english/" + name
            dest = TARGET / rel
            dest.parent.mkdir(exist_ok=True, parents=True)
            dest.write_bytes(z.read(rel))


if __name__ == "__main__":
    with urlopen(URL, timeout=45) as response:
        install(response.read())
    print(TARGET)
