from __future__ import annotations
from datetime import datetime
import base64
def parse_message(message:dict)->dict:
    headers={h["name"].lower():h["value"] for h in message.get("payload",{}).get("headers",[])}
    def body(part):
        data=part.get("body",{}).get("data","")
        if data:
            try:return base64.urlsafe_b64decode(data+"==").decode("utf-8","replace")
            except Exception:return ""
        return "".join(body(x) for x in part.get("parts",[]))
    return {"source_id":message["id"],"thread_id":message.get("threadId",""),"sender":headers.get("from",""),"subject":headers.get("subject",""),"timestamp":headers.get("date",""),"body":body(message.get("payload",{})),"url":f"https://mail.google.com/mail/u/0/#all/{message['id']}"}
def gmail_service(credentials_file:str, token_file:str, interactive:bool=True):
    """Create a Gmail read-only client; scheduled syncs never start OAuth themselves."""
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request
    import os
    scopes=["https://www.googleapis.com/auth/gmail.readonly"]; creds=None
    if os.path.exists(token_file):creds=Credentials.from_authorized_user_file(token_file,scopes)
    if creds and creds.expired and creds.refresh_token:creds.refresh(Request())
    if not creds or not creds.valid:
        if not interactive:
            raise RuntimeError("Gmail needs a valid existing read-only OAuth token before auto-sync can run.")
        flow=InstalledAppFlow.from_client_secrets_file(credentials_file,scopes);creds=flow.run_local_server(port=0)
        with open(token_file,"w") as f:f.write(creds.to_json())
    from googleapiclient.discovery import build
    return build("gmail","v1",credentials=creds)

def fetch_messages(service, start_date:str, end_date:str, sender:str="", subject:str=""):
    """Read only manager-selected Gmail scope; returns canonical records without mutation."""
    terms=[f"after:{start_date}",f"before:{end_date}"]
    if sender: terms.append(f"from:{sender}")
    if subject: terms.append(f"subject:{subject}")
    response=service.users().messages().list(userId="me",q=" ".join(terms)).execute()
    records=[]
    for item in response.get("messages",[]):
        records.append(parse_message(service.users().messages().get(userId="me",id=item["id"],format="full").execute()))
    return records
