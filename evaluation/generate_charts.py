"""Generate ChronoMesh evaluation and performance figures from saved reports."""
import json
from pathlib import Path
import math
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
E = ROOT / 'evaluation' / 'results'
B = ROOT / 'benchmarks' / 'results'
EF = ROOT / 'evaluation' / 'figures'
BF = ROOT / 'benchmarks' / 'figures'
BLUE, GREEN, ORANGE, PURPLE = '#4668C5', '#16856D', '#D38B35', '#8658B4'
COLORS = [BLUE, GREEN, ORANGE, PURPLE]
plt.rcParams.update({'font.size': 11, 'axes.spines.top': False,
                     'axes.spines.right': False, 'axes.titleweight': 'bold',
                     'figure.facecolor': 'white', 'axes.facecolor': 'white'})
manifest = []


def load(folder, name):
    with (folder / name).open(encoding='utf-8') as f:
        return json.load(f)


def percent(value):
    if not isinstance(value, (float, int)) or not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError(f'Expected a metric between 0 and 1, got {value!r}')
    return value * 100


def canvas(title, ylabel, note, size=(9, 5.4)):
    fig, ax = plt.subplots(figsize=size)
    ax.set_title(title, pad=16)
    ax.set_ylabel(ylabel)
    ax.set_axisbelow(True)
    ax.grid(axis='y', alpha=.18)
    fig.text(.5, .025, note, ha='center', fontsize=9, color='#526071', wrap=True)
    return fig, ax


def save(fig, folder, name, source):
    folder.mkdir(parents=True, exist_ok=True)
    fig.tight_layout(rect=(0, .08, 1, 1))
    for ext in ('png', 'svg'):
        path = folder / f'{name}.{ext}'
        fig.savefig(path, dpi=300, bbox_inches='tight')
        manifest.append({'file': str(path.relative_to(ROOT)), 'source': source})
    plt.close(fig)
    print('Generated:', name)


def bars(title, labels, values, note, folder, name, source, pct=False, ylabel='Count'):
    fig, ax = canvas(title, 'Percent (%)' if pct else ylabel, note)
    rects = ax.bar(labels, values, color=[COLORS[i % len(COLORS)] for i in range(len(labels))], width=.58)
    ax.bar_label(rects, labels=[f'{v:.1f}%' if pct else f'{v:,.0f}' for v in values], padding=4)
    ax.set_ylim(0, 115 if pct else max(1, max(values)*1.22))
    save(fig, folder, name, source)


def grouped(title, labels, series, note, folder, name, source, pct=True, ylabel='Latency (ms)', log=False):
    fig, ax = canvas(title, 'Percent (%)' if pct else ylabel, note)
    x = np.arange(len(labels)); width = .75 / len(series)
    for i, (label, values) in enumerate(series.items()):
        rects = ax.bar(x + (i-(len(series)-1)/2)*width, values, width, label=label, color=COLORS[i%len(COLORS)])
        ax.bar_label(rects, labels=[f'{v:.1f}%' if pct else f'{v:,.2f}' for v in values], padding=3, fontsize=8)
    ax.set_xticks(x, labels)
    ax.legend(loc='upper center', bbox_to_anchor=(.5, 1.0), ncol=min(4,len(series)), frameon=False)
    if pct: ax.set_ylim(0, 130)
    elif log:
        ax.set_yscale('log'); ax.set_ylim(top=max(max(v) for v in series.values())*4)
    else: ax.set_ylim(0, max(1,max(max(v) for v in series.values())*1.35))
    save(fig, folder, name, source)


def matrix(title, summary, note, name, source):
    cm = summary['confusion_matrix']; labels = list(cm)
    values = np.array([[cm[a][b] for b in labels] for a in labels])
    fig, ax = plt.subplots(figsize=(7.5, 6.3))
    im = ax.imshow(values, cmap='Blues', vmin=0)
    ax.set_title(title, pad=16); ax.set_xlabel('Predicted label'); ax.set_ylabel('Expected label')
    ax.set_xticks(range(len(labels)), labels, rotation=25, ha='right'); ax.set_yticks(range(len(labels)), labels)
    for i in range(len(labels)):
        for j in range(len(labels)):
            ax.text(j,i,str(values[i,j]),ha='center',va='center',color='white' if values[i,j]>values.max()/2 else '#17243A')
    fig.colorbar(im, ax=ax, label='Cases')
    fig.text(.5,.025,note,ha='center',fontsize=9,wrap=True)
    save(fig, EF, name, source)


