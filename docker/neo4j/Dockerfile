FROM neo4j:5.14.0

# Set environment variables
ENV NEO4J_AUTH=neo4j/password123
ENV NEO4J_PLUGINS='["apoc"]'
ENV NEO4J_server_memory_pagecache_size=512M
ENV NEO4J_server_memory_heap_max__size=1G

# Copy initialization scripts
COPY --chown=neo4j:neo4j init-scripts/ /var/lib/neo4j/import/

# Copy pre-populated data (we'll create this later)
COPY --chown=neo4j:neo4j data/ /data/