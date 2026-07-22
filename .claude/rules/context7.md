# Context7 Rule

Use Context7 before implementing or changing code that depends on third-party
library, framework, SDK, or API behavior.

Trigger examples:

- React 19, Vite 6, Tailwind CSS 4, Radix UI, lucide-react, React Router
- Flask 3, SQLAlchemy 2, Alembic, Redis, pytest
- Stripe, OpenAI, Groq, HTTP clients, provider SDKs
- Setup/configuration steps or version-specific examples

Prefer explicit library IDs and versions when known. If Context7 is unavailable,
use official docs and say what could not be verified through Context7.
