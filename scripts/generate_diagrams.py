"""Generate seven ChronoMesh AI diagrams without Graphviz."""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / 'docs' / 'diagrams'
PALETTE = {'blue':('#E8EEFF','#4668C5'),'green':('#E4F4EE','#16856D'),'amber':('#FFF2D9','#B7791F'),'red':('#FCE8E8','#C54B4B'),'gray':('#F1F5F9','#64748B')}

def draw(name,title,subtitle,nodes,edges,footer='',size=(12,8)):
    fig,ax=plt.subplots(figsize=size)
    fig.patch.set_facecolor('white')
    ax.set(xlim=(0,12),ylim=(0,10)); ax.axis('off')
    ax.text(.2,9.8,title,fontsize=21,weight='bold',color='#172033',va='top')
    ax.text(.2,9.25,subtitle,fontsize=11,color='#475569',va='top')
    for key,(x,y,w,h,label,kind) in nodes.items():
        bg,fg=PALETTE[kind]
        patch=FancyBboxPatch((x-w/2,y-h/2),w,h,boxstyle='round,pad=0.04,rounding_size=0.12',facecolor=bg,edgecolor=fg,linewidth=1.5,zorder=3)
        ax.add_patch(patch)
        ax.text(x,y,label,ha='center',va='center',fontsize=10 if h<2 else 9.5,color='#172033',linespacing=1.35,zorder=4)
    for edge in edges:
        a,b,label,*opts=edge
        rad=opts[0] if opts else 0
        x,y,w,h,*_=nodes[a]; X,Y,W,H,*_=nodes[b]
        dx,dy=X-x,Y-y
        t=min(w/2/abs(dx) if dx else float('inf'),h/2/abs(dy) if dy else float('inf'))
        u=min(W/2/abs(dx) if dx else float('inf'),H/2/abs(dy) if dy else float('inf'))
        start=(x+t*dx,y+t*dy); end=(X-u*dx,Y-u*dy)
        arrow=FancyArrowPatch(start,end,arrowstyle='-|>',mutation_scale=13,color='#64748B',linewidth=1.35,connectionstyle=f'arc3,rad={rad}',shrinkA=3,shrinkB=3,zorder=2)
        ax.add_patch(arrow)
        if label:
            mx=(start[0]+end[0])/2; my=(start[1]+end[1])/2
            ax.text(mx,my,label,ha='center',va='center',fontsize=8.5,color='#334155',bbox=dict(facecolor='white',edgecolor='none',pad=1.4),zorder=5)
    ax.text(.2,.22,footer,fontsize=9,color='#475569',va='bottom')
    fig.subplots_adjust(left=.025,right=.975,bottom=.025,top=.98)
    for ext in ('png','svg'):
        path=OUTPUT/f'{name}.{ext}'; fig.savefig(path,dpi=300,facecolor='white'); print('Generated:',path)
    plt.close(fig)

def n(x,y,label,kind='blue',w=3,h=.85): return (x,y,w,h,label,kind)

