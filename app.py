"""Microsoft Intelligence Hub: compact source-led Streamlit dashboard."""
from datetime import datetime
import json

import pandas as pd
import plotly.express as px
import streamlit as st

from database.connection import init_db
from database.operations import fetch_all, seed_curated
from scraper.pipeline import run_pipeline
from services.export_service import export_datasets


st.set_page_config(page_title="Microsoft Intelligence Hub", page_icon="M", layout="wide", initial_sidebar_state="expanded")
init_db()
seed_curated()

st.markdown("""<style>
:root{--ink:#182433;--muted:#627184;--line:#dce2e8;--paper:#f4f6f8;--blue:#0866b2;--navy:#172838}
html,body,[class*="css"]{font-family:'Segoe UI',Arial,sans-serif;color:var(--ink)}
.stApp{background:var(--paper)}
[data-testid="stSidebar"]{background:var(--navy);border-right:1px solid #293b4d}
[data-testid="stSidebar"] *{color:#edf2f6}
[data-testid="stSidebar"] [data-testid="stRadio"] label{padding:.34rem .45rem;border-radius:5px}
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover{background:#24394d}
[data-testid="stSidebar"] [aria-checked="true"]{background:#2a435b;border-radius:5px}
.block-container{max-width:1320px;padding-top:2.5rem;padding-bottom:2.5rem}
.page-heading{padding:.3rem 0 1.05rem;border-bottom:1px solid var(--line);margin-bottom:1.2rem}
.page-kicker{font-size:.72rem;letter-spacing:.11em;text-transform:uppercase;font-weight:700;color:var(--blue);margin-bottom:.25rem}
.page-heading h1{font-family:'Segoe UI',Arial,sans-serif;font-size:1.9rem;line-height:1.2;font-weight:650;color:var(--ink);margin:.05rem 0 .35rem}
.page-heading p{color:var(--muted);font-size:.98rem;margin:0;max-width:850px}
.section-title{font-family:'Segoe UI',Arial,sans-serif;font-weight:650;font-size:1.2rem;margin:.3rem 0 .2rem;color:var(--ink)}
.section-note{color:var(--muted);font-size:.88rem;margin:0 0 .75rem}
[data-testid="stMetric"]{background:#fff;border:1px solid var(--line);border-radius:5px;padding:.8rem 1rem}
[data-testid="stMetricLabel"]{color:var(--muted)}
[data-testid="stMetricValue"]{color:var(--ink);font-weight:650}
[data-testid="stButton"] button,[data-testid="stDownloadButton"] button{border-radius:4px;font-weight:600}
[data-testid="stBaseButton-primary"]{background:var(--blue);border-color:var(--blue)}
[data-testid="stDataFrame"]{border:1px solid var(--line);border-radius:4px}
[data-testid="stPlotlyChart"]{background:#fff;border:1px solid var(--line);border-radius:4px;padding:.35rem}
hr{border-color:var(--line)}
@media(max-width:760px){.block-container{padding-top:.7rem}.page-heading h1{font-size:1.55rem}}
</style>""", unsafe_allow_html=True)

PAGES=["Overview","Leadership","Products and services","Company network","Sources and exports"]
with st.sidebar:
    st.markdown("## Microsoft")
    st.caption("Company intelligence research")
    st.divider()
    page=st.radio("Sections",PAGES,label_visibility="collapsed")
    st.divider()
    st.caption("Independent assessment project. Not affiliated with Microsoft.")


def rows(query):
    return fetch_all(query)


