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

# Build same-page links from claim/evidence citations. Each claim was extracted
# from its cited PDF page, so these are reproducible page-level co-occurrences.
page_entities=defaultdict(dict)
for c in claims:
    page_entities[(c['source_id'],int(c['pdf_page']))].setdefault(c['ku_id'],[]).append(c['evidence_id'])
pair_pages=defaultdict(list)
for (sid,page_no),entity_map in page_entities.items():
    ids=sorted(entity_map)
    for a,b in itertools.combinations(ids,2):
        pair_pages[(a,b)].append(dict(source_id=sid,pdf_page=page_no,evidence_ids=entity_map[a]+entity_map[b]))

explicit_pairs={tuple(sorted((r['subject'],r['object']))) for r in relations}
inferred=[]
for i,((a,b),support) in enumerate(sorted(pair_pages.items()),1):
    if (a,b) in explicit_pairs:continue
    inferred.append(dict(id=f'IR{i:05d}',subject=a,predicate='同页共现',object=b,kind='inferred',rule_id='co-mention-same-page',support_count=len(support),support_pages=support,interpretation='弱上下文关联；表示名称在同一PDF页共现，不表示因果或语义关系。'))

# Connect otherwise isolated units to nearby citations within the same chapter.
claim_by_unit={}
for c in claims:claim_by_unit.setdefault(c['ku_id'],c)
chapter_items=defaultdict(list)
for u in units:
    c=claim_by_unit.get(u['id'])
    if c:chapter_items[c['source_id']].append((u['id'],c['pdf_page'],c['evidence_id']))
known_pairs={tuple(sorted((r['subject'],r['object']))) for r in inferred}|explicit_pairs
nearby=[]
for sid,items in chapter_items.items():
    items.sort(key=lambda x:x[1])
    for (a,pa,ea),(b,pb,eb) in itertools.combinations(items,2):
        distance=abs(pa-pb);pair=tuple(sorted((a,b)))
        if 0<distance<=3 and pair not in known_pairs:
            nearby.append(dict(id='',subject=pair[0],predicate='邻近页同章关联',object=pair[1],kind='inferred',rule_id='nearby-pages-same-chapter',support_count=0,distance_pdf_pages=distance,support_pages=[dict(source_id=sid,pdf_page=pa,evidence_id=ea),dict(source_id=sid,pdf_page=pb,evidence_id=eb)],interpretation='弱章节上下文关联；表示两个知识元的证据页相邻，不表示因果或直接语义关系。'))
            known_pairs.add(pair)
for j,r in enumerate(nearby,len(inferred)+1):r['id']=f'IR{j:05d}'
inferred.extend(nearby)

# Keep a curated-size visual graph. Preserve all explicit relations, then select
# support-ranked repeated co-mentions, nearby-page cues and one-page co-mentions
# across source documents so no single dense chapter dominates the display.
all_candidates=inferred
single=[r for r in all_candidates if r['rule_id']=='co-mention-same-page' and r['support_count']==1]
recurrent=[r for r in all_candidates if r['rule_id']=='co-mention-same-page' and r['support_count']>=2]
nearby_candidates=[r for r in all_candidates if r['rule_id']=='nearby-pages-same-chapter']

def spread(items,limit,rank):
    groups=defaultdict(list)
    for r in items:
        sid=(r.get('support_pages') or [{}])[0].get('source_id','')
        groups[sid].append(r)
    for sid in groups:groups[sid].sort(key=rank)
    result=[]
    while len(result)<limit:
        moved=False
        for sid in sorted(groups):
            if groups[sid]:
                result.append(groups[sid].pop(0));moved=True
                if len(result)>=limit:break
        if not moved:break
    return result

relation_budget=max(0,18000-len(relations))
selected_recurrent=spread(recurrent,min(len(recurrent),9000,relation_budget),lambda r:(-r['support_count'],r['subject'],r['object']))
remaining=relation_budget-len(selected_recurrent)
selected_nearby=spread(nearby_candidates,min(len(nearby_candidates),1800,remaining),lambda r:(r.get('distance_pdf_pages',99),r['subject'],r['object']))
remaining-=len(selected_nearby)
selected_single=spread(single,max(0,remaining),lambda r:(r['support_pages'][0]['pdf_page'],r['subject'],r['object']))
remaining-=len(selected_single)
# Fill any shortfall from the strongest remaining evidence candidates, without
# changing their weak-link interpretation.
if remaining:
    chosen={r['id'] for r in selected_recurrent+selected_nearby+selected_single}
    rest=[r for r in all_candidates if r['id'] not in chosen]
    selected_recurrent.extend(spread(rest,remaining,lambda r:(-r.get('support_count',0),r['subject'],r['object'])))
visible_inferred=selected_recurrent+selected_nearby+selected_single
for i,r in enumerate(visible_inferred,1):
    r['id']=f'IR{i:05d}'
    r['kind']='inferred_single' if r['rule_id']=='co-mention-same-page' and r['support_count']==1 else 'inferred'

source_links=[dict(id='L-'+c['id'],subject=c['source_id'],predicate='提供证据',object=c['ku_id'],kind='source_link',claim_id=c['id']) for c in claims]
all_links=relations+visible_inferred+source_links
stats=json.loads((SYS/'04-processing/statistics.json').read_text(encoding='utf-8'))
stats.update(explicit_relations=len(relations),candidate_inferred_relations=len(all_candidates),candidate_recurrent_page_relations=len(recurrent),candidate_single_page_relations=len(single),candidate_nearby_chapter_relations=len(nearby_candidates),inferred_relations=len(visible_inferred),recurrent_page_relations=sum(r['rule_id']=='co-mention-same-page' and r['support_count']>=2 for r in visible_inferred),single_page_relations=sum(r['rule_id']=='co-mention-same-page' and r['support_count']==1 for r in visible_inferred),nearby_chapter_relations=sum(r['rule_id']=='nearby-pages-same-chapter' for r in visible_inferred),visualized_inferred_relations=len(visible_inferred),visualized_relations=len(relations)+len(visible_inferred),source_links=len(source_links))
graph=dict(nodes=units+sources,links=all_links,claims=claims,evidence=evidence,structures=structures,stats=stats)
def dump(path,obj):
    q=KNOW/path;q.parent.mkdir(parents=True,exist_ok=True);q.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8')
dump(Path('inferred-relations.json'),visible_inferred)
dump(Path('graph.json'),graph)
(KNOW/'data.js').write_text('window.KDS='+json.dumps(graph,ensure_ascii=False)+';',encoding='utf-8')
stats_path=SYS/'04-processing/statistics.json'
stats_path.write_text(json.dumps(stats,ensure_ascii=False,indent=2),encoding='utf-8')
print(f"Visualization: {len(units)} knowledge units, {len(relations)+len(visible_inferred)} relations ({len(relations)} explicit; {stats['recurrent_page_relations']} recurrent, {stats['nearby_chapter_relations']} nearby-page, {stats['single_page_relations']} single-page). From {len(all_candidates)} candidates.")
