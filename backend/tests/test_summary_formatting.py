import os
from unittest.mock import patch

from app import ai


def test_page_markers_are_removed_from_summary_text():
    text='[Page 1]\nQuantum computing uses qubits.\n\n[Page 2]\nA qubit is a quantum state.'
    cleaned=ai.clean_for_summary(text)
    assert '[Page' not in cleaned
    assert 'Quantum computing' in cleaned


def test_math_equation_is_preserved_in_summary():
    text='[Page 4]\nA nonzero vector v is an eigenvector of A with eigenvalue lambda if A v = lambda v.'
    with patch.dict(os.environ,{"USE_BART":"0"}):
        result=ai.summarize(text, 'detailed')
    assert 'Mathematical expressions' in result
    assert 'A v = lambda v' in result or 'Av = lambda v' in result
    assert '[Page' not in result


def test_equation_extraction_keeps_display_equations():
    equations=ai.extract_equations('Eigenvector condition:\nAv = λv')
    assert equations
    assert 'Av = λv' in equations


class FakeTokenizer:
    model_max_length=64
    def num_special_tokens_to_add(self,pair=False): return 2
    def encode(self,text,add_special_tokens=False): return text.split()
    def decode(self,tokens,skip_special_tokens=True): return ' '.join(tokens)


def test_cleanup_removes_toc_but_keeps_repeated_definition_and_paragraphs():
    definition="Entropy is a measure of uncertainty in a system."
    text="TABLE OF CONTENTS\n1 Introduction ........ 1\n2 Entropy ........ 3\n\n"+definition+"\n\nA separate explanation follows.\n\n"+definition
    cleaned=ai.clean_for_summary(text)
    assert "TABLE OF CONTENTS" not in cleaned
    assert "Introduction ........" not in cleaned
    assert cleaned.count(definition)==2
    assert "\n\nA separate explanation" in cleaned


def test_chunks_preserve_headings_overlap_and_token_budget():
    tokenizer=FakeTokenizer()
    text="THERMODYNAMICS\n\nalpha beta gamma epsilon\n\nepsilon zeta eta theta\n\niota kappa lambda mu"
    chunks=ai._token_chunks(text,tokenizer,max_tokens=12,overlap_tokens=6)
    assert len(chunks)>=2
    assert all(len(tokenizer.encode(chunk.text))<=12 for chunk in chunks)
    assert all(chunk.text.startswith("THERMODYNAMICS") for chunk in chunks)
    assert "epsilon" in chunks[0].text and "epsilon" in chunks[1].text


def test_latex_unicode_and_prose_math_are_preserved():
    text="A nonzero vector v is an eigenvector if A v = lambda v.\n\n\\frac{a}{b} = c\n\n|ψ⟩ = α|0⟩ + β|1⟩"
    equations=ai.extract_equations(text)
    assert any("A v = lambda v" in item for item in equations)
    assert any("\\frac{a}{b} = c" in item for item in equations)
    assert any("|ψ⟩" in item for item in equations)
