import argparse, collections, datetime as dt, json, pathlib, subprocess, random, html, sys, time, concurrent.futures as cf
p=argparse.ArgumentParser(); p.add_argument('repo',nargs='?'); p.add_argument('--slack',default='slack.json'); p.add_argument('--demo',action='store_true')
p.add_argument('--workers',type=int,default=6,help='antall parallelle kall for PR-detaljer (default 6)'); p.add_argument('-v','--verbose',action='store_true',help='logg hvert enkelt API-kall'); a=p.parse_args()
root=pathlib.Path(__file__).parent; start='2026-01-01'; end=min(dt.date.today().isoformat(),'2026-12-31'); cards=[]; rng=random.Random(2026)
T0=time.monotonic()
def log(msg): print(f'[{time.monotonic()-T0:6.1f}s] {msg}',file=sys.stderr,flush=True)
def gh(path, pages=False, stop=None):
    if pages: return gh_pages(path, stop)
    t=time.monotonic()
    try: data=json.loads(subprocess.check_output(['gh','api',path],text=True))
    except subprocess.CalledProcessError as e: log(f'FEIL: gh api {path} feilet (exit {e.returncode}) – se meldingen fra gh over'); raise
    if a.verbose: log(f'  GET {path} ({time.monotonic()-t:.1f}s)')
    return data
def gh_pages(path, stop=None):
    # Manuell paginering (per_page=100) så vi kan logge fremdrift og stoppe tidlig.
    out=[]; page=1
    while True:
        batch=gh(f'{path}&page={page}'); out+=batch
        log(f'  {path.split("?")[0]} · side {page}: {len(batch)} stk (totalt {len(out)})')
        if len(batch)<100: return out
        if stop and stop(batch): log('  Nådd elementer fra før perioden – stopper paginering.'); return out
        page+=1
def rate_limit(label):
    try: c=gh('rate_limit')['resources']['core']; log(f'{label}: {c["remaining"]}/{c["limit"]} API-kall igjen, nullstilles {dt.datetime.fromtimestamp(c["reset"]):%H:%M}'); return c['remaining']
    except Exception as e: log(f'{label}: klarte ikke lese rate limit ({e})'); return None
