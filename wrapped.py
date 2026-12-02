import re
from zoneinfo import ZoneInfo
import argparse, collections, datetime as dt, json, pathlib, subprocess, random, html, sys, time, concurrent.futures as cf
p=argparse.ArgumentParser(); p.add_argument('repo',nargs='?'); p.add_argument('--slack',default='slack.json'); p.add_argument('--demo',action='store_true'); p.add_argument('--public-safe',action='store_true')
p.add_argument('--workers',type=int,default=6,help='antall parallelle kall for PR-detaljer (default 6)'); p.add_argument('-v','--verbose',action='store_true',help='logg hvert enkelt API-kall'); p.add_argument('--refresh',action='store_true',help='ignorer lokal cache og hent GitHub-data på nytt'); a=p.parse_args()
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
def card(q,answer,unit,joke,options=None,info=False): cards.append(dict(q=q,answer=str(answer),unit=unit,joke=joke,options=options or [],info=info))
def quiz(q,n,unit,joke):
    opts={n}; step=max(1,n//4)
    for x in [-2,-1,1,2,3]:
        if n+x*step>=0: opts.add(n+x*step)
        if len(opts)==4: break
    opts=list(map(str,sorted(opts))); rng.shuffle(opts); card(q,n,unit,joke,opts)
if a.demo:
    prs=[dict(number=1,merged_at='2026-02-02T12:00:00Z',additions=400,deletions=50,title='Rydd opp i gammel config',changed_files=12),dict(number=2,merged_at='2026-02-02T13:00:00Z',additions=12,deletions=100)]; releases=3; titles={'fix: handle empty cookie jar','fix: update tests','add: update docs','refactor: remove old code'}; slack=dict(messages=1234,emoji_top5=['👀','🚀','❤️','😂','🔥'],custom_emoji=':demo:',top_message='Eksempelmelding',top_message_reactions=42,longest_thread=57,buzzword='deploy',monthly_messages=[80,90,100,95,110,105,50,120,180,140,164,None],rocket_messages=287)
else:
    if not a.repo: p.error('Oppgi ORG/REPO eller --demo')
    cache=root/'.cache'/(a.repo.replace('/','__')+'.json')
    if cache.exists() and not a.refresh:
        c=json.loads(cache.read_text()); prs,releases,commits,end=c['prs'],c['releases'],c['commits'],c['end']
        log(f'Bruker lokal cache {cache} (hentet {c["fetched_at"]}, periode {c["start"]} – {end}). Bruk --refresh for å hente på nytt.')
    else:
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
        # Lagre bare feltene som brukes, så cachen blir liten. Inneholder commit-titler: ikke del den.
        cache.parent.mkdir(exist_ok=True)
        cache.write_text(json.dumps(dict(repo=a.repo,start=start,end=end,fetched_at=dt.datetime.now().isoformat(timespec='seconds'),releases=releases,
            prs=[{k:x.get(k) for k in ('number','merged_at','additions','deletions','title','changed_files')} for x in prs],
            commits=[dict(commit=dict(message=x['commit']['message']),parents=[dict(sha=y.get('sha')) for y in x.get('parents',[])]) for x in commits]),ensure_ascii=False))
        log(f'Lagret GitHub-data i {cache}')
    slack=json.loads(pathlib.Path(a.slack).read_text())
quiz('The Merge Era · Hvor mange PR-er merget vi i år?',len(prs),'mergede PR-er i Fasit','Noen av dem ble til og med reviewet.')
def local_day(x): return dt.datetime.fromisoformat(x['merged_at'].replace('Z','+00:00')).astimezone(ZoneInfo('Europe/Oslo')).weekday()
quiz('Weekend Warriors · Hvor mange PR-er ble merget i helgen?',sum(local_day(x)>=5 for x in prs),'PR-er merget på lørdag eller søndag','Noen kan bare ikke la være.')
if prs:
    days=['Mandag','Tirsdag','Onsdag','Torsdag','Fredag','Lørdag','Søndag']; counts=collections.Counter(local_day(x) for x in prs); winners=[days[k] for k,v in counts.items() if v==max(counts.values())]; card('Your Favourite Day to Ship · Hvilken ukedag merget vi flest PR-er?',' / '.join(winners),f'{max(counts.values())} mergede PR-er','Fredagsdeploy er en livsstil.' if 'Fredag' in winners else 'Fredagsdeploy? Aldri hørt om.',days if len(winners)==1 else [])
quiz('Give and Take · Hvor mange kodelinjer la vi til?',sum(x['additions'] for x in prs),'','Og ikke alle var YAML.')
quiz('Give and Take · Hvor mange kodelinjer slettet vi?',sum(x['deletions'] for x in prs),'','Den beste koden er den du sletter.')
if prs:
    largest=max(prs,key=lambda x:x['additions']+x['deletions']); quiz('Just a Small Change™ · Hvor mange linjer endret årets største PR?',largest['additions']+largest['deletions'],'linjer lagt til og slettet, i én PR','«Bare en rask liten fiks.»')
    if not a.demo and (largest.get('title') is None or largest.get('changed_files') is None):
        # Eldre cache mangler tittel/filantall: hent bare denne ene PR-en og oppdater cachen.
        d=gh(f'repos/{a.repo}/pulls/{largest["number"]}'); largest.update(title=d['title'],changed_files=d['changed_files'])
        c=json.loads(cache.read_text())
        for x in c['prs']:
            if x['number']==largest['number']: x.update(title=d['title'],changed_files=d['changed_files'])
        cache.write_text(json.dumps(c,ensure_ascii=False))
    # Tittelen er intern tekst: med --public-safe vises kortet bare hvis PR-nummeret er godkjent i approved_largest_pr.
    if not a.public_safe or slack.get('approved_largest_pr')==largest['number']:
        n=lambda v:f'{v:,}'.replace(',',' '); md=dt.datetime.fromisoformat(largest['merged_at'].replace('Z','+00:00')).astimezone(ZoneInfo('Europe/Oslo'))
        mnd='januar februar mars april mai juni juli august september oktober november desember'.split()
        card('Just a Small Change™ · Årets største PR',f'#{largest["number"]}',f'«{largest["title"]}» · merget {md.day}. {mnd[md.month-1]} · {n(largest["changed_files"])} filer · +{n(largest["additions"])} / −{n(largest["deletions"])} linjer','Respekt til den som reviewet den.',info=True)
    elif a.public_safe: print(f'Største PR-kort: sett approved_largest_pr til {largest["number"]} i slack.json for å vise det med --public-safe.')
ndays=(dt.date.fromisoformat(end)-dt.date.fromisoformat(start)).days+1; every=round(ndays/releases) if releases else 0
quiz('We Actually Shipped It · Hvor mange releases publiserte vi?',releases,'GitHub-releases, prereleases inkludert','Ingen releases? Da er vel alt i main.' if not releases else 'Det blir mer enn én release om dagen.' if releases>ndays else 'Det blir omtrent én release hver dag.' if every<=1 else f'Det blir én release omtrent hver {every}. dag.')
# Count occurrences in commit subjects, not unique titles; exclude merge commits and common filler words.
subjects=list(titles) if a.demo else [x['commit']['message'].splitlines()[0] for x in commits if x['commit']['message'].splitlines() and len(x.get('parents',[]))<2]
stop=set('the a an to of in on for and or with from by is it as at this that og i på av til en et å med som for det den merge pull request fra ikke ved har kan når om er ut skal nye ny nytt alle mer også bare der denne dette vi seg sin etter før under over så men eller hvis inn opp'.split())
words=collections.Counter(w for subject in subjects for w in re.findall(r'[^\W\d_]+',subject.lower()) if len(w)>2 and w not in stop)
if a.public_safe and not a.demo:
    allowed={str(w).lower() for w in slack.get('approved_commit_words',[])}
    print('Lokale toppord (godkjenn ufarlige ord i approved_commit_words):',words.most_common(15))
    words=collections.Counter({w:n for w,n in words.items() if w in allowed})
if words: card('Your Top Words · Hvilke ord brukte vi mest i commit-meldingene?',' · '.join(w for w,n in words.most_common(5)),'de fem vanligste '+('godkjente ' if a.public_safe else '')+'ordene i commit-titler','Poesi, rett fra main.')
months=slack.get('monthly_messages',[])
if isinstance(months,list) and len(months)==12:
    valid=[(i,n) for i,n in enumerate(months) if type(n) is int and n>=0]
    if valid:
        names='Januar Februar Mars April Mai Juni Juli August September Oktober November Desember'.split()
        peak=max(n for i,n in valid); winners=[names[i] for i,n in valid if n==peak]
        card('Peak Chatter · Hvilken måned skrev vi mest i Slack?',' / '.join(winners),'','Noen hadde mye på hjertet.',names if len(winners)==1 else [])
if type(slack.get('rocket_messages')) is int: quiz('To the Moon · Hvor mange meldinger fikk en 🚀?',slack['rocket_messages'],'meldinger med minst én 🚀','Alt er en launch hvis du tror nok på det.')
emojis=slack.get('emoji_top5',[])
if isinstance(emojis,list) and len(set(emojis))>=2:
    opts=list(dict.fromkeys(emojis))[:4]; rng.shuffle(opts); card('Emoji Battle · Hvilken emoji brukte vi mest som reaksjon?',emojis[0],'','Folket har talt.',opts)
# Meldingstekst vises aldri med --public-safe; da blir kortet en tallquiz.
tm,tr=slack.get('top_message'),slack.get('top_message_reactions')
if tm and not a.public_safe: card('Your Greatest Hit · Hvilken melding fikk flest reaksjoner?',tm,f'{tr} reaksjoner' if type(tr) is int else '','En ekte slager.')
elif type(tr) is int: quiz('Your Greatest Hit · Hvor mange reaksjoner fikk årets mest populære melding?',tr,'','En ekte slager.')
for key,q,unit,joke in [('emoji_top5','Your Emotional Range · Hvilke emojier brukte vi mest?','','Hvem trenger egentlig ord?'),('buzzword','Most Played Track · Hvilket buzzword hørte vi aller mest i år?','','På repeat hele året.')]:
    v=slack.get(key)
    if v: card(q,' · '.join(v) if isinstance(v,list) else v,unit,joke)
if type(slack.get('longest_thread')) is int: quiz('This Could Have Been a Meeting · Hvor mange svar fikk årets lengste Slack-tråd?',slack['longest_thread'],'','Og ja, det ble et møte etterpå.')
card('Your Top Genres · Hva var årets sjanger?','Scope creep & chill','Smidig jazz · Lo-fi-debugging · Fredagsdeploy-rock','Ingen statistikk, bare vibber.')
template=(root/'template.html').read_text(); data=json.dumps(cards,ensure_ascii=True).replace('<','\\u003c'); out=template.replace('__TOPLINE__','<small>FIKTIV DEMO · '+html.escape(start+' – '+end)+'</small>' if a.demo else '').replace('__DATA__',data); target=pathlib.Path('demo.html' if a.demo else 'index.html' if a.public_safe else 'team-wrapped.html'); target.write_text(out); print(f'Ferdig: {target}')
