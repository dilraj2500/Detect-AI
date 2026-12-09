from datetime import datetime, timedelta
from sqlalchemy import select
from .models import Employee,Project,RawActivity,ConnectedSource
from .agents.workflow import build_workflow

DEMO_EMPLOYEES=[("Rahul Sharma","rahul@acme.demo","Backend Engineer"),("Priya Iyer","priya@acme.demo","Product Manager"),("Arjun Mehta","arjun@acme.demo","Frontend Engineer"),("Sara Khan","sara@acme.demo","QA Engineer"),("Neha Gupta","neha@acme.demo","Data Analyst")]
DEMO_PROJECTS=[("Payment Platform","Checkout reliability and API modernization","ACTIVE"),("Atlas Mobile","Customer mobile application","ACTIVE"),("Insight Hub","Analytics reporting workspace","ACTIVE")]
TEMPLATES=[
 ("gmail","Completed {project} API validation and shared the results with the team."),("github","commit: fixed {project} error handling and added tests"),("github","Merged pull request for {project} dashboard improvements"),("gmail","Started work on {project} integration flow."),("document","Weekly report: working on {project} requirements and review."),("gmail","Blocked waiting for API credentials for {project}."),("gmail","Pending product approval before deploying {project}."),("gmail","Reviewed {project} PR and left feedback."),("github","commit: refactor {project} component tests"),("gmail","The {project} task is complete."),]
def seed_demo(session, force=False):
    if session.scalar(select(Employee.id).limit(1)) and not force:return False
    employees=[];projects=[]
    for n,e,r in DEMO_EMPLOYEES:
        obj=Employee(name=n,email=e,role=r);session.add(obj);employees.append(obj)
    for n,d,s in DEMO_PROJECTS:
        obj=Project(name=n,description=d,status=s);session.add(obj);projects.append(obj)
    session.flush()
    for i,e in enumerate(employees): e.projects.extend([projects[i%3],projects[(i+1)%3]])
    for typ in ["gmail","github","document"]:session.add(ConnectedSource(employee_id=None,source_type=typ,connection_status="DEMO"))
    now=datetime.utcnow()
    for i in range(54):
        emp=employees[i%5]; p=projects[i%3]; source,template=TEMPLATES[i%len(TEMPLATES)]
        extra=" Contradiction: deployment is blocked by a failing review." if i in (17,37) else ""
        session.add(RawActivity(employee_id=emp.id,source_type=source,source_id=f"demo-{i}",source_url=f"demo://{source}/{i}",content_reference=template.format(project=p.name)+extra,timestamp=now-timedelta(days=i//3,hours=i%10)))
    session.commit(); ids=list(session.scalars(select(RawActivity.id)).all());build_workflow(session).invoke({"raw_ids":ids,"review":[]});return True
