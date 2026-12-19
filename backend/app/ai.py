import re, os
import threading
from collections import Counter
from dataclasses import dataclass

_STOP=set('a an the and or but if then is are was were be been being to of in on for with as by from at this that these those it its into about over under we you your they them their he she his her i'.split())


class SummarizationError(RuntimeError):
    """A model/configuration failure that the API can report clearly."""


@dataclass(frozen=True)
class DocumentChunk:
    text: str
    section: str | None
    index: int


@dataclass(frozen=True)
class SummaryUnit:
    text: str
    sections: frozenset[str]


_MODEL_LOCK=threading.RLock()
_INFERENCE_LOCK=threading.BoundedSemaphore(1)
_MODEL_CACHE={"tokenizer":None,"model":None,"device":None,"name":None}


def _is_toc_line(line: str) -> bool:
    value=re.sub(r'\s+',' ',line).strip()
    return bool(re.search(r'(?:\.{2,}|…{2,}|·{3,})\s*\d{0,4}\s*$',value) or (len(value)<180 and re.match(r'^\d+(?:\.\d+){1,4}\s+',value) and re.search(r'\s\d{1,3}\s*$',value)))


def _is_math_line(line: str) -> bool:
    relation=bool(re.search(r'(?:=|≠|≤|≥|≈|→|↔|∝)',line))
    math=bool(re.search(r'[λμσαβγΔ∑∫√∞×±ψφθ⟨⟩|^_{}]|\\(?:frac|sum|int|sqrt|lambda|mu|alpha|beta)|\$[^$]+\$|\b(?:lambda|alpha|beta|sigma|delta|eigenvalue|eigenvector)\b',line,re.I))
    return relation and math


def _is_heading(line: str) -> bool:
    value=line.strip()
    if not value or _is_math_line(value) or len(value)>120: return False
    if value.startswith('#') or value.endswith(':'): return True
    letters=re.sub(r'[^A-Za-z]+','',value)
    return bool(letters and letters.isupper() and len(value.split())<=14)


def clean_for_summary(text: str) -> str:
    """Conservatively remove extraction noise while retaining document structure."""
    lines=[]; in_contents=False; previous=None
    for raw in (text or '').replace('\x0c','\n').replace('\u00ad','').splitlines():
        line=raw.strip()
        if not line:
            lines.append(''); previous=None; continue
        if re.fullmatch(r'\[(?:page|slide|sheet|table)\s*:?\s*[^\]]*\]',line,re.I): continue
        line=re.sub(r'^\[(?:page|slide|sheet|table)\s*:?\s*[^\]]*\]\s*','',line,flags=re.I)
        if re.fullmatch(r'(?:page|slide)\s+\d+',line,re.I): continue
        if re.fullmatch(r'(?:table\s+of\s+)?contents|index',line,re.I): in_contents=True; continue
        if _is_toc_line(line): continue
        if in_contents:
            if re.match(r'^\d+(?:\.\d+){0,4}\s+\S+',line) and len(line)<150 and not re.search(r'[.!?]',line): continue
            in_contents=False
        line=re.sub(r'[ \t]+',' ',line).strip()
        key=re.sub(r'\W+','',line.lower())
        if key and key==previous: continue
        lines.append(line); previous=key
    blocks=[]
    for block in re.split(r'\n\s*\n','\n'.join(lines)):
        block_lines=[line.strip() for line in block.splitlines() if line.strip()]
        if not block_lines: continue
        rebuilt=[]
        for line in block_lines:
            if rebuilt and not _is_math_line(rebuilt[-1]) and not _is_math_line(line):
                prior=rebuilt[-1]
                if prior.endswith('-') and line[:1].islower(): rebuilt[-1]=prior[:-1]+line; continue
                if not re.search(r'[.!?:;]$',prior) and line[:1].islower() and not _is_heading(prior): rebuilt[-1]=prior+' '+line; continue
            rebuilt.append(line)
        blocks.append('\n'.join(rebuilt))
    return '\n\n'.join(blocks).strip()


