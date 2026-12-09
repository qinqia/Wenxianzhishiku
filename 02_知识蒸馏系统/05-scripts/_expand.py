"""从45份PDF的页级文本补充可追溯知识元。所有新条目均需人工复核。"""
from pathlib import Path
from collections import defaultdict, Counter
import hashlib, json, re, unicodedata

ROOT=Path(__file__).resolve().parents[2]
SYS=ROOT/'02_知识蒸馏系统'; SRC=SYS/'02-sources'; KNOW=SYS/'03-knowledge'
registry=json.loads((SRC/'registry.json').read_text(encoding='utf-8'))
page_file=SRC/'parser-pages.jsonl' if (SRC/'parser-pages.jsonl').exists() else SRC/'pages.jsonl'
pages=[json.loads(x) for x in page_file.read_text(encoding='utf-8').splitlines()]
by_source=defaultdict(list)
for p in pages: by_source[p['source_id']].append(p)
source_titles={s['source_id']:s['title'] for s in registry}
base_units=json.loads((KNOW/'units.json').read_text(encoding='utf-8'))
base_claims=json.loads((KNOW/'claims.json').read_text(encoding='utf-8'))
base_evidence=json.loads((KNOW/'evidence/records.json').read_text(encoding='utf-8'))
relations=json.loads((KNOW/'relations.json').read_text(encoding='utf-8'))
structures=json.loads((KNOW/'structure/index.json').read_text(encoding='utf-8'))
source_nodes=json.loads((KNOW/'sources.json').read_text(encoding='utf-8'))
units=list(base_units); claims=list(base_claims); evidence=list(base_evidence); reviews=[]
review_path=KNOW/'evidence/_claim_reviews.jsonl'
if review_path.exists():
    reviews=[json.loads(x) for x in review_path.read_text(encoding='utf-8').splitlines() if x.strip()]
type_map={'concept':'term','movement':'culture','process':'procedure','program':'procedure','institution':'institution','place':'place','event':'event'}
for unit in units:
    unit['type']=type_map.get(unit.get('type'),unit.get('type','term'))
    if not unit.get('primary_source_id'):
        c=next((x for x in claims if x['ku_id']==unit['id']),None)
        if c: unit['primary_source_id']=c['source_id']
def surface_key(value):
    value=unicodedata.normalize('NFKD',str(value or '')).encode('ascii','ignore').decode('ascii').casefold()
    return re.sub(r'[^a-z0-9]+',' ',value).strip()
used_titles={re.sub(r'\s+','',u['title']).casefold() for u in units}
used_surfaces={surface_key(v) for u in units for v in [u.get('title',''),u.get('name_en',''),*u.get('aliases',[])] if surface_key(v)}
existing_by_id={u['id']:u for u in units}

def clean(s): return re.sub(r'\s+',' ',s).strip()
def add_title_key(title):
    key=re.sub(r'\s+','',title).casefold()
    if not key or key in used_titles:return False
    used_titles.add(key);return True
def choose_spread(items,limit):
    """Pick high-confidence candidates round-robin by source, retaining chapter coverage."""
    groups=defaultdict(list)
    for item in items: groups[item['source_id']].append(item)
    for sid in groups: groups[sid].sort(key=lambda x:(-x.get('score',0),x['pdf_page'],x['title']))
    result=[]; keys=sorted(groups)
    while len(result)<limit:
        moved=False
        for sid in keys:
            if groups[sid]:
                result.append(groups[sid].pop(0));moved=True
                if len(result)>=limit:break
        if not moved:break
    return result