company_rows=rows("""SELECT c.*,s.url AS source_url,fs.url AS founders_source_url,es.url AS employee_source_url
FROM company c LEFT JOIN sources s ON c.source_id=s.id
LEFT JOIN sources fs ON c.founders_source_id=fs.id
LEFT JOIN sources es ON c.employee_count_source_id=es.id LIMIT 1""")
company=company_rows[0] if company_rows else {}
products=rows("SELECT p.*,s.url AS source_url,s.title AS source_title FROM products p LEFT JOIN sources s ON s.id=p.source_id ORDER BY p.name")
people=rows("SELECT p.*,s.url AS source_url,ps.url AS profile_source_url FROM people p LEFT JOIN sources s ON s.id=p.source_id LEFT JOIN sources ps ON ps.id=p.profile_source_id ORDER BY p.name")
financials=rows("SELECT f.*,s.url AS source_url FROM financials f LEFT JOIN sources s ON s.id=f.source_id ORDER BY f.period DESC")
sources=rows("SELECT * FROM sources ORDER BY collected_at DESC")
runs=rows("SELECT * FROM collection_runs ORDER BY started_at DESC")
news=rows("SELECT n.title,n.url,n.published_at,n.verification_status,s.title AS source_title FROM news n LEFT JOIN sources s ON s.id=n.source_id ORDER BY COALESCE(n.published_at,'') DESC,n.id DESC")
locations=rows("SELECT l.*,s.url AS source_url FROM company_locations l LEFT JOIN sources s ON s.id=l.source_id ORDER BY l.country,l.name")
socials=rows("SELECT cs.*,s.url AS source_url FROM company_socials cs LEFT JOIN sources s ON s.id=cs.source_id ORDER BY cs.platform")
relationships=rows("SELECT r.*,s.url AS source_url FROM relationships r LEFT JOIN sources s ON s.id=r.source_id ORDER BY r.relationship_type,r.entity")
industries=rows("SELECT i.*,s.url AS source_url FROM industries i LEFT JOIN sources s ON s.id=i.source_id ORDER BY i.name")
technologies=rows("SELECT t.*,s.url AS source_url FROM technologies t LEFT JOIN sources s ON s.id=t.source_id ORDER BY t.category,t.name")


def heading(kicker,title,description):
    st.markdown(f'<div class="page-heading"><div class="page-kicker">{kicker}</div><h1>{title}</h1><p>{description}</p></div>',unsafe_allow_html=True)


def section(title,note=None):
    st.markdown(f'<div class="section-title">{title}</div>',unsafe_allow_html=True)
    if note: st.markdown(f'<div class="section-note">{note}</div>',unsafe_allow_html=True)


def source_link(url,label="Open source"):
    return f"[{label} ↗]({url})" if url else "Source link unavailable"


def fmt_day(value):
    if not value: return "Not recorded"
    try: return datetime.fromisoformat(value.replace("Z","+00:00")).strftime("%d %b %Y")
    except (TypeError,ValueError): return str(value)


status_col,refresh_col=st.columns([4,1])
last_run=runs[0] if runs else None
if last_run:
    run_desc=f"Last collection attempt: {fmt_day(last_run.get('finished_at'))} · {last_run.get('pages_success',0)}/{last_run.get('pages_total',0)} sources succeeded"
else:
    run_desc="Collection has not been run from this workspace yet."
status_col.caption(run_desc)
if refresh_col.button("Refresh public sources",type="primary",width="stretch",key="refresh_sources"):
    with st.spinner("Collecting public pages, checking evidence, and updating exports…"):
        try:
            outcome=run_pipeline(collect=True)
            st.session_state["pipeline_notice"]=("success" if outcome["status"]=="completed" else "warning",outcome)
        except Exception as exc:
            st.session_state["pipeline_notice"]=("error",f"Pipeline stopped: {type(exc).__name__}: {exc}")
    st.rerun()
notice=st.session_state.pop("pipeline_notice",None)
if notice:
    kind,payload=notice
    if kind=="error": st.error(payload)
    else:
        message=(f"Collection {payload['status']}: {payload['pages_success']}/{payload['pages_total']} sources succeeded; "
                 f"{payload['products_processed']} product evidence records processed; exports refreshed.")
        (st.success if kind=="success" else st.warning)(message)


