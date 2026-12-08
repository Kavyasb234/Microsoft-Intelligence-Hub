import json
import re
from config.settings import AI_PROVIDER, OPENAI_API_KEY, OPENAI_MODEL
from processing.rule_based_extractor import extract as rule_extract

def _normalise(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip().casefold()

def _validate_products(rows, page):
    text=_normalise(page.get("text", "")); validated=[]
    if not isinstance(rows, list): return validated
    for item in rows:
        if not isinstance(item, dict): continue
        name=item.get("name"); category=item.get("category"); evidence=item.get("evidence")
        if not all(isinstance(v,str) and v.strip() for v in (name,category,evidence)): continue
        clean_evidence=re.sub(r"\s+", " ", evidence).strip()
        folded_evidence=_normalise(clean_evidence)
        short_name=name.strip().casefold().removeprefix("microsoft ")
        if folded_evidence not in text or short_name not in folded_evidence: continue
        validated.append({"name":name.strip(),"category":category.strip(),"description":item.get("description") if isinstance(item.get("description"),str) else None,"evidence":clean_evidence,"source_url":page.get("url"),"verification_status":"requires_verification","extraction_method":"openai"})
    return validated

def extract_page(page: dict):
    if AI_PROVIDER == "openai" and OPENAI_API_KEY:
        try:
            from openai import OpenAI
            client = OpenAI(api_key=OPENAI_API_KEY, timeout=30)
            response = client.chat.completions.create(model=OPENAI_MODEL, temperature=0, response_format={"type":"json_object"}, messages=[
                {"role":"system","content":"Extract only evidence-supported Microsoft products/services from the supplied page. Return JSON object {products:[{name,category,description,evidence}]}. Never infer unsupported facts."},
                {"role":"user","content":json.dumps({"url":page.get("url"),"text":page.get("text","")[:18000]})},
            ])
            data = json.loads(response.choices[0].message.content or "{}")
            return _validate_products(data.get("products", []), page)
        except Exception:
            pass
    return rule_extract(page.get("text", ""), page.get("url", ""))

def extract_leadership_page(page: dict):
    """Find executive roles only when both the source evidence and official profile URL are present."""
    links=page.get("executive_links", [])
    text=page.get("text", "")
    if AI_PROVIDER == "openai" and OPENAI_API_KEY and links:
        try:
            from openai import OpenAI
            client=OpenAI(api_key=OPENAI_API_KEY,timeout=30)
            response=client.chat.completions.create(model=OPENAI_MODEL,temperature=0,response_format={"type":"json_object"},messages=[
                {"role":"system","content":"Extract executives from the supplied Microsoft leadership text only. Return JSON {people:[{name,designation,profile_url,evidence,background}]}. profile_url must exactly match one supplied official profile link. Include a verbatim evidence excerpt from the supplied text that includes the name and designation. Do not infer missing roles or biography details."},
                {"role":"user","content":json.dumps({"url":page.get("url"),"text":text[:18000],"official_profile_links":links})},
            ])
            data=json.loads(response.choices[0].message.content or "{}")
            people=[]
            for item in data.get("people",[]) if isinstance(data,dict) else []:
                if not isinstance(item,dict): continue
                name=item.get("name"); role=item.get("designation"); evidence=item.get("evidence"); profile=item.get("profile_url")
                if not all(isinstance(v,str) and v.strip() for v in (name,role,evidence,profile)): continue
                if _normalise(evidence) not in _normalise(text) or _normalise(name) not in _normalise(evidence) or _normalise(role) not in _normalise(evidence): continue
                if not any(link.get("url")==profile and link.get("name","").casefold()==name.casefold() for link in links): continue
                background=item.get("background") if isinstance(item.get("background"),str) else None
                if background and _normalise(background) not in _normalise(text):
                    background=None
                people.append({"name":name.strip(),"designation":role.strip(),"source_url":page.get("url"),"profile_url":profile,"evidence":re.sub(r"\s+"," ",evidence).strip(),"background":background,"extraction_method":"openai"})
            return people
        except Exception:
            pass
    # Transparent fallback: identify a role phrase adjacent to a linked executive name.
    role_re=re.compile(r"(?:Chairman and Chief Executive Officer|Chief Executive Officer|Chief Technology Officer|Chief Financial Officer|Chief Operating Officer|Chief People Officer|Chief Marketing Officer|Vice Chair and President|CEO, Microsoft Commercial Business|Executive Vice President[^\n]{0,100})",re.I)
    people=[]
    for index,link in enumerate(links):
        name=(link.get("name") or "").strip(); profile=link.get("url")
        if not name or not profile: continue
        match=re.search(re.escape(name),text,re.I)
        if not match: continue
        next_positions=[]
        for later in links[index+1:]:
            later_name=(later.get("name") or "").strip()
            later_match=re.search(re.escape(later_name),text[match.end():],re.I) if later_name else None
            if later_match: next_positions.append(match.end()+later_match.start())
        end=min(next_positions) if next_positions else min(len(text),match.start()+360)
        window=text[match.start():end]
        role=role_re.search(window)
        if not role: role=role_re.search(link.get("context", ""))
        if not role: continue
        designation=role.group(0).strip()
        evidence=window[:role.end()].strip()
        if not evidence or _normalise(evidence) not in _normalise(text): continue
        people.append({"name":name,"designation":designation,"source_url":page.get("url"),"profile_url":profile,"evidence":evidence,"extraction_method":"rule_based"})
    return people
