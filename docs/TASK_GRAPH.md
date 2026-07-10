# Task Graph

```mermaid
flowchart TD
  A["Audit repository state"] --> B["Verify critical path code"]
  A --> C["Find unsafe production/test behavior"]
  C --> D["Add production startup guard"]
  C --> E["Disable test helpers by default in Docker"]
  C --> F["Remove runtime logs from source"]
  B --> G["Add acceptance and verification docs"]
  D --> H["Add regression test"]
  E --> I["Run Docker config checks"]
  F --> J["Run no-secrets/runtime-artifact search"]
  G --> K["Update completion matrix"]
  H --> L["Run backend tests"]
  I --> M["Run final verification"]
  J --> M
  K --> M
  L --> M
```
