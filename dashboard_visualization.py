
import glob, os, numpy as np, pandas as pd, plotly.express as px
from flask import Flask, render_template_string, request

app = Flask(__name__)

def norm_fmt(t):
    t = str(t).lower()
    if 'hybrid' in t or 'гибрид' in t: return 'Гибрид'
    if any(w in t for w in ['remote', 'удален', 'удалён', 'дистанц']): return 'Удаленно'
    if 'freelance' in t or 'фриланс' in t: return 'Фриланс'
    if any(w in t for w in ['office', 'офис']): return 'Офис'
    return 'Не указан'

def norm_exp(lvl, full_text=''):
    l = str(lvl).lower().strip()
    mapping = {'junior': 'Junior (Без опыта / Стажировка)', 'middle': 'Middle (1–3 года)', 'senior': 'Senior (3–6 лет)', 'lead': 'Lead (Более 6 лет)'}
    if l in mapping: return mapping[l]
    t = f"{l} {full_text}".lower()
    if any(w in t for w in ['без опыта', 'стажер', 'intern', 'junior', 'от 0']): return 'Junior (Без опыта / Стажировка)'
    if any(w in t for w in ['1-3', '1–3', 'от 1', 'от 2', 'middle']): return 'Middle (1–3 года)'
    if any(w in t for w in ['3-6', '3–6', 'от 3', 'от 5', 'senior']): return 'Senior (3–6 лет)'
    if any(w in t for w in ['от 6', 'lead', 'тимлид']): return 'Lead (Более 6 лет)'
    return 'Не указан'

def load_df():
    candidates = ['out/items.csv', '../out/items.csv', 'items.csv'] + glob.glob('*.csv') + glob.glob('../*.csv') + glob.glob('out/*.csv')
    csv_path = next((p for p in candidates if os.path.exists(p)), None)
    if not csv_path:
        return pd.DataFrame(columns=['Должность', 'Город', 'ЗП', 'ЗП_текст', 'Опыт', 'Формат', 'Ссылка'])
    raw = pd.read_csv(csv_path)
    has_period = 'salary_period' in raw.columns
    rows = []
    for _, r in raw.iterrows():
        title = str(r['title']) if pd.notna(r.get('title')) else 'Без названия'
        desc = str(r['description']) if pd.notna(r.get('description')) else ''
        city = str(r['city']).strip() if pd.notna(r.get('city')) and str(r.get('city')).strip() else 'Не указан'
        s1 = float(r['salary_min']) if pd.notna(r.get('salary_min')) else 0
        s2 = float(r['salary_max']) if pd.notna(r.get('salary_max')) else 0
        curr = str(r['currency']).strip().upper() if pd.notna(r.get('currency')) else ''
        period = str(r['salary_period']).strip().lower() if has_period and pd.notna(r.get('salary_period')) else 'month'
        vals = [v for v in (s1, s2) if v > 0]
        raw_sal = int(np.mean(vals)) if vals else 0
        if raw_sal > 0 and curr in ('RUB', 'RUR') and period == 'month':
            sal = raw_sal
            sal_txt = f"{sal:,.0f} руб.".replace(",", " ")
        elif raw_sal > 0:
            sal = 0
            sal_txt = f"{raw_sal:,.0f} {curr} ({period})".replace(",", " ")
        else:
            sal = 0
            sal_txt = "Не указана"
        exp = norm_exp(r.get('level', ''), f"{title} {desc}")
        fmt = norm_fmt(f"{r.get('work_format', '')} {title} {desc}")
        rows.append({'Должность': title[:90], 'Город': city, 'ЗП': sal, 'ЗП_текст': sal_txt, 'Опыт': exp, 'Формат': fmt, 'Ссылка': str(r['url']) if pd.notna(r.get('url')) else ''})
    return pd.DataFrame(rows)

DF = load_df()