def sentences(text):
    text=re.sub(r'\s+',' ',text).strip()
    return [s.strip() for s in re.split(r'(?<=[.!?])\s+(?=[A-Z0-9\[])',text) if len(s.strip())>25]


def extract_equations(text):
    """Collect source equations, including prose relations such as A v = lambda v."""
    source=clean_for_summary(text); found=[]
    candidates=[line.strip() for line in source.splitlines() if line.strip()]
    candidates.extend(re.split(r'(?<=[.;])\s+',re.sub(r'\s+',' ',source)))
    for line in candidates:
        if len(line)<=240 and len(line.split())<=20 and _is_math_line(line):
            line=re.sub(r'^\$\$?|\$\$?$','',line).strip()
            if line and line not in found: found.append(line)
    patterns=[
        r'\b[A-Za-z]{1,3}\s*(?:\([^)]{1,12}\))?\s*=\s*(?:λ|μ|α|β|lambda|mu|alpha|beta)\s*[A-Za-z]{1,3}\b',
        r'\b[A-Za-z]\s+[A-Za-z]\s*=\s*(?:λ|μ|α|β|lambda|mu|alpha|beta)\s*[A-Za-z]\b',
        r'\|[^|\n]{1,24}[>⟩]\s*=\s*[^.;,]{3,80}',
        r'⟨[^⟩\n]{1,24}[⟩]\s*=\s*[^.;,]{3,80}',
        r'\\(?:frac|sum|int|sqrt)\{?[^\n]{1,120}?\s*=\s*[^\n]{1,120}',
        r'\$[^$\n]{1,120}(?:=|≤|≥|≈)[^$\n]{1,120}\$',
        r'\b[A-Za-z]\s*=\s*[^,;.]{1,55}(?:\^\s*\d+|²|³)',
    ]
    for pattern in patterns:
        for match in re.finditer(pattern,source,re.I):
            value=re.sub(r'\s+',' ',match.group(0)).strip()
            if value not in found: found.append(value)
    unique=[]; seen=set()
    for value in found:
        key=re.sub(r'\s+','',value).lower()
        if key not in seen: seen.add(key); unique.append(value)
    return unique[:14]


def extractive_summary(text, mode='medium'):
    text=clean_for_summary(text)
    sents=sentences(text)
    if not sents: return text[:1200] if text else 'No readable text was found in this document.'
    if len(sents)<=3: return ' '.join(sents)
    words=re.findall(r'[a-zA-Z][a-zA-Z0-9-]+',text.lower()); freq=Counter(w for w in words if w not in _STOP and len(w)>2)
    scored=[]
    for i,s in enumerate(sents):
        sw=re.findall(r'[a-zA-Z][a-zA-Z0-9-]+',s.lower()); score=sum(freq[w] for w in sw if w not in _STOP)/(len(sw)**0.6+1)
        if i==0: score*=1.12
        scored.append((score,i,s))
    ratio={'short':0.15,'medium':0.28,'detailed':0.45}.get(mode,0.28)
    count=max(2,min(len(sents),int(len(sents)*ratio)+1, 18 if mode=='detailed' else 12))
    chosen=sorted(i for _,i,_ in sorted(scored,reverse=True)[:count])
    return ' '.join(sents[i] for i in chosen)

def _flag(name, default):
    return os.getenv(name,default).lower() in ('1','true','yes')


def _requested_device(torch, override=None):
    preference=(override or os.getenv('BART_DEVICE','auto')).lower()
    if preference not in ('auto','cpu','cuda'):
        raise SummarizationError('BART_DEVICE must be auto, cpu, or cuda.')
    if preference=='cpu': return 'cpu'
    if preference=='cuda':
        if not torch.cuda.is_available(): raise SummarizationError('BART_DEVICE=cuda was requested, but CUDA is unavailable to PyTorch.')
        return 'cuda'
    return 'cuda' if torch.cuda.is_available() else 'cpu'


def unload_summary_model():
    """Release the cached model, notably after a CUDA OOM."""
    with _MODEL_LOCK:
        _MODEL_CACHE.update(tokenizer=None,model=None,device=None,name=None)
        try:
            import torch
            if torch.cuda.is_available(): torch.cuda.empty_cache()
        except Exception:
            pass



