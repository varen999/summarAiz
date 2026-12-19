import os
from unittest.mock import patch

from app import ai


class FakeTokenizer:
    model_max_length=64
    def num_special_tokens_to_add(self,pair=False): return 2
    def encode(self,text,add_special_tokens=False): return text.split()
    def decode(self,tokens,skip_special_tokens=True): return ' '.join(tokens)

def test_summary_returns_text():
    text = "Photosynthesis is the process by which plants convert light energy into chemical energy. Chlorophyll absorbs sunlight. Plants use carbon dioxide and water to produce glucose and oxygen. This process supports most food chains."
    with patch.dict(os.environ,{"USE_BART":"0"}):
        assert ai.summarize(text, "short")

def test_notes_has_key_points():
    with patch.dict(os.environ,{"USE_BART":"0"}):
        notes = ai.make_notes("A cell is the basic unit of life. Cells contain genetic material. The nucleus stores DNA.")
    assert "key_points" in notes

def test_question_returns_grounded_excerpt():
    result = ai.answer_question("The nucleus stores DNA in eukaryotic cells.", "Where is DNA stored?")
    assert result["sources"]


def test_model_loading_error_is_not_silently_extractive():
    text=" ".join(["Quantum computing uses qubits and superposition."]*8)
    with patch.dict(os.environ,{"USE_BART":"1","ALLOW_EXTRACTIVE_FALLBACK":"0"}), patch.object(ai,"_load_summary_model",side_effect=ai.SummarizationError("model unavailable")):
        try:
            ai.summarize(text,"medium")
            assert False, "BART error must be surfaced"
        except ai.SummarizationError as exc:
            assert "model unavailable" in str(exc)


def test_extractive_fallback_requires_explicit_configuration():
    text=" ".join(["Quantum computing uses qubits and superposition."]*8)
    with patch.dict(os.environ,{"USE_BART":"1","ALLOW_EXTRACTIVE_FALLBACK":"1"}), patch.object(ai,"_load_summary_model",side_effect=ai.SummarizationError("model unavailable")):
        result=ai.summarize(text,"medium")
    assert result


def test_recursive_reduction_covers_late_sections_without_oversized_inputs():
    tokenizer=FakeTokenizer(); calls=[]
    def fake_generate(text,_tokenizer,_model,_device,maximum,_minimum):
        calls.append((len(_tokenizer.encode(text)),maximum,text))
        marker="FINAL_SECTION_SIGNAL" if "FINAL_SECTION_SIGNAL" in text else "EARLY_SECTION"
        if maximum==165: return "Final coherent summary " + marker
        return (marker+" ")*12
    paragraphs=[f"section {i} "+"context "*45 for i in range(109)]
    paragraphs.append("final section FINAL_SECTION_SIGNAL "+"context "*42)
    with patch.dict(os.environ,{"USE_BART":"1","ALLOW_EXTRACTIVE_FALLBACK":"0"}), patch.object(ai,"_load_summary_model",return_value=(tokenizer,object(),"cpu")), patch.object(ai,"_generate_bart_piece",side_effect=fake_generate):
        result=ai.summarize("\n\n".join(paragraphs),"medium")
    assert "FINAL_SECTION_SIGNAL" in result
    assert len(calls)>110
    assert all(size<=62 for size,_,_ in calls)


def test_summary_modes_use_distinct_final_generation_limits():
    tokenizer=FakeTokenizer(); limits=[]
    def fake_generate(text,_tokenizer,_model,_device,maximum,_minimum):
        limits.append(maximum); return "coherent generated summary"
    text=" ".join(["concept"]*45)
    with patch.dict(os.environ,{"USE_BART":"1"}), patch.object(ai,"_load_summary_model",return_value=(tokenizer,object(),"cpu")), patch.object(ai,"_generate_bart_piece",side_effect=fake_generate):
        for mode in ("short","medium","detailed"): ai.summarize(text,mode)
    assert 85 in limits and 165 in limits and 260 in limits