# People with explicit life dates in the source text; dates are transcribed, not inferred.
person_re=re.compile(r'(?P<zh>[\u4e00-\u9fff][\u4e00-\u9fff•♦·.、\-]{1,25})\s*[（(]\s*(?P<en>[A-Z][A-Za-zÀ-ÿ][A-Za-zÀ-ÿ.\-]*(?:\s+[A-Z][A-Za-zÀ-ÿ][A-Za-zÀ-ÿ.\-]*){1,5})[,，\s]+(?P<life>(?:18|19|20)\d{2}\s*[—–\-一至]\s*(?:(?:18|19|20)\d{2}|卒年不详))',re.S)
bad_first={'american','british','german','french','russian','japanese','italian','dutch','swedish','austrian','belgian','danish','norwegian','polish','architect','artist','designer','painter','sculptor','photographer','professor','doctor','dr','sir','the','latvian','female','male','russian-born','french-born'}
people={}
for p in pages:
    if p['source_id'] in {'S001','S003','S022','S045'}:continue
    for m in person_re.finditer(p['text']):
        en=clean(m.group('en')).strip(' .-'); words=en.split()
        if not 2<=len(words)<=5 or words[0].casefold().strip('.') in bad_first:continue
        if any(len(w)<2 for w in words):continue
        zh=clean(m.group('zh')).strip('的和与以及、•♦·.-')
        # If the scanned Chinese prefix contains a role/grammar fragment, retain it only as an alias.
        score=(4 if any(ch in zh for ch in '•♦·') else 0)+(2 if 2<=len(zh)<=8 else 0)-sum(3 for q in ('画家','艺术家','设计师','建筑师','诗人','作家','教授','他的','她的','以及','包括') if q in zh)
        key=en.casefold()
        candidate=dict(source_id=p['source_id'],pdf_page=p['pdf_page'],title=zh or en,name_en=en,aliases=[zh] if zh else [],life=clean(m.group('life')),quote=p['text'],score=score,kind='person')
        old=people.get(key)
        if old is None or candidate['score']>old['score']:people[key]=candidate
people_selected=choose_spread(list(people.values()),320)

