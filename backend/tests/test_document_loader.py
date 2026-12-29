from unittest.mock import MagicMock, patch

from app.tools.document_loader import (clean_documents, digit_ratio,
                                       load_documents, split_documents)


class _Doc:
    def __init__(self, page_content):
        self.page_content = page_content


def test_document_loader_with_path():
    with patch('app.tools.document_loader.PyPDFLoader') as mock_loader:
        mock_instance = MagicMock()
        mock_instance.load.return_value = ["Doc1"]
        mock_loader.return_value = mock_instance
        docs = load_documents("dummy.pdf")
        assert docs == ["Doc1"]


def test_document_loader_default_path():
    with patch('app.tools.document_loader.PyPDFLoader') as mock_loader:
        mock_instance = MagicMock()
        mock_instance.load.return_value = ["DefaultDoc"]
        mock_loader.return_value = mock_instance
        # This will trigger 'if not pdf_path'
        docs = load_documents()
        assert docs == ["DefaultDoc"]


def test_split_documents():
    with patch('app.tools.document_loader.RecursiveCharacterTextSplitter') as mock_splitter:
        mock_instance = MagicMock()
        mock_instance.split_documents.return_value = ["Split1"]
        mock_splitter.from_tiktoken_encoder.return_value = mock_instance
        docs = [MagicMock(page_content="Doc1")]
        splits = split_documents(docs)
        assert splits == ["Split1"]


def test_digit_ratio():
    assert digit_ratio("abcd") == 0.0
    assert digit_ratio("1234") == 1.0
    assert digit_ratio("ab12") == 0.5
    assert digit_ratio("...") == 1.0, "no alphanumerics is treated as unusable"


def test_clean_documents_strips_the_pdf_watermark():
    prose = "Graham argues for a margin of safety. " * 10
    doc = _Doc(f"{prose}\nwww.fx1618.com\n")
    kept = clean_documents([doc])
    assert len(kept) == 1
    assert "fx1618" not in kept[0].page_content
    assert "margin of safety" in kept[0].page_content


def test_clean_documents_drops_page_break_fragments():
    assert clean_documents([_Doc("www.fx1618.com")]) == []
    assert clean_documents([_Doc("To E.M.G.")]) == []


def test_clean_documents_drops_number_dense_tables():
    table = "1962 9.8 13.4 14.4 12.2 7.6 30.1 20.1 " * 8
    assert clean_documents([_Doc(table)]) == []


def test_clean_documents_keeps_prose_that_merely_mentions_numbers():
    prose = ("The defensive investor should require uninterrupted dividend payments "
             "for at least the past 20 years before buying any common stock at all. ") * 3
    kept = clean_documents([_Doc(prose)])
    assert len(kept) == 1
    assert "20 years" in kept[0].page_content


def test_clean_documents_collapses_runs_of_whitespace():
    prose = "Value   investing    rewards    patience. " * 10
    kept = clean_documents([_Doc(prose)])
    assert "   " not in kept[0].page_content
