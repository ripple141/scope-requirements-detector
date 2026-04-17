"""Unit tests for document ingestion."""
import os
import tempfile
import pytest
from src.ingest import read_document


def test_read_markdown_file():
    with tempfile.NamedTemporaryFile(suffix=".md", mode="w", delete=False) as f:
        f.write("# Title\n\nSome requirement text.")
        path = f.name

    try:
        text = read_document(path)
        assert "Title" in text
        assert "requirement" in text
    finally:
        os.unlink(path)


def test_read_txt_file():
    with tempfile.NamedTemporaryFile(suffix=".txt", mode="w", delete=False) as f:
        f.write("Plain text requirement")
        path = f.name

    try:
        text = read_document(path)
        assert "Plain text" in text
    finally:
        os.unlink(path)


def test_raw_text_passthrough():
    raw = "This is raw requirement text with no file path"
    result = read_document(raw)
    assert result == raw


def test_unsupported_extension_raises():
    with tempfile.NamedTemporaryFile(suffix=".xyz", delete=False) as f:
        path = f.name

    try:
        with pytest.raises(ValueError, match="Unsupported file type"):
            read_document(path)
    finally:
        os.unlink(path)