# Explicitly titled items. A local context cue distinguishes publications from other works.
title_stop={'海报','风格','生活','时尚','传统','世界','现代','美学','东方','西方','红色','白色','工业','装饰','建筑','设计','艺术','运动','劳动','家庭','材料','机器','广告','手工艺','城市','历史','战争','人民','社会','自由'}
title_candidates={}
for p in pages:
    if p['source_id'] in {'S001','S003','S022','S045'}:continue
    for m in re.finditer(r'《([^》\n]{3,45})》',p['text']):
        t=clean(m.group(1)).strip(' ：:，,。.!！?？')
        if len(t)<4 or t in title_stop or re.fullmatch(r'[\d\s—–\-年月日]+',t):continue
        context=p['text'][max(0,m.start()-55):min(len(p['text']),m.end()+55)]
        pub=bool(re.search(r'杂志|报纸|日报|周刊|月刊|期刊|出版|公报|报刊|刊物|画报|报社',context))
        kind='publication' if pub else 'work'
        score=min(5,len(t)//5)+(2 if pub else 0)+(1 if re.search(r'[《》\u4e00-\u9fff]',t) else 0)
        key=re.sub(r'\s+','',t).casefold()
        c=dict(source_id=p['source_id'],pdf_page=p['pdf_page'],title=t,name_en='',aliases=[],quote=p['text'],score=score,kind=kind)
        old=title_candidates.get(key)
        if old is None or c['score']>old['score']:title_candidates[key]=c
works=choose_spread([x for x in title_candidates.values() if x['kind']=='work'],90)
publications=choose_spread([x for x in title_candidates.values() if x['kind']=='publication'],90)

# Institutions with a Chinese institutional suffix and an English name or acronym in the same page.
org_suffix='大学|学院|学校|研究所|研究院|博物馆|美术馆|协会|学会|委员会|联盟|联合会|公司|工厂|工作室|商店|出版社|报社|展览馆'
org_re=re.compile(r'(?P<zh>[\u4e00-\u9fff]{2,24}(?:'+org_suffix+r'))\s*[（(]\s*(?P<en>[A-Z][A-Za-zÀ-ÿ&.\-]+(?:\s+[A-Z][A-Za-zÀ-ÿ&.\-]+){0,7})[^）)]{0,8}[）)]')
orgs={}
bad_org_prefix=('这些','他们','许多','它们','这里','由于','相当','大部分','包括','允许建立','一个','这个','各种','尤其是','称为')
for p in pages:
    if p['source_id'] in {'S001','S003','S022','S045'}:continue
    for m in org_re.finditer(p['text']):
        zh=clean(m.group('zh')); en=clean(m.group('en')).strip(' .-')
        if any(zh.startswith(x) for x in bad_org_prefix) or len(en)<2:continue
        key=en.casefold()
        cand=dict(source_id=p['source_id'],pdf_page=p['pdf_page'],title=en,name_en='',aliases=[zh],quote=p['text'],score=4 if len(zh)<=12 else 1,kind='institution')
        old=orgs.get(key)
        if old is None or cand['score']>old['score']:orgs[key]=cand
institutions=choose_spread(list(orgs.values()),65)

# Geographic names are an explicit curated lexicon; include only terms found on a cited page.
place_terms='''欧洲 美洲 亚洲 非洲 近东 中东 南亚 东亚 东南亚 斯堪的纳维亚 巴尔干 英国 英格兰 苏格兰 爱尔兰 德国 法国 意大利 西班牙 葡萄牙 荷兰 比利时 瑞士 奥地利 丹麦 瑞典 挪威 芬兰 波兰 捷克 匈牙利 希腊 俄罗斯 苏联 乌克兰 中国 日本 印度 缅甸 暹罗 泰国 印度尼西亚 菲律宾 越南 韩国 澳大利亚 新西兰 加拿大 美国 墨西哥 古巴 巴西 智利 阿根廷 南非 埃及 土耳其 伊朗 伊拉克 巴勒斯坦 黎巴嫩 伦敦 巴黎 柏林 魏玛 慕尼黑 汉堡 德累斯顿 斯图加特 维也纳 格拉斯哥 爱丁堡 罗马 米兰 巴塞罗那 布鲁塞尔 阿姆斯特丹 莫斯科 列宁格勒 圣彼得堡 纽约 芝加哥 波士顿 底特律 洛杉矶 东京 京都 大阪 上海 北京 广州 香港 南京 杭州 武汉 天津 苏州 赫尔辛基 斯德哥尔摩 哥本哈根 布拉格 华沙 布达佩斯 开罗 孟买 加尔各答 德里'''.split()
def lexical_candidates(terms,kind):
    found={}
    for term in terms:
        hits=[]
        for p in pages:
            if p['source_id'] in {'S001','S003','S022','S045'}:continue
            if term in p['text']:hits.append(p)
        if hits:
            p=hits[0]
            found[term]=dict(source_id=p['source_id'],pdf_page=p['pdf_page'],title=term,name_en='',aliases=[],quote=p['text'],score=min(8,len(hits)),kind=kind)
    return list(found.values())
places=choose_spread(lexical_candidates(place_terms,'place'),70)

term_terms='''艺术与手工艺 新艺术 装饰艺术 现代主义 构成主义 达达主义 立体主义 未来主义 表现主义 超现实主义 风格派 包豪斯 功能主义 国际风格 工业设计 平面设计 字体设计 标准化 大规模生产 流水线 劳动分工 机器美学 有机设计 设计教育 设计改革 实用艺术 维也纳分离派 格拉斯哥学派 现代建筑 现代主义绘画 商业艺术 应用艺术 设计史 设计理论 现代性 民族风格 民族主义 乡土主义 机械化 工艺美术 工艺生产 装饰主义 视觉传达 海报设计 商业广告 包豪斯预科 基础课程 设计课程 艺术教育 工业艺术 社会设计 大众文化 大众生产 消费文化 机器生产 手工生产 工匠精神 设计标准 工业标准 住宅设计 室内设计 家具设计 产品设计 展览设计 交通设计 包装设计 书籍设计 电影设计 摄影设计 摄影蒙太奇 无线电 广播设计 现代材料 钢筋混凝土 钢材 玻璃 赛璐珞 塑料 铝材 人造纤维 有机玻璃 霓虹灯 印刷术 活字印刷 石版印刷 木刻 凸版印刷 摄影制版 商业摄影 彩色印刷'''.split()
terms=choose_spread(lexical_candidates(term_terms,'term'),85)

event_terms='''工业革命 第一次世界大战 第二次世界大战 俄国革命 十月革命 俄罗斯革命 墨西哥革命 世界博览会 伦敦博览会 万国博览会 1851年大博览会 水晶宫博览会 芝加哥世界博览会 巴黎世界博览会 巴黎国际博览会 1900年巴黎博览会 1925年巴黎博览会 1937年巴黎博览会 1951年不列颠节 现代工业与装饰艺术国际博览会 进步世纪博览会 世纪进步博览会 伦敦万国工业博览会 巴黎沙龙 格拉斯哥国际展览会 都灵国际博览会 柏林工业博览会 世博会 巴黎和会 俄国十月革命 德国革命 西班牙内战 西班牙革命 日本明治维新'''.split()
events=choose_spread(lexical_candidates(event_terms,'event'),40)

program_terms='''基础课程 预科课程 包豪斯预科课程 初步课程 设计课程 教学计划 课程设置 工业设计教育 工艺美术教育 设计改革计划 艺术教育计划 职业培训 设计师培训 教师培训 教育改革 设计教育改革 劳动教育计划 艺术与生产计划'''.split()
programs=choose_spread(lexical_candidates(program_terms,'program'),20)

# Parenthetical Latin names and titles are frequent in the chapter text (people, works,
# institutions, publications, movements, and events). Preserve each as a sourced candidate;
# classify from nearby labels and keep every record explicitly awaiting human review.
paren_re=re.compile(r'[（(]([^（）()\n]{2,100})[）)]')
latin_name_re=re.compile(r"[A-ZÀ-ÖØ-Þ][A-Za-zÀ-ÿÀ-ÖØ-öø-ÿ.'’\-]*(?:\s+(?:[A-ZÀ-ÖØ-Þ][A-Za-zÀ-ÿÀ-ÖØ-öø-ÿ.'’\-]*|de|del|van|von|di|la|le|der|and|of|the|du|des|da|dos|bin|al)){1,5}")
parenthetical_candidates={}
control_starts={'see','figure','fig','table','chapter','plate','photo','courtesy','source','page','vol','no'}
for p in pages:
    if p['source_id'] in {'S001','S003','S022','S045'}:continue
    text=p['text']
    for m in paren_re.finditer(text):
        inner=clean(m.group(1))
        lm=latin_name_re.search(inner)
        if not lm:continue
        name=clean(lm.group()).strip(' .,-;:')
        words=name.split()
        if not 2<=len(words)<=6 or len(name)<5 or words[0].casefold().strip('.') in control_starts:continue
        key=surface_key(name)
        if len(key.split())<2 or not key:continue
        before=text[max(0,m.start()-100):m.start()]
        after=text[m.end():min(len(text),m.end()+100)]
        ctx=before+' '+inner+' '+after
        cn=re.search(r'([\u4e00-\u9fff·•・]{2,10})\s*$',before)
        cn_alias=clean(cn.group(1)).strip('的和与及、，。；：') if cn else ''
        life_match=re.search(r'(?:18|19|20)\d{2}\s*[—–\-一至~～]\s*(?:(?:18|19|20)\d{2}|卒年不详|生年不详)',inner)
        life=bool(life_match)
        low=(name+' '+ctx).casefold()
        if life or re.search(r'生卒|生于|卒于|设计师|建筑师|画家|艺术家|作家|摄影师|雕塑家|教授|学者',ctx):kind='person'
        elif re.search(r'Family|Dynasty|Clan|Household|家族|王朝|宗族',low,re.I):kind='family'
        elif re.search(r'Empire|Kingdom|Republic|Government|Nation|State\b|政权|帝国|王国|共和国|政府',low,re.I):kind='political_entity'
        elif re.search(r'Civilization|文明',low,re.I):kind='civilization'
        elif re.search(r'Company|Corporation|University|College|School|Institute|Institution|Association|Society|Museum|Gallery|Factory|Studio|Press|Publishing|Department|Ministry|Committee|Council|Bureau|Union|Organization|Organisation|Ltd\b|Inc\b|公司|大学|学院|协会|学会|博物馆|研究所|出版社|工作室|工厂|委员会',low,re.I):kind='institution'
        elif re.search(r'Exhibition|Exposition|World Fair|World’s Fair|International Fair|War\b|Revolution|Congress|Festival|博览会|展览会|革命|战争',low,re.I):kind='event'
        elif re.search(r'Course|Curriculum|Program|Programme|Project|Plan|Scheme|课程|计划|项目|培训|Method|Process|Technique|Procedure|Production|工艺|工序|生产方式|制作方法',low,re.I):kind='procedure'
        elif re.search(r'Magazine|Journal|Newspaper|Gazette|Review|Weekly|Monthly|Annual|刊|报|杂志|期刊|Book|书籍',low,re.I):kind='publication'
        elif re.search(r'Manuscript|Letter|Document|Diary|Archive|档案|书信|手稿|文书|日记',low,re.I):kind='archive'
        elif re.search(r'Movement|Style|ism\b|Culture|Tradition|文化|运动|风格|主义',low,re.I):kind='culture'
        elif re.search(r'Theory|Concept|Ideology|Philosophy|Principle|观念|理论|思想|理念',low,re.I):kind='idea'
        elif re.search(r'City|Town|Country|Province|Region|River|Island|Street|巴黎|伦敦|柏林|纽约|城市|国家|地区',low,re.I):kind='place'
        elif re.search(r'Palace|Hall|House|Station|Church|Bridge|Building|Theatre|Theater|建筑|宫殿|车站|桥梁|教堂|住宅',low,re.I):kind='building'
        elif re.search(r'Term|术语|定义',low,re.I):kind='term'
        else:kind='work'
        # Prefer the cleanest evidence span when a surface form appears more than once.
        score=(5 if life else 0)+(2 if cn_alias else 0)+(1 if len(words)>=2 else 0)
        cand=dict(source_id=p['source_id'],pdf_page=p['pdf_page'],title=name,name_en='',aliases=[cn_alias] if cn_alias else [],quote=p['text'],score=score,kind=kind,life=clean(life_match.group()) if life_match else '')
        old=parenthetical_candidates.get(key)
        if old is None or cand['score']>old['score']:parenthetical_candidates[key]=cand

selected=people_selected+works+publications+institutions+places+terms+events+programs+list(parenthetical_candidates.values())
new_items=[]
for item in selected:
    # Normalize legacy labels to the 15 classes defined by the manual.
    item['kind']=type_map.get(item['kind'],item['kind'])
    # Existing canonical records win over surface-form candidates across all aliases.
    title=item['title'] or item['name_en']
    surfaces=[title,item.get('name_en',''),*item.get('aliases',[])]
    keys={surface_key(v) for v in surfaces if surface_key(v)}
    title_key=re.sub(r'\s+','',title).casefold()
    if not title or title_key in used_titles or keys & used_surfaces:continue
    used_titles.add(title_key);used_surfaces.update(keys)
    new_items.append(item)

start=len(units)+1
for idx,item in enumerate(new_items,start):
    kid=f'K{idx:03d}'; title=item['title'] or item['name_en']; sid=item['source_id']; page=item['pdf_page']
    if item['kind']=='person':
        alias=f"（{item['name_en']}）" if item['name_en'] else ''
        if item.get('life'):
            statement=f"原文记载人物“{title}{alias}”的生卒年份为{item['life']}。";field='人物生卒';scope='source_fact'
        else:
            statement=f"原文第{page}页括号或图注中出现人物名称候选“{title}”。";field='人物名称';scope='source_mention'
    elif item['kind'] in ('work','publication'):
        statement=f"原文第{page}页出现题名《{title}》，归档为{'出版物' if item['kind']=='publication' else '作品'}知识元。"
        field='题名'; scope='source_mention'
    elif item['kind']=='institution':
        statement=f"原文页将“{item['aliases'][0] if item['aliases'] else title}”作为机构名称提及。"
        field='机构名称'; scope='source_mention'
    elif item['kind']=='place':
        statement=f"原文第{page}页提及地点或区域“{title}”。";field='地点';scope='source_mention'
    elif item['kind']=='event':
        statement=f"原文第{page}页提及历史事件或展览“{title}”。";field='事件';scope='source_mention'
    elif item['kind']=='program':
        statement=f"原文第{page}页提及设计教育或行业项目“{title}”。";field='项目';scope='source_mention'
    else:
        label={'term':'术语','idea':'观念','culture':'文化','work':'作品','publication':'出版物','archive':'档案','person':'人物','family':'家族','institution':'机构','political_entity':'政治主体','civilization':'文明','place':'地点','building':'建筑','event':'事件','procedure':'工序'}.get(item['kind'],'知识元')
        statement=f"原文第{page}页括号或图注中出现名称“{title}”，按词项规则归为{label}候选。";field=label;scope='source_mention'
    fingerprint=hashlib.sha256((statement+item['quote']).encode()).hexdigest()
    cid='clm-'+hashlib.sha256(f'{kid}|{sid}|{page}|{statement}'.encode()).hexdigest()[:16]
    eid=f'evd-{len(evidence)+1:05d}'
    unit=dict(id=kid,title=title,name_en=item['name_en'],aliases=item['aliases'],type=item['kind'],role='subject',claims=[cid],primary_source_id=sid,extraction_method='基于VLM+OCR页块/括号专名候选抽取，类型待人工复核',admission_status='pending')
    units.append(unit)
    claims.append(dict(id=cid,ku_id=kid,text=statement,source_id=sid,pdf_page=page,evidence_id=eid,fingerprint=fingerprint))
    evidence.append(dict(evidence_id=eid,ku_id=kid,field=field,source_id=sid,source_span=f'PDF第{page}页',original_quote=item['quote'],claim_scope=scope,independence_group='world-design-history-translated-edition',accessed_date='2026-12-07'))
    reviews.append(dict(claim_id=cid,outcome='candidate_needs_human_review',review_method='规则辅助实体抽取',human_reviewed=False,fingerprint=fingerprint,reason='名称由VLM+OCR页块中的括号/专名线索抽取；局部上下文不足以通过准入四问，当前为pending候选，需人工核对后再admit。'))

# Put each knowledge unit under its cited chapter in the browseable topic structure.
for sid,title in source_titles.items():
    members=[u['id'] for u in units if u.get('primary_source_id')==sid]
    if not members:continue
    structures.append(dict(id='TS-'+sid,level='Topic',title=title,members=members,question='本章节出现了哪些设计史知识元？',boundary='本章节的实体索引；具体论断须回到各知识元标注的原始页码。'))

stats=json.loads((SYS/'04-processing/statistics.json').read_text(encoding='utf-8'))
type_counts=dict(Counter(u['type'] for u in units))
stats.update(knowledge_units=len(units),admitted_knowledge_units=sum(u.get('admission_status')!='pending' for u in units),pending_knowledge_candidates=sum(u.get('admission_status')=='pending' for u in units),claims=len(claims),semantic_relations=len(relations),source_links=len(claims),topics=sum(x.get('level')=='Topic' for x in structures),themes=sum(x.get('level')=='Theme' for x in structures),type_counts=type_counts,automatically_added_units=len(new_items),human_reviewed_claims=0,sources_with_knowledge_units=len({c['source_id'] for c in claims}),parser_source='content_list_v2 VLM+OCR normalized pages')
links=[dict(id='L-'+c['id'],subject=c['source_id'],predicate='提供证据',object=c['ku_id'],kind='source_link',claim_id=c['id']) for c in claims]
graph=dict(nodes=units+source_nodes,links=relations+links,claims=claims,evidence=evidence,structures=structures,stats=stats)
def dump(path,obj):
    q=KNOW/path;q.parent.mkdir(parents=True,exist_ok=True);q.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8')
dump(Path('units.json'),units);dump(Path('claims.json'),claims);dump(Path('evidence/records.json'),evidence);dump(Path('structure/index.json'),structures);dump(Path('graph.json'),graph)
review_path.write_text('\n'.join(json.dumps(x,ensure_ascii=False) for x in reviews)+'\n',encoding='utf-8')
(KNOW/'evidence/_relation_reviews.jsonl').write_text('\n'.join(json.dumps(x,ensure_ascii=False) for x in relations)+'\n',encoding='utf-8')
(KNOW/'data.js').write_text('window.KDS='+json.dumps(graph,ensure_ascii=False)+';',encoding='utf-8')
(SYS/'04-processing/statistics.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2),encoding='utf-8')
print('Knowledge units:',len(units),'new:',len(new_items),'types:',json.dumps(type_counts,ensure_ascii=False))
print('Parenthetical named-item candidates:',len(parenthetical_candidates),'; all generated claims require human review.')
print('Sources with claims:',stats['sources_with_knowledge_units'],'of',len(registry),'PDFs; all generated claims require human review.')