CSS = """
*{box-sizing:border-box}body{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif;background:#f8f9fa;color:#212529;margin:0}
.nav{background:#fff;box-shadow:0 4px 20px rgba(0,0,0,.06);border-bottom:1px solid #dee2e6;padding:.9rem 2rem;display:flex;justify-content:space-between;align-items:center}
.brand{font-weight:700;font-size:1.2rem;color:#6f42c1;text-decoration:none}
.links a{color:#495057;font-weight:500;padding:.45rem .9rem;text-decoration:none;border-radius:8px;margin-left:.4rem}
.links a.act{color:#fff;background:linear-gradient(135deg,#8e44ad,#6f42c1)}
.wrap{max-width:1350px;margin:0 auto;padding:1.5rem 2rem;display:flex;gap:1.5rem;align-items:flex-start;flex-wrap:wrap}
.side{flex:0 0 280px;background:#fff;border:1px solid #dee2e6;border-radius:12px;box-shadow:0 4px 20px rgba(0,0,0,.06);overflow:hidden}
.head{background:linear-gradient(135deg,#8e44ad,#6f42c1);color:#fff;font-weight:600;padding:.85rem 1.2rem}
.body{padding:1.2rem}.fg{margin-bottom:.85rem}.fg label{display:block;font-size:.85rem;font-weight:600;margin-bottom:.3rem}
.fc{width:100%;padding:.45rem .65rem;border:1px solid #dee2e6;border-radius:8px;font-size:.9rem}
.btn{display:block;width:100%;padding:.55rem;border-radius:50px;font-weight:500;text-align:center;text-decoration:none;cursor:pointer;border:none;background:linear-gradient(135deg,#8e44ad,#6f42c1);color:#fff}
.btn-out{background:transparent;border:1px solid #adb5bd;color:#495057;margin-top:.5rem}
.main{flex:1;min-width:300px}.stats{display:flex;gap:1rem;margin-bottom:1.5rem;flex-wrap:wrap}
.sc{flex:1;min-width:160px;background:#fff;padding:1.1rem;border-radius:12px;text-align:center;box-shadow:0 4px 20px rgba(0,0,0,.06);border:1px solid #dee2e6}
.sc h4{font-size:1.4rem;margin:.2rem 0;color:#6f42c1}.sc p{color:#6c757d;margin:0;font-size:.85rem}
.card{background:#fff;border:1px solid #dee2e6;border-radius:12px;box-shadow:0 4px 20px rgba(0,0,0,.06);overflow:hidden}
.tbl-wrap{overflow-x:auto;max-height:70vh}table{width:100%;border-collapse:collapse;font-size:.9rem}
th,td{padding:.75rem .9rem;text-align:left;border-bottom:1px solid #dee2e6}th{background:#f1f3f5;position:sticky;top:0}tr:hover{background:#f8f9fa}
.b{display:inline-block;padding:.25rem .6rem;border-radius:6px;font-size:.78rem;font-weight:600;color:#fff;background:#6c757d}
.b-rem{background:#198754}.b-off{background:#0d6efd}.b-hyb{background:#fd7e14}.b-exp{background:#e9ecef;color:#343a40}
.lnk{background:#f3e8ff;color:#6f42c1;padding:.3rem .75rem;border-radius:50px;text-decoration:none;font-size:.8rem;font-weight:500}
.grid{max-width:1350px;margin:0 auto;padding:1.5rem 2rem;display:grid;grid-template-columns:repeat(auto-fit,minmax(450px,1fr));gap:1.5rem}
"""

