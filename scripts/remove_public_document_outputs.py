"""Remove superseded public document logs/artifacts after retaining a private chat copy."""
import json,os,urllib.request,urllib.error
BASE='https://api.github.com/repos/pranava0x0/sciencesleuth'
RUNS=[50885854459,51117224069,51117448313,51117852537,51118091670,51118547165,51119075626]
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
        if item['name'] in ('dc-document-first','hardware-lead-sources'):
            request('/actions/artifacts/%s'%item['id'],'DELETE')
            print('Removed superseded public source artifact',item['id'])
    request('/actions/runs/%s/logs'%run,'DELETE')
    print('Removed superseded raw-document log',run)
