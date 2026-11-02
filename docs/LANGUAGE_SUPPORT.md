# Language Support

The public website at `/` is available in English and Dutch through a visible
language switch. The selected language is stored on the current device under
`cp_locale`, is reflected in the document `lang` attribute, and is shared with
the sign-in and registration modal. The English motto remains
"Venture-building simplified." The public-site choice uses the same preference
as the signed-in app rather than silently resetting it when the modal opens.

The public venture diagram is an interactive explanation, not live account
data. Its start and login actions open the existing authentication flow.
Run the `@landing` Playwright checks in `playwright/tests/landing.spec.js`
against the local frontend (set `BASE_URL` to its address) for public
navigation, language persistence and handoff to authentication, FAQ, keyboard,
and responsive checks. Those checks do not create an account or exercise paid
AI/provider calls.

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