HTML = """<!doctype html><html lang="ru"><head><meta charset="utf-8"><title>IT Вакансии — Дашборд</title><style>""" + CSS + """</style></head><body>
<div class="nav"><a class="brand" href="/">IT Вакансии Дашборд</a><div class="links">
<a href="/" class="{{ 'act' if page=='main' else '' }}">Поиск и Фильтры</a>
<a href="/charts" class="{{ 'act' if page=='charts' else '' }}">Аналитика рынка</a></div></div>
{% if page == 'main' %}<div class="wrap"><div class="side"><div class="head">Фильтры</div><div class="body"><form method="get">
<div class="fg"><label>Ключевое слово</label><input name="q" class="fc" placeholder="Python, 1С, SEO..." value="{{ f.q }}"></div>
<div class="fg"><label>Город</label><select name="city" class="fc"><option value="">Все города</option>{% for c in opts.cities %}<option {% if f.city==c %}selected{% endif %}>{{ c }}</option>{% endfor %}</select></div>
<div class="fg"><label>Формат работы</label><select name="fmt" class="fc"><option value="">Любой формат</option>{% for x in opts.fmts %}<option {% if f.fmt==x %}selected{% endif %}>{{ x }}</option>{% endfor %}</select></div>
<div class="fg"><label>Опыт работы</label><select name="exp" class="fc"><option value="">Любой опыт</option>{% for x in opts.exps %}<option {% if f.exp==x %}selected{% endif %}>{{ x }}</option>{% endfor %}</select></div>
<div class="fg"><label>Зарплата от (руб./мес)</label><input type="number" name="sal" class="fc" placeholder="Например: 100000" step="5000" value="{{ f.sal }}"></div>
<button class="btn">Применить фильтры</button><a href="/" class="btn btn-out">Сбросить</a></form></div></div>
<div class="main"><div class="stats">
<div class="sc"><h4>{{ st.cnt }}</h4><p>Найдено вакансий</p></div>
<div class="sc"><h4>{{ st.avg }}</h4><p>Средняя ЗП (RUB / мес)</p></div>
<div class="sc"><h4>{{ st.rem }}%</h4><p>Удалёнка</p></div></div>
<div class="card"><div class="head"><span>Список вакансий</span><span>Показано: {{ rows|length }}</span></div><div class="tbl-wrap"><table>
<thead><tr><th>Должность</th><th>Город</th><th>Зарплата</th><th>Опыт</th><th>Формат</th><th>Пост</th></tr></thead><tbody>
{% for v in rows %}<tr><td style="font-weight:600">{{ v['Должность'] }}</td><td>{{ v['Город'] }}</td>
<td style="font-weight:700;color:{{ '#198754' if v['ЗП'] > 0 else '#6c757d' }}">{{ v['ЗП_текст'] }}</td>
<td><span class="b b-exp">{{ v['Опыт'] }}</span></td>
<td><span class="b {{ 'b-rem' if v['Формат']=='Удаленно' else ('b-off' if v['Формат']=='Офис' else ('b-hyb' if v['Формат']=='Гибрид' else '')) }}">{{ v['Формат'] }}</span></td>
<td>{% if v['Ссылка'] %}<a href="{{ v['Ссылка'] }}" target="_blank" class="lnk">Открыть</a>{% else %}—{% endif %}</td></tr>{% endfor %}
</tbody></table></div></div></div></div>
{% else %}<div class="grid"><div class="card" style="padding:1rem">{{ p1|safe }}</div><div class="card" style="padding:1rem">{{ p2|safe }}</div>
<div class="card" style="padding:1rem">{{ p3|safe }}</div><div class="card" style="padding:1rem">{{ p4|safe }}</div></div>{% endif %}</body></html>"""

@app.route('/')
def index():
    d = DF.copy()
    f = {'q': request.args.get('q',''), 'city': request.args.get('city',''), 'fmt': request.args.get('fmt',''), 'exp': request.args.get('exp',''), 'sal': request.args.get('sal','')}
    if f['q']: d = d[d['Должность'].str.contains(f['q'], case=False, na=False)]
    if f['city']: d = d[d['Город'] == f['city']]
    if f['fmt']: d = d[d['Формат'] == f['fmt']]
    if f['exp']: d = d[d['Опыт'] == f['exp']]
    if f['sal']: d = d[d['ЗП'] >= float(f['sal'])]
    vs = d[d['ЗП'] > 0]['ЗП']
    st = {'cnt': f"{len(d)} / {len(DF)}", 'avg': f"{vs.mean():,.0f} руб.".replace(',', ' ') if len(vs) else "—", 'rem': round((d['Формат']=='Удаленно').mean()*100, 1) if len(d) else 0}
    opts = {'cities': sorted(DF['Город'].unique()), 'fmts': sorted(DF['Формат'].unique()), 'exps': sorted(DF['Опыт'].unique())}
    return render_template_string(HTML, page='main', rows=d.to_dict('records'), f=f, opts=opts, st=st)

@app.route('/charts')
def charts():
    p1 = px.bar(DF['Город'].value_counts().reset_index(), x='Город', y='count', title='Вакансии по городам', color_discrete_sequence=['#6f42c1']).update_layout(template='plotly_white').to_html(full_html=False, include_plotlyjs='cdn')
    p2 = px.pie(DF['Формат'].value_counts().reset_index(), names='Формат', values='count', title='Формат работы').update_layout(template='plotly_white').to_html(full_html=False, include_plotlyjs=False)
    ds = DF[DF['ЗП'] > 0]
    p3 = px.bar(ds.groupby('Опыт')['ЗП'].mean().reset_index(), x='Опыт', y='ЗП', title='Средняя ЗП по опыту (RUB / мес)', color_discrete_sequence=['#8e44ad']).update_layout(template='plotly_white').to_html(full_html=False, include_plotlyjs=False) if len(ds) else ''
    p4 = px.histogram(ds, x='ЗП', nbins=15, title='Распределение зарплат (RUB / мес)', color_discrete_sequence=['#198754']).update_layout(template='plotly_white').to_html(full_html=False, include_plotlyjs=False) if len(ds) else ''
    return render_template_string(HTML, page='charts', p1=p1, p2=p2, p3=p3, p4=p4)

if __name__ == '__main__':
    print('Дашборд запущен: http://127.0.0.1:8007')
    app.run(host='127.0.0.1', port=8007, debug=False)
