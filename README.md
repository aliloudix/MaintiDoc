# MaintiDoc

## Assistant documentaire multimodal et agentique pour la maintenance

MaintiDoc est une plateforme intelligente exploitant les systèmes
RAG multimodaux et les agents IA pour assister les techniciens
de maintenance.

## Objectifs

- Extraction et analyse de documents techniques.
- Recherche multimodale : textes, tableaux et images.
- Génération de réponses sourcées.
- Orchestration agentique avec LangGraph.
- Intégration des outils MCP.
- Gestion des tickets avec validation humaine.
- Sécurité et contrôle des accès.
- Fine-tuning du reranker.
- Évaluation et monitoring du système.

## Technologies

- Python 3.14
- FastAPI
- Streamlit
- PyMuPDF
- LlamaIndex
- LangChain et LangGraph
- BGE-M3 et CLIP
- Qdrant
- PostgreSQL
- MinIO
- Qwen et Ollama
- MCP
- MLflow
- Docker Compose

## Installation

```bash
python -m venv .venv
python -m pip install -r requirements.txt
```

## État du projet

En cours de développement.

## Limites

MaintiDoc est un assistant documentaire.
Il ne remplace pas un technicien habilité et ne pilote
aucun équipement réel.