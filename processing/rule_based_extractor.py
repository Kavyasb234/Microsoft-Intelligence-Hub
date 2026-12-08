import re

PRODUCTS = [
    ("Microsoft 365", "Productivity", r"Microsoft\s+365"),
    ("Azure", "Cloud", r"\bAzure\b"), ("Windows", "Operating system", r"\bWindows\b"),
    ("Microsoft Copilot", "AI", r"\b(?:Microsoft\s+)?Copilot\b"),
    ("GitHub", "Developer platform", r"\bGitHub\b"), ("LinkedIn", "Professional network", r"\bLinkedIn\b"),
    ("Dynamics 365", "Business applications", r"Dynamics\s+365"), ("Xbox", "Gaming", r"\bXbox\b"),
    ("Surface", "Devices", r"\bSurface\b"), ("Microsoft Security", "Security", r"Microsoft\s+Security"),
    ("Visual Studio", "Developer tools", r"Visual\s+Studio"),
]

def extract(text: str, source_url: str):
    out = []
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    for name, category, pattern in PRODUCTS:
        match_line = next((line for line in lines if re.search(pattern, line, re.I) and len(line) >= 18), None)
        if match_line:
            snippet = match_line[:600]
            out.append({"name": name, "category": category, "description": snippet, "source_url": source_url, "evidence": snippet, "verification_status": "requires_verification", "extraction_method": "rule_based"})
    return out
