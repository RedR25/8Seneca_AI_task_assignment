// This file will be used to verify data loaded correctly
// You can add constraints here too if needed

// Show stats
MATCH (n) RETURN count(n) as total_nodes;
MATCH ()-[r]->() RETURN count(r) as total_relationships;