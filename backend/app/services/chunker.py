import logging
from app.config import get_settings
from llama_index.core.node_parser import MarkdownElementNodeParser
from llama_index.llms.openai import OpenAI
from llama_index.core import Document as LlamaDocument
from llama_index.core.schema import IndexNode

logger = logging.getLogger(__name__)

def chunk_text(text: str, chunk_size: int = 1500, overlap: int = 200) -> list[dict]:
    """
    Chunks structured markdown documents using LlamaIndex's Element Parser.
    Isolates tables, automatically summarizes them, and returns dicts containing
    both the semantic summary and the raw layout.
    """
    if not text or not text.strip():
        logger.info('Chunking skipped: empty text')
        return []

    logger.info('LlamaIndex element chunking started chars=%s', len(text))
    settings = get_settings()
    
    # Configure the LLM strictly for table summarization during chunking
    llm = OpenAI(
        model=settings.openai_model,
        api_key=settings.openai_api_key,
        api_base=settings.openai_base_url
    )
    
    # The Element Parser automatically splits prose and extracts/summarizes tables
    node_parser = MarkdownElementNodeParser(
        llm=llm,
        num_workers=4,
    )
    
    llama_doc = LlamaDocument(text=text)
    
    try:
        nodes = node_parser.get_nodes_from_documents([llama_doc])
        base_nodes, objects = node_parser.get_nodes_and_objects(nodes)
        all_nodes = base_nodes + objects
    except Exception as exc:
        logger.warning('Element node parsing failed. Error: %s', exc)
        return [{"page_content": text[:chunk_size], "chunk_type": "text", "raw_content": ""}]

    chunks = []
    for node in all_nodes:
        if isinstance(node, IndexNode):
            # It's an Object Summary Node (Table/Image)
            chunks.append({
                "page_content": node.text, # The summary (for Qdrant semantic search)
                "chunk_type": "table_summary",
                "raw_content": node.obj.text if node.obj else "" # The full markdown table
            })
        else:
            # Standard Prose Node
            chunks.append({
                "page_content": node.text,
                "chunk_type": "text",
                "raw_content": ""
            })

    logger.info('LlamaIndex element chunking completed chunks=%s', len(chunks))
    return chunks