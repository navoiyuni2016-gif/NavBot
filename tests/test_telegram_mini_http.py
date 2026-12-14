import json
import socket
import subprocess
import sys
import time
from pathlib import Path
from test_workflow import APP, Client, WorkflowAcceptance
from test_telegram_mini import signed,TOKEN

class TelegramMiniHTTPTests(WorkflowAcceptance):
    def configure(self):
        return self.ok(self.client('admin'),'/api/admin/integrations',{'kind':'telegram','token':TOKEN,'enabled':True})
    def test_public_page_has_scoped_telegram_csp_without_relaxing_admin(self):
        status,body,headers=self.public.request('/student')
        self.assertEqual(status,200);self.assertIn('student.js',body);self.assertIsNone(headers.get('X-Frame-Options'))
        self.assertIn('https://telegram.org',headers['Content-Security-Policy']);self.assertIn('https://web.telegram.org',headers['Content-Security-Policy'])
        _,_,staff_headers=self.public.request('/admin')
        self.assertEqual(staff_headers['X-Frame-Options'],'DENY');self.assertNotIn('https://telegram.org',staff_headers['Content-Security-Policy'])
        for asset in ('student.js','student.css','student-pattern.svg'):self.assertEqual(self.public.request('/assets/'+asset)[0],200)
    def test_separate_listener_allows_only_student_resources(self):
        self.configure()
        with socket.socket() as listener:
            listener.bind(('127.0.0.1',0))
            port=listener.getsockname()[1]
        database=Path(self.temp.name)/'test.sqlite3'
        with subprocess.Popen([sys.executable,str(APP),'--mini-only','--port',str(port),'--db',str(database)],
                              stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as server:
            try:
                mini=Client(f'http://127.0.0.1:{port}')
                for _ in range(100):
                    try:
                        if mini.request('/student')[0]==200:
                            break
                    except OSError:
                        time.sleep(.05)
                else:
                    self.fail('Mini App listener did not start')
                for path in ('/','/login','/admin','/kiosk','/tv','/owner','/api/settings','/api/requests','/student?demo=1'):
                    self.assertEqual(mini.request(path)[0],404,path)
                for path in ('/assets/student.js','/assets/student.css','/assets/national-mosaic.svg'):
                    self.assertEqual(mini.request(path)[0],200,path)
                brand=self.ok(mini,'/api/telegram/mini-brand')['settings']
                self.assertEqual(set(brand),{'office','university_short','branding'})
                self.assertEqual(mini.request('/api/ticket',{'section':0})[0],404)
                self.assertEqual(mini.request('/api/telegram/mini',{'action':'state'})[0],401)
                self.assertEqual(self.ok(mini,'/api/telegram/mini',{'init_data':signed(),'action':'state'}),{'linked':False,'lang':'uz'})
                self.assertEqual(self.public.request('/login')[0],200)
            finally:
                server.terminate()
                server.wait(timeout=5)

    def test_signed_public_api_refuses_cookie_only_and_cross_origin(self):
        self.configure()
        self.assertEqual(self.public.request('/api/telegram/mini',{'action':'state'})[0],401)
        self.assertEqual(self.client('admin').request('/api/telegram/mini',{'action':'state'})[0],401)
        data={'init_data':signed(),'action':'state'}
        self.assertEqual(self.ok(self.public,'/api/telegram/mini',data),{'linked':False,'lang':'uz'})
        self.assertEqual(self.public.request('/api/telegram/mini',data,headers={'Origin':'https://malicious.example'})[0],403)
        self.assertEqual(self.public.request('/api/telegram/mini',{'init_data':signed()+'&user=bad','action':'state'})[0],401)
    def test_link_failures_persist_and_sensitive_payloads_never_enter_audit(self):
        self.configure();admin=self.client('admin');sid='100000000001'
        code=self.ok(admin,'/api/telegram/code',{'hemis_id':sid,'identity_confirmed':True})['code']
        init=signed()
        for _ in range(5):
            result=self.ok(self.public,'/api/telegram/mini',{'init_data':init,'action':'link','hemis_id':sid,'code':'WRONG'})
            self.assertFalse(result['ok'])
        result=self.ok(self.public,'/api/telegram/mini',{'init_data':init,'action':'link','hemis_id':sid,'code':code})
        self.assertEqual(result['error_code'],'locked')
        audit=json.dumps(self.ok(admin,'/api/security/audit'))
        self.assertNotIn(init,audit);self.assertNotIn(code,audit);self.assertNotIn(TOKEN,audit)
        self.assertEqual(self.client('manager').request('/api/telegram/mini-config')[0],403)
        self.ok(admin,'/api/telegram/mini-config',{'url':'https://example.com/student'})
        self.assertEqual(self.ok(admin,'/api/telegram/mini-config')['url'],'https://example.com/student')

for name in list(WorkflowAcceptance.__dict__):
    if name.startswith('test_') and name not in TelegramMiniHTTPTests.__dict__:setattr(TelegramMiniHTTPTests,name,None)
del WorkflowAcceptance