def period(s): return bool(s and start<=s[:10]<=end)
def card(q,answer,unit,joke,options=None): cards.append(dict(q=q,answer=str(answer),unit=unit,joke=joke,options=options or []))
def quiz(q,n,unit,joke):
    opts={n}; step=max(1,n//4)
    for x in [-2,-1,1,2,3]:
        if n+x*step>=0: opts.add(n+x*step)
        if len(opts)==4: break
    opts=list(map(str,sorted(opts))); rng.shuffle(opts); card(q,n,unit,joke,opts)
if a.demo:
    prs=[dict(number=1,merged_at='2026-02-02T12:00:00Z',additions=400,deletions=50),dict(number=2,merged_at='2026-02-02T13:00:00Z',additions=12,deletions=100)]; releases=3; real='fix: handle empty cookie jar'; slack=dict(messages=1234,emoji_top5=['👀','🚀','❤️','😂','🔥'],custom_emoji=':demo:',top_message='Eksempelmelding',top_message_reactions=42,longest_thread=57,buzzword='deploy')
else:
    if not a.repo: p.error('Oppgi ORG/REPO eller --demo')
    log(f'Repo: {a.repo} · periode {start} – {end} · {a.workers} parallelle kall')
    remaining=rate_limit('Rate limit ved start')
    log('Henter liste over lukkede PR-er (nyest oppdatert først) …')
    # Sortert på updated desc: en PR merget i perioden har updated_at >= start, så vi kan stoppe når en hel side er eldre.
    allprs=gh(f'repos/{a.repo}/pulls?state=closed&sort=updated&direction=desc&per_page=100',True,stop=lambda b:(b[-1].get('updated_at') or '')[:10]<start)
    prs=[x for x in allprs if period(x.get('merged_at'))]
    log(f'{len(allprs)} lukkede PR-er hentet, {len(prs)} ble merget i perioden.')
    if remaining is not None and remaining<len(prs)+20: log(f'ADVARSEL: trenger ca. {len(prs)} kall men har bare {remaining} igjen – kjøringen kan feile på rate limit.')
    log(f'Henter detaljer (linjetall) for {len(prs)} PR-er …')
    t=time.monotonic(); detailed=[]
    with cf.ThreadPoolExecutor(max(1,a.workers)) as ex:
        for i,pr in enumerate(ex.map(lambda x:gh(f'repos/{a.repo}/pulls/{x["number"]}'),prs),1):
            detailed.append(pr)
            if i%10==0 or i==len(prs):
                el=time.monotonic()-t; eta=el/i*(len(prs)-i); log(f'  PR-detaljer {i}/{len(prs)} · {i/el:.1f} PR/s · ca. {eta:.0f}s igjen')
    prs=detailed
    log('Henter releases …')
    releases=sum(not x.get('draft') and period(x.get('published_at')) for x in gh(f'repos/{a.repo}/releases?per_page=100',True))
    log(f'{releases} releases i perioden.')
    log('Henter commits …')
    commits=gh(f'repos/{a.repo}/commits?since={start}T00:00:00Z&until={end}T23:59:59Z&per_page=100',True)
    log(f'{len(commits)} commits i perioden.')
    rate_limit('Rate limit etter henting')
    # Opt-in exact title, to avoid exposing internal commit text by default.
    real=None
    slack=json.loads(pathlib.Path(a.slack).read_text())
    approved=slack.get('approved_commit_title'); titles={x['commit']['message'].splitlines()[0] for x in commits if x['commit']['message'].splitlines()}
    if approved and approved in titles: real=approved
    elif approved: print('Godkjent commit-tittel ikke funnet; hopper over commit-quiz.')
    else: print('Commit-quiz: fyll inn approved_commit_title i slack.json. Eksempler på titler kan ses lokalt med git log --oneline.')
quiz('The Merge Era · Hvor mange PR-er merget vi?',len(prs),'mergede PR-er','LGTM.')
if prs:
    days=['Mandag','Tirsdag','Onsdag','Torsdag','Fredag','Lørdag','Søndag']; counts=collections.Counter(dt.date.fromisoformat(x['merged_at'][:10]).weekday() for x in prs); winners=[days[k] for k,v in counts.items() if v==max(counts.values())]; card('Your Favourite Day to Ship',' / '.join(winners),'Flest mergede PR-er (UTC)','Kalenderen har talt.',days if len(winners)==1 else [])
quiz('Give and Take · Hvor mange linjer ble lagt til?',sum(x['additions'] for x in prs),'tillagte linjer i mergede PR-er','Mer er ikke alltid bedre.')
quiz('Give and Take · Hvor mange linjer ble slettet?',sum(x['deletions'] for x in prs),'slettede linjer i mergede PR-er','Less is more.')
if prs:
    largest=max(prs,key=lambda x:x['additions']+x['deletions']); quiz('Just a Small Change™ · Hvor stor var største PR?',largest['additions']+largest['deletions'],f'endrede linjer · PR #{largest["number"]}','Det skulle bare være en liten endring.')
quiz('We Actually Shipped It · Hvor mange releases?',releases,'publiserte GitHub Releases (inkl. prereleases)','Ship it!')
if type(slack.get('messages')) is int: quiz('A Year in Words · Hvor mange meldinger?',slack['messages'],'meldinger i valgt Slack-kanal','Dette kunne vært et møte.')
for key,q,unit,joke in [('emoji_top5','Your Emotional Range','Topp 5 blant undersøkte reaksjoner','Who needs words?'),('custom_emoji','Inside Joke of the Year','Custom emoji blant undersøkte reaksjoner','If you know, you know.'),('top_message','Your Greatest Hit','Utvalgt melding med flest reaksjoner','Certified banger.'),('buzzword','Most Played Track','Utvalgt buzzword','On repeat.')]:
    v=slack.get(key)
    if v: card(q,' · '.join(v) if isinstance(v,list) else v,unit+(f' · {slack["top_message_reactions"]} reaksjoner' if key=='top_message' and type(slack.get('top_message_reactions')) is int else ''),joke)
if type(slack.get('longest_thread')) is int: quiz('This Could Have Been a Meeting · Hvor mange svar?',slack['longest_thread'],'svar i lengste tråd funnet','At least it wasn’t a meeting.')
if real:
    fake='fix: negotiate peace with the semicolon'; fake2='refactor: move chaos into a separate module'; fake3='chore: teach the pipeline to believe in itself'; opts=[real]+[x for x in [fake,fake2,fake3] if x!=real and (a.demo or x not in titles)]; rng.shuffle(opts)
    if len(opts)>1: card('Hvilken commit-melding er ekte?',real,'Én ekte, resten oppdiktet (ikke funnet i undersøkt historikk)','Git happens.',opts)
card('Your top genres','Scope creep & chill','Agile jazz · Lo-fi debugging · Release rock','Humoristiske sjangere, ikke målt statistikk.')
template=(root/'template.html').read_text(); data=json.dumps(cards,ensure_ascii=True).replace('<','\\u003c'); out=template.replace('__PERIOD__',html.escape(start+' – '+end+(' · FIKTIV DEMO' if a.demo else ''))).replace('__DATA__',data); target=pathlib.Path('demo.html' if a.demo else 'team-wrapped.html'); target.write_text(out); print(f'Ferdig: {target}')
