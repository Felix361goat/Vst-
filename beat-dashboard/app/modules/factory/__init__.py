from .router import router

MODULE = {
    "id": "factory",
    "name": "Beat-Fabrik",
    "icon": "🏭",
    "order": 5,
    "description": "Pipeline, Upload-Kalender, Performance pro Video & Lane, Testphase, nächster Beat, Verkäufe",
    "router": router,
    "page": "page.js",
    "settings": [
        {"key": "BEATFACTORY_DIR", "label": "Ordner der BeatFactory", "secret": False,
         "help": "Leer lassen, wenn BeatFactory neben beat-dashboard liegt. Sonst vollen Pfad eintragen, z.B. C:\\Musik\\BeatFactory"},
    ],
}
