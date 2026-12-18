# MaintiDoc — Data Preparation

## 1. Introduction

La phase Data Preparation transforme les éléments documentaires extraits pendant l'ingestion en données structurées, enrichies et exploitables par un système RAG multimodal.

Cette phase s'inscrit dans la méthodologie CRISP-DM et prépare les données nécessaires à la génération des embeddings et à la recherche sémantique.

## 2. Objectifs

- Extraire les informations textuelles présentes dans les images.
- Nettoyer et normaliser les textes.
- Identifier la structure logique des documents.
- Associer les images à leurs légendes.
- Structurer les tableaux techniques.
- Segmenter les contenus en chunks.
- Garantir la traçabilité documentaire.
- Préparer les métadonnées nécessaires au contrôle d'accès.
- Enregistrer les chunks dans PostgreSQL.

## 3. Technologies utilisées

| Technologie | Rôle |
|---|---|
| Python 3.14 | Langage principal |
| PyMuPDF | Analyse des documents PDF |
| Tesseract OCR | Reconnaissance optique de caractères |
| Pytesseract | Interface Python pour Tesseract |
| Pillow | Traitement des images |
| Hugging Face Tokenizers | Tokenisation |
| BGE-M3 Tokenizer | Mesure de la taille des chunks |
| Pydantic | Validation des données |
| SQLAlchemy | Persistance relationnelle |
| PostgreSQL | Stockage des chunks et métadonnées |
| RustFS | Stockage des ressources documentaires |
| Pytest | Tests automatisés |

## 4. Architecture du pipeline

Le pipeline de préparation comprend les étapes suivantes :

1. Validation du document ingéré.
2. Détection des régions nécessitant un OCR.
3. Extraction des informations textuelles visuelles.
4. Nettoyage et normalisation des textes.
5. Analyse de la structure documentaire.
6. Association des images et des légendes.
7. Préparation des tableaux.
8. Chunking multimodal.
9. Enrichissement des métadonnées.
10. Contrôle qualité.
11. Génération des rapports.
12. Persistance dans PostgreSQL.

## 5. Configuration du chunking

| Paramètre | Valeur |
|---|---|
| Tokenizer | BAAI/bge-m3 |
| Bibliothèque tokenizers | 0.22.2 |
| Taille maximale | 512 tokens |
| Overlap | 64 tokens |
| Modalités | Texte, tableau, image |
| Stratégie textuelle | Structure-aware chunking |
| Stratégie tabulaire | Row-based chunking |
| Stratégie visuelle | Contextual image chunking |

Les paramètres de segmentation constituent une configuration initiale qui pourra être optimisée pendant l'évaluation du RAG.

L'overlap est principalement appliqué lors de la segmentation par fenêtres de tokens.

## 6. Métadonnées et traçabilité

Chaque chunk conserve notamment :

- Son identifiant unique.
- L'identifiant et la révision du document.
- Les pages documentaires.
- Les références des éléments sources.
- Le type et l'identifiant de l'équipement.
- Les groupes d'accès autorisés.
- L'empreinte SHA-256 du document.
- Les références des ressources stockées dans RustFS.

Ces métadonnées permettront de préparer les citations documentaires et les futurs filtres de recherche dans Qdrant.

## 7. Persistance des données

Les chunks enrichis sont enregistrés dans la table `chunks` de PostgreSQL.

Chaque chunk est associé à un document par une clé étrangère.

Le repository implémente une stratégie de persistance idempotente :

- `created` : première insertion.
- `skipped` : données identiques.
- `updated` : remplacement transactionnel des données modifiées.

## 8. Exécution

Préparation de l'ensemble du corpus :

```powershell
python -m scripts.prepare_documents
```

Préparation d'un document spécifique :

```powershell
python -m scripts.prepare_documents --document-id SAN-MAN-001 --revision 1.1
```

## 9. Validation et tests

La stratégie de validation repose sur :

- Les tests unitaires des composants.
- Les tests d'intégration PostgreSQL.
- Les tests End-to-End.
- La vérification des références documentaires.
- Le contrôle du nombre de tokens.
- La vérification de l'idempotence.
- La cohérence des métadonnées et des groupes d'accès.

Les résultats effectifs doivent être obtenus à partir des rapports d'exécution et de Pytest.

## 10. Livrables

- `ocr_results.json`
- `layout_analysis.json`
- `enriched_images.json`
- `prepared_tables.json`
- `chunks.json`
- `enriched_chunks.json`
- `preparation_quality_report.json`
- `preparation_report.json`
- `preparation_summary.json`
- Table PostgreSQL `chunks`

## 11. Limites actuelles

- Les performances OCR dépendent de la qualité des documents.
- L'association des images et des légendes repose sur des heuristiques spatiales.
- La segmentation peut entraîner une perte partielle du contexte.
- Les références ne garantissent pas encore une localisation exacte de chaque passage.
- Le contrôle d'accès effectif sera appliqué dans la couche de retrieval et les services applicatifs.
- Les rapports JSON et PostgreSQL ne partagent pas une transaction globale.
- Le pipeline recalcule actuellement les traitements lors de chaque exécution.
- Les tests multimodaux approfondis et les évaluations quantitatives restent à compléter.

## 12. Conclusion

La phase Data Preparation fournit les composants nécessaires à la transformation des documents en chunks multimodaux structurés, enrichis et traçables.

La prochaine phase consiste à générer les représentations vectorielles des contenus textuels avec BGE-M3, puis les représentations visuelles avec CLIP, avant leur indexation dans Qdrant.