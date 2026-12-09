from __future__ import annotations
def github_records(token:str|None, repo_name:str, since=None):
    from github import Github
    # A public repository can be inspected without credentials; private repositories still require a token.
    repo=Github(token or None).get_repo(repo_name);rows=[]
    commit_args={"since":since} if since else {}
    for c in repo.get_commits(**commit_args):rows.append({"source_id":c.sha,"url":c.html_url,"text":f"commit: {c.commit.message}","author":getattr(c.author,"login",c.commit.author.name),"timestamp":c.commit.author.date})
    for pr in repo.get_pulls(state="all"):
        rows.append({"source_id":f"pr-{pr.number}","url":pr.html_url,"text":f"Pull request {pr.title}. {pr.body or ''}. {'merged' if pr.merged_at else pr.state}","author":pr.user.login,"timestamp":pr.updated_at})
    return rows
