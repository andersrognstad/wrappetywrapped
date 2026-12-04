TEAM WRAPPED 2026
Mac: cd til denne mappen, kjør gh auth status, deretter python3 wrapped.py ORG/REPO og open team-wrapped.html.
Demo: python3 wrapped.py --demo; open demo.html. Alle demotall er fiktive.
Alle kort bygges fra GitHub-data. GitHub API er read-only, men mange PR-er kan kreve mange kall. Linjetall summeres per merget PR og kan telle samme linje flere ganger. Releaser inkluderer prereleases, ikke drafts. Del kun generert HTML etter lokal gjennomgang, ikke rådata. HTML har ingen eksterne avhengigheter.

Helg, ukedag og måned beregnes i Europe/Oslo. Commit-ord fra titler på standardgren, uten merge-commits og vanlige fyllord.
Publisering: python3 wrapped.py ORG/REPO --public-safe lager index.html. Kort med intern tekst krever godkjenning i approved.json (annen fil med --approved):
  {"approved_commit_words": ["fix", "fjern"], "approved_first_pr": 1234, "approved_largest_pr": 2913}
Skriptet skriver ut hvilke verdier som må godkjennes. Gå gjennom tall og titler manuelt før publisering. Ikke publiser rådata.
Henting: fremdrift og rate limit logges til stderr. --workers N styrer parallelle PR-kall (default 6), -v logger hvert API-kall. PR-listen hentes nyest først og stopper når sidene er eldre enn perioden.
Cache: første kjøring lagrer GitHub-data i .cache/ORG__REPO.json; senere kjøringer bruker cachen uten API-kall. --refresh henter på nytt. Cachen inneholder PR- og commit-titler: ikke del den (.cache/ er i .gitignore).
Forhåndsvisning (Slack o.l.): og:image peker til <site-url>/og.png. Standard --site-url er https://andersrognstad.github.io/wrappetywrapped/. og.png lages fra og-image.html (kommando øverst i filen). Publiser index.html og og.png sammen.
