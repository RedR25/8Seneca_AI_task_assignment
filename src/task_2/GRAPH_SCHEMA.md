# Czech Legal Knowledge Graph Schema

## Node Types

### Law
```
Properties:
- id: String (unique, e.g., "262/2006")
- title: String
- effective_date: Date
- source_file: String
- total_characters: Integer
- total_sections: Integer
```

### Section
```
Properties:
- id: String (unique, e.g., "262/2006_s1")
- number: String
- text: String (max 1000 chars)
- embedding: Vector[768]
```

## Relationships

### Law -> Section
```
(:Law)-[:HAS_SECTION]->(:Section)
```

### Law -> Law
```
(:Law)-[:REFERENCES]->(:Law)
```

## Indexes
- CONSTRAINT law_id UNIQUE
- CONSTRAINT section_id UNIQUE
- INDEX law_title
- INDEX law_date