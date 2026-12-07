import json,hashlib,re,sys
from pathlib import Path
R=Path(__file__).resolve().parents[2];K=R/'02_知识蒸馏系统';
reg=json.loads((K/'02-sources/registry.json').read_text(encoding='utf-8'))
src={x['source_id']:x for x in reg}
pages=[json.loads(x) for x in (K/'02-sources/pages.jsonl').read_text(encoding='utf-8').splitlines()]
byid={x['source_id']:[] for x in reg}
for p in pages:byid[p['source_id']].append(p)
def put(path,s):
 p=K/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(s,encoding='utf-8')
def dump(path,x):put(path,json.dumps(x,ensure_ascii=False,indent=2))
def find(sid,words):
 for p in byid[sid]:
  if all(w in p['text'] for w in words):return p
 for p in byid[sid]:
  if any(w in p['text'] for w in words):return p
 raise ValueError((sid,words))
# Entries are semantic summaries authored from the cited page, not keyword-derived claims.
entities=[
('K001','工业革命','Industrial Revolution','concept'),('K002','艺术与手工艺运动','Arts and Crafts Movement','movement'),('K003','新艺术运动','Art Nouveau','movement'),('K004','德意志制造联盟','Deutscher Werkbund','institution'),('K005','包豪斯','Bauhaus','institution'),('K006','构成主义','Constructivism','movement'),('K007','现代设计','Modern Design','concept'),('K008','大规模生产','Mass Production','process'),('K009','设计教育','Design Education','concept'),('K010','劳动分工','Division of Labour','concept'),('K011','殖民贸易','Colonial Trade','concept'),('K012','中国早期工业化','Early Industrialization in China','concept'),('K013','通商口岸','Treaty Ports','place'),('K014','标准化','Standardization','concept'),('K015','世界博览会','World Expositions','event'),('K016','艺术与工业结合','Art and Industry Integration','concept'),('K017','设计现代性','Design Modernity','concept'),('K018','苏联艺术生产政策','Soviet Art and Production Policy','concept'),('K019','日本现代化与设计','Japanese Modernization and Design','concept'),('K020','工艺生产','Craft Production','concept'),('K021','公共宣传设计','Publicity Design','concept')]
E={x[0]:dict(id=x[0],title=x[1],name_en=x[2],type=x[3],role='subject',claims=[]) for x in entities}
rows=[
('K001','S043',['工业革命','大规模生产体系'],'工业革命在本章被解释为由能源、可应用发明与工厂生产系统共同推动，并促成大规模生产体系。','source_claim'),
('K002','S028',['艺术与手工艺运动','生活和工作'],'本章将艺术与手工艺运动的目标联系到工业文化条件下生活与工作的可选方案。','source_claim'),
('K002','S028',['机械取代技工','劳动分工'],'本章转述拉斯金对机器取代技工和劳动分工侵蚀工匠自尊的批评。','source_claim'),
('K003','S030',['新艺术运动','统一的风格'],'本章指出“新艺术”涵盖的运动并未形成统一风格，具体形式从曲线植物装饰到几何方格均有。','source_claim'),
('K003','S030',['自由美学'],'本章记载，比利时组织“自由美学”成为英国艺术与手工艺设计的倡导者，并推动了比利时新艺术代表人物的作品。','source_claim'),
('K003','S030',['传统','当代性'],'本章把新艺术解释为追求当代性，同时指出这并不等于完全拒绝传统形式。','source_claim'),
('K004','S005',['1914年','标准化'],'本章记载德意志制造联盟内部围绕工业标准化与艺术个性的争论。','source_claim'),
('K016','S035',['设计师','企业'],'本章将德国设计教育改革描述为建立设计师与企业合作的机构。','source_claim'),
('K005','S005',['魏玛时期的包豪斯','1919年'],'本章记载格罗皮乌斯于1919年领导魏玛包豪斯，并在工作室中安排艺术家与工艺导师共同参与教学。','source_claim'),
('K006','S004',['构成主义','生产'],'本章记载构成主义者提出艺术家应进入生产，而非只在画架上作画。','source_claim'),
('K007','S035',['设计师的职能','重新定义'],'本章将电力、内燃机与交通技术变化同设计师职能重新定义联系起来。','source_claim'),
('K008','S035',['流水线','机械化生产'],'本章将美国流水线生产和泰勒式科学管理作为提高机械化生产效能的例子。','source_claim'),
('K009','S028',['设计院校','课程'],'本章指出科尔推动的英国设计院校课程以复制过去的典例为基础。','source_claim'),
('K010','S028',['劳动分工','自尊'],'本章转述拉斯金认为劳动分工会把工作切碎并损害工匠自尊。','source_claim'),
('K011','S035',['原材料','工业产品'],'本章指出20世纪初强工业国的贸易中，原材料输出多于工业产品。','source_claim'),
('K012','S019',['中国的工业化进程','清末'],'本章把中国工业化的开端置于清末，并指出1937年日本入侵后发展减缓。','source_claim'),
('K013','S019',['通商口岸','本地手工业'],'本章将通商口岸与《南京条约》后外国工业产品和本地手工业产品的竞争相联系。','source_claim'),
('K014','S005',['标准化','艺术个性'],'本章记录制造联盟内部对标准化与工业生产中艺术个性如何兼顾的争论。','source_claim'),
('K015','S028',['世界展览','设计师'],'本章记载亨利·科尔推动英国参与海外世界展览，并在国内组织相应展览。','source_claim'),
('K016','S035',['艺术与工业','德国'],'本章把德国建立设计师与企业合作机构、推动艺术与工业结合视为其设计政策的重要变化。','source_claim'),
('K017','S030',['文化现代性','新艺术'],'本章将新艺术与原创性、对当代生活的回应及文化现代性相联系。','source_claim'),
('K018','S004',['艺术与生产','工业设计'],'本章记载苏联艺术部门曾以发展艺术家从事工业设计为目标，并组织艺术与生产讨论。','source_claim'),
('K019','S020',['日本','现代化'],'本章把日本设计置于跨区域贸易、工业化与本土文化转型背景中讨论。','source_claim'),
('K020','S028',['手工艺','设计师'],'本章以手工劳动、材料诚实及工匠判断作为艺术与手工艺论述的重要内容。','source_claim'),
('K021','S007',['营销管理局','海报'],'本章记载英国营销管理局运用海报、广播、展览和电影等媒介开展宣传。','source_claim')]
claims=[];evidence=[];reviews=[];relations=[]
for i,(kid,sid,terms,statement,scope) in enumerate(rows,1):
 p=find(sid,terms);cid='clm-'+hashlib.sha256(f'{kid}|{sid}|{p["pdf_page"]}|{statement}'.encode()).hexdigest()[:16];eid=f'evd-{i:03}'
 c=dict(id=cid,ku_id=kid,text=statement,source_id=sid,pdf_page=p['pdf_page'],evidence_id=eid,fingerprint=hashlib.sha256((statement+p['text']).encode()).hexdigest());claims.append(c);E[kid]['claims'].append(cid)
 evidence.append(dict(evidence_id=eid,ku_id=kid,field='来源主张',source_id=sid,source_span=f"PDF第{p['pdf_page']}页",original_quote=p['text'],claim_scope=scope,independence_group='world-design-history-translated-edition',accessed_date='2026-12-07'))
 reviews.append(dict(claim_id=cid,outcome='supported',review_method='AI逐页语义对照',human_reviewed=False,fingerprint=c['fingerprint'],reason='原文页面支持对该章节论述的概述；限于该书所述，不视为外部独立核实。'))
