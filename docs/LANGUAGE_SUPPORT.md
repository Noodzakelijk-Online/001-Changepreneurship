# Language Support

The application supports English (`en`) and Dutch (`nl`) on catalog-backed
surfaces. Account Settings exposes the display-language selector, the choice is
stored on the current device under `cp_locale`, and changing it immediately
updates the document `lang` attribute. Catalog-backed dates use `en-GB` or
`nl-NL` through `Intl.DateTimeFormat`.

`src/i18n.test.js` checks preference persistence, locale resolution, document
language, date formatting, and that every translation key used by frontend
source has both English and Dutch entries. This is not evidence that every
literal, imported questionnaire, transactional message, or third-party
response is translated. The product may describe Dutch as an in-product
display option, but must not claim complete Dutch localization until the final
catalogue/literal-string audit and Dutch browser/accessibility review pass on
the release candidate.
