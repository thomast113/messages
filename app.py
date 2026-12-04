import os, ssl, imaplib, smtplib, email, re, json, secrets
from email.message import EmailMessage
from email.utils import parseaddr, getaddresses, parsedate_to_datetime
from email.policy import default
from flask import Flask, request, jsonify, send_from_directory, abort
from datetime import datetime, timezone
app=Flask(__name__)
ACCOUNT='dillyskitchensketty@icloud.com'
PASSWORD=os.environ.get('ICLOUD_APP_PASSWORD','')
TOKEN=secrets.token_urlsafe(32)
CTX=ssl.create_default_context()
def connect():
    c=imaplib.IMAP4_SSL('imap.mail.me.com',993,ssl_context=CTX,timeout=25); c.login(ACCOUNT,PASSWORD); return c
def folders(c):
    _, rows=c.list(); out={'inbox':'INBOX'}
    for row in rows or []:
        if not row: continue
        s=row.decode(errors='replace'); m=re.match(r'\((.*?)\)\s+(?:"[^"]*"|NIL)\s+(.+)',s)
        if m:
            for role in ('Sent','Archive','Junk','Trash'):
                if '\\'+role in m[1].split(): out[role.lower()]=m[2].strip('"')
    return out
def select(c,f,readonly=True):
    if c.select('"'+f.replace('"','\\"')+'"',readonly=readonly)[0]!='OK': raise RuntimeError('Folder unavailable')
def body(m):
    p=m.get_body(preferencelist=('plain','html'))
    if not p:return ''
    t=p.get_content()
    if p.get_content_type()=='text/html':
        from bs4 import BeautifulSoup
        soup=BeautifulSoup(t,'html.parser')
        for el in soup(['script','style','blockquote']):el.decompose()
        t=soup.get_text('\n',strip=True)
    return t.strip()
def clean(t):
    return re.split(r'(?im)^On .{0,500}wrote:\s*$|^-----Original Message-----|^From: .+\nSent: ',t,maxsplit=1)[0].strip() or t
@app.before_request
def guard():
    if request.path.startswith('/api/') and request.headers.get('X-App-Token')!=TOKEN:abort(403)
@app.get('/')
def index():
    return open(os.path.join(app.root_path,'index.html')).read().replace('__TOKEN__',TOKEN)
@app.get('/api/messages')
def messages():
    if not PASSWORD:return jsonify(mode='demo',messages=[])
    result=[]; c=connect()
    try:
        fs=folders(c)
        for role in ('inbox','sent','archive'):
            if role not in fs:continue
            f=fs[role]; select(c,f); _, ids=c.uid('search',None,'ALL')
            for uid in ids[0].split()[-150:]:
                status, data=c.uid('fetch',uid,'(BODY.PEEK[] FLAGS)')
                if status!='OK':continue
                for item in data:
                    if not isinstance(item,tuple):continue
                    m=email.message_from_bytes(item[1],policy=default); sender=parseaddr(str(m.get('From',''))); mine=sender[1].lower()==ACCOUNT; recipients=getaddresses([str(m.get('To',''))]); people=[p for p in recipients if p[1].lower()!=ACCOUNT] if mine else [sender]
                    try:dt=parsedate_to_datetime(str(m['Date'])); date=dt.astimezone(timezone.utc).isoformat()
                    except Exception:date='1970-01-01T00:00:00+00:00'
                    full=body(m); subject=str(m.get('Subject','')); promo=bool(m.get('List-Unsubscribe') or m.get('List-Id'))
                    for name,addr in people:
                        if not addr:continue
                        result.append(dict(id=role+':'+uid.decode(),folder=f,uid=uid.decode(),name=name or addr,address=addr.lower(),mine=mine,date=date,subject=subject,body=clean(full),full=full,unread=not mine and b'\\Seen' not in item[0],promo=promo,messageId=str(m.get('Message-ID','')),references=str(m.get('References',''))))
        return jsonify(mode='live',messages=result)
    finally:c.logout()
@app.post('/api/read')
def read():
    if not PASSWORD:return jsonify(ok=True)
    d=request.json;c=connect()
    try:
        fs=folders(c)
        for m in d.get('messages',[]):
            if m['folder'] not in fs.values() or not str(m['uid']).isdigit():continue
            select(c,m['folder'],False);c.uid('store',m['uid'],'+FLAGS','(\\Seen)')
        return jsonify(ok=True)
    finally:c.logout()
@app.post('/api/send')
def send():
    if not PASSWORD:return jsonify(error='Demo mode: no email sent'),400
    d=request.json; addr=parseaddr(d.get('to',''))[1]; text=d.get('body','').strip(); subject=d.get('subject','').strip()
    if not addr or '@' not in addr or not text:return jsonify(error='Recipient and message required'),400
    m=EmailMessage();m['From']=f"Dilly’s Kitchen <{ACCOUNT}>";m['To']=addr;m['Subject']=subject or 'Message from Dilly’s Kitchen';m['Date']=email.utils.formatdate(localtime=True);m['Message-ID']=email.utils.make_msgid(domain='icloud.com');m.set_content(text)
    if d.get('replyId'):m['In-Reply-To']=d['replyId'];m['References']=(d.get('references','')+' '+d['replyId']).strip()
    with smtplib.SMTP('smtp.mail.me.com',587,timeout=25) as s:s.starttls(context=CTX);s.login(ACCOUNT,PASSWORD);s.send_message(m)
    warning=None
    try:
        c=connect()
        try:
            f=folders(c).get('sent')
            if f and c.append('"'+f+'"','\\Seen',None,m.as_bytes())[0]!='OK':warning='Email sent; sent-folder copy could not be saved.'
        finally:c.logout()
    except Exception:warning='Email sent; sent-folder copy could not be verified.'
    return jsonify(ok=True,warning=warning)
@app.errorhandler(Exception)
def errors(e):
    from werkzeug.exceptions import HTTPException
    if isinstance(e,HTTPException):return jsonify(error=e.name),e.code
    return jsonify(error='Mail operation failed. Check connection and app-specific password.'),502
if __name__=='__main__':app.run(host='127.0.0.1',port=8765,debug=False)