def main():
    OUTPUT.mkdir(parents=True,exist_ok=True)
    draw('01_system_architecture','ChronoMesh AI | System architecture','Separate ingestion, decision-making and retrieval responsibilities.',{
      'ui':n(6,8.2,'Streamlit frontend · 8 modules','gray',5), 'extract':n(2.2,6.7,'Hybrid extraction\nRules + Qwen2.5'), 'validate':n(2.2,5.15,'Validation + confirmation','amber'), 'engine':n(6,3.65,'Memory engine\nConflict resolution + decisions','amber',4), 'nli':n(6,5.15,'DeBERTa NLI + source confidence','blue',3.8), 'db':n(6,1.9,'SQLite\nMemories · Evidence · Events · Dependencies','green',5.5,1), 'search':n(9.9,6.7,'Semantic / temporal retrieval\nMiniLM embeddings','blue',3.6,1), 'analysis':n(9.9,4.9,'Graph · provenance\nDependency analysis','blue',3.6,1)},
      [('ui','extract','Ingest'),('extract','validate',''),('validate','engine',''),('nli','engine',''),('engine','db','Persist / read'),('ui','search','Query'),('ui','analysis','Inspect',-.16),('db','search','Candidates',.18),('db','analysis','Records')], 'Conceptual service architecture; arrows summarize principal data flows.')
    draw('02_hybrid_extraction','ChronoMesh AI | Hybrid extraction','Rules handle supported inputs; local AI assists when needed.',{
      'input':n(6,8.3,'Natural language input','gray'), 'rules':n(6,7,'Deterministic extraction'), 'ai':n(9.8,5.65,'Qwen2.5-1.5B\nAI assistance'), 'check':n(6,4.4,'Structured / semantic checks','amber',3.8), 'fail':n(2,3.1,'Reject extraction','red'), 'confirm':n(6,3.1,'Confirmation required?','amber'), 'review':n(9.8,2,'User review'), 'end':n(6,.95,'Memory processing','green'), 'cancel':n(2,1.5,'Discard candidate','red')},
      [('input','rules',''),('rules','check','Supported'),('rules','ai','AI needed'),('ai','check',''),('check','fail','Invalid'),('check','confirm','Valid'),('confirm','end','No'),('confirm','review','Yes'),('review','end','Confirmed'),('review','cancel','Cancelled',-.22)],'Confirmation is required for selected candidates, not every input.')
    draw('03_memory_decisions','ChronoMesh AI | Memory decisions','Conceptual pairwise policy; aggregate decisions conservatively.',{
      'input':n(6,8.4,'Validated incoming fact'), 'exists':n(6,7.15,'Relevant existing memories?','amber',3.6), 'create':n(2,7.15,'CREATE','green',2), 'same':n(6,5.9,'Same subject, predicate, context?','amber',4), 'older':n(6,4.65,'Incoming fact older?','amber'), 'coexist':n(10,4.65,'COEXIST','green',2.5), 'conflict':n(6,3.4,'Structured / high-confidence NLI conflict?','amber',4.6), 'trusted':n(2.6,2.05,'Trusted update policy met?','amber',3.6), 'object':n(9.4,2.05,'Same object?','amber',3), 'replace':n(1.3,.85,'REPLACE','green',2), 'reject':n(3.9,.85,'REJECT','red',2), 'modify':n(9.4,.85,'MODIFY','green',2)},
      [('input','exists',''),('exists','create','No'),('exists','same','Yes'),('same','coexist','No'),('same','older','Yes'),('older','coexist','Yes'),('older','conflict','No'),('conflict','trusted','Yes'),('conflict','object','No'),('trusted','replace','Yes'),('trusted','reject','No'),('object','modify','Yes'),('object','coexist','No',.15)],'Any rejection or incompatible mixed actions leads to conservative rejection.')
    draw('04_semantic_retrieval','ChronoMesh AI | Semantic retrieval','Temporal filters, entity awareness and adaptive ranking.',{
      'query':n(6,8.35,'User query','gray'), 'filter':n(6,7.1,'Temporal / context / optional field filters','blue',5), 'entity':n(6,5.85,'Candidate availability + entity checks','amber',4.6), 'empty':n(10,5.85,'Return empty results','gray',2.8), 'embed':n(6,4.6,'MiniLM query and candidate embeddings','blue',5), 'sim':n(6,3.35,'Cosine similarity · threshold 0.30','blue',4.6), 'rank':n(6,2.1,'Adaptive ranking\nSimilarity + confidence + entity match','amber',5,1.1), 'out':n(6,.85,'Top-K ranked memories','green',4)},
      [('query','filter',''),('filter','entity',''),('entity','empty','No candidates / unknown entity'),('entity','embed','Continue'),('embed','sim',''),('sim','rank','Eligible'),('rank','out','')], 'Uncached candidate embeddings are the main measured scalability bottleneck.')
    draw('05_temporal_lifecycle','ChronoMesh AI | Temporal memory lifecycle','Illustrative example: a trusted Python version update.',{
      'old':n(6,8,'Active: Python 3.12\nFrom 2026-10-01','green',4,1.1), 'update':n(6,6.2,'Trusted update: Python 3.13\n2026-11-01','amber',4.5,1.1), 'hist':n(3,4.1,'Historical: Python 3.12\n[Oct 1, Nov 1)','gray',4,1.2), 'new':n(9,4.1,'Active: Python 3.13\nFrom Nov 1, open-ended','green',4,1.2), 'q1':n(3,1.9,'Query: Oct 15\nReturns Python 3.12','blue',4,1.1), 'q2':n(9,1.9,'Query: Nov 15\nReturns Python 3.13','blue',4,1.1)},
      [('old','update',''),('update','hist','Preserve'),('update','new','Replace'),('hist','q1','Historical lookup'),('new','q2','Later lookup')], 'Validity intervals are inclusive at the start and exclusive at the end.')
    draw('06_database_schema','ChronoMesh AI | Database schema','Four tables, five foreign keys; physical schema verified from SQLite export.',{
      'm':n(6,6.85,'memories\nPK id\nsubject · predicate · object\ncontent · source · confidence\ncontext · valid_from · valid_to\nstatus · created_at','blue',5.5,3), 'ev':n(2,2.5,'memory_evidence\nPK id · FK memory_id\nsource · evidence\nconfidence · evidence_type\nvalid_from · created_at','green',3.6,2.5), 'events':n(6,2.5,'memory_events\nPK id\nFK old_memory_id (nullable)\nFK new_memory_id\naction · reason · created_at','green',3.6,2.5), 'dep':n(10,2.5,'memory_dependencies\nPK id\nFK dependent_memory_id\nFK required_memory_id\nreason · created_at','green',3.6,2.5)},
      [('m','ev','memory_id'),('m','events','old / new IDs'),('m','dep','dependent / required IDs')], 'Each child FK references memories.id; events and dependencies each have two FKs.')
    draw('07_dependency_impact','ChronoMesh AI | Dependency impact','Arrows point from dependent memory to required memory.',{
      'root':n(6,7.8,'Python environment\nChanged memory','red',4,1.1), 'back':n(3,5.35,'Application backend\nDirect dependent','amber',4,1.1), 'pipe':n(9,5.35,'Data pipeline\nDirect dependent','amber',4,1.1), 'report':n(3,2.8,'Reporting service\nIndirect dependent','blue',4,1.1), 'dash':n(9,2.8,'Dashboard service\nIndirect dependent','blue',4,1.1)},
      [('back','root','DEPENDS_ON'),('pipe','root','DEPENDS_ON'),('report','back','DEPENDS_ON'),('dash','pipe','DEPENDS_ON')], 'Illustrative impact: 2 direct + 2 indirect = 4 potentially affected memories.')
    print('\n===== DIAGRAM GENERATION COMPLETED =====')
    for ext in ('png','svg'): print(ext.upper(),'files:',len(list(OUTPUT.glob('*.'+ext))))

if __name__=='__main__': main()
