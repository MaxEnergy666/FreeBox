from pathlib import Path

import pytest

from freebox.tools.document.word_to_pdf import find_engine
from tests.sample_documents import write_sample


@pytest.fixture(scope="session")
def engine() -> Path:
    program = find_engine()
    if program is None:
        pytest.skip("Prepare the LibreOffice runtime to run the integration tests.")
    return program


@pytest.fixture
def word_sample(tmp_path: Path) -> Path:
    folder = tmp_path / "输入 文档"
    folder.mkdir()
    path = folder / "项目 进展.DOCX"
    write_sample(path)
    return path
