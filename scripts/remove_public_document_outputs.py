"""Remove superseded public document logs/artifacts after retaining a private chat copy."""
import json,os,urllib.request,urllib.error
BASE='https://api.github.com/repos/pranava0x0/sciencesleuth'
RUNS=[50883634063,50854169554,50853342039,50852880163,50852411784,50859657859,50859284985,50858854543,50870292060,50869458189,51096276488,50885854459,50884749346,50883633996,50883040466,51106396518,51105779571,51116718048,51095600823,50884749337,50883940941,50883040259,50882160184,50881915575,51117224069,51117448313,51117852537,51118091670,51118547165,51119075626]
def request(path,method='GET'):
    req=urllib.request.Request(BASE+path,method=method,headers={'Authorization':'Bearer '+os.environ['GH_TOKEN'],'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28'})
    try:
        with urllib.request.urlopen(req,timeout=60) as response:
            raw=response.read()
    except urllib.error.HTTPError as error:
        if method=='DELETE' and error.code in (404,410):return None
        raise
    return json.loads(raw) if raw else None
for run in RUNS:
    artifacts=request('/actions/runs/%s/artifacts'%run)['artifacts']
    for item in artifacts:
        if item['name'] in ('dc-document-first','hardware-lead-sources','school-contract-originals-and-text','spending-followup-results-and-sources','delivery-record-source-captures','additional-dc-sources','tic120977099-deep') or item['name'].startswith('novel-search-'):
            request('/actions/artifacts/%s'%item['id'],'DELETE')
            print('Removed superseded public source artifact',item['id'])
    request('/actions/runs/%s/logs'%run,'DELETE')
    print('Removed superseded raw-document log',run)

