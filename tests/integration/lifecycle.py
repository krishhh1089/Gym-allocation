"""Execute with pytest on the host after workflow.py against gymslotqa only."""

import subprocess, json, uuid
from pathlib import Path


def execute(service, body):
    program = (
        "from app.main import *\nasync def scenario():\n"
        + "\n".join("    " + line for line in body.strip().splitlines())
        + "\nasyncio.run(scenario())"
    )
    result = subprocess.run(
        [
            "docker",
            "compose",
            "-p",
            "gymslotqa",
            "-f",
            "docker-compose.yml",
            "-f",
            "tests/compose.yml",
            "exec",
            "-T",
            service,
            "python",
            "-",
        ],
        input=program,
        cwd=Path(__file__).resolve().parents[2],
        text=True,
        capture_output=True,
        timeout=90,
    )
    assert result.returncode == 0, result.stderr[-700:]
    return result.stdout.strip()


def test_retention():
    # Only advance the isolated fixture's dates, never the host clock.
    member = json.loads(
        execute(
            "allocation",
            """
async with Session.begin() as d:
    m=(await rows(d,'member',status='ACTIVE'))[-1]
    m.change(since=(now()-timedelta(days=31)).isoformat())
    print(json.dumps(m.view()))
""",
        )
    )
    execute(
        "attendance",
        f"""
m={json.dumps(member)}
async with Session.begin() as d:
    p=Policy(minimum=1).model_dump()
    await add(d,'policy',p)
    stamp=(now()-timedelta(days=5)).isoformat()
    s=await add(d,'session',dict(status='FINAL',start=stamp,slot=m['slot'],policy=dict(p,id='qa')))
    await post(d,s,m,'ABSENT','SYSTEM','system','Fixture')
    await post(d,s,m,'PRESENT','CORRECTION','admin','Correction')
    assert sum(e.data['points'] for e in await rows(d,'ledger',owner=m['owner']) if e.data['scheduled']==stamp)==5
    await post(d,s,m,'ABSENT','CORRECTION','admin','Reviewed')
    assert (await score(m['id'],dict(since=m['since']),d))['low']
""".replace(": null", ": None"),
    )
    execute(
        "allocation",
        f"""
async with Session.begin() as d:
    await evaluate(d)
    m=await get(d,'member','{member["id"]}')
    assert m.data['status']=='UNDER_REVIEW'
    r=(await rows(d,'review',parent=m.id))[0]
    await appeal(r.id,'Appeal',dict(id=m.owner_id),d)
    assert r.data['status']=='APPEALED'
    try: await decide(r.id,False,'Too soon',{{}},d)
    except HTTPException as e: assert e.status_code==409
    else: raise AssertionError('Early revocation')
    r.change(deadline=(now()-timedelta(seconds=1)).isoformat())
    first=(await rows(d,'member',slot=m.data['slot'],status='WAITLISTED'))[0]
    await decide(r.id,False,'Reviewed',{{}},d)
    assert m.data['status']=='REVOKED' and first.data['status']=='ACTIVE'
""",
    )


def test_leave_and_ledger():
    execute(
        "attendance",
        """
async with Session.begin() as d:
    m=dict(id=uid(),owner=uid())
    stamp=now()-timedelta(days=2)
    slot=(await call('slot','internal/export'))[0]
    s=await add(d,'session',dict(status='FINAL',start=stamp.isoformat(),slot=slot['id'],policy=dict(Policy().model_dump(),id='qa')))
    r=await post(d,s,m,'ABSENT','SYSTEM','system','Missed session')
    l=await leave(stamp.date(),'Medical leave',dict(id=m['owner']),d)
    await approve(l['id'],True,dict(id=uid(),role='ADMIN'),d)
    ledger=await rows(d,'ledger',parent=r['id'])
    assert [e.data['points'] for e in ledger]==[-10,10]
    assert (await score(m['id'],dict(since=(stamp-timedelta(days=1)).isoformat()),d))['count']==0
    try:
        async with d.begin_nested():
            ledger[0].change(points=100)
            await d.flush()
    except Exception as e: assert 'immutable' in str(e)
    else: raise AssertionError('Ledger allowed mutation')
""",
    )
