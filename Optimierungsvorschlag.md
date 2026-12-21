# Projektprüfung

## CRT-40163531 · 2026-12-21 UTC · UMGESETZT

- Die Basis `bf3fdee` änderte nur die Projektbeschreibung in `README.md`.
- Die bestehende Verifizierungsdatei `app-ads.txt` benötigt keine Anpassung.
- Die Dokumentationsänderung in PR #1 betrifft die Übersicht und die Stempeluhr. Die neue Messseite hat ihren eigenen Pfad.
- Die Seite muss ohne Webserver funktionieren. Zeitstempel im Browser allein belegen keine sichtbaren Aussetzer.
- Der Test schreibt die Bildnummer in dieselbe Zeichenfläche wie die bewegten Streifen. Bei Bedarf lässt sich eine externe Aufnahme damit vergleichen.

Die Prüfung von `chromium-40163531/index.html` in `89eadc8` ergab dieselben Bytes wie der lokale Build. Sechs JavaScript- und zwölf Python-Tests bestanden. Die abschließende Browserprüfung kontrollierte beide Zeichenwege und die Messdatenexporte. Die Protokolle stehen in `chromium-40163531/evidence/`.

Die unabhängige Prüfung der Quelldateien ergab keine privaten Messdaten. Als nächster Schritt bleibt ein physischer Vergleich. Der bestehende PR #1 wurde nur auf Überschneidungen geprüft. Weitere Änderungen außerhalb der Messung entfallen wegen des engen Auftragsumfangs (SKIPPED_SCOPE).
