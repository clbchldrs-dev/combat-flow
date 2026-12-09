# Optional CSV import path (`neo4j-import-skill`)

Native markdown is the judge-default. If you prefer `relate import`:

1. Export nodes/rels from the vault with a short Cypher dump, or hand CSV files aligned to labels `Art`, `Range`, `Position`, `Movement` plus relationship CSVs for the typed verbs in the ontology.
2. `relate import --database store/from-csv ...` per the import skill.
3. Keep labels/rel types identical to `ontology/combat-flow.ontology.yaml` so demo queries stay copy-pasteable.