if page=="Overview":
    heading("MICROSOFT CORPORATION","Company overview","A concise view of Microsoft’s business, leadership, and reported results, with links to public sources.")
    revenue=next((r for r in financials if r.get("metric")=="Revenue"),None)
    employees=company.get("employee_count")
    m1,m2,m3=st.columns(3)
    m1.metric("Founded",company.get("founded") or "Not available")
    m1.caption("Albuquerque, New Mexico" if company.get("founded") else "No sourced founding year")
    m2.metric("Employees",f"{employees:,}" if employees else "Not available")
    m2.caption(company.get("employee_count_period") or "Latest sourced figure")
    m3.metric("Annual revenue",f"${revenue['value']/1000:,.1f}B" if revenue else "Not available")
    m3.caption(revenue.get("period") if revenue else "No sourced annual figure")

    st.write("")
    left,right=st.columns([1.2,1])
    with left:
        section("Company at a glance")
        st.write(company.get("overview") or "A sourced company overview is not available in the current dataset.")
        st.markdown(f"**Headquarters:** {company.get('headquarters') or 'Not available'}")
        st.markdown(f"**Industry:** {company.get('industry') or 'Not classified'}")
        st.markdown(f"**Founders:** {company.get('founders') or 'Not available'}")
        st.markdown(f"**Website:** {source_link(company.get('website'),'Microsoft official website')}")
        if socials:
            st.markdown("**Social:** " + " · ".join(f"[{s['platform']} ↗]({s['url']})" for s in socials))
        st.caption("Company facts are linked to Microsoft pages. The employee figure is for the period shown above.")
        st.markdown(source_link(company.get("source_url"),"Company source")+"  ·  "+source_link(company.get("founders_source_url"),"Founding history"))
    with right:
        section("Reported financial results", "USD millions, Microsoft fiscal year")
        core=[r for r in financials if r.get("metric") in {"Revenue","Operating income","Net income"}]
        if core:
            chart=pd.DataFrame(core).copy(); chart["USD billions"]=chart["value"]/1000
            fig=px.bar(chart,x="metric",y="USD billions",color="metric",title=core[0].get("period","Reported results"),color_discrete_sequence=["#0866b2","#3d7da8","#91a9ba"])
            fig.update_layout(showlegend=False,margin={"l":10,"r":10,"t":48,"b":15},height=330,yaxis_title="USD billions",xaxis_title="")
            st.plotly_chart(fig,width="stretch",config={"displayModeBar":False})
            st.caption(source_link(core[0].get("source_url"),"Microsoft annual report"))
        else: st.info("No sourced annual results are available.")

    st.write("")
    lower_left,lower_right=st.columns([1,1])
    with lower_left:
        section("Leadership represented",f"{len(people)} source-linked executive records")
        if people:
            small=pd.DataFrame(people)[["name","designation"]]
            st.dataframe(small,hide_index=True,width="stretch")
            st.caption("The reviewed directory lists CEO, CFO, and other executive roles. Kevin Scott’s CTO role is linked to his official biography. No COO is listed in the reviewed directory.")
        else: st.info("No source-linked leadership records are stored.")
    with lower_right:
        section("Selected public announcements","Story links collected from Microsoft’s news index; full article text is not stored.")
        if news:
            for item in news[:5]:
                st.markdown(f"[{item['title']}]({item['url']})")
                st.caption(item.get("published_at") or item.get("source_title") or "Publication date not shown")
        else: st.info("No announcement links are stored.")