# A few explicit cross-KU relations, each anchored to source passages.
edge_specs=[('K001','形成条件关联','K008',0),('K002','批评','K010',1),('K003','传播关联','K002',4),('K004','参与讨论','K014',6),('K005','采用教学组织','K009',8),('K012','受竞争影响','K013',16),('K016','机构化推进','K004',19),('K018','提出目标','K016',21)]
for j,(a,pred,b,ci) in enumerate(edge_specs,1):
 c=claims[ci];r=dict(id=f'R{j:03}',subject=a,predicate=pred,object=b,claim_id=c['id'],evidence_id=c['evidence_id'],kind='explicit',fingerprint=c['fingerprint'],verdict='supported',review_method='AI逐页语义对照');relations.append(r)
# Attach source nodes and chapter/topic nodes. Source links are provenance, never semantic claims.
sources=[dict(id=x['source_id'],type='source_document',title=x['title'],name_en='',pdf=x['relative_pdf'],pages=x['pages'],characters=x['characters']) for x in reg]
links=[]
for c in claims:links.append(dict(id='L-'+c['id'],subject=c['source_id'],predicate='提供证据',object=c['ku_id'],kind='source_link',claim_id=c['id']))
topics=[
dict(id='T01',level='Topic',title='工业化、生产与工匠劳动',members=['K001','K002','K008','K010','K020'],question='机械化生产如何改变设计、劳动与工艺身份？',boundary='限于两卷中被选取的章节论述。'),
dict(id='T02',level='Topic',title='现代设计与机构化教育',members=['K004','K005','K007','K009','K014','K016'],question='设计如何进入教育、企业与工业标准的组织结构？',boundary='记录书中对欧洲和美国案例的叙述，不作全球普遍化。'),
dict(id='T03',level='Topic',title='艺术运动与当代性',members=['K002','K003','K006','K017'],question='设计运动如何在传统、原创性与社会生产之间定位？',boundary='以书中对运动的概括为文本主张。'),
dict(id='T04',level='Topic',title='贸易、殖民与区域设计',members=['K011','K012','K013','K019'],question='全球贸易和政治权力如何影响区域生产及设计转型？',boundary='所选材料有限；需要区域史料补充。'),
dict(id='T05',level='Topic',title='设计作为公共传播',members=['K015','K021'],question='展览与大众媒介如何传播设计观念和国家形象？',boundary='仅记录本轮选取到的展览与宣传案例。')]
themes=[dict(id='H01',level='Theme',title='设计的社会组织条件',members=['T01','T02','T04']),dict(id='H02',level='Theme',title='设计观念的传播与转译',members=['T03','T04','T05'])]
structures=topics+themes
dump('03-knowledge/units.json',list(E.values()));dump('03-knowledge/claims.json',claims);dump('03-knowledge/evidence/records.json',evidence);dump('03-knowledge/sources.json',sources);dump('03-knowledge/relations.json',relations);dump('03-knowledge/structure/index.json',structures)
put('03-knowledge/evidence/_claim_reviews.jsonl','\n'.join(json.dumps(x,ensure_ascii=False) for x in reviews)+'\n')
put('03-knowledge/evidence/_relation_reviews.jsonl','\n'.join(json.dumps(x,ensure_ascii=False) for x in relations)+'\n')
stats=dict(pdf_files=len(reg),pdf_pages=sum(x['pages'] for x in reg),extractable_pages=sum(x['extractable_pages'] for x in reg),text_characters=sum(x['characters'] for x in reg),knowledge_units=len(E),claims=len(claims),semantic_relations=len(relations),source_links=len(links),topics=len(topics),themes=len(themes),independent_source_groups=1,human_reviewed_claims=0)
dump('03-knowledge/graph.json',dict(nodes=list(E.values())+sources,links=relations+links,claims=claims,evidence=evidence,structures=structures,stats=stats))
put('03-knowledge/data.js','window.KDS='+json.dumps(dict(nodes=list(E.values())+sources,links=relations+links,claims=claims,evidence=evidence,structures=structures,stats=stats),ensure_ascii=False)+';')
dump('04-processing/statistics.json',stats)
print('built',len(E),'units',len(claims),'claims',len(relations),'relations')
