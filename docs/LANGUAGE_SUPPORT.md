# Language Support

The current founder-facing application is English-only. The document root is
explicitly `lang="en"`, and version-history dates are formatted with the fixed
English locale rather than silently following a browser language that would
produce mixed-language screens.

Dutch is not yet a supported product locale. Adding it safely requires a
translation catalog for every founder-facing string, locale-aware date/number
formats, a persisted language preference, translated transactional content,
and a full language-specific accessibility and browser review. Until those
requirements are met, the product must not advertise Dutch support.
