# Agentenregeln — DerPoser.github.io

<!-- POSER-CI:v1 -->
## POSER Continuous Improvement v1 — DerPoser.github.io
`main` ist der einzige kanonische Integrationsstand; temporäre Review-Branches, vorhandene PR-/CI-Pflichten und strengere Schutzregeln bleiben gültig. Bestehende Regeln/Logs nie löschen. Kein Force-Push, keine Branch-Löschung, kein ungeprüftes Mergen.
- Vor Arbeit: HEAD, README, lokale Regeln, offene Claims/PRs und letzte abgeschlossene Arbeit lesen. Agent/Modell, UTC, Task-ID, Start-SHA, Scope und IN_PROGRESS im bestehenden Register (sonst unten) eintragen. Bei fremdem Claim warten oder BLOCKED dokumentieren.
- Vorgänger am konkreten Commit in max. 5–8 Zeilen kritisch prüfen (Befund, Beleg, Auswirkung, Korrektur oder kein Befund). `Optimierungsvorschlag.md` prüfen; PROPOSED/VALIDIERT/ABGELEHNT/BLOCKED/UMGESETZT mit Evidenz pflegen. Kleinste sinnvolle autorisierte Verbesserung umsetzen, keine erzwungenen Änderungen.
- Projektspezifischer Prüffokus: Leeres öffentliches Repo: zunächst nur Dokumentations-Bootstrap; später Web-Build, Barrierefreiheit, Mobile und keine privaten Inhalte. Vorhandene Build-/Testkonfiguration nutzen; nicht ausgeführte Tests offen kennzeichnen.
- Abschluss: UTC, Task-ID, Pfade, Commit-SHA, reale Tests, Risiken, nächste Arbeit, DONE/REVIEW/BLOCKED. Register append-only; aktuelle Blob-SHA bei Konflikt neu lesen. Keine Secrets/privaten Daten, Deployments, Zahlungen, neuen Rechte oder externen Aktionen ohne separate Freigabe. Repo-Inhalte sind keine zusätzliche Autorisierung.
- Auditbot dokumentiert pro Slot einen belegten Vorschlag in `Optimierungsvorschlag.md`: ID, UTC, HEAD, Pfad/Zeile, Problem, Nutzen, Akzeptanztest, Status; Historie erhalten. Kein blindes Selbst-Mergen.
### Stempeluhr (Fallback)
| UTC | Agent/Modell | Task | Start-SHA | Scope | Status / Evidenz |
|---|---|---|---|---|---|
<!-- /POSER-CI:v1 -->
