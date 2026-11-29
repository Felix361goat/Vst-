from .router import router

MODULE = {
    "id": "aufgaben",
    "name": "Aufgaben",
    "icon": "✅",
    "order": 3,
    "description": "To-dos mit Datum – auch per Sprache über Claude eintragen",
    "router": router,
    "page": "page.js",
    "schema": "schema.sql",
}
