# Lab 3 changes
- `client_agent.py`: sale requests now always reach `record_sale`, so your log can show the server refusing an oversale (the old log shows only the model refusing).
- `concept_check.md`: draft answers added.
- To do: `python client_agent.py --demo` (this sells 2 packs again), and take the MCP Inspector screenshot into `evidence/`:
  `npx @modelcontextprotocol/inspector python server.py`
