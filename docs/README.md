# Documentation layout

| Folder | Contents | Produced by |
|---|---|---|
| `product/` | PRD, requirements, user stories, journeys | `/product-discovery` |
| `architecture/` | HLD, LLD, capacity, failure analysis, deployment, cost | `/system-architecture` |
| `architecture/adr/` | Architecture Decision Records `NNNN-title.md` | any significant decision |
| `runbooks/` | Incident runbooks, operational procedures | `/production-readiness` |
| `templates/` | Blank templates for all of the above (copy, don't fill in place) | template |
| `reference-index.md` | Which authoritative sources to consult per topic | template |

Diagrams are Mermaid inside Markdown so they are versioned and reviewed with the text. When a diagram
and the prose disagree, fix both in the same change.
