"""Fetch only public news link metadata. No full articles, images or personal data."""
import datetime as dt
import email.utils
import html
import json
import pathlib
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

OUT = pathlib.Path("news/feed.json")
UTC = dt.timezone.utc
QUERIES = {
    "legal": '("court ruling" OR "supreme court" OR "legal reform") sourcelang:english sourcecountry:US',
    "usa": '("public policy" OR "US economy" OR "education policy" OR "weather forecast") sourcelang:english sourcecountry:US',
    "world": '("global economy" OR "international summit" OR "climate policy" OR "science discovery") sourcelang:english',
    "visa": '("US visa" OR "immigration policy" OR USCIS) sourcelang:english',
    "markets": '("stock market" OR bitcoin OR cryptocurrency) sourcelang:english',
    "regulation": '("financial regulation" OR "securities regulation" OR "crypto regulation" OR CFTC) sourcelang:english',
    "trending": '("technology trends" OR "science discovery" OR "social media trends" OR "viral trend") sourcelang:english',
    "sports": '("sports news" OR NBA OR NFL OR "film festival" OR "music awards") sourcelang:english',
}
ALLOWED = {
    "reuters.com","apnews.com","bbc.com","bbc.co.uk","npr.org","pbs.org","abcnews.go.com",
    "cbsnews.com","nbcnews.com","usatoday.com","theguardian.com","aljazeera.com",
    "news.un.org","espn.com","mlb.com","nba.com","nfl.com","nhl.com",
    "variety.com","hollywoodreporter.com","billboard.com","cnbc.com",
    "sec.gov","federalreserve.gov","justice.gov","uscis.gov","cftc.gov","uscourts.gov"
}
OFFICIAL = [
    ("legal", "U.S. Department of Justice — Antitrust", "https://www.justice.gov/news/rss?field_component=376&require_all=0&search_api_language=en&show_public_archived=0&type%5B1%5D=press_release"),
    ("markets", "Federal Reserve", "https://www.federalreserve.gov/feeds/press_all.xml"),
    ("regulation", "U.S. Securities and Exchange Commission", "https://www.sec.gov/news/pressreleases.rss"),
]
EXCLUDED = re.compile(r"\b(shoot(?:ing|er|ings)?|gun(?:s|man|fire)?|weapon(?:s)?|ammunition|massacre|terror(?:ist|ism)?|bomb(?:ing|s)?|attack(?:s|er|ers|ed)?|kill(?:ed|ing|s|er)?|dead|death(?:s)?|casualt(?:y|ies)|injur(?:ed|ies)|murder(?:ed|er)?|suicide|self.harm|rape|porn(?:ography)?|gambling|betting)\b",re.I)

def fetch(url):
    req=urllib.request.Request(url,headers={"User-Agent":"AmericanLegalVoice News links (americanlegalvoice@gmail.com)","Accept":"application/json, application/rss+xml, application/xml, text/xml"})
    with urllib.request.urlopen(req,timeout=18) as response:
        body=response.read(3_000_001)
    if len(body)>3_000_000: raise ValueError("response too large")
    return body

def iso(s):
    for f in (lambda:dt.datetime.fromisoformat(s.replace("Z","+00:00")),lambda:email.utils.parsedate_to_datetime(s),lambda:dt.datetime.strptime(s,"%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)):
        try:
            d=f()
            if d.tzinfo is None:d=d.replace(tzinfo=UTC)
            return d.astimezone(UTC).isoformat()
        except (TypeError,ValueError,AttributeError,OverflowError):pass
    return None

def valid_title(title):
    title=html.unescape(re.sub(r"<[^>]*>"," ",str(title or "")))
    title=" ".join(title.split())
    if not title or EXCLUDED.search(title):return ""
    words=title.split()
    return " ".join(words[:20])+("…" if len(words)>20 else "")

def item(category,title,url,source,stamp,kind):
    title=valid_title(title)
    try:
        p=urllib.parse.urlsplit(url)
        if p.scheme not in ("https","http") or not p.hostname or p.username or p.password:return None
        host=p.hostname.lower()
        if not any(host==d or host.endswith("."+d) for d in ALLOWED):return None
        stamp=iso(stamp)
        if not title or not stamp:return None
        age=dt.datetime.now(UTC)-dt.datetime.fromisoformat(stamp)
        if age>dt.timedelta(days=14) or age<dt.timedelta(hours=-3):return None
        return {"category":category,"title":title,"url":url,"source":source or host,"timestamp":stamp,"date_kind":kind}
    except (TypeError,ValueError):return None

def from_gdelt(category,query):
    params={"query":query,"mode":"ArtList","format":"json","maxrecords":100,"timespan":"3d","sort":"DateDesc"}
    data=json.loads(fetch("https://api.gdeltproject.org/api/v2/doc/doc?"+urllib.parse.urlencode(params)))
    articles=data.get("articles")
    if not isinstance(articles,list):raise ValueError("missing articles")
    return [a for row in articles if (a:=item(category,row.get("title"),row.get("url"),row.get("domain"),row.get("seendate"),"indexed"))][:15]

def from_rss(category,source,url):
    root=ET.fromstring(fetch(url))
    rows=[]
    for entry in root.findall(".//item")+root.findall(".//{http://www.w3.org/2005/Atom}entry"):
        def text(*names):
            for n in names:
                v=entry.find(n)
                if v is not None:return v.text or v.get("href") or ""
            return ""
        a=item(category,text("title","{http://www.w3.org/2005/Atom}title"),text("link","{http://www.w3.org/2005/Atom}link"),source,text("pubDate","{http://www.w3.org/2005/Atom}published","{http://www.w3.org/2005/Atom}updated"),"published")
        if a:rows.append(a)
    return rows[:15]

def main():
    try:old=json.loads(OUT.read_text())
    except (OSError,ValueError):old={"items":[]}
    previous=old.get("items",[])
    new=[]; failures=[]; successes=0
    for cat,q in QUERIES.items():
        try:new.extend(from_gdelt(cat,q));successes+=1
        except Exception as exc:failures.append(cat);print("Source unavailable:",cat,type(exc).__name__)
        time.sleep(6)
    for cat,label,url in OFFICIAL:
        try:new.extend(from_rss(cat,label,url));successes+=1
        except Exception as exc:failures.append(label);print("Source unavailable:",label,type(exc).__name__)
        time.sleep(2)
    if not successes:raise SystemExit("No sources responded; preserving previous feed.")
    merged={}
    for a in previous+new:
        cleaned=item(a.get("category"),a.get("title"),a.get("url"),a.get("source"),a.get("timestamp"),a.get("date_kind"))
        if not cleaned or cleaned["category"] not in QUERIES:continue
        key=cleaned["category"],cleaned["url"].split("#")[0]
        if key not in merged or cleaned["timestamp"]>=merged[key]["timestamp"]:merged[key]=cleaned
    results=[];counts={}
    for a in sorted(merged.values(),key=lambda v:v["timestamp"],reverse=True):
        cat=a["category"]
        if counts.get(cat,0)>=18:continue
        counts[cat]=counts.get(cat,0)+1
        results.append(a)
    OUT.write_text(json.dumps({"updated_at":dt.datetime.now(UTC).isoformat(),"partial":bool(failures),"items":results},ensure_ascii=False,indent=2)+"\n")
    print("PUBLIC HEADLINES",len(results),"SOURCE SUCCESSES",successes,"UNAVAILABLE",len(failures))
if __name__=="__main__":main()
