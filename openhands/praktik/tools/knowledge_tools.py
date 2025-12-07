"""
Knowledge tools for Praktik agents.

The knowledge base provides shared organizational context:
- Brand guidelines, code standards, reference docs
- Mounted read-only at /knowledge
- Searchable via these tools
"""

from litellm import ChatCompletionToolParam, ChatCompletionToolParamFunctionChunk

# Tool names as constants
KNOWLEDGE_SEARCH_TOOL_NAME = "knowledge_search"
KNOWLEDGE_READ_TOOL_NAME = "knowledge_read"

_KNOWLEDGE_SEARCH_DESCRIPTION = """Search the knowledge base for relevant documents.

The knowledge base contains organizational reference materials like:
- Brand guidelines and style guides
- Code standards and conventions
- Reference documentation
- Templates and examples

Returns a list of matching documents with relevance scores.

Parameters:
- query: Search query (keywords or natural language)
- limit: Maximum number of results (default: 10)
"""

KnowledgeSearchTool = ChatCompletionToolParam(
    type="function",
    function=ChatCompletionToolParamFunctionChunk(
        name=KNOWLEDGE_SEARCH_TOOL_NAME,
        description=_KNOWLEDGE_SEARCH_DESCRIPTION,
        parameters={
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Search query",
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of results (default: 10)",
                    "default": 10,
                },
            },
            "required": ["query"],
        },
    ),
)

_KNOWLEDGE_READ_DESCRIPTION = """Read a document from the knowledge base.

Use this after searching to read the full content of a knowledge document.
Documents are located at /knowledge/{path}.

Parameters:
- path: Path to the knowledge document (relative to /knowledge)
"""

KnowledgeReadTool = ChatCompletionToolParam(
    type="function",
    function=ChatCompletionToolParamFunctionChunk(
        name=KNOWLEDGE_READ_TOOL_NAME,
        description=_KNOWLEDGE_READ_DESCRIPTION,
        parameters={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the knowledge document",
                },
            },
            "required": ["path"],
        },
    ),
)