def _load_summary_model(device_override=None):
    """Lazily cache BART and select CUDA/FP16 when the configuration allows it."""
    try:
        import torch
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
    except ImportError as exc:
        raise SummarizationError('BART dependencies are unavailable. Install torch, transformers, and sentencepiece, then restart the backend.') from exc
    name=os.getenv('BART_MODEL','facebook/bart-large-cnn'); device=_requested_device(torch,device_override)
    with _MODEL_LOCK:
        if _MODEL_CACHE['model'] is not None and _MODEL_CACHE['name']==name and _MODEL_CACHE['device']==device:
            return _MODEL_CACHE['tokenizer'],_MODEL_CACHE['model'],device
        unload_summary_model()
        try:
            tokenizer=AutoTokenizer.from_pretrained(name)
            model_kwargs = {}

            if device == 'cuda':
                model_kwargs['dtype'] = torch.float16

            model = AutoModelForSeq2SeqLM.from_pretrained(name, **model_kwargs)
            model.to(device); model.eval()
            
        except Exception as exc:
            unload_summary_model()
            raise SummarizationError(f"Could not load BART model '{name}' on {device}. Check network access for the first download, PyTorch, and available GPU memory. Details: {str(exc)[:240]}") from exc
        _MODEL_CACHE.update(tokenizer=tokenizer,model=model,device=device,name=name)
        return tokenizer,model,device


def _input_token_budget(tokenizer, model=None, requested=None):
    limits=[]
    token_limit=getattr(tokenizer,'model_max_length',None)
    if isinstance(token_limit,int) and 0<token_limit<100000: limits.append(token_limit)
    position_limit=getattr(getattr(model,'config',None),'max_position_embeddings',None)
    if isinstance(position_limit,int) and position_limit>0: limits.append(position_limit)
    actual=min(limits) if limits else (requested or 900)
    specials=tokenizer.num_special_tokens_to_add(pair=False) if callable(getattr(tokenizer,'num_special_tokens_to_add',None)) else 2
    available=max(1,actual-specials)
    return min(available,requested) if requested else available


def _paragraph_units(text):
    paragraphs=[part.strip() for part in re.split(r'\n\s*\n',text) if part.strip()]
    if len(paragraphs)<=1: paragraphs=[line.strip() for line in text.splitlines() if line.strip()] or [text]
    result=[]; section=None
    for paragraph in paragraphs:
        if _is_heading(paragraph): section=paragraph; continue
        pieces=sentences(paragraph) if len(paragraph.split())>180 and not _is_math_line(paragraph) else [paragraph]
        for piece in pieces or [paragraph]:
            if piece.strip(): result.append((section,piece.strip()))
    return result


def _render_chunk(section, entries):
    return ((section+'\n') if section else '')+'\n'.join(entries)


def _split_oversized_prose(text, tokenizer, budget, overlap):
    sentence_parts=sentences(text)
    if len(sentence_parts)>1:
        pieces=[]; current=[]
        for sentence in sentence_parts:
            if current and len(tokenizer.encode(' '.join(current+[sentence]),add_special_tokens=False))>budget:
                pieces.append(' '.join(current)); current=[current[-1],sentence] if overlap else [sentence]
            else: current.append(sentence)
        if current: pieces.append(' '.join(current))
        return pieces
    ids=tokenizer.encode(text,add_special_tokens=False); step=max(1,budget-overlap)
    return [tokenizer.decode(ids[start:start+budget],skip_special_tokens=True) for start in range(0,len(ids),step)]