elif page=="Leadership":
    heading("PEOPLE","Leadership","Search executive names and filter by role. Profile links open Microsoft biographies.")
    if people:
        search_col,role_col=st.columns([2,1])
        query=search_col.text_input("Search leaders",placeholder="Name, designation, or background")
        designations=sorted({p.get("designation") for p in people if p.get("designation")})
        role=role_col.selectbox("Designation",["All roles"]+designations)
        filtered=pd.DataFrame(people)
        if role!="All roles": filtered=filtered[filtered.designation==role]
        if query:
            filtered=filtered[filtered.apply(lambda r:query.casefold() in " ".join(str(v) for v in [r.get("name"),r.get("designation"),r.get("background")]).casefold(),axis=1)]
        chart=px.bar(pd.DataFrame(people).groupby("designation",as_index=False).size(),x="size",y="designation",orientation="h",labels={"size":"People","designation":"Designation"},color_discrete_sequence=["#0866b2"])
        chart.update_layout(showlegend=False,height=max(280,30*len(designations)+80),margin={"l":8,"r":12,"t":20,"b":10},xaxis_title="People",yaxis_title="")
        st.plotly_chart(chart,width="stretch",config={"displayModeBar":False})
        if filtered.empty: st.info("No leaders match this search.")
        for start in range(0,len(filtered),2):
            cards=st.columns(2)
            for col,(_,person) in zip(cards,filtered.iloc[start:start+2].iterrows()):
                with col:
                    with st.container(border=True):
                        st.subheader(person["name"])
                        st.caption(person["designation"])
                        if person.get("background"): st.write(person["background"])
                        st.markdown(source_link(person.get("profile_url"),"Official Microsoft biography"))
                        if person.get("verification_status")!="verified_official": st.warning("Needs source review; not presented as verified.")
                        with st.expander("Evidence and record source"):
                            st.write(person.get("evidence") or "No evidence excerpt stored.")
                            st.markdown(source_link(person.get("source_url"),"Leadership source"))
    else: st.info("No leadership records are available.")

elif page=="Products and services":
    heading("BUSINESS","Products and services","Browse source mentions captured from public Microsoft pages. The list is not an exhaustive catalog; candidate mentions may need review.")
    if products:
        df=pd.DataFrame(products)
        a,b=st.columns([2,1]); query=a.text_input("Search offerings",placeholder="Product or service"); categories=sorted(df.category.dropna().unique())
        category=b.selectbox("Category",["All categories"]+categories)
        if query: df=df[df.name.str.contains(query,case=False,na=False,regex=False)|df.description.fillna("").str.contains(query,case=False,na=False,regex=False)]
        if category!="All categories": df=df[df.category==category]
        if df.empty: st.info("No product mentions match the selected filters.")
        else:
            st.dataframe(df[["name","category","description","verification_status","source_url"]],hide_index=True,width="stretch",column_config={"source_url":st.column_config.LinkColumn("Source"),"description":st.column_config.TextColumn("Source mention",width="large")})
            if df.category.nunique()>1:
                section("Mentions by category")
                chart=px.bar(df.groupby("category",as_index=False).size().sort_values("size"),x="size",y="category",orientation="h",labels={"size":"Evidence records","category":"Category"},color_discrete_sequence=["#0866b2"])
                chart.update_layout(showlegend=False,height=max(230,28*df.category.nunique()+65),margin={"l":8,"r":10,"t":12,"b":8})
                st.plotly_chart(chart,width="stretch",config={"displayModeBar":False})
            with st.expander("Review source excerpts"):
                for _,item in df.head(20).iterrows():
                    st.markdown(f"**{item['name']}** · {item.get('verification_status','status unavailable')}")
                    st.write(item.get("evidence") or "Evidence excerpt not available.")
                    st.markdown(source_link(item.get("source_url")))
    else: st.info("No product or service mentions are stored.")
    if industries:
        st.write(""); section("Industry", "Company classification from the source record.")
        st.dataframe(pd.DataFrame(industries)[["name","description","source_url"]],hide_index=True,width="stretch",column_config={"source_url":st.column_config.LinkColumn("Source")})
    if technologies:
        with st.expander("Documented technology themes"):
            st.dataframe(pd.DataFrame(technologies)[["name","category","verification_status","source_url"]],hide_index=True,width="stretch",column_config={"source_url":st.column_config.LinkColumn("Source")})

