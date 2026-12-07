"""Build weak, transparent co-mention links for visualization, never factual assertions."""
from pathlib import Path
from collections import defaultdict
import itertools, json, re

ROOT=Path(__file__).resolve().parents[2]
SYS=ROOT/'02_知识蒸馏系统';SRC=SYS/'02-sources';KNOW=SYS/'03-knowledge'
units=json.loads((KNOW/'units.json').read_text(encoding='utf-8'))
claims=json.loads((KNOW/'claims.json').read_text(encoding='utf-8'))
evidence=json.loads((KNOW/'evidence/records.json').read_text(encoding='utf-8'))
relations=json.loads((KNOW/'relations.json').read_text(encoding='utf-8'))
sources=json.loads((KNOW/'sources.json').read_text(encoding='utf-8'))
structures=json.loads((KNOW/'structure/index.json').read_text(encoding='utf-8'))
pages=[json.loads(x) for x in (SRC/'pages.jsonl').read_text(encoding='utf-8').splitlines()]

# Match the longest known label at each position. A shared page is an association clue only.
phrase_to_id={}
for unit in units:
    if not unit['id'].startswith('K'):continue
    for phrase in [unit.get('title',''),unit.get('name_en',''),*unit.get('aliases',[])]:
        phrase=' '.join(phrase.split()).strip()
        if len(phrase)>=2:phrase_to_id.setdefault(phrase.casefold(),unit['id'])
phrases=sorted({p for p in phrase_to_id},key=len,reverse=True)
pattern=re.compile('|'.join(re.escape(x) for x in phrases),re.I)
pair_pages=defaultdict(list)
for page in pages:
    hits=set()
    for m in pattern.finditer(page['text']):
        kid=phrase_to_id.get(m.group().casefold())
        if kid:hits.add(kid)
    if len(hits)<2:continue
    for a,b in itertools.combinations(sorted(hits),2):pair_pages[(a,b)].append(dict(source_id=page['source_id'],pdf_page=page['pdf_page']))

explicit_pairs={tuple(sorted((r['subject'],r['object']))) for r in relations}
inferred=[]
for i,((a,b),support) in enumerate(sorted(pair_pages.items()),1):
    if (a,b) in explicit_pairs:continue
    inferred.append(dict(id=f'IR{i:05d}',subject=a,predicate='同页共现',object=b,kind='inferred',rule_id='co-mention-same-page',support_count=len(support),support_pages=support,interpretation='弱上下文关联；表示名称在同一PDF页共现，不表示因果或语义关系。'))

source_links=[dict(id='L-'+c['id'],subject=c['source_id'],predicate='提供证据',object=c['ku_id'],kind='source_link',claim_id=c['id']) for c in claims]
all_links=relations+inferred+source_links
stats=json.loads((SYS/'04-processing/statistics.json').read_text(encoding='utf-8'))
stats.update(explicit_relations=len(relations),inferred_relations=len(inferred),visualized_relations=len(relations)+len(inferred),source_links=len(source_links))
graph=dict(nodes=units+sources,links=all_links,claims=claims,evidence=evidence,structures=structures,stats=stats)
def dump(path,obj):
    q=KNOW/path;q.parent.mkdir(parents=True,exist_ok=True);q.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8')
dump(Path('inferred-relations.json'),inferred)
dump(Path('graph.json'),graph)
(KNOW/'data.js').write_text('window.KDS='+json.dumps(graph,ensure_ascii=False)+';',encoding='utf-8')
stats_path=SYS/'04-processing/statistics.json'
stats_path.write_text(json.dumps(stats,ensure_ascii=False,indent=2),encoding='utf-8')
print(f"Visualization: {len(units)} knowledge units, {len(relations)} explicit relations, {len(inferred)} same-page inferred relations.")
