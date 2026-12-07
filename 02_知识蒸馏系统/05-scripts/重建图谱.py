"""从现有已抽取源文本重建知识主张、证据、关系、统计与网页数据。"""
from pathlib import Path
import runpy

root = Path(__file__).resolve().parents[2]
builder = root / '02_知识蒸馏系统' / '05-scripts' / '_build.py'
runpy.run_path(str(builder), run_name='__main__')
expander = root / '02_知识蒸馏系统' / '05-scripts' / '_expand.py'
runpy.run_path(str(expander), run_name='__main__')
relations = root / '02_知识蒸馏系统' / '05-scripts' / '_build_inferred.py'
runpy.run_path(str(relations), run_name='__main__')