elif page=="Company network":
    heading("OPERATIONS","Company network and locations","Source-linked relationship examples and selected public office listings. Neither list is exhaustive.")
    rel_col,loc_col=st.columns([1.1,1])
    with rel_col:
        section("Associated companies and partners")
        if relationships:
            rel=pd.DataFrame(relationships); types=sorted(rel.relationship_type.dropna().unique())
            selected=st.selectbox("Relationship type",["All types"]+types)
            term=st.text_input("Find a company",placeholder="Name")
            shown=rel if selected=="All types" else rel[rel.relationship_type==selected]
            if term: shown=shown[shown.entity.str.contains(term,case=False,na=False,regex=False)]
            st.dataframe(shown[["entity","relationship_type","description","source_url"]],hide_index=True,width="stretch",column_config={"source_url":st.column_config.LinkColumn("Evidence")})
            with st.expander("Review relationship evidence"):
                for _,item in shown.iterrows():
                    st.markdown(f"**{item['entity']}**")
                    st.write(item.get("evidence") or "No excerpt stored.")
                    st.markdown(source_link(item.get("source_url")))
        else: st.info("No sourced company relationships are stored.")
    with loc_col:
        section("Selected office locations")
        if locations:
            loc=pd.DataFrame(locations); countries=sorted(loc.country.dropna().unique())
            selected_country=st.selectbox("Country",["All countries"]+countries)
            shown=loc if selected_country=="All countries" else loc[loc.country==selected_country]
            st.dataframe(shown[["name","country","region","source_url"]],hide_index=True,width="stretch",column_config={"source_url":st.column_config.LinkColumn("Source")})
            if not shown.empty and shown.country.nunique()>1:
                counts=shown.groupby("country",as_index=False).size().sort_values("size")
                chart=px.bar(counts,x="size",y="country",orientation="h",labels={"size":"Listed locations","country":"Country"},color_discrete_sequence=["#0866b2"])
                chart.update_layout(showlegend=False,height=280,margin={"l":8,"r":10,"t":16,"b":8})
                st.plotly_chart(chart,width="stretch",config={"displayModeBar":False})
        else: st.info("No sourced office locations are stored.")

elif page=="Sources and exports":
    heading("PROVENANCE","Sources and downloads","Check what was collected, when a source was last attempted, and which records still need review.")
    verified=sum(r.get("verification_status")=="verified_official" for r in products+people+financials+relationships+locations)
    candidates=sum(r.get("verification_status")=="requires_verification" for r in products+people+financials+relationships+locations)
    a,b,c=st.columns(3); a.metric("Public and reference sources",len(sources)); b.metric("Source-verified records",verified); c.metric("Review-needed records",candidates)
    st.caption("A public source link or matching excerpt does not make every product mention comprehensive. News entries are links to stories rather than collected article text.")
    section("Source register")
    if sources:
        df=pd.DataFrame(sources); col1,col2=st.columns([1,2]); kinds=sorted(df.source_type.dropna().unique())
        kind=col1.selectbox("Source type",["All types"]+kinds); term=col2.text_input("Search sources",placeholder="Page title or URL")
        if kind!="All types": df=df[df.source_type==kind]
        if term: df=df[df.title.fillna("").str.contains(term,case=False,regex=False)|df.url.str.contains(term,case=False,regex=False)]
        st.dataframe(df[["title","url","source_type","collected_at","status","error"]],hide_index=True,width="stretch",column_config={"url":st.column_config.LinkColumn("URL"),"error":st.column_config.TextColumn("Last error",width="large")})
    else: st.info("No sources are registered.")
    section("Collection history")
    if runs: st.dataframe(pd.DataFrame(runs),hide_index=True,width="stretch")
    else: st.caption("No collection runs have been recorded.")
    section("Download datasets")
    st.caption("CSV and JSON files are generated from the current SQLite database.")
    col1,col2,col3=st.columns(3)
    full=json.dumps({"company":company,"leadership":people,"products":products,"financials":financials,"relationships":relationships,"locations":locations,"sources":sources,"news":news},ensure_ascii=False,indent=2)
    col1.download_button("Complete dataset (JSON)",full,"microsoft_intelligence_dataset.json","application/json",width="stretch")
    if people: col2.download_button("Leadership (CSV)",pd.DataFrame(people).to_csv(index=False),"microsoft_leadership.csv","text/csv",width="stretch")
    col3.download_button("Company data (CSV)",pd.DataFrame([company]).to_csv(index=False),"microsoft_company_data.csv","text/csv",width="stretch")
    st.caption("Generated local exports are in `data/exports/`, including the full table-level CSV and JSON set.")

st.divider()
st.caption("Research uses publicly available pages. Confirm source dates and review-needed records before citing findings in an assessment.")