def lines(title, x, series, note, name, ylabel='Average latency (ms)', log=False):
    fig, ax = canvas(title, ylabel, note)
    for i,(label,values) in enumerate(series.items()):
        ax.plot(x, values, marker='o', linewidth=2, label=label, color=COLORS[i%len(COLORS)])
    ax.set_xlabel('Memory records / graph nodes'); ax.set_xscale('log'); ax.set_xticks(x, [f'{v:,}' for v in x])
    ax.minorticks_off()
    if log: ax.set_yscale('log')
    else: ax.set_ylim(bottom=0)
    ax.legend(frameon=False)
    save(fig, BF, name, name.split('_')[0] if False else {'11_retrieval_scalability':'retrieval_benchmark_results.json','12_database_abstention':'retrieval_benchmark_results.json','13_embedding_workload':'retrieval_benchmark_results.json','14_temporal_scalability':'temporal_benchmark_results.json','15_dependency_scalability':'dependency_benchmark_results.json'}[name])


def evaluation_charts():
    src='fact_extraction_results.json'; d=load(E,src)
    keys=['subject_accuracy','predicate_accuracy','object_accuracy','exact_match_accuracy']
    grouped('Fact extraction accuracy',['Subject','Predicate','Object','Exact match'],{label:[percent(d[k]['summary'][m]) for m in keys] for k,label in [('baseline','Deterministic'),('hybrid','Hybrid')]},f"Same synthetic dataset: {d['total_cases']} cases per method.",EF,'01_extraction_accuracy',src)
    dist=d['hybrid']['summary']['successful_method_distribution']
    bars('Successful hybrid extractions',list(dist),list(dist.values()),'Counts by extraction method; not independent model accuracy.',EF,'02_extraction_methods',src)
    src='contradiction_results.json'; s=load(E,src)['summary']
    matrix('Neural contradiction detection',s,f"{s['total_cases']} synthetic cases; raw NLI predictions before structured safeguards.",'03_nli_confusion',src)
    classes=list(s['per_class']); grouped('NLI classification metrics',classes,{m.upper():[percent(s['per_class'][c][m]) for c in classes] for m in ['precision','recall','f1']},f"Support: {', '.join(c+'='+str(s['per_class'][c]['support']) for c in classes)}.",EF,'04_nli_metrics',src)
    src='decision_results.json'; s=load(E,src)['summary']
    matrix('Memory decision engine',s,f"{s['total_cases']} cases. CREATE support: {s['per_class']['CREATE']['support']}; a zero-support class is not evaluated.",'05_decision_confusion',src)
    src='safeguard_results.json'; s=load(E,src)['summary']
    total=s['nli_false_contradictions']; corrected=s['false_contradictions_corrected']
    bars('False contradictions and structural safeguards',['Raw NLI errors','Remaining after safeguards'],[total,total-corrected],f'{corrected}/{total} false contradictions corrected in selected cases.',EF,'06_structural_safeguards',src)
    for src,name,title in [('baseline_comparison_results.json','07_baseline_comparison','Original retrieval benchmark'),('challenge_comparison_results.json','08_challenge_comparison','Challenge retrieval benchmark')]:
        d=load(E,src); methods=d['summaries']; keys=['hit_at_1','hit_at_3','hit_at_5','mrr_at_5']; n=methods['chronomesh']['answerable_cases']
        grouped(title,['Hit@1','Hit@3','Hit@5','MRR@5'],{m.capitalize():[percent(methods[m][k]) for k in keys] for m in ['keyword','semantic','confidence','chronomesh']},f"{d['corpus_size']} memories; {n} answerable queries; MRR shown on 0–100 scale.",EF,name,src)
    src='challenge_comparison_results.json'; old=load(E/'before_retrieval_improvement',src); new=load(E,src)
    a,b=[d['summaries']['chronomesh'] for d in (old,new)]
    if a['unanswerable_cases'] != b['unanswerable_cases']: raise ValueError('Abstention denominators differ')
    bars('Unknown-entity retrieval hardening',['Before','After'],[percent(a['abstention_accuracy']),percent(b['abstention_accuracy'])],f"Overall abstention accuracy on {b['unanswerable_cases']} unanswerable challenge queries.",EF,'09_abstention_improvement',['before_retrieval_improvement/'+src,src],True)
    src='temporal_retrieval_results.json'; s=load(E,src)['summary']
    bars('Temporal retrieval evaluation',['Exact match','Answerable','Abstention','Contextual'],[percent(s[k]) for k in ['exact_match_accuracy','answerable_accuracy','abstention_accuracy','contextual_exact_match_accuracy']],f"{s['total_cases']} cases; answerable={s['answerable_cases']}, abstention={s['abstention_cases']}, contextual={s['contextual_cases']}.",EF,'10_temporal_correctness',src,True)