def _token_chunks(text, tokenizer, model=None, max_tokens=850, overlap_tokens=60):
    """Create heading-aware, complete-unit chunks under the actual BART budget."""
    budget=_input_token_budget(tokenizer,model,max_tokens); overlap_tokens=max(0,min(overlap_tokens,budget//3))
    chunks=[]; section=None; entries=[]
    def count(candidate_section,candidate_entries): return len(tokenizer.encode(_render_chunk(candidate_section,candidate_entries),add_special_tokens=False))
    def flush():
        nonlocal entries
        if not entries: return
        chunks.append(DocumentChunk(_render_chunk(section,entries),section,len(chunks)))
        retained=[]
        for entry in reversed(entries):
            if _is_math_line(entry): break
            proposal=[entry]+retained
            if count(section,proposal)>overlap_tokens+(len(tokenizer.encode(section,add_special_tokens=False)) if section else 0): break
            retained=proposal
        entries=retained
    for unit_section,unit in _paragraph_units(text):
        if unit_section!=section:
            flush(); section=unit_section; entries=[]
        if count(section,[unit])>budget:
            if _is_math_line(unit): raise SummarizationError('A mathematical expression exceeds the model input budget and cannot be safely split.')
            for piece in _split_oversized_prose(unit,tokenizer,budget,overlap_tokens):
                rendered=_render_chunk(section,[piece])
                chunks.append(DocumentChunk(rendered if len(tokenizer.encode(rendered,add_special_tokens=False))<=budget else piece,section,len(chunks)))
            continue
        if entries and count(section,entries+[unit])>budget:
            flush()
            while entries and count(section,entries+[unit])>budget: entries.pop(0)
        entries.append(unit)
    flush()
    return chunks or ([DocumentChunk(text.strip(),None,0)] if text.strip() else [])



def _generate_bart_piece(text, tokenizer, model, device, max_new_tokens, min_new_tokens):
    """Generate one summary without truncating input or mutating model config."""
    import torch

    budget = _input_token_budget(tokenizer, model)
    size = len(tokenizer.encode(text, add_special_tokens=False))
    if size > budget:
        raise SummarizationError(
            f"Refusing to truncate a {size}-token input; safe budget is {budget}."
        )

    try:
        with _INFERENCE_LOCK, torch.inference_mode():
            inputs = tokenizer(text, return_tensors="pt", truncation=False)
            inputs = {key: value.to(device) for key, value in inputs.items()}

            output = model.generate(
                **inputs,
                max_new_tokens=max_new_tokens,
                min_new_tokens=min(min_new_tokens, max_new_tokens - 1),
                num_beams=4,
                do_sample=False,
                length_penalty=1.05,
                no_repeat_ngram_size=3,
                early_stopping=True,
                forced_bos_token_id=0,
            )

    except Exception as exc:
        if "out of memory" in str(exc).lower() or "cuda oom" in str(exc).lower():
            unload_summary_model()
            raise SummarizationError(
                "CUDA ran out of memory. The cached model was released."
            ) from exc
        raise SummarizationError(
            f"BART generation failed on {device}: {str(exc)[:240]}"
        ) from exc

    result = tokenizer.decode(output[0], skip_special_tokens=True).strip()
    result = re.sub(r"\s+", " ", result)
    result = re.sub(r"(?<=[.!?])(?=[A-Z])", " ", result)
    result = re.sub(r"\beigen\s+vector\b", "eigenvector", result, flags=re.I)
    return result.strip()

def _render_summary_units(units):
    return '\n\n'.join((next(iter(unit.sections))+'\n' if len(unit.sections)==1 else '')+unit.text for unit in units)


def _reduce_summaries(units, tokenizer, model, device):
    """Recursively reduce every intermediate summary until final synthesis fits."""
    budget=_input_token_budget(tokenizer,model); current=units
    for _round in range(32):
        if len(tokenizer.encode(_render_summary_units(current),add_special_tokens=False))<=budget: return _render_summary_units(current)
        groups=[]; group=[]
        for unit in current:
            candidate=group+[unit]
            if group and len(tokenizer.encode(_render_summary_units(candidate),add_special_tokens=False))>budget:
                groups.append(group); group=[unit]
            else: group=candidate
            if len(tokenizer.encode(_render_summary_units(group),add_special_tokens=False))>budget: raise SummarizationError('An intermediate summary exceeds the safe token budget and cannot be reduced without truncation.')
        if group: groups.append(group)
        before=sum(len(tokenizer.encode(unit.text,add_special_tokens=False)) for unit in current); reduced=[]
        for group in groups:
            sections=frozenset(section for unit in group for section in unit.sections)
            reduced.append(SummaryUnit(_generate_bart_piece(_render_summary_units(group),tokenizer,model,device,135,40),sections))
        after=sum(len(tokenizer.encode(unit.text,add_special_tokens=False)) for unit in reduced)
        if after>=before and len(reduced)>=len(current): raise SummarizationError('Recursive reduction did not shrink the input; refusing to omit later document sections.')
        current=reduced
    raise SummarizationError('Recursive reduction exceeded 32 rounds; refusing to truncate source coverage.')



def _ollama_chat(prompt, *, system=None, max_tokens=500):
    """Call the local Ollama chat API without adding a Python dependency."""
    import json
    import urllib.request
    import urllib.error

    host=os.getenv('OLLAMA_HOST','http://127.0.0.1:11434').rstrip('/')
    model=os.getenv('OLLAMA_MODEL','qwen2.5:7b')
    payload={
        'model': model,
        'stream': False,
        'messages': ([{'role':'system','content':system}] if system else []) + [
            {'role':'user','content':prompt}
        ],
        'options': {
            'temperature': float(os.getenv('OLLAMA_TEMPERATURE','0.15')),
            'num_ctx': int(os.getenv('OLLAMA_NUM_CTX','6144')),
            'num_predict': int(max_tokens),
            'top_p': 0.85,
            'repeat_penalty': 1.08
        }
    }
    request=urllib.request.Request(
        host+'/api/chat',
        data=json.dumps(payload).encode('utf-8'),
        headers={'Content-Type':'application/json'},
        method='POST'
    )
    try:
        with urllib.request.urlopen(request,timeout=int(os.getenv('OLLAMA_TIMEOUT','900'))) as response:
            data=json.loads(response.read().decode('utf-8'))
        result=(data.get('message') or {}).get('content','').strip()
        if not result:
            raise SummarizationError('Ollama returned an empty response.')
        return result
    except urllib.error.HTTPError as exc:
        detail=exc.read().decode('utf-8','replace')[:400]
        raise SummarizationError(f'Ollama request failed ({exc.code}): {detail}') from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise SummarizationError(
            'Could not reach Ollama at '+host+'. Make sure the Ollama app is running. Details: '+str(exc)[:220]
        ) from exc


def _ollama_word_chunks(text, max_words=1400):
    """Split on paragraph boundaries; never discard the document tail."""
    paragraphs=[p.strip() for p in re.split(r'\n\s*\n',text) if p.strip()]
    if not paragraphs:
        paragraphs=[p.strip() for p in text.splitlines() if p.strip()]
    chunks=[]; current=[]; count=0
    for paragraph in paragraphs:
        words=paragraph.split()
        if len(words)>max_words:
            # Split unusually long paragraphs at sentence boundaries.
            sentences_list=re.split(r'(?<=[.!?])\s+',paragraph)
            for sentence in sentences_list:
                sw=len(sentence.split())
                if current and count+sw>max_words:
                    chunks.append('\n\n'.join(current)); current=[]; count=0
                if sw>max_words:
                    tokens=sentence.split()
                    for i in range(0,len(tokens),max_words):
                        if current: chunks.append('\n\n'.join(current)); current=[]; count=0
                        chunks.append(' '.join(tokens[i:i+max_words]))
                else:
                    current.append(sentence); count+=sw
            continue
        if current and count+len(words)>max_words:
            chunks.append('\n\n'.join(current)); current=[]; count=0
        current.append(paragraph); count+=len(words)
    if current: chunks.append('\n\n'.join(current))
    return chunks


_OLLAMA_SYSTEM = """You are the document summarization engine for summarAIz.
Summarize only what the supplied source supports. Preserve the author's meaning,
important qualifications, named concepts, definitions, theorem statements,
assumptions, equations, numerical results, examples and conclusions.
Do not invent facts, citations, results, or claims. Do not claim a known result
is original. If the source is uncertain or incomplete, preserve that uncertainty.
Use clear, precise prose. Avoid repeating the same point. Keep technical terms
and mathematical notation unchanged wherever possible."""


def _ollama_summarize_chunk(chunk, mode, index, total):
    targets={
        'short':'Write a compact summary of the central question, main ideas and conclusion. Aim for 100-140 words.',
        'medium':'Write a coherent section summary covering the important concepts, reasoning, evidence, examples and conclusions. Aim for 180-260 words.',
        'detailed':'Write a thorough but concise section summary. Preserve definitions, logical steps, theorem conditions, equations, numerical examples, algorithms and limitations. Aim for 280-420 words.'
    }
    prompt=f"""Summarize source segment {index} of {total}.
{targets[mode]}

Important:
- Retain the segment's specific contribution and supporting details.
- Include equations as plain text or LaTeX when present.
- Distinguish definitions, established results, methods and the author's own contribution.
- Do not add a generic introduction or conclusion unless the source segment contains one.

SOURCE SEGMENT:
{chunk}"""
    return _ollama_chat(prompt,system=_OLLAMA_SYSTEM,max_tokens={'short':220,'medium':380,'detailed':560}[mode])


def _ollama_reduce(items, mode):
    """Reduce summaries in groups until one complete synthesis fits the context."""
    max_group_words=2600
    current=items[:]
    for depth in range(8):
        if len(current)==1:
            return current[0]
        groups=[]; group=[]; words=0
        for item in current:
            n=len(item.split())
            if group and words+n>max_group_words:
                groups.append(group); group=[]; words=0
            group.append(item); words+=n
        if group: groups.append(group)
        reduced=[]
        for group in groups:
            prompt=f"""Combine these summaries into one accurate, non-repetitive synthesis.
Preserve every distinct important idea, section-specific result, equation,
example, numerical value and qualification. Do not introduce unsupported claims.
This is reduction pass {depth+1}; retain coverage rather than making it overly short.

SUMMARY MATERIAL:
{chr(10).join('--- SUMMARY ---'+chr(10)+x for x in group)}"""
            reduced.append(_ollama_chat(prompt,system=_OLLAMA_SYSTEM,max_tokens=900 if mode=='detailed' else 650))
        if len(reduced)>=len(current):
            # One final group can still be reduced by tightening the input in pairs.
            if len(current)>1 and len(groups)==len(current):
                raise SummarizationError('Ollama could not reduce the intermediate summaries safely.')
        current=reduced
    raise SummarizationError('Ollama hierarchical synthesis exceeded its safety limit.')


def _ollama_final(summary_material, mode):
    instructions={
        'short':'Produce a concise, standalone summary of about 150-200 words.',
        'medium':'Produce a well-structured standalone summary of about 350-500 words.',
        'detailed':'Produce a comprehensive standalone summary of about 650-900 words. Organize it into meaningful paragraphs or headings when appropriate.'
    }
    prompt=f"""Create the final {mode} summary from the complete intermediate document summaries.
{instructions[mode]}

Requirements:
- Cover the document as a whole, not just its opening sections.
- Preserve the central thesis, key concepts, methods, important evidence,
  equations, examples, results, limitations and conclusion when present.
- Maintain the distinction between background/known results and the author's contribution.
- Remove repetition, but do not remove unique technical details.
- Do not mention that this was assembled from chunks.
- Do not fabricate information.

INTERMEDIATE SUMMARIES:
{summary_material}"""
    return _ollama_chat(prompt,system=_OLLAMA_SYSTEM,max_tokens={'short':300,'medium':650,'detailed':1100}[mode])


def _summarize_with_ollama(clean_text, mode):
    chunks=_ollama_word_chunks(clean_text)
    if not chunks:
        return 'No readable text was found in this document.'
    partials=[]
    for i,chunk in enumerate(chunks,1):
        partials.append(_ollama_summarize_chunk(chunk,mode,i,len(chunks)))
    material=_ollama_reduce(partials,mode)
    return _ollama_final(material,mode)


def summarization_model_status():
    """Return local model-provider status without loading a model."""
    provider=os.getenv('SUMMARY_PROVIDER','ollama').lower()
    if provider=='ollama':
        return {
            'loaded':False,
            'model':os.getenv('OLLAMA_MODEL','qwen2.5:7b'),
            'device':'managed by Ollama',
            'provider':'ollama',
            'host':os.getenv('OLLAMA_HOST','http://127.0.0.1:11434'),
            'cuda_available':None
        }
    try:
        import torch
        cuda_available=torch.cuda.is_available()
    except Exception:
        cuda_available=False
    return {'loaded':_MODEL_CACHE['model'] is not None,'model':_MODEL_CACHE['name'],'device':_MODEL_CACHE['device'],'provider':'bart','configured_device':os.getenv('BART_DEVICE','auto'),'cuda_available':cuda_available}


def summarize(text, mode='medium'):
    if mode not in ('short','medium','detailed'):
        raise ValueError('Mode must be short, medium, or detailed.')
    clean_text=clean_for_summary(text)
    if not clean_text:
        summary='No readable text was found in this document.'
    elif len(clean_text.split())<18:
        summary=clean_text
    elif os.getenv('SUMMARY_PROVIDER','ollama').lower()=='ollama':
        try:
            summary=_summarize_with_ollama(clean_text,mode)
        except SummarizationError:
            if _flag('ALLOW_EXTRACTIVE_FALLBACK','0'):
                summary=extractive_summary(clean_text,mode)
            else:
                raise
    elif not _flag('USE_BART','1'):
        summary=extractive_summary(clean_text,mode)
    else:
        try:
            tokenizer,model,device=_load_summary_model()
            chunks=_token_chunks(clean_text,tokenizer,model)
            limits={'short':(85,25),'medium':(165,40),'detailed':(230,55)}
            chunk_max,chunk_min=limits[mode]
            units=[]
            for chunk in chunks:
                generated=_generate_bart_piece(chunk.text,tokenizer,model,device,chunk_max,chunk_min)
                units.append(SummaryUnit(generated,frozenset({chunk.section}) if chunk.section else frozenset()))
            material=_reduce_summaries(units,tokenizer,model,device)
            final_limits={'short':(100,25),'medium':(165,40),'detailed':(260,60)}
            summary=_generate_bart_piece(material,tokenizer,model,device,*final_limits[mode])
        except SummarizationError:
            if _flag('ALLOW_EXTRACTIVE_FALLBACK','0'):
                summary=extractive_summary(clean_text,mode)
            else:
                raise

    equations=extract_equations(clean_text)
    if equations and 'Mathematical expressions' not in summary:
        summary = summary.rstrip() + '\n\nMathematical expressions\n' + '\n'.join(f'- {eq}' for eq in equations)
    return summary.strip()


def make_notes(text,summary_text=None):
    text=clean_for_summary(text)
    s=sentences(text); summary=summary_text if summary_text is not None else summarize(text,'detailed')
    summary=re.split(r'\n\s*Mathematical expressions\s*\n',summary,maxsplit=1,flags=re.I)[0].strip()
    terms=Counter(w for w in re.findall(r'\b[A-Z][a-zA-Z-]{3,}\b',text))
    definitions=[]
    for sentence in s:
        if re.search(r'\b(is defined as|refers to|is a|are called|means)\b',sentence,re.I): definitions.append(sentence)
    return {"overview":summary,"key_points":sentences(summary)[:8],"definitions":definitions[:10],"important_terms":[w for w,_ in terms.most_common(12)],"mathematical_expressions":extract_equations(text),"word_count":len(text.split())}

def answer_question(text,question):
    qwords={w.lower() for w in re.findall(r'[a-zA-Z]{3,}',question) if w.lower() not in _STOP}
    ranked=[]
    for i,s in enumerate(sentences(clean_for_summary(text))):
        ws={w.lower() for w in re.findall(r'[a-zA-Z]{3,}',s)}
        overlap=len(qwords & ws)
        if overlap: ranked.append((overlap/(len(qwords)+1),i,s))
    ranked.sort(reverse=True)
    if not ranked or ranked[0][0]<0.12:
        return {"answer":"I couldn't find a sufficiently relevant passage in this document to answer that confidently.","sources":[]}
    best=ranked[:3]
    return {"answer":" ".join(x[2] for x in best),"sources":[{"excerpt":x[2]} for x in best]}
