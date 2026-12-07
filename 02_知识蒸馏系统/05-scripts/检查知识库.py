from pathlib import Path
import hashlib, json, sys

ROOT = Path(__file__).resolve().parents[2]
SYS = ROOT / '02_知识蒸馏系统'
def read(path): return json.loads(path.read_text(encoding='utf-8'))

registry = read(SYS/'02-sources/registry.json')
pages = [json.loads(x) for x in (SYS/'02-sources/pages.jsonl').read_text(encoding='utf-8').splitlines()]
page_map = {(p['source_id'], p['pdf_page']): p['text'] for p in pages}
claims = read(SYS/'03-knowledge/claims.json')
evidence = read(SYS/'03-knowledge/evidence/records.json')
relations = read(SYS/'03-knowledge/relations.json')
inferred = read(SYS/'03-knowledge/inferred-relations.json')
stats = read(SYS/'04-processing/statistics.json')
units = read(SYS/'03-knowledge/units.json')
unit_ids = {x['id'] for x in units}; source_ids = {x['source_id'] for x in registry}
errors=[]
expected_types={'person','institution','place','work','publication','term','program','event'}
actual_types={x.get('type') for x in units}
if len(units)<400: errors.append(f"知识元少于400：{len(units)}")
if actual_types != expected_types: errors.append(f"知识元类型不符合八类方案：{sorted(actual_types)}")
if stats.get('knowledge_units')!=len(units): errors.append('统计中的知识元数量不一致')
if stats.get('inferred_relations')!=len(inferred): errors.append('统计中的推导关系数量不一致')
if stats.get('visualized_relations')!=len(relations)+len(inferred): errors.append('统计中的可视化关系数量不一致')
for ev in evidence:
    if (ev['source_id'], int(ev['source_span'].removeprefix('PDF第').removesuffix('页'))) not in page_map:
        errors.append(f"证据页不存在: {ev['evidence_id']}")
    elif ev['original_quote'] != page_map[(ev['source_id'], int(ev['source_span'].removeprefix('PDF第').removesuffix('页')))]:
        errors.append(f"证据原文与页索引不一致: {ev['evidence_id']}")
claim_map={c['id']:c for c in claims}
for c in claims:
    if c['source_id'] not in source_ids: errors.append(f"主张来源缺失: {c['id']}")
    if c['ku_id'] not in unit_ids: errors.append(f"主张知识单元缺失: {c['id']}")
    if not any(e['evidence_id']==c['evidence_id'] for e in evidence): errors.append(f"主张证据缺失: {c['id']}")
for r in relations:
    if r['subject'] not in unit_ids or r['object'] not in unit_ids: errors.append(f"关系端点缺失: {r['id']}")
    if r['claim_id'] not in claim_map: errors.append(f"关系主张缺失: {r['id']}")
    elif r['fingerprint'] != claim_map[r['claim_id']]['fingerprint']: errors.append(f"关系指纹不匹配: {r['id']}")
for r in inferred:
    if r['subject'] not in unit_ids or r['object'] not in unit_ids: errors.append(f"推导关系端点缺失: {r['id']}")
    if r.get('rule_id')!='co-mention-same-page' or not r.get('support_pages'): errors.append(f"推导关系缺少规则或页证据: {r['id']}")
    for sp in r.get('support_pages',[]):
        if (sp['source_id'],sp['pdf_page']) not in page_map: errors.append(f"推导关系页证据不存在: {r['id']}")
for s in registry:
    if not (ROOT/'01_原始文献PDF'/s['relative_pdf']).is_file(): errors.append(f"原始 PDF 缺失: {s['source_id']}")
if errors:
    print('\n'.join('ERROR '+e for e in errors)); sys.exit(1)
print(f"结构核对通过：{len(registry)} 份 PDF；{len(pages)} 页索引；{len(units)} 个知识元；{len(claims)} 条主张；{len(relations)} 条显式关系；{len(inferred)} 条规则推导关系。")
print('注意：结构一致性检查不等于人工史实复核。')