def performance_charts():
    rows=sorted(load(B,'retrieval_benchmark_results.json')['results'],key=lambda r:r['dataset_size']); x=[r['dataset_size'] for r in rows]
    lines('Semantic retrieval scalability',x,{k:[r['retrieval_latency'][field] for r in rows] for k,field in [('Average','average_ms'),('P95','p95_ms')]},'Uncached retrieval; synthetic workload; measured queries per size: '+str(rows[0]['measured_queries']),'11_retrieval_scalability')
    lines('Database and unknown-entity latency',x,{'Database retrieval':[r['database_latency']['average_ms'] for r in rows],'Unknown-entity abstention':[r['abstention']['latency']['average_ms'] for r in rows]},'Different operations on the same tested corpus sizes.','12_database_abstention')
    lines('Embedding workload per query',x,{'Semantic search':[r['average_embedding_calls'] for r in rows],'Unknown entity':[sum(r['abstention']['embedding_calls'])/len(r['abstention']['embedding_calls']) for r in rows]},'Measured embedding calls; no caching speedup claimed.','13_embedding_workload',ylabel='Average embedding calls')
    rows=sorted(load(B,'temporal_benchmark_results.json')['results'],key=lambda r:r['dataset_size']); x=[r['dataset_size'] for r in rows]
    def op(r,name): return next(e['latency']['average_ms'] for e in r['experiments'] if e['operation']==name)
    lines('Temporal retrieval scalability',x,{label:[op(r,k) for r in rows] for k,label in [('current_production','Current'),('historical_production','Historical'),('entity_specific_current','Entity-specific'),('entity_history','Entity history')]},'Structured SQLite queries; no neural inference.','14_temporal_scalability')
    rows=load(B,'dependency_benchmark_results.json')['results']; x=sorted({r['dataset_size'] for r in rows})
    lookup={(r['dataset_size'],r['topology']):r for r in rows}
    lines('Dependency impact scalability',x,{t.capitalize():[op(lookup[n,t],'root_impact_analysis') for n in x] for t in ['chain','star']},'Synthetic chain and star graphs; average root impact analysis latency.','15_dependency_scalability')
    src='model_benchmark_results.json'; models=load(B,src)['results']; oll=load(B,'ollama_benchmark_results.json'); s=oll['summary']
    labels=['MiniLM','DeBERTa NLI','Qwen2.5']
    grouped('Warm AI inference latency',labels,{label:[models[k]['latency'][key] for k in ['embeddings','contradictions']]+[s['latency'][key]] for label,key in [('Average','average_ms'),('Median','median_ms'),('P95','p95_ms')]},'Log scale; different workloads, not interchangeable tasks.',BF,'16_model_inference',[src,'ollama_benchmark_results.json'],False,log=True)
    vals=[models[k]['model_loading_ms'] for k in ['embeddings','contradictions']]+[oll['cold_start']['model_loading_ms']]
    grouped('AI model loading latency',labels,{'Loading':vals},'Recorded loading durations; OS filesystem caches were not cleared.',BF,'17_model_loading',[src,'ollama_benchmark_results.json'],False)
    bars('Standalone Qwen extraction results',['Correct','Incorrect'],[s['correct_extractions'],s['incorrect_extractions']],f"{s['total_runs']} measured requests; {s['unique_cases']} unique cases; separate prompt from hybrid evaluation.",BF,'18_ollama_correctness','ollama_benchmark_results.json')


def main():
    manifest.clear()
    evaluation_charts(); performance_charts()
    assert len(manifest)==36
    path=EF/'chart_manifest.json'
    path.write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    print('\nCHART GENERATION COMPLETED')
    print('Evaluation charts: 10')
    print('Performance charts: 8')
    print('Image files generated:',len(manifest))
    print('Manifest:',path)

if __name__=='__main__':
    main()
