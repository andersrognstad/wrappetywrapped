TEAM WRAPPED 2026
Mac: cd til denne mappen, kjør gh auth status, deretter python3 wrapped.py ORG/REPO og open team-wrapped.html.
Demo: python3 wrapped.py --demo; open demo.html. Alle demotall er fiktive.
Fyll slack.json manuelt med godkjente, delbare data. Tomme felt hoppes over. emoji_top5 er en liste i rangert rekkefølge, f.eks. ["👀", "🚀"]. Søk in:teamkanal after:2025-12-31 before:2027-01-01, og legg til has::eyes: eller et buzzword. Reaksjonssøk teller meldinger, ikke reaksjoner. Sammenlign kandidater; noter antall svar i tråder manuelt. Ikke kopier sensitiv meldingstekst. GitHub API er read-only, men mange PR-er kan kreve mange kall. Linjetall summeres per merget PR og kan telle samme linje flere ganger. Releaser inkluderer prereleases, ikke drafts. Datoer UTC. Del kun generert HTML etter lokal gjennomgang, ikke rådata. HTML har ingen eksterne avhengigheter.

V3: monthly_messages er januar–desember (null = ukjent/ikke undersøkt).
rocket_messages er antall meldinger med minst én rakettreaksjon, ikke totalt antall reaksjoner.
Slack-søk: in:KANAL has::rocket: after:2025-12-31 before:2027-01-01
Måneder: in:KANAL after:2026-01-01 before:2026-02-01 (kontroller datogrensene i Slack).
emoji_top5 må være sortert med vinner først; quiz vises før listen.
Helg og merge-ukedag beregnes i Europe/Oslo. Commit-ord fra titler på standardgren, uten merge-commits og vanlige fyllord.
Publisering: python3 wrapped.py ORG/REPO --public-safe lager index.html, skjuler meldingstekst og krever godkjente commit-ord i approved_commit_words. Godkjenn også alle andre Slack-felt og tall manuelt. Ikke publiser rådata.
Henting: fremdrift og rate limit logges til stderr. --workers N styrer parallelle PR-kall (default 6), -v logger hvert API-kall. PR-listen hentes nyest først og stopper når sidene er eldre enn perioden.
Cache: første kjøring lagrer GitHub-data i .cache/ORG__REPO.json; senere kjøringer bruker cachen uten API-kall. --refresh henter på nytt. Cachen inneholder commit-titler: ikke del den (.cache/ er i .gitignore).
Største PR: et infokort etter "Just a Small Change" viser nummer, tittel, dato, filer og linjer. Med --public-safe vises det bare hvis approved_largest_pr i slack.json er satt til PR-nummeret.
